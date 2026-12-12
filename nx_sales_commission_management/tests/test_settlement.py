import hashlib
from datetime import date
from uuid import uuid4
from psycopg2 import IntegrityError
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged, Form
from odoo.tests.common import new_test_user
from odoo.tools import mute_logger


@tagged('post_install','-at_install')
class TestMonthlySettlements(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company=cls.env['res.company'].create({'name':'Monthly payout verification company'})
        cls.other=cls.env['res.company'].create({'name':'Other payout company'})
        cls.env=cls.env(context=dict(cls.env.context,allowed_company_ids=cls.company.ids))
        cls.policy=cls.env['nx.commission.company.policy'].create({'company_id':cls.company.id,'settlement_policy':'internal_monthly'})
        cls.manager=new_test_user(cls.env,login='nx_month_manager',groups='nx_sales_commission_management.group_manager',company_id=cls.company.id,company_ids=[Command.set(cls.company.ids)])
        cls.owner=new_test_user(cls.env,login='nx_month_owner',groups='nx_sales_commission_management.group_owner',company_id=cls.company.id,company_ids=[Command.set(cls.company.ids)])
        cls.delegate=new_test_user(cls.env,login='nx_month_delegate',groups='nx_sales_commission_management.group_settlement_approver,nx_sales_commission_management.group_payment_approver',company_id=cls.company.id,company_ids=[Command.set(cls.company.ids)])
        cls.user=new_test_user(cls.env,login='nx_month_worker',groups='nx_sales_commission_management.group_workshop',company_id=cls.company.id,company_ids=[Command.set(cls.company.ids)])
        cls.worker=cls.env['nx.commission.worker'].create({'partner_id':cls.user.partner_id.id,'user_id':cls.user.id,'is_cutter':True,'is_tailor':True,'is_salesperson':True})
        cls.worker2=cls.env['nx.commission.worker'].create({'partner_id':cls.env['res.partner'].create({'name':'Other monthly worker'}).id,'is_cutter':True})
        cls.method=cls.env['nx.commission.payment.method'].create({'name':'Recorded Cash','kind':'cash'})
        cls.Settlement=cls.env['nx.commission.settlement'];cls.Payment=cls.env['nx.commission.worker.payment']

    def earn(self,amount=100,operation='cutting',when='2026-01-15',worker=None):
        key=uuid4().hex
        return self.env['nx.commission.earning']._post_work({'worker_id':(worker or self.worker).id,'company_id':self.company.id,
            'currency_id':self.company.currency_id.id,'source_module':'nx_settlement_test_source','source_order':'Confirmed fixture work',
            'source_order_key':key,'source_line_key':key,'source_assignment_key':key,'source_reference':'Confirmed fixture '+key,
            'operation':operation,'quantity':1,'unit_rate':amount,'amount':self.company.currency_id.round(amount),'work_cycle':1,
            'earning_date':when,'occurred_at':fields.Datetime.now()})

    def settlement(self,month='2026-01-01',approve=True,worker=None):
        record=self.Settlement.with_user(self.manager).create({'worker_id':(worker or self.worker).id,'month':month})
        record.action_review()
        if approve:record.with_user(self.owner).action_approve()
        return record

    def pay(self,settlement,amount,key=None,**extra):
        return self.Payment.with_user(self.delegate).create({'settlement_id':settlement.id,'amount':amount,
            'method_id':self.method.id,'request_key':key or str(uuid4()),**extra})

    def adjust(self,entry,amount,when='2026-02-05',approve=True):
        from unittest.mock import patch
        request=self.env['nx.commission.earning.adjustment'].create({'earning_id':entry.id,'amount':amount,'reason':'Explicit approved work correction'})
        if approve:
            with patch.object(fields.Date,'context_today',return_value=date.fromisoformat(when)):
                request.with_user(self.owner).action_approve()
        return request

    def test_same_worker_categories_and_signed_adjustments(self):
        cut=self.earn(100);self.earn(200,'stitching')
        self.adjust(cut,25,when='2026-01-20')
        self.adjust(cut,50,approve=False)
        record=self.settlement()
        self.assertEqual(record.cutting_total,100);self.assertEqual(record.stitching_total,200)
        self.assertEqual(record.adjustments_total,25);self.assertEqual(record.total_earned,325)
        self.assertEqual(len(record.line_ids),3)
        self.assertEqual(record.state,'approved')

    def test_multiple_workers_and_future_earnings_excluded(self):
        self.earn(100);self.earn(500,worker=self.worker2);self.earn(900,when='2026-02-01')
        record=self.settlement();other=self.settlement(worker=self.worker2)
        self.assertEqual(record.total_earned,100);self.assertEqual(other.total_earned,500)
        self.assertEqual(len(record.line_ids),1)

    def test_partial_multiple_and_full_payouts_idempotent(self):
        self.earn(100);record=self.settlement()
        first=self.pay(record,30);first.with_user(self.owner).action_confirm();first.with_user(self.owner).action_confirm()
        self.assertEqual(record.total_paid,30);self.assertEqual(record.remaining_payable,70);self.assertEqual(record.state,'partial')
        second=self.pay(record,70);second.with_user(self.delegate).action_confirm()
        self.assertEqual(record.total_paid,100);self.assertEqual(record.state,'paid')
        self.assertEqual(self.worker.payments_received,100);self.assertEqual(self.worker.earned_remaining,0)
        self.assertEqual(self.worker.approved_remaining,0);self.assertTrue(self.worker.last_payment_date)

    def test_previous_outstanding_stays_separate(self):
        self.earn(100);january=self.settlement();self.pay(january,30).with_user(self.owner).action_confirm()
        self.earn(200,when='2026-02-10');february=self.settlement('2026-02-01')
        self.assertEqual(february.previous_outstanding,70)
        self.assertEqual(february.total_earned,200);self.assertEqual(february.remaining_payable,200)
        self.pay(february,50).with_user(self.owner).action_confirm()
        self.assertEqual(january.remaining_payable,70);self.assertEqual(february.remaining_payable,150)
        action=february.action_oldest_unpaid();self.assertIn(('month','<',february.month),action['domain'])
        from unittest.mock import patch
        with patch.object(fields.Date,'context_today',return_value=date(2026,2,15)):
            worker=self.worker.with_user(self.user)
            action=worker.action_previous_unpaid_settlements()
            self.assertEqual(self.Settlement.with_user(self.user).search(action['domain']).ids,january.ids)
        self.assertTrue(self.env.ref('nx_sales_commission_management.action_outstanding_settlements'))

    def test_late_entries_next_open_settlement(self):
        original=self.earn(100);january=self.settlement();snapshot=january.line_ids.read(['amount','snapshot'])
        late=self.earn(40,when='2026-01-20');self.adjust(original,-10)
        february=self.settlement('2026-02-01')
        self.assertEqual(february.total_earned,30)
        self.assertEqual(february.line_ids.filtered('late_entry').earning_id,late)
        self.assertEqual(january.line_ids.read(['amount','snapshot']),snapshot)
        self.assertEqual(january.total_earned,100)

    def test_negative_month_owner_review_no_payout_or_automatic_recovery(self):
        original=self.earn(100);january=self.settlement();payment=self.pay(january,100);payment.with_user(self.owner).action_confirm()
        self.adjust(original,-50)
        february=self.settlement('2026-02-01',approve=False)
        self.assertEqual(february.total_earned,-50);self.assertEqual(february.review_ids.kind,'negative')
        with self.assertRaises(UserError):february.with_user(self.owner).action_approve()
        review=february.review_ids;review.with_user(self.owner).resolution='Reviewed; no recovery is authorized. Await future approved earning.'
        review.with_user(self.owner).action_resolve()
        with self.assertRaises(UserError):february.with_user(self.owner).action_approve()
        self.assertEqual(payment.state,'confirmed');self.assertEqual(january.total_paid,100)

    def test_duplicate_period_and_allocation_database_guards(self):
        self.earn(100);self.settlement()
        with self.assertRaises(IntegrityError),mute_logger('odoo.sql_db'),self.cr.savepoint():
            self.Settlement.create({'worker_id':self.worker.id,'month':'2026-01-19'})
        other=self.Settlement.create({'worker_id':self.worker.id,'month':'2026-02-01'})
        with self.assertRaises(UserError):other.action_review()
        self.env.cr.execute("SELECT indexdef FROM pg_indexes WHERE indexname='nx_commission_settlement_line_earning_unique'")
        self.assertIn('UNIQUE',self.env.cr.fetchone()[0])

    def test_duplicate_payout_request_database_guard(self):
        self.earn(100);record=self.settlement();key=str(uuid4());self.pay(record,30,key)
        with self.assertRaises(IntegrityError),mute_logger('odoo.sql_db'),self.cr.savepoint():self.pay(record,30,key.upper().replace('-',''))

    def test_duplicate_confirmed_payment_reference(self):
        self.earn(100)
        record=self.settlement()
        first=self.pay(record,20,external_reference=' Payout-42 ')
        second=self.pay(record,20,external_reference='Payout-42')
        first.with_user(self.owner).action_confirm()
        self.assertEqual(first.external_reference,'Payout-42')
        with self.assertRaisesRegex(ValidationError,'already uses'),self.cr.savepoint():
            second.with_user(self.delegate).action_confirm()
        self.assertEqual(second.state,'draft')
        self.assertEqual(record.total_paid,20)

    def test_payment_overpay_zero_negative_nonfinite_and_precision(self):
        self.earn(100);record=self.settlement()
        excessive=self.pay(record,101)
        with self.assertRaises(ValidationError):excessive.with_user(self.owner).action_confirm()
        for amount in (0,-1,float('inf'),float('nan')):
            with self.subTest(amount=amount),self.assertRaises(ValidationError),mute_logger('odoo.sql_db'),self.cr.savepoint():self.pay(record,amount)
        payment=self.pay(record,12.3456);self.assertEqual(payment.amount,self.company.currency_id.round(12.3456))

    def test_unauthorized_worker_manager_and_self_approval(self):
        self.earn(100)
        with self.assertRaises(AccessError):self.Settlement.with_user(self.user).create({'worker_id':self.worker.id})
        record=self.settlement(approve=False)
        with self.assertRaises(AccessError):record.with_user(self.manager).action_approve()
        record.with_user(self.delegate).action_approve()
        payment_values={'settlement_id':record.id,'amount':30,'method_id':self.method.id}
        for person in (self.user,self.manager):
            with self.assertRaises(AccessError):self.Payment.with_user(person).create(payment_values)
        payment=self.pay(record,30)
        with self.assertRaises(AccessError):payment.with_user(self.manager).write({'amount':50})
        with self.assertRaises(AccessError):payment.with_user(self.manager).action_cancel()
        with self.assertRaises(AccessError):payment.with_user(self.manager).action_confirm()
        self.user.group_ids |= self.env.ref('nx_sales_commission_management.group_owner')
        with self.assertRaises(AccessError):payment.with_user(self.user).action_confirm()
        other=self.earn(20,when='2026-02-02')
        february=self.settlement('2026-02-01',approve=False)
        with self.assertRaises(AccessError):february.with_user(self.user).action_approve()

    def test_forged_context_and_direct_workflow_values_rejected(self):
        self.earn(100)
        for ctx in ({'default_state':'approved'},{'default_approved_by_id':self.owner.id},{'default_revision':5}):
            with self.assertRaises(AccessError):self.Settlement.with_user(self.manager).with_context(**ctx).create({'worker_id':self.worker.id})
        record=self.settlement()
        for ctx in ({'default_state':'confirmed'},{'default_confirmed_by_id':self.owner.id},{'default_confirmed_at':str(fields.Datetime.now())}):
            with self.assertRaises(AccessError):self.Payment.with_user(self.delegate).with_context(**ctx).create({'settlement_id':record.id,'amount':10,'method_id':self.method.id})
        for vals in ({'state':'paid'},{'total_paid':999},{'approved_by_id':self.owner.id}):
            with self.assertRaises(AccessError):record.with_user(self.manager).write(vals)
        with self.assertRaises(AccessError):record.line_ids.with_context(_nx_snapshot=True).write({'amount':999})
        with self.assertRaises(AccessError):self.env['nx.commission.settlement.line'].with_context(_nx_snapshot=True).create({'amount':999})

    def test_confirmed_payment_immutable_review_preserves_money(self):
        original=self.earn(100);record=self.settlement();payment=self.pay(record,40);payment.with_user(self.owner).action_confirm()
        before=payment.read(['amount','state','confirmed_by_id','confirmed_at'])
        for vals in ({'amount':1},{'state':'draft'},{'currency_id':self.company.currency_id.id}):
            with self.assertRaises(AccessError):payment.write(vals)
        with self.assertRaises(UserError):payment.action_cancel()
        payment.correction_reason='Owner must investigate bank-reference mismatch';payment.action_request_correction();payment.action_request_correction()
        review=record.review_ids;self.assertEqual(len(review),1)
        with self.assertRaises(AccessError):review.with_user(self.manager).write({'resolution':'Forged approval'})
        review.with_user(self.owner).resolution='Reviewed; no cash recovery evidence. Keep confirmed payout unchanged.'
        review.with_user(self.owner).action_resolve()
        self.assertEqual(payment.read(['amount','state','confirmed_by_id','confirmed_at']),before)
        self.assertEqual(original.amount,100)

    def test_owner_cancel_unpaid_releases_but_retains_snapshot(self):
        original=self.earn(100);record=self.settlement();snap=record.line_ids.read(['amount','snapshot','earning_id'])
        record.review_reason='Rebuild unpaid allocation';record.action_request_cancellation();record.action_request_cancellation()
        self.assertEqual(len(record.review_ids),1)
        review=record.review_ids;review.with_user(self.owner).resolution='Approved unpaid cancellation'
        review.with_user(self.owner).action_cancel_unpaid()
        self.assertEqual(record.state,'cancelled');self.assertFalse(record.line_ids.active_allocation)
        self.assertEqual(record.line_ids.read(['amount','snapshot','earning_id']),snap)
        replacement=self.settlement();self.assertEqual(replacement.line_ids.earning_id,original)

    def test_paid_cancellation_never_rewrites_payout(self):
        self.earn(100);record=self.settlement();payment=self.pay(record,40);payment.with_user(self.owner).action_confirm()
        record.review_reason='Investigate requested cancellation';record.action_request_cancellation()
        review=record.review_ids;review.with_user(self.owner).resolution='Partial payout already made'
        with self.assertRaises(UserError):review.with_user(self.owner).action_cancel_unpaid()
        self.assertEqual(record.state,'partial');self.assertEqual(record.total_paid,40)

    def test_company_and_worker_privacy(self):
        self.earn(100);record=self.settlement();self.earn(200,worker=self.worker2);other=self.settlement(worker=self.worker2)
        self.assertEqual(self.Settlement.with_user(self.user).search([]),record)
        with self.assertRaises(AccessError):other.with_user(self.user).read(['total_earned'])
        with self.assertRaises(AccessError):other.line_ids.with_user(self.user).read(['amount'])
        foreign=self.env['nx.commission.payment.method'].with_company(self.other).create({'name':'Foreign Cash','kind':'cash'})
        with self.assertRaises(ValidationError),self.cr.savepoint():self.Payment.create({'settlement_id':record.id,'amount':10,'method_id':foreign.id})
        with self.assertRaises(AccessError):record.with_user(self.manager).with_context(allowed_company_ids=self.other.ids).read(['total_earned'])
        with self.assertRaises(ValidationError),self.cr.savepoint():self.Settlement.with_context(allowed_company_ids=(self.company|self.other).ids).create({'worker_id':self.worker.id,'company_id':self.other.id})

    def test_explicit_policy_currency_and_inactive_worker(self):
        self.policy.settlement_policy='undecided'
        with self.assertRaises(UserError),self.cr.savepoint():self.Settlement.create({'worker_id':self.worker.id})
        self.policy.settlement_policy='internal_monthly';self.earn(100);self.worker.active=False
        record=self.settlement();self.assertEqual(record.total_earned,100)
        currency=self.env['res.currency'].search([('id','!=',self.company.currency_id.id),('active','=',True)],limit=1)
        if currency:
            with self.assertRaises(ValidationError),self.cr.savepoint():self.Settlement.create({'worker_id':self.worker.id,'month':'2026-02-01','currency_id':currency.id})

    def test_draft_cancel_and_payment_draft_cancel(self):
        self.earn(100);draft=self.Settlement.create({'worker_id':self.worker.id});draft.review_reason='Draft entered in wrong month';draft.action_request_cancellation()
        self.assertEqual(draft.state,'cancelled')
        record=self.settlement();payment=self.pay(record,10);payment.action_cancel()
        with self.assertRaises(UserError):payment.with_user(self.owner).action_confirm()
        self.assertEqual(record.total_paid,0)

    def test_reports_access_confirmed_only_and_one_credit(self):
        self.earn(100);record=self.settlement();payment=self.pay(record,10)
        report=self.env['ir.actions.report']
        with self.assertRaises(UserError):report._render_qweb_html('nx_sales_commission_management.worker_payment_receipt',payment.ids)
        payment.with_user(self.owner).action_confirm()
        for name,ids in [('settlement_statement',record.ids),('worker_payment_receipt',payment.ids)]:
            html,_=report.with_user(self.user)._render_qweb_html('nx_sales_commission_management.'+name,ids)
            self.assertEqual(html.decode().count('Software System developed by NerithonX Technologies'),1)
            self.assertIn(self.company.name,html.decode())
        with self.assertRaises(AccessError):report.with_user(self.manager).with_context(allowed_company_ids=self.other.ids)._render_qweb_html('nx_sales_commission_management.settlement_statement',record.ids)

    def test_native_forms_onchange_and_views(self):
        self.earn(100);record=self.settlement()
        with Form(self.Payment.with_user(self.delegate)) as form:
            form.settlement_id=record;form.amount=20;form.method_id=self.method
        payment=form.record;self.assertEqual(payment.company_id,self.company)
        self.assertEqual(payment.currency_id,self.company.currency_id)
        self.assertTrue(self.env.ref('nx_sales_commission_management.action_settlements'))
        self.assertIn('Total earned',str(self.policy.settlement_dashboard))

    def test_ledger_accounting_and_snapshots_unchanged(self):
        cut=self.earn(100);stitch=self.earn(200,'stitching');before=(cut|stitch).read()
        tables=['account_move','account_move_line','account_payment','account_partial_reconcile']
        def fingerprints():
            result={}
            for table in tables:
                self.cr.execute('SELECT row_to_json(t)::text FROM '+table+' t ORDER BY id');result[table]=hashlib.sha256(repr(self.cr.fetchall()).encode()).hexdigest()
            return result
        money=fingerprints();record=self.settlement();self.pay(record,150).with_user(self.owner).action_confirm()
        self.assertEqual((cut|stitch).read(),before);self.assertEqual(fingerprints(),money)
        with self.assertRaises(AccessError):record.unlink()
        with self.assertRaises(AccessError):record.line_ids.unlink()
        with self.assertRaises(AccessError):record.payment_ids.unlink()

    def test_native_settlement_form_and_zero_net_approval(self):
        original=self.earn(100);self.settlement()
        self.adjust(original,-100);self.earn(100,'stitching',when='2026-02-10')
        with Form(self.Settlement.with_user(self.manager)) as form:
            form.worker_id=self.worker
            form.month=date(2026,2,1)
        record=form.record;record.action_review();record.with_user(self.owner).action_approve()
        self.assertEqual(record.total_earned,0);self.assertEqual(record.state,'paid')
        self.assertFalse(record.payment_ids)

    def test_mixed_currency_settlements_do_not_convert_or_aggregate(self):
        other_currency=self.env['res.currency'].with_context(active_test=False).search([('id','!=',self.company.currency_id.id)],limit=1)
        other_currency.active=True
        self.policy.write({'currency_mode':'allowed','allowed_currency_ids':[Command.link(other_currency.id)]})
        self.earn(100);first=self.settlement()
        # A separate trusted-source fixture in an explicitly allowed currency.
        key=uuid4().hex
        self.env['nx.commission.earning']._post_work({'worker_id':self.worker.id,'company_id':self.company.id,
            'currency_id':other_currency.id,'source_module':'nx_settlement_test_source','source_order':'Other currency fixture',
            'source_order_key':key,'source_line_key':key,'source_assignment_key':key,'source_reference':key,'operation':'cutting',
            'quantity':1,'unit_rate':75,'amount':75,'work_cycle':1,'earning_date':'2026-01-15','occurred_at':fields.Datetime.now()})
        second=self.Settlement.create({'worker_id':self.worker.id,'month':'2026-01-01','currency_id':other_currency.id})
        second.action_review();second.with_user(self.owner).action_approve()
        self.assertEqual(first.total_earned,100);self.assertEqual(second.total_earned,75)
        self.assertNotEqual(first.currency_id,second.currency_id)
        self.assertFalse(self.Settlement._fields['total_earned'].aggregator)
        self.assertEqual(second.previous_outstanding,0)

    def test_late_entries_use_earliest_open_settlement(self):
        self.earn(100);self.settlement()
        late=self.earn(50,when='2026-01-25')
        february,march=self.Settlement.create([{'worker_id':self.worker.id,'month':'2026-02-01'}, {'worker_id':self.worker.id,'month':'2026-03-01'}])
        with self.assertRaises(UserError):march.action_review()
        february.action_review()
        self.assertEqual(february.line_ids.earning_id,late)
        self.assertEqual(february.total_earned,50)
