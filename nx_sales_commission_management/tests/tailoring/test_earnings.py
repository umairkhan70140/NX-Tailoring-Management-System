from datetime import timedelta
from unittest.mock import patch
from psycopg2 import IntegrityError
from odoo import Command,fields
from odoo.exceptions import AccessError,UserError,ValidationError
from odoo.tests import TransactionCase,tagged
from odoo.tests.common import new_test_user
from odoo.tools import mute_logger


@tagged('post_install','-at_install')
class TestAutomaticEarnings(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pkr=cls.env.ref('base.PKR'); cls.pkr.active=True
        cls.company=cls.env['res.company'].create({'name':'Earning test company','currency_id':cls.pkr.id})
        cls.other=cls.env['res.company'].create({'name':'Other earning company','currency_id':cls.pkr.id})
        cls.env=cls.env(context=dict(cls.env.context,allowed_company_ids=[cls.company.id]))
        cls.env['nx.commission.company.policy'].create({'company_id':cls.company.id})
        cls.env['nx.commission.company.policy'].with_company(cls.other).create({'company_id':cls.other.id})
        cls.staff=new_test_user(cls.env,login='nx_earning_staff',groups='nx_tailoring_management.group_tailoring_user',company_id=cls.company.id,company_ids=[Command.set([cls.company.id])])
        cls.manager=new_test_user(cls.env,login='nx_earning_manager',groups='nx_sales_commission_management.group_integration_manager',company_id=cls.company.id,company_ids=[Command.set([cls.company.id])])
        cls.worker_user=new_test_user(cls.env,login='nx_earning_worker',groups='nx_sales_commission_management.group_workshop',company_id=cls.company.id,company_ids=[Command.set([cls.company.id])])
        cls.worker=cls.env['nx.commission.worker'].create({'partner_id':cls.worker_user.partner_id.id,'user_id':cls.worker_user.id,'is_cutter':True,'is_tailor':True})
        cls.cutter=cls.env['tailoring.cutter'].create({'name':'Earning cutter'})
        cls.tailor=cls.env['tailoring.tailor'].create({'name':'Earning tailor'})
        cls.link=cls.env['nx.tailoring.worker.link'].create({'worker_id':cls.worker.id,'cutter_id':cls.cutter.id,'tailor_id':cls.tailor.id})
        cls.garment=cls.env['tailoring.garment.type'].create({'name':'Earning sample garment','gender':'both'})
        for operation,value in [('cutting',100.1234),('stitching',300)]:
            cls.env['nx.commission.rate.rule'].create({'name':'Earning '+operation,'garment_type_id':cls.garment.id,
                'operation':operation,'value':value,'basis':'unit'}).action_approve()
        cls.Ledger=cls.env['nx.commission.earning']

    def order(self,quantity=2,authorize=True):
        order=self.env['tailoring.order'].create({'customer_name':'Earning sample customer','customer_phone':'03001234567','gender':'both',
            'company_id':self.company.id,'currency_id':self.pkr.id,'delivery_date':fields.Date.today()})
        line=self.env['tailoring.order.line'].create({'order_id':order.id,'garment_type_id':self.garment.id,'quantity':quantity,'tailor_id':self.tailor.id})
        line.fabric_line_ids.write({'cutter_id':self.cutter.id,'tailor_id':self.tailor.id})
        if authorize:
            order.action_prepare_commission_assignments();order.nx_assignment_ids.action_authorize()
        return order,line

    def entries(self,line):
        return self.Ledger.search([('source_line_key','=',str(line.id)),('source_module','=','nx_tailoring_commission')])

    def done(self,order):
        order.with_context(skip_stitching_validation=True).action_start_stitching()
        order.action_mark_done()

    def test_cutting_and_stitching_same_person_and_totals(self):
        order,line=self.order()
        self.assertFalse(self.entries(line))
        line.fabric_line_ids.with_user(self.staff).action_confirm_cutting_completed()
        cut=self.entries(line)
        self.assertEqual(len(cut),1);self.assertEqual(cut.operation,'cutting')
        self.assertEqual(cut.quantity,2);self.assertEqual(cut.unit_rate,100.1234);self.assertEqual(cut.amount,200.25)
        self.assertEqual(cut.create_uid,self.staff)
        self.assertNotIn(self.staff.partner_id,cut.message_partner_ids)
        self.done(order)
        entries=self.entries(line)
        self.assertEqual(len(entries),2);self.assertEqual(entries.worker_id,self.worker)
        self.assertEqual(self.worker.total_earned,800.25)
        self.assertEqual(self.worker.cutting_earned,200.25)
        self.assertEqual(self.worker.stitching_earned,600)
        self.assertEqual(self.worker.current_month_earned,800.25)
        self.assertEqual(self.worker.completed_garments,2)
        self.assertEqual(self.worker.completed_cutting_units,2)

    def test_pkr_job_reconciles_dashboard_profiles_and_posted_cost(self):
        from odoo.tools.misc import format_amount

        order, line = self.order(quantity=1, authorize=False)
        line.price_unit = 2200
        profile_rules = self.env['nx.commission.rate.rule'].create([
            {'name': 'Cutter override', 'garment_type_id': self.garment.id, 'operation': 'cutting',
             'value': 300, 'basis': 'unit', 'workshop_cutter_id': self.cutter.id},
            {'name': 'Tailor override', 'garment_type_id': self.garment.id, 'operation': 'stitching',
             'value': 300, 'basis': 'unit', 'workshop_tailor_id': self.tailor.id},
        ])
        profile_rules.action_approve()
        self.assertIn(format_amount(self.env, 600, self.pkr), line.nx_workshop_labor_estimate)
        self.assertIn(format_amount(self.env, 1600, self.pkr), line.nx_workshop_labor_detail)
        self.assertFalse(self.entries(line))
        action = order.action_open_commission_assignments()
        self.assertIn(('order_id', '=', order.id), action['domain'])
        order.nx_assignment_ids.action_authorize()
        line.fabric_line_ids.action_confirm_cutting_completed()
        self.done(order)
        order.write({'state': 'done'})
        entries = self.entries(line)
        self.assertEqual({entry.operation: entry.amount for entry in entries}, {'cutting': 300, 'stitching': 300})
        self.assertEqual(entries.worker_id, self.worker)
        self.assertIn('Posted work', line.nx_workshop_labor_estimate)

        today = str(fields.Date.context_today(self.env['nx.commission.company.policy']))
        policy = self.env['nx.commission.company.policy']
        rows = policy.get_owner_dashboard_rows(self.company.id, today, today, 'workers', self.worker.reference)['rows']
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['cutting_earnings'][0]['value'], 300)
        self.assertEqual(rows[0]['stitching_earnings'][0]['value'], 300)
        profile = policy.get_workshop_worker_profile(self.company.id, self.worker.id, 'custom', today, today)
        for operation in profile['operations']:
            self.assertEqual(operation['earnings'][0]['value'], 300)
            self.assertEqual(operation['history'][0]['order'], order.name)
            self.assertEqual(operation['history'][0]['settlement_status'], 'Unsettled')

        policy.search([('company_id', '=', self.company.id)]).settlement_policy = 'internal_monthly'
        settlement = self.env['nx.commission.settlement'].with_user(self.manager).create({
            'worker_id': self.worker.id, 'month': fields.Date.to_date(today).replace(day=1),
        })
        settlement.action_review()
        settlement.with_env(self.env).action_approve()
        self.assertEqual(settlement.line_ids.earning_id, entries)
        self.assertEqual((settlement.cutting_total, settlement.stitching_total), (300, 300))
        method = self.env['nx.commission.payment.method'].create({'name': 'Workshop fixture cash', 'kind': 'cash'})
        payment = self.env['nx.commission.worker.payment'].create({
            'settlement_id': settlement.id, 'amount': 200, 'method_id': method.id,
        })
        payment.action_confirm()
        payment.action_confirm()
        self.assertEqual((settlement.total_paid, settlement.remaining_payable), (200, 400))
        self.assertEqual(self.entries(line), entries)
        for operation in policy.get_workshop_worker_profile(self.company.id, self.worker.id)['operations']:
            self.assertEqual(operation['history'][0]['settlement_status'], 'Partially Paid')
            self.assertEqual(operation['earnings'][0]['value'], 300)

    def test_same_name_different_identities_and_four_completed_units(self):
        name = 'Two distinct workshop identities'
        Partner = self.env['res.partner']
        Worker = self.env['nx.commission.worker']
        central_cut = Worker.create({
            'partner_id': Partner.create({'name': name, 'phone': '03001110001'}).id, 'is_cutter': True,
        })
        central_stitch = Worker.create({
            'partner_id': Partner.create({'name': name, 'phone': '03001110002'}).id, 'is_tailor': True,
        })
        cutter = self.env['tailoring.cutter'].create({'name': name, 'phone': '03001110001'})
        tailor = self.env['tailoring.tailor'].create({'name': name, 'phone': '03001110002'})
        link = self.env['nx.tailoring.worker.link']
        link.create([{'worker_id': central_cut.id, 'cutter_id': cutter.id},
                     {'worker_id': central_stitch.id, 'tailor_id': tailor.id}])
        self.env['nx.commission.rate.rule'].create({
            'name': 'Four-unit specific cutting', 'garment_type_id': self.garment.id,
            'operation': 'cutting', 'value': 300, 'basis': 'unit', 'workshop_cutter_id': cutter.id,
        }).action_approve()
        order, line = self.order(quantity=4, authorize=False)
        line.tailor_id = tailor
        line.fabric_line_ids.write({'cutter_id': cutter.id, 'tailor_id': tailor.id})
        order.action_prepare_commission_assignments()
        order.nx_assignment_ids.action_authorize()
        line.fabric_line_ids.action_confirm_cutting_completed()
        self.done(order)
        self.assertEqual({entry.operation: (entry.worker_id.id, entry.amount, entry.quantity)
                          for entry in self.entries(line)}, {
            'cutting': (central_cut.id, 1200, 4), 'stitching': (central_stitch.id, 1200, 4),
        })

    def test_multiple_fabrics_wait_for_all_and_no_duplicate(self):
        order,line=self.order()
        lining=self.env['tailoring.order.line.fabric'].create({'order_line_id':line.id,'name':'Earning lining','cutter_id':self.cutter.id,'tailor_id':self.tailor.id})
        (line.fabric_line_ids-lining).action_confirm_cutting_completed()
        self.assertFalse(self.entries(line))
        lining.action_confirm_cutting_completed()
        self.assertEqual(len(self.entries(line)),1)
        line.fabric_line_ids.action_confirm_cutting_completed()
        self.assertEqual(len(self.entries(line)),1)
        self.done(order)
        order.write({'state':'done'})
        self.assertEqual(len(self.entries(line)),2)

    def test_missing_assignment_and_late_authorization_flag_review(self):
        order,line=self.order(authorize=False)
        line.fabric_line_ids.action_confirm_cutting_completed()
        self.assertFalse(self.entries(line))
        self.assertTrue(self.env['nx.tailoring.earning.review'].search([('source_line_key','=',str(line.id))]))
        order.action_prepare_commission_assignments();order.nx_assignment_ids.action_authorize()
        line.fabric_line_ids.action_confirm_cutting_completed()
        self.assertFalse(self.entries(line))

    def test_reset_reconfirmation_new_cycle_preserves_old(self):
        order,line=self.order()
        line.fabric_line_ids.action_confirm_cutting_completed()
        first=self.entries(line);before=first.read(['amount','quantity','unit_rate','audit_snapshot'])
        order.with_context(skip_stitching_validation=True).action_start_stitching()
        order._reset_to_pending('Earning reset test','stitching')
        self.assertEqual(first.read(['amount','quantity','unit_rate','audit_snapshot']),before)
        self.assertEqual(order.nx_work_cycle,2)
        order.action_prepare_commission_assignments()
        order.nx_assignment_ids.filtered(lambda a:a.work_cycle==2).action_authorize()
        line.fabric_line_ids.action_confirm_cutting_completed()
        self.assertEqual(len(self.entries(line)),2)
        self.assertEqual(set(self.entries(line).mapped('work_cycle')),{1,2})

    def test_revoke_and_reconfirm_same_cycle_does_not_pay_twice(self):
        order,line=self.order();line.fabric_line_ids.action_confirm_cutting_completed()
        original=self.entries(line)
        line.fabric_line_ids.action_revoke_cutting()
        line.fabric_line_ids.action_confirm_cutting_completed()
        self.assertEqual(self.entries(line),original)

    def test_cancellation_keeps_earnings_and_requires_review(self):
        order,line=self.order();line.fabric_line_ids.action_confirm_cutting_completed()
        first=self.entries(line);before=first.read(['amount','audit_snapshot'])
        order.action_cancel()
        self.assertEqual(first.read(['amount','audit_snapshot']),before)
        self.assertTrue(self.env['nx.tailoring.earning.review'].search([('source_line_key','=',str(line.id))]))

    def test_rate_revision_uses_frozen_assignment(self):
        order,line=self.order()
        original=order.nx_assignment_ids.filtered(lambda a:a.operation=='cutting').rate_rule_id
        original_date=original.date_start
        # A future version does not change the authorized job or its earning.
        revision=self.env['nx.commission.rate.rule'].browse(original.action_new_version()['res_id'])
        revision.value=999;revision.action_approve()
        line.fabric_line_ids.action_confirm_cutting_completed()
        self.assertEqual(self.entries(line).unit_rate,100.1234)

    def test_staff_worker_and_company_security(self):
        order,line=self.order();line.fabric_line_ids.with_user(self.staff).action_confirm_cutting_completed()
        entry=self.entries(line)
        self.assertEqual(self.Ledger.with_user(self.worker_user).search([]),entry)
        self.assertEqual(entry.with_user(self.worker_user).amount,200.25)
        self.assertEqual(self.worker.with_user(self.worker_user).total_earned,200.25)
        with self.assertRaises(AccessError):entry.with_user(self.staff).read(['amount'])
        with self.assertRaises(AccessError):entry.with_user(self.worker_user).read(['audit_snapshot'])
        with self.assertRaises(AccessError):self.Ledger.with_user(self.manager).with_context(_nx_ledger_post=True).create({'worker_id':self.worker.id})
        with self.assertRaises(AccessError):entry.with_user(self.manager).write({'amount':0})
        with self.assertRaises(AccessError):entry.unlink()
        other_worker=self.env['nx.commission.worker'].with_company(self.other).create({'partner_id':self.env['res.partner'].create({'name':'Other earning worker'}).id,'is_cutter':True})
        vals={key:entry[key].id if entry._fields[key].type=='many2one' else entry[key] for key in (
            'company_id','currency_id','source_module','source_order','source_order_key','source_line_key','source_assignment_key','source_reference','operation','quantity','unit_rate','amount','work_cycle','earning_date','occurred_at')}
        vals.update(company_id=self.other.id,worker_id=other_worker.id)
        other=self.Ledger.with_company(self.other)._post_work(vals)
        self.assertNotIn(other,self.Ledger.with_user(self.manager).search([]))
        self.assertNotIn(other,self.Ledger.with_user(self.worker_user).search([]))

    def test_adjustment_and_reversal_are_append_only(self):
        order,line=self.order();line.fabric_line_ids.action_confirm_cutting_completed()
        entry=self.entries(line);before=entry.read(['amount','unit_rate','quantity','audit_snapshot'])
        Request=self.env['nx.commission.earning.adjustment']
        request=Request.with_user(self.manager).create({'earning_id':entry.id,'amount':-50,'reason':'Approved quality correction'})
        with self.assertRaises(AccessError):request.with_user(self.manager).action_approve()
        request.with_env(self.env).action_approve()
        self.assertEqual(entry.read(['amount','unit_rate','quantity','audit_snapshot']),before)
        self.assertEqual(entry.net_amount,150.25)
        self.assertEqual(self.worker.total_earned,150.25)
        with self.assertRaises(AccessError):request.write({'amount':-5})
        with self.assertRaises(UserError):request.with_env(self.env).action_approve()
        reversal=Request.create({'earning_id':entry.id,'kind':'reversal','reason':'Owner approves remaining reversal'})
        reversal.action_approve()
        self.assertEqual(entry.net_amount,0)
        self.assertEqual(len(self.entries(line)),3)
        self.assertEqual(self.worker.completed_cutting_units,2)
        own=self.Ledger.with_user(self.worker_user).search([]).read()
        self.assertEqual(len(own),3)
        self.assertTrue(all('request_id' not in row and 'audit_snapshot' not in row for row in own))
        excessive=Request.create({'earning_id':entry.id,'amount':-1,'reason':'Invalid excess deduction'})
        with self.assertRaises(ValidationError),self.cr.savepoint():excessive.action_approve()

    def test_source_history_preserved_and_no_customer_money_side_effects(self):
        order,line=self.order()
        fields_to_check=['amount_total','amount_paid','advance_payment','remaining_balance','invoice_id','currency_id']
        before=order.read(fields_to_check)
        moves=self.env['account.move'].search_count([]);payments=self.env['account.payment'].search_count([])
        line.fabric_line_ids.action_confirm_cutting_completed()
        history=line.fabric_line_ids.cutting_history_ids
        history_before=history.read(['cutting_status','cutting_date','cutter_id','confirmed_by_id','notes'])
        self.done(order)
        self.assertEqual(order.read(fields_to_check),before)
        self.assertEqual(history.read(['cutting_status','cutting_date','cutter_id','confirmed_by_id','notes']),history_before)
        self.assertEqual(self.env['account.move'].search_count([]),moves)
        self.assertEqual(self.env['account.payment'].search_count([]),payments)

    def test_historical_completion_not_backfilled(self):
        order,line=self.order()
        with patch.object(type(line),'_nx_capture_earning',lambda *args:None):
            line.fabric_line_ids.action_confirm_cutting_completed()
        self.env['ir.config_parameter'].sudo().set_param('nx_tailoring_commission.earning_history_floor',str(max(line.fabric_line_ids.cutting_history_ids.ids)))
        line.fabric_line_ids.action_confirm_cutting_completed()
        self.assertFalse(self.entries(line))

    def test_order_deletion_retains_posted_earnings(self):
        order,line=self.order();line.fabric_line_ids.action_confirm_cutting_completed()
        entry=self.entries(line);before=entry.read(['amount','audit_snapshot','source_order_key','source_line_key'])
        action=order.action_open_deletion_wizard()
        self.env['tailoring.order.reset.wizard'].browse(action['res_id']).action_confirm_delete()
        self.assertEqual(entry.read(['amount','audit_snapshot','source_order_key','source_line_key']),before)
        self.assertTrue(entry.assignment_id)
        self.assertFalse(entry.assignment_id.order_id)

    def test_different_workers_and_multiple_lines(self):
        order,line=self.order(authorize=False)
        worker2=self.env['nx.commission.worker'].create({'partner_id':self.env['res.partner'].create({'name':'Other paid tailor'}).id,'is_tailor':True})
        tailor2=self.env['tailoring.tailor'].create({'name':'Other earning tailor'})
        self.env['nx.tailoring.worker.link'].create({'worker_id':worker2.id,'tailor_id':tailor2.id})
        line.tailor_id=tailor2;line.fabric_line_ids.tailor_id=tailor2
        second=self.env['tailoring.order.line'].create({'order_id':order.id,'garment_type_id':self.garment.id,'quantity':1,'tailor_id':tailor2.id})
        second.fabric_line_ids.write({'cutter_id':self.cutter.id,'tailor_id':tailor2.id})
        order.action_prepare_commission_assignments();order.nx_assignment_ids.action_authorize()
        order.fabric_line_ids.action_confirm_cutting_completed();self.done(order)
        entries=self.entries(line)|self.entries(second)
        self.assertEqual(len(entries),4)
        self.assertEqual(set(entries.filtered(lambda e:e.operation=='cutting').worker_id.ids),{self.worker.id})
        self.assertEqual(set(entries.filtered(lambda e:e.operation=='stitching').worker_id.ids),{worker2.id})
        self.assertEqual(worker2.total_earned,900)
        self.assertEqual(self.worker.completed_cutting_units,3)
        self.assertEqual(worker2.completed_garments,3)

    def test_partial_custom_rate_precision_and_replacement_no_duplicate(self):
        order,line=self.order(authorize=False,quantity=3)
        order.action_prepare_commission_assignments()
        order.nx_assignment_ids.write({'rate_mode':'custom','custom_unit_rate':0.004,'custom_reason':'Approved fractional unit rate'})
        order.nx_assignment_ids.action_authorize()
        line.fabric_line_ids.action_confirm_cutting_completed()
        entry=self.entries(line)
        self.assertEqual(entry.amount,0.01);self.assertEqual(entry.unit_rate,0.004)
        old=order.nx_assignment_ids.filtered(lambda a:a.operation=='cutting')
        old.cancel_reason='Review a changed agreement after earned work';old.action_cancel()
        replacement=self.env['nx.tailoring.work.assignment'].create({'line_id':line.id,'operation':'cutting','worker_link_id':self.link.id,
            'rate_mode':'custom','custom_unit_rate':200,'custom_reason':'Reconfirmation must not create another full earning'})
        replacement.action_authorize()
        line.fabric_line_ids.action_confirm_cutting_completed()
        self.assertEqual(self.entries(line),entry)
        self.assertTrue(self.env['nx.tailoring.earning.review'].search([('source_line_key','=',str(line.id))]))

    def test_posted_customer_accounting_fingerprints_unchanged(self):
        income=self.env['account.account'].create({'name':'Earning sales','code':'NXEL700','account_type':'income'})
        receive=self.env['account.account'].create({'name':'Earning receivable','code':'NXEL110','account_type':'asset_receivable','reconcile':True})
        cash=self.env['account.account'].create({'name':'Earning bank','code':'NXEL100','account_type':'asset_cash'})
        sales=self.env['account.journal'].create({'name':'Earning sales','code':'NXES','type':'sale','default_account_id':income.id})
        bank=self.env['account.journal'].create({'name':'Earning bank','code':'NXEB','type':'bank','default_account_id':cash.id})
        bank.inbound_payment_method_line_ids.payment_account_id=cash
        product=self.env['product.product'].create({'name':'Earning customer service','type':'service','property_account_income_id':income.id})
        self.garment.product_id=product
        order,line=self.order(quantity=1)
        order.partner_id.property_account_receivable_id=receive
        order.with_context(default_journal_id=sales.id).action_create_invoice()
        invoice=order.invoice_id;invoice.invoice_line_ids.tax_ids=[Command.clear()];invoice.action_post()
        payment=self.env['account.payment.register'].with_context(active_model='account.move',active_ids=invoice.ids).create({'journal_id':bank.id,'amount':500})._create_payments()
        financial=['amount_total','amount_paid','advance_payment','remaining_balance','currency_id','invoice_id']
        invoice_fields=['amount_total','amount_residual','state','payment_state','currency_id']
        ledger_fields=['debit','credit','amount_currency','account_id','matched_debit_ids','matched_credit_ids']
        before=order.read(financial);before_invoice=invoice.read(invoice_fields);before_ledger=invoice.line_ids.read(ledger_fields)
        before_payment=payment.read(['state','amount','currency_id','move_id'])
        moves=self.env['account.move'].search_count([]);payments=self.env['account.payment'].search_count([])
        line.fabric_line_ids.action_confirm_cutting_completed();self.done(order)
        self.assertEqual(len(self.entries(line)),2)
        self.assertEqual(order.read(financial),before)
        self.assertEqual(invoice.read(invoice_fields),before_invoice)
        self.assertEqual(invoice.line_ids.read(ledger_fields),before_ledger)
        self.assertEqual(payment.read(['state','amount','currency_id','move_id']),before_payment)
        self.assertEqual(self.env['account.move'].search_count([]),moves)
        self.assertEqual(self.env['account.payment'].search_count([]),payments)

    def test_forged_history_and_unproved_flags_do_not_create_earnings(self):
        order,line=self.order()
        with self.assertRaises(AccessError):
            self.env['tailoring.fabric.cutting.history'].with_context(_cutting_history_token=True).create({'fabric_line_id':line.fabric_line_ids[0].id})
        line.fabric_line_ids.write({'cutting_status':'completed','cutting_confirmed':True})
        self.done(order)
        self.assertFalse(self.entries(line))
        self.assertTrue(self.env['nx.tailoring.earning.review'].search([('source_line_key','=',str(line.id))]))

    def test_context_defaults_cannot_authorize_or_create_an_earning(self):
        order, line = self.order(authorize=False)
        Assignment = self.env['nx.tailoring.work.assignment']
        forged = {'worker_id': self.worker.id, 'quantity': 2, 'unit_rate': 9999, 'work_cycle': 1}
        contexts = [
            {'default_state': 'authorized'}, {'default_rate_snapshot': forged},
            {'default_unit_rate': 9999}, {'default_authorized_by_id': self.env.uid},
            {'default_authorized_at': str(fields.Datetime.now())},
            {'default_rate_rule_id': 1}, {'default_work_cycle': 99},
            {'default_earning_authorization_history_floor': -1},
            {'default_earning_authorized_after_cutting': True},
            {'default_state': 'authorized', 'default_rate_snapshot': forged,
             'default_unit_rate': 9999, '_nx_assignment_internal': True},
        ]
        for context in contexts:
            with self.subTest(context=context), self.assertRaises(AccessError), self.cr.savepoint():
                Assignment.with_user(self.manager).with_context(**context).create({
                    'line_id': line.id, 'operation': 'cutting', 'worker_link_id': self.link.id,
                    'rate_mode': 'custom', 'custom_unit_rate': 9999, 'custom_reason': 'Unapproved job'})
        self.assertFalse(order.nx_assignment_ids)
        line.fabric_line_ids.with_user(self.staff).action_confirm_cutting_completed()
        self.assertFalse(self.entries(line))
        self.assertEqual(order.state, 'pending')
        self.assertTrue(self.env['nx.tailoring.earning.review'].search([('source_line_key', '=', str(line.id))]))

    def test_assignment_model_defaults_cannot_supply_authority(self):
        order, line = self.order(authorize=False)
        Assignment = self.env['nx.tailoring.work.assignment']
        original = type(Assignment).default_get
        injected = dict(Assignment._creation_metadata_defaults(), state='authorized', unit_rate=9999,
                        rate_snapshot={'worker_id': self.worker.id}, authorized_by_id=self.env.uid,
                        earning_authorization_history_floor=-1)

        def forged_defaults(model, names):
            result = original(model, names)
            result.update({key: value for key, value in injected.items() if key in names})
            return result

        with patch.object(type(Assignment), 'default_get', forged_defaults):
            assignment = Assignment.with_user(self.manager).with_context(default_line_id=line.id).create({
                'operation': 'cutting', 'worker_link_id': self.link.id})
        self.assertEqual(assignment.state, 'draft')
        self.assertEqual(assignment.worker_id, self.worker)
        self.assertFalse(assignment.unit_rate or assignment.rate_snapshot or assignment.authorized_by_id
                         or assignment.authorized_at or assignment.earning_authorization_history_floor)
        self.assertFalse(self.entries(line))

    def test_custom_authorization_permissions_frozen_metadata_and_delegation(self):
        order, line = self.order(authorize=False)
        order.action_prepare_commission_assignments()
        assignments = order.nx_assignment_ids
        assignments.with_user(self.manager).write({'rate_mode': 'custom', 'custom_unit_rate': 175,
                                                   'custom_reason': 'Explicit approved job rate'})
        with self.assertRaises(AccessError), self.cr.savepoint():
            assignments.with_user(self.manager).with_context(default_authorized_by_id=self.env.uid,
                                                             _nx_assignment_internal=True).action_authorize()
        assignments.action_authorize()
        frozen = assignments.read(['unit_rate', 'rate_snapshot', 'authorized_by_id', 'authorized_at'])
        for values in [{'unit_rate': 1}, {'rate_snapshot': {}}, {'state': 'authorized'}]:
            with self.assertRaises(AccessError):
                assignments.with_user(self.manager).with_context(_nx_assignment_internal=True).write(values)
        self.assertEqual(assignments.read(['unit_rate', 'rate_snapshot', 'authorized_by_id', 'authorized_at']), frozen)
        second, second_line = self.order(authorize=False)
        second.action_prepare_commission_assignments()
        second.nx_assignment_ids.write({'rate_mode': 'custom', 'custom_unit_rate': 200,
                                        'custom_reason': 'Delegated Manager job approval'})
        self.env['nx.commission.company.policy']._for_company(self.company).manager_can_approve = True
        second.nx_assignment_ids.with_user(self.manager).action_authorize()
        self.assertEqual(second.nx_assignment_ids.authorized_by_id, self.manager)
        second_line.fabric_line_ids.with_user(self.staff).action_confirm_cutting_completed()
        self.assertEqual(self.entries(second_line).amount, 400)

    def test_incomplete_legacy_authorization_is_reviewed_not_earned(self):
        import json
        order, line = self.order(authorize=False)
        order.action_prepare_commission_assignments()
        assignment = order.nx_assignment_ids.filtered(lambda a: a.operation == 'cutting')
        # Simulate a pre-repair corrupted record in this rolled-back test only.
        # No public create/write or approval bypass is added to application code.
        snapshot = {'worker_id': self.worker.id, 'quantity': 2, 'unit_rate': 9999, 'work_cycle': 1}
        self.env.cr.execute('UPDATE nx_tailoring_work_assignment SET state=%s, unit_rate=%s, '
                            'rate_snapshot=%s::jsonb WHERE id=%s',
                            ('authorized', 9999, json.dumps(snapshot), assignment.id))
        assignment.invalidate_recordset()
        line.fabric_line_ids.with_user(self.staff).action_confirm_cutting_completed()
        self.assertFalse(self.entries(line))
        self.assertTrue(line.fabric_line_ids.cutting_confirmed)
        review = self.env['nx.tailoring.earning.review'].search([('source_line_key', '=', str(line.id))])
        self.assertIn('Authorization evidence', review.reason)

    def test_actual_cancellation_dialog_reviews_once_and_keeps_earnings(self):
        order, line = self.order()
        line.fabric_line_ids.action_confirm_cutting_completed()
        earning = self.entries(line)
        before = earning.read(['amount', 'quantity', 'unit_rate', 'audit_snapshot', 'source_order_key'])
        history = line.fabric_line_ids.cutting_history_ids
        history_before = history.read(['cutting_status', 'cutting_date', 'confirmed_by_id', 'cutter_id'])
        action = order.action_open_cancel_wizard()
        wizard = self.env['tailoring.order.reset.wizard'].with_context(action['context']).create({
            'reason': 'Cancellation through the actual confirmation dialog'})
        wizard.action_confirm_cancel()
        self.assertEqual(order.state, 'cancelled')
        review = self.env['nx.tailoring.earning.review'].search([('source_line_key', '=', str(line.id))])
        self.assertEqual(len(review), 1)
        self.assertEqual(earning.read(['amount', 'quantity', 'unit_rate', 'audit_snapshot', 'source_order_key']), before)
        self.assertEqual(history.read(['cutting_status', 'cutting_date', 'confirmed_by_id', 'cutter_id']), history_before)
        for action_call in (wizard.action_confirm_cancel, order.action_cancel):
            with self.assertRaises(UserError), self.cr.savepoint():
                action_call()
        self.assertEqual(self.env['nx.tailoring.earning.review'].search([('source_line_key', '=', str(line.id))]), review)

    def test_cancel_review_failure_rolls_back_cancellation_and_history(self):
        order, line = self.order()
        line.fabric_line_ids.action_confirm_cutting_completed()
        entry = self.entries(line)
        before = entry.read(['amount', 'audit_snapshot'])
        action = order.action_open_cancel_wizard()
        wizard = self.env['tailoring.order.reset.wizard'].with_context(action['context']).create({'reason': 'Rollback test'})
        original = type(order)._nx_review_existing_earnings

        def fail_after_review(records, *args, **kwargs):
            original(records, *args, **kwargs)
            raise UserError('Simulated review failure')

        with patch.object(type(order), '_nx_review_existing_earnings', fail_after_review):
            with self.assertRaises(UserError):
                wizard.action_confirm_cancel()
        self.assertEqual(order.state, 'pending')
        self.assertFalse(self.env['nx.tailoring.earning.review'].search([('source_line_key', '=', str(line.id))]))
        self.assertFalse(self.env['tailoring.order.reset.log'].search([('order_id', '=', order.id), ('operation', '=', 'cancel')]))
        self.assertEqual(entry.read(['amount', 'audit_snapshot']), before)

    def test_unauthorized_and_foreign_cancellation_cannot_create_reviews(self):
        order, line = self.order()
        line.fabric_line_ids.action_confirm_cutting_completed()
        with self.assertRaises(AccessError):
            order.with_user(self.worker_user).action_open_cancel_wizard()
        foreign = self.env['nx.tailoring.work.assignment'].with_company(self.other)
        with self.assertRaises(AccessError), self.cr.savepoint():
            foreign.with_user(self.manager).create({'line_id': line.id, 'operation': 'cutting',
                                                   'worker_link_id': self.link.id})
        self.assertFalse(self.env['nx.tailoring.earning.review'].search([('source_line_key', '=', str(line.id))]))
