from datetime import timedelta

from psycopg2 import IntegrityError
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged, Form
from odoo.tests.common import new_test_user
from odoo.tools import mute_logger


@tagged('post_install', '-at_install')
class TestTailoringCommission(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pkr = cls.env.ref('base.PKR')
        cls.pkr.active = True
        cls.company = cls.env['res.company'].create({'name': 'NX Tailoring Commission Test', 'currency_id': cls.pkr.id})
        cls.other = cls.env['res.company'].create({'name': 'NX Tailoring Commission Other', 'currency_id': cls.pkr.id})
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=[cls.company.id]))
        cls.Policy = cls.env['nx.commission.company.policy']
        cls.Worker = cls.env['nx.commission.worker']
        cls.Link = cls.env['nx.tailoring.worker.link']
        cls.Rate = cls.env['nx.commission.rate.rule']
        cls.Assignment = cls.env['nx.tailoring.work.assignment']
        cls.policy = cls.Policy.create({'company_id': cls.company.id})
        cls.Policy.with_company(cls.other).create({'company_id': cls.other.id})
        cls.worker = cls.Worker.create({'partner_id': cls.env['res.partner'].create({'name': 'Dual-role craftsman'}).id,
                                       'is_cutter': True, 'is_tailor': True})
        cls.second_worker = cls.Worker.create({'partner_id': cls.env['res.partner'].create({'name': 'Separate tailor'}).id, 'is_tailor': True})
        cls.cutter = cls.env['tailoring.cutter'].create({'name': 'Legacy cutter'})
        cls.tailor = cls.env['tailoring.tailor'].create({'name': 'Legacy tailor'})
        cls.second_tailor = cls.env['tailoring.tailor'].create({'name': 'Second legacy tailor'})
        cls.link = cls.Link.create({'worker_id': cls.worker.id, 'cutter_id': cls.cutter.id, 'tailor_id': cls.tailor.id})
        cls.second_link = cls.Link.create({'worker_id': cls.second_worker.id, 'tailor_id': cls.second_tailor.id})
        cls.garment = cls.env['tailoring.garment.type'].create({'name': 'Commission test garment', 'gender': 'both'})
        cls.manager = new_test_user(cls.env, login='nx_tailor_cost_manager', groups='nx_sales_commission_management.group_integration_manager',
                                    company_id=cls.company.id, company_ids=[Command.set([cls.company.id])])
        cls.staff = new_test_user(cls.env, login='nx_tailor_cost_staff', groups='nx_tailoring_management.group_tailoring_user',
                                  company_id=cls.company.id, company_ids=[Command.set([cls.company.id])])
        cls.workshop = new_test_user(cls.env, login='nx_tailor_cost_worker', groups='nx_sales_commission_management.group_workshop',
                                     company_id=cls.company.id, company_ids=[Command.set([cls.company.id])])
        cls.owner = new_test_user(cls.env, login='nx_tailor_cost_owner', groups='nx_sales_commission_management.group_owner',
                                  company_id=cls.company.id, company_ids=[Command.set([cls.company.id])])

    def order(self, garment=None, quantity=1, price=2200, currency=None):
        garment = garment or self.garment
        order = self.env['tailoring.order'].with_company(self.company).create({
            'customer_name': 'Commission estimate customer', 'customer_phone': '03001234567',
            'gender': 'both', 'currency_id': (currency or self.pkr).id, 'delivery_date': fields.Date.today()})
        line = self.env['tailoring.order.line'].create({'order_id': order.id, 'garment_type_id': garment.id,
            'quantity': quantity, 'price_unit': price, 'tailor_id': self.tailor.id})
        line.fabric_line_ids.write({'cutter_id': self.cutter.id, 'tailor_id': self.tailor.id})
        return order, line

    def rate(self, operation='cutting', value=100, garment=None, **extra):
        vals = {'name': 'Garment ' + operation, 'company_id': self.company.id, 'currency_id': self.pkr.id,
                'garment_type_id': (garment or self.garment).id, 'operation': operation,
                'value': value, 'basis': 'unit', 'date_start': fields.Date.today() - timedelta(days=10)}
        vals.update(extra)
        rule = self.Rate.create(vals)
        rule.action_approve()
        return rule

    def defaults(self, garment=None):
        return self.rate(garment=garment), self.rate('stitching', 300, garment=garment)

    def prepared(self, quantity=1):
        order, line = self.order(quantity=quantity)
        order.action_prepare_commission_assignments()
        return order, line, order.nx_assignment_ids

    def financial(self, order):
        return order.read(['amount_total', 'advance_payment', 'amount_paid', 'remaining_balance', 'currency_id', 'invoice_id'])[0]

    def test_live_cost_uses_both_roles_and_explicitly_reports_gaps(self):
        from odoo.tools.misc import format_amount

        self.rate(value=300)
        _, line = self.order()
        self.assertIn('Incomplete', line.nx_workshop_labor_estimate)
        self.assertIn(format_amount(self.env, 300, self.pkr), line.nx_workshop_labor_detail)
        self.assertIn('No applicable approved rate', line.nx_workshop_labor_detail)

        self.rate('stitching', 300)
        line.invalidate_recordset(['nx_workshop_labor_estimate', 'nx_workshop_labor_detail'])
        self.assertIn(format_amount(self.env, 600, self.pkr), line.nx_workshop_labor_estimate)
        self.assertIn(format_amount(self.env, 1600, self.pkr), line.nx_workshop_labor_detail)
        draft = self.env['tailoring.order.line'].new({
            'quantity': 4,
            'order_id': line.order_id, 'garment_type_id': line.garment_type_id,
            'tailor_id': line.tailor_id, 'fabric_line_ids': line.fabric_line_ids,
            'price_unit': line.price_unit,
        }, origin=line)
        self.assertIn(format_amount(self.env, 2400, self.pkr), draft.nx_workshop_labor_estimate)
        line.quantity = 4
        self.assertIn(format_amount(self.env, 2400, self.pkr), line.nx_workshop_labor_estimate)

        line.fabric_line_ids.cutter_id = False
        self.assertIn('Assign a Cutter', line.nx_workshop_labor_estimate)
        self.assertIn(format_amount(self.env, 1200, self.pkr), line.nx_workshop_labor_detail)
        self.assertNotIn(format_amount(self.env, 2400, self.pkr), line.nx_workshop_labor_estimate)
        self.assertFalse(self.env['nx.commission.earning'].search_count([
            ('source_module', '=', 'nx_tailoring_commission'), ('source_line_key', '=', str(line.id)),
        ]))

    def test_default_estimates_same_worker_no_financial_change(self):
        self.defaults()
        order, line, assignments = self.prepared(quantity=2)
        before = self.financial(order)
        price = line.price_unit
        assignments.with_user(self.manager).action_authorize()
        self.assertEqual(assignments.worker_id, self.worker)
        self.assertEqual(line.nx_cutting_cost, 200)
        self.assertEqual(line.nx_stitching_cost, 600)
        self.assertEqual(order.nx_total_labor_cost, 800)
        self.assertEqual(order.nx_estimated_shop_margin, 3600)
        self.assertTrue(order.nx_cost_ready)
        self.assertEqual(self.financial(order), before)
        self.assertEqual(line.price_unit, price)
        self.assertFalse(order.invoice_id)

    def test_distinct_workers_and_worker_specific_precedence(self):
        self.defaults()
        specific = self.rate('stitching', 350, worker_id=self.second_worker.id)
        order, line = self.order()
        line.tailor_id = self.second_tailor
        line.fabric_line_ids.tailor_id = self.second_tailor
        order.action_prepare_commission_assignments()
        order.nx_assignment_ids.action_authorize()
        stitch = order.nx_assignment_ids.filtered(lambda a: a.operation == 'stitching')
        self.assertEqual(stitch.worker_id, self.second_worker)
        self.assertEqual(stitch.rate_rule_id, specific)
        self.assertEqual(order.nx_total_labor_cost, 450)

    def test_custom_rate_authorization_permissions_and_zero(self):
        order, line, assignments = self.prepared()
        cutting = assignments.filtered(lambda a: a.operation == 'cutting')
        cutting.with_user(self.manager).write({'rate_mode': 'custom', 'custom_unit_rate': 175, 'custom_reason': 'Complex approved job'})
        before = self.financial(order)
        with self.assertRaises(AccessError), self.cr.savepoint():
            cutting.with_user(self.manager).action_authorize()
        cutting.with_user(self.owner).action_authorize()
        self.assertEqual(cutting.unit_rate, 175)
        self.assertEqual(cutting.rate_snapshot['source'], 'custom_job')
        self.assertEqual(cutting.authorized_by_id, self.owner)
        self.assertEqual(self.financial(order), before)
        stitching = assignments - cutting
        stitching.write({'rate_mode': 'custom', 'custom_unit_rate': 0})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            stitching.action_authorize()
        stitching.custom_reason = 'Owner explicitly approves no charge for this test operation'
        self.policy.manager_can_approve = True
        stitching.with_user(self.manager).action_authorize()
        self.assertEqual(stitching.authorized_by_id, self.manager)
        self.assertEqual(stitching.unit_rate, 0)
        self.assertTrue(order.nx_cost_ready)

    def test_missing_rate_not_zero_and_generic_rule_not_used(self):
        self.Rate.create({'name': 'Generic core cutting', 'operation': 'cutting', 'value': 500, 'basis': 'unit'}).action_approve()
        order, line, assignments = self.prepared()
        with self.assertRaises(UserError), self.cr.savepoint():
            assignments.action_authorize()
        self.assertFalse(order.nx_cost_ready)
        self.assertTrue(all(not assignment.rate_snapshot for assignment in assignments))
        self.assertTrue(all(a.state == 'draft' for a in assignments))

    @mute_logger('odoo.sql_db')
    def test_multiple_fabrics_do_not_duplicate_cutting(self):
        self.defaults()
        order, line, assignments = self.prepared(quantity=3)
        self.env['tailoring.order.line.fabric'].create([
            {'order_line_id': line.id, 'name': name, 'cutter_id': self.cutter.id, 'tailor_id': self.tailor.id}
            for name in ('Outer material', 'Lining')])
        order.action_prepare_commission_assignments()
        self.assertEqual(len(order.nx_assignment_ids), 2)
        assignments.action_authorize()
        self.assertEqual(line.nx_cutting_cost, 300)
        with self.assertRaises(IntegrityError), self.cr.savepoint():
            self.Assignment.create({'line_id': line.id, 'operation': 'cutting', 'worker_link_id': self.link.id})

    def test_conflicting_fabric_workers_require_review(self):
        self.defaults()
        order, line, assignments = self.prepared()
        other = self.env['tailoring.cutter'].create({'name': 'Conflicting cutter'})
        self.env['tailoring.order.line.fabric'].create({'order_line_id': line.id, 'name': 'Conflicting fabric', 'cutter_id': other.id})
        cutting = assignments.filtered(lambda a: a.operation == 'cutting')
        with self.assertRaises(UserError), self.cr.savepoint():
            cutting.action_authorize()
        self.assertIn('conflicts', cutting.review_message)

    def test_quantity_change_preserves_snapshot_requires_reauthorization(self):
        self.defaults()
        order, line, assignments = self.prepared()
        assignments.action_authorize()
        snapshot = assignments[0].rate_snapshot.copy()
        line.quantity = 4
        self.assertEqual(assignments[0].rate_snapshot, snapshot)
        self.assertFalse(order.nx_cost_ready)
        self.assertEqual(line.nx_cost_status, 'review')
        assignments.write({'cancel_reason': 'Quantity changed'})
        assignments.action_cancel()
        self.assertTrue(all(a.estimated_total > 0 for a in assignments))
        order.action_prepare_commission_assignments()
        replacements = order.nx_assignment_ids - assignments
        self.assertEqual(len(replacements), 2)
        replacements.action_authorize()
        self.assertEqual(order.nx_total_labor_cost, 1600)

    def test_rate_revision_preserves_authorized_job_rate(self):
        original, _stitch = self.defaults()
        order, line, assignments = self.prepared()
        assignments.action_authorize()
        cutting = assignments.filtered(lambda a: a.operation == 'cutting')
        snapshot = cutting.rate_snapshot.copy()
        revision = self.Rate.browse(original.action_new_version()['res_id'])
        revision.write({'date_start': fields.Date.today(), 'value': 150})
        revision.action_approve()
        self.assertEqual(cutting.unit_rate, 100)
        self.assertEqual(cutting.rate_snapshot, snapshot)
        self.assertEqual(order.nx_total_labor_cost, 400)
        next_order, next_line, next_assignments = self.prepared()
        next_assignments.action_authorize()
        self.assertEqual(next_line.nx_cutting_rate, 150)

    def test_rate_scope_versions_and_overlap(self):
        self.rate()
        other = self.env['tailoring.garment.type'].create({'name': 'Second rate garment', 'gender': 'ladies'})
        self.rate(garment=other)
        overlap = self.Rate.create({'name': 'Conflicting garment rate', 'garment_type_id': self.garment.id,
            'operation': 'cutting', 'value': 200, 'basis': 'unit'})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            overlap.action_approve()
        generic = self.Rate.resolve_rate(self.company.id, 'cutting', worker_id=self.worker.id)
        self.assertEqual(generic['status'], 'missing')
        for changes in [{'operation': 'pos_sale'}, {'method': 'percentage'}, {'category_id': self.env['product.category'].create({'name': 'Invalid garment category'}).id}]:
            vals = {'name': 'Invalid garment rule', 'garment_type_id': self.garment.id,
                    'operation': 'cutting', 'value': 1, 'basis': 'unit'}
            vals.update(changes)
            with self.assertRaises(ValidationError), self.cr.savepoint():
                self.Rate.create(vals)

    @mute_logger('odoo.sql_db')
    def test_mapping_identity_roles_and_uniqueness(self):
        self.assertEqual(self.link.worker_id, self.worker)
        with self.assertRaises(IntegrityError), self.cr.savepoint():
            self.Link.create({'worker_id': self.worker.id, 'cutter_id': self.cutter.id})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.Link.create({'worker_id': self.Worker.create({'partner_id': self.env['res.partner'].create({'name':'Tailor role only'}).id,'is_tailor':True}).id, 'cutter_id': self.env['tailoring.cutter'].create({'name':'Role mismatch cutter'}).id})
        self.prepared()
        with self.assertRaises(UserError):
            self.link.write({'tailor_id': self.second_tailor.id})
        self.link.active = False
        self.assertFalse(self.link.active)

    def test_invalid_quantities_and_metadata_rpc(self):
        order, line = self.order(quantity=2)
        for vals in [{'quantity':0}, {'quantity':1}, {'quantity':2.5}, {'quantity':float('inf')}, {'unit_rate':1},
                     {'state':'authorized'}, {'work_cycle':100}, {'company_id':self.other.id}, {'custom_unit_rate':-1}]:
            expected = AccessError if {'unit_rate', 'state', 'work_cycle'}.intersection(vals) else ValidationError
            with self.assertRaises(expected), self.cr.savepoint():
                self.Assignment.create(dict(line_id=line.id, operation='cutting', **vals))
        order.action_prepare_commission_assignments()
        assignment = order.nx_assignment_ids[0]
        with self.assertRaises(AccessError):
            assignment.with_context(_nx_assignment_internal=True).write({'state':'authorized'})
        with self.assertRaises(AccessError):
            order.with_context(_nx_assignment_internal=True).write({'nx_work_cycle':100})

    def test_company_isolation_and_confidential_order_fields(self):
        order, line, assignments = self.prepared()
        for user in (self.staff, self.workshop):
            with self.assertRaises(AccessError):
                assignments.with_user(user).read(['unit_rate'])
            with self.assertRaises(AccessError):
                order.with_user(user).read(['nx_total_labor_cost'])
            with self.assertRaises(AccessError):
                order.with_user(user).action_prepare_commission_assignments()
        other_worker = self.Worker.with_company(self.other).create({'partner_id': self.env['res.partner'].create({'name':'Other company worker'}).id, 'is_cutter':True})
        other_link = self.Link.with_company(self.other).create({'worker_id':other_worker.id, 'cutter_id':self.cutter.id})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            assignments[0].write({'worker_link_id':other_link.id})
        self.assertNotIn(other_link,self.Link.with_user(self.manager).search([]))
        with self.assertRaises(AccessError):
            other_link.with_user(self.manager).read(['worker_id'])

    def test_reset_advances_cycle_without_changing_estimates_or_cutting_history(self):
        self.defaults()
        order, line, assignments = self.prepared()
        assignments.action_authorize()
        line.fabric_line_ids.action_confirm_cutting_completed()
        history = line.fabric_line_ids.cutting_history_ids
        before = history.read(['cutting_status','cutting_date','cutter_id','confirmed_by_id'])
        snapshots = assignments.read(['rate_snapshot','quantity','unit_rate','work_cycle'])
        order.action_start_stitching()
        self.assertTrue(order.nx_cost_ready)
        self.assertTrue(all(not assignment.review_message for assignment in assignments))
        order._reset_to_pending('Authorized isolated reset test', 'stitching')
        self.assertEqual(order.nx_work_cycle,2)
        self.assertEqual(assignments.read(['rate_snapshot','quantity','unit_rate','work_cycle']),snapshots)
        self.assertEqual(history.read(['cutting_status','cutting_date','cutter_id','confirmed_by_id']),before)
        self.assertFalse(order.nx_cost_ready)
        order.action_prepare_commission_assignments()
        self.assertEqual(len(order.nx_assignment_ids),4)
        with self.assertRaises(UserError),self.cr.savepoint():
            order.action_start_stitching()

    def test_order_deletion_retains_estimate_snapshot_and_company(self):
        self.defaults()
        order, line, assignments = self.prepared()
        assignments.action_authorize()
        reference = order.name
        snapshots = assignments.read(['rate_snapshot','quantity','unit_rate','company_id'])
        action = order.action_open_deletion_wizard()
        self.env['tailoring.order.reset.wizard'].browse(action['res_id']).action_confirm_delete()
        self.assertFalse(order.exists())
        assignments.invalidate_recordset()
        self.assertTrue(all(not a.order_id and not a.line_id for a in assignments))
        self.assertEqual(assignments.read(['rate_snapshot','quantity','unit_rate','company_id']),snapshots)
        self.assertEqual(set(assignments.mapped('order_reference')),{reference})
        with self.assertRaises(UserError):
            assignments.unlink()

    def test_all_active_garments_gents_ladies_both(self):
        garments = self.env['tailoring.garment.type'].search([('active','=',True)])
        self.assertIn('gents',garments.mapped('gender'))
        self.assertIn('ladies',garments.mapped('gender'))
        for garment in garments:
            with self.subTest(garment=garment.name):
                self.defaults(garment=garment)
                order,line=self.order(garment=garment)
                order.action_prepare_commission_assignments()
                order.nx_assignment_ids.action_authorize()
                self.assertEqual(line.nx_total_labor_cost,400)
                self.assertTrue(order.nx_cost_ready)

    def test_multiple_garments_and_apply_worker_without_history(self):
        self.defaults()
        order,line=self.order()
        second=self.env['tailoring.order.line'].create({'order_id':order.id,'garment_type_id':self.garment.id,
            'tailor_id':self.tailor.id,'quantity':2,'price_unit':2200})
        second.fabric_line_ids.cutter_id=self.cutter
        order.action_prepare_commission_assignments()
        self.assertEqual(len(order.nx_assignment_ids),4)
        order.nx_assignment_ids.action_authorize()
        self.assertEqual(order.nx_total_labor_cost,1200)
        self.assertEqual(order.nx_estimated_shop_margin,5400)
        cutting=order.nx_assignment_ids.filtered(lambda a:a.line_id==line and a.operation=='cutting')
        with self.assertRaises(UserError):
            cutting.action_apply_worker()

    def test_currency_mismatch_does_not_relabel_customer_values(self):
        self.defaults()
        other_currency=self.env.ref('base.USD')
        other_currency.active=True
        order,line=self.order(currency=other_currency)
        order.action_prepare_commission_assignments()
        assignments=order.nx_assignment_ids
        before=self.financial(order)
        assignments.action_authorize()
        self.assertEqual(self.financial(order),before)
        self.assertFalse(order.nx_cost_ready)
        self.assertFalse(line.nx_margin_available)
        self.assertIn('different selling currency',order.nx_cost_message)

    def test_cancelled_and_authorized_rows_are_immutable(self):
        self.defaults()
        order,line,assignments=self.prepared()
        assignments.action_authorize()
        for vals in [{'quantity':3},{'worker_link_id':self.second_link.id},{'unit_rate':1},{'rate_snapshot':{}}]:
            expected = AccessError if {'unit_rate', 'rate_snapshot'}.intersection(vals) else UserError
            with self.assertRaises(expected):
                assignments[0].write(vals)
        assignments.write({'cancel_reason':'Isolated adjustment'})
        assignments.action_cancel()
        with self.assertRaises(UserError):
            assignments.write({'cancel_reason':'Rewrite cancellation history'})
        with self.assertRaises(UserError):
            assignments.unlink()

    def test_parent_moves_blocked_without_changing_customer_prices(self):
        order,line,assignments=self.prepared()
        second_order,second_line=self.order()
        with self.assertRaises(UserError):
            line.write({'order_id':second_order.id})
        with self.assertRaises(UserError):
            order.company_id=self.other
        self.assertEqual(line.price_unit,2200)

    def test_views_and_no_worker_accounting_integration(self):
        arch=self.env['tailoring.order'].with_user(self.manager).get_views([(self.env.ref('nx_tailoring_management.view_tailoring_order_form').id,'form')])['views']['form']['arch']
        from lxml import etree
        from odoo.tools.safe_eval import safe_eval
        cost_column = ("//page[@name='garment_order_lines_page']/field[@name='order_line_ids']"
                       "/list/field[@name='nx_workshop_labor_estimate']")
        columns = etree.fromstring(arch.encode()).xpath(cost_column)
        self.assertEqual(len(columns), 1)
        self.assertTrue(safe_eval(columns[0].get('readonly', 'False')))
        staff_arch=self.env['tailoring.order'].with_user(self.staff).get_views([(self.env.ref('nx_tailoring_management.view_tailoring_order_form').id,'form')])['views']['form']['arch']
        self.assertFalse(etree.fromstring(staff_arch.encode()).xpath(cost_column))
        self.assertNotIn('name="nx_assignment_ids"',staff_arch)
        self.assertIn('nx.commission.earning',self.env.registry)
        self.assertIn('nx.commission.settlement', self.env.registry)
        self.assertIn('nx.commission.worker.payment', self.env.registry)
        self.assertNotIn('account_payment_id', self.env['nx.commission.worker.payment']._fields)
        self.assertNotIn('move_id', self.env['nx.commission.worker.payment']._fields)

    def test_native_assignment_form_creation(self):
        order, line = self.order()
        with Form(self.Assignment, view='nx_sales_commission_management.assignment_form') as form:
            form.line_id = line
            form.operation = 'cutting'
            form.worker_link_id = self.link
        assignment = form.record
        self.assertEqual(assignment.order_id, order)
        self.assertEqual(assignment.company_id, self.company)
        self.assertEqual(assignment.quantity, line.quantity)
        self.assertEqual(assignment.state, 'draft')

    def test_explicit_apply_worker_preserves_pending_cutting(self):
        order, line = self.order()
        line.tailor_id = False
        line.fabric_line_ids.write({'cutter_id': False, 'tailor_id': False})
        order.action_prepare_commission_assignments()
        assignments = order.nx_assignment_ids
        self.assertFalse(assignments.worker_id)
        assignments.write({'worker_link_id': self.link.id})
        assignments.action_apply_worker()
        self.assertEqual(line.tailor_id, self.tailor)
        self.assertEqual(line.fabric_line_ids.cutter_id, self.cutter)
        self.assertFalse(line.fabric_line_ids.cutting_history_ids)
        self.assertTrue(all(not fabric.cutting_confirmed and fabric.cutting_status == 'pending' for fabric in line.fabric_line_ids))
        line.fabric_line_ids.action_confirm_cutting_completed()
        before = line.fabric_line_ids.cutting_history_ids.read(['cutting_status', 'cutting_date', 'confirmed_by_id'])
        with self.assertRaises(UserError), self.cr.savepoint():
            assignments.action_apply_worker()
        self.assertEqual(line.fabric_line_ids.cutting_history_ids.read(['cutting_status', 'cutting_date', 'confirmed_by_id']), before)

    def test_posted_customer_invoice_payment_and_ledger_unchanged(self):
        # Customer accounting fixtures only, inside this rolled-back isolated test.
        income = self.env['account.account'].create({'name':'Cost test sales','code':'NXCS700','account_type':'income'})
        receivable = self.env['account.account'].create({'name':'Cost test receivable','code':'NXCS110','account_type':'asset_receivable','reconcile':True})
        cash = self.env['account.account'].create({'name':'Cost test cash','code':'NXCS100','account_type':'asset_cash'})
        sales = self.env['account.journal'].create({'name':'Cost test sales','code':'NXCS','type':'sale','default_account_id':income.id})
        bank = self.env['account.journal'].create({'name':'Cost test bank','code':'NXCB','type':'bank','default_account_id':cash.id})
        bank.inbound_payment_method_line_ids.payment_account_id = cash
        product = self.env['product.product'].create({'name':'Cost test service','type':'service','property_account_income_id':income.id})
        garment = self.env['tailoring.garment.type'].create({'name':'Posted accounting cost test','gender':'both','product_id':product.id})
        self.defaults(garment=garment)
        order, line = self.order(garment=garment)
        order.partner_id.property_account_receivable_id = receivable
        order.with_context(default_journal_id=sales.id).action_create_invoice()
        invoice = order.invoice_id
        invoice.invoice_line_ids.tax_ids = [Command.clear()]
        invoice.action_post()
        payments = self.env['account.payment.register'].with_context(active_model='account.move', active_ids=invoice.ids).create({
            'journal_id':bank.id, 'amount':500})._create_payments()
        before = self.financial(order)
        invoice_fields = ['state','amount_total','amount_residual','payment_state','currency_id']
        ledger_fields = ['debit','credit','amount_currency','account_id','matched_debit_ids','matched_credit_ids']
        invoice_before = invoice.read(invoice_fields)
        ledger_before = invoice.line_ids.read(ledger_fields)
        payments_before = payments.read(['state','amount','currency_id','move_id'])
        move_count = self.env['account.move'].search_count([])
        payment_count = self.env['account.payment'].search_count([])
        order.action_prepare_commission_assignments()
        order.nx_assignment_ids.action_authorize()
        self.assertEqual(self.financial(order),before)
        self.assertEqual(invoice.read(invoice_fields),invoice_before)
        self.assertEqual(invoice.line_ids.read(ledger_fields),ledger_before)
        self.assertEqual(payments.read(['state','amount','currency_id','move_id']),payments_before)
        self.assertEqual(self.env['account.move'].search_count([]),move_count)
        self.assertEqual(self.env['account.payment'].search_count([]),payment_count)
        self.assertEqual(order.amount_paid,500)
        self.assertEqual(order.remaining_balance,1700)
        self.assertEqual(order.nx_total_labor_cost,400)

    def test_fractional_pkr_unit_rates_preserve_snapshot_and_extended_cost(self):
        self.rate(value=0.004)
        self.rate('stitching',100.1234)
        order, line, assignments = self.prepared(quantity=3)
        assignments.action_authorize()
        cutting = assignments.filtered(lambda a:a.operation=='cutting')
        stitching = assignments.filtered(lambda a:a.operation=='stitching')
        self.assertEqual(cutting.unit_rate,0.004)
        self.assertEqual(cutting.rate_snapshot['unit_rate'],cutting.unit_rate)
        self.assertEqual(line.nx_cutting_rate,0.004)
        self.assertEqual(cutting.estimated_total,0.01)
        self.assertEqual(stitching.unit_rate,100.1234)
        self.assertEqual(stitching.rate_snapshot['unit_rate'],stitching.unit_rate)
        self.assertEqual(stitching.estimated_total,300.37)
        self.assertEqual(order.nx_total_labor_cost,300.38)
        cutting.cancel_reason='Check custom fractional PKR replacement'
        cutting.action_cancel()
        replacement=self.Assignment.create({'line_id':line.id,'operation':'cutting','worker_link_id':self.link.id,
            'rate_mode':'custom','custom_unit_rate':0.004,'custom_reason':'Explicit fractional per-unit job rate'})
        replacement.action_authorize()
        self.assertEqual(replacement.unit_rate,0.004)
        self.assertEqual(replacement.estimated_total,0.01)
        self.assertEqual(replacement.rate_snapshot['unit_rate'],replacement.unit_rate)
