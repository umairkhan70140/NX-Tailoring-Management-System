"""Currency defaults must not relabel historical orders or company ledgers."""
from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user

from ..controllers.main import TailoringReceiptPrintController


@tagged('post_install', '-at_install', 'currency_integrity')
class TestCurrencyIntegrity(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.usd = cls.env.ref('base.USD')
        cls.pkr = cls.env.ref('base.PKR')
        (cls.usd | cls.pkr).active = True
        cls.company = cls.env.company
        cls.other = cls.env['res.company'].create({'name': 'Currency audit second company', 'currency_id': cls.usd.id})
        cls.company_currency_before = cls.company.currency_id
        cls.env['res.currency.rate'].create([
            {'currency_id': cls.usd.id, 'company_id': cls.company.id, 'name': '2020-01-01', 'rate': 1},
            {'currency_id': cls.pkr.id, 'company_id': cls.company.id, 'name': '2020-01-01', 'rate': 280},
        ])
        cls.env['ir.config_parameter'].set_param('nx_tailoring_management.tailoring_currency_id.%s' % cls.company.id, cls.usd.id)
        cls.income = cls.env['account.account'].create({'name': 'Currency audit income', 'code': 'NXCI700', 'account_type': 'income'})
        cls.receivable = cls.env['account.account'].create({'name': 'Currency audit receivable', 'code': 'NXCI110', 'account_type': 'asset_receivable', 'reconcile': True})
        cls.cash = cls.env['account.account'].create({'name': 'Currency audit cash', 'code': 'NXCI100', 'account_type': 'asset_cash'})
        cls.sales = cls.env['account.journal'].create({'name': 'Currency audit sales', 'code': 'NXCI', 'type': 'sale', 'default_account_id': cls.income.id})
        cls.bank = cls.env['account.journal'].create({'name': 'Currency audit bank', 'code': 'NXCB', 'type': 'bank', 'default_account_id': cls.cash.id})
        cls.bank.inbound_payment_method_line_ids.payment_account_id = cls.cash
        product = cls.env['product.product'].create({'name': 'Currency audit stitching', 'type': 'service', 'property_account_income_id': cls.income.id})
        other_env = cls.env['account.account'].with_company(cls.other).env
        cls.other_receivable = other_env['account.account'].create({'name': 'Currency other receivable', 'code': 'NXCO110', 'account_type': 'asset_receivable', 'reconcile': True})
        other_income = other_env['account.account'].create({'name': 'Currency other income', 'code': 'NXCO700', 'account_type': 'income'})
        other_env['account.journal'].create({'name': 'Currency other sales', 'code': 'NXCO', 'type': 'sale', 'default_account_id': other_income.id})
        product.with_company(cls.other).property_account_income_id = other_income
        cls.garment = cls.env['tailoring.garment.type'].create({'name': 'Currency audit garment', 'gender': 'both', 'product_id': product.id})

    def order(self, currency=None, company=None):
        company = company or self.company
        values = {'company_id': company.id, 'customer_name': 'Currency audit customer', 'customer_phone': '03001234567', 'gender': 'both'}
        if currency:
            values['currency_id'] = currency.id
        order = self.env['tailoring.order'].with_company(company).create(values)
        self.env['tailoring.order.line'].create({'order_id': order.id, 'garment_type_id': self.garment.id, 'price_unit': 100})
        order.partner_id.with_company(company).property_account_receivable_id = self.other_receivable if company == self.other else self.receivable
        return order

    def test_settings_preserve_existing_orders_company_and_posted_money(self):
        order = self.order()
        order.with_context(default_journal_id=self.sales.id).action_create_invoice()
        invoice = order.invoice_id
        invoice.invoice_line_ids.tax_ids = [Command.clear()]
        invoice.action_post()
        before = invoice.read(['currency_id', 'amount_total', 'line_ids', 'company_id', 'state'])
        customer_currency = order.partner_id.currency_id
        settings = self.env['res.config.settings'].create({'company_id': self.company.id, 'tailoring_currency_id': self.pkr.id})
        settings.set_values()
        self.env.invalidate_all()
        self.assertEqual(order.currency_id, self.usd)
        self.assertEqual(self.company.currency_id, self.company_currency_before)
        self.assertEqual(invoice.read(['currency_id', 'amount_total', 'line_ids', 'company_id', 'state']), before)
        self.assertEqual(order.partner_id.currency_id, customer_currency)
        self.assertEqual(self.order().currency_id, self.pkr)
        self.assertEqual(self.order(company=self.other).currency_id, self.other.currency_id)
        with self.assertRaisesRegex(UserError, 'saved order'), self.cr.savepoint():
            order.currency_id = self.pkr
        with self.assertRaises(UserError), self.cr.savepoint():
            order.company_id = self.other

    def test_customer_summary_converts_company_signed_totals_once(self):
        order = self.order(currency=self.pkr)
        order.order_line_ids.price_unit = 28000
        order.with_context(default_journal_id=self.sales.id).action_create_invoice()
        invoice = order.invoice_id
        invoice.invoice_line_ids.tax_ids = [Command.clear()]
        invoice.action_post()
        self.env['account.payment.register'].with_context(active_model='account.move', active_ids=invoice.ids).create({
            'journal_id': self.bank.id, 'currency_id': self.pkr.id, 'amount': 14000,
        })._create_payments()
        customer = order.partner_id.with_context(skip_measurement_profile_sync=True)
        customer.invalidate_recordset()
        self.assertEqual(customer.tailoring_currency_id, self.usd)
        self.assertAlmostEqual(customer.tailoring_total_ordered, 100, places=2)
        self.assertAlmostEqual(customer.tailoring_total_paid, 50, places=2)
        self.assertAlmostEqual(customer.tailoring_cash_paid, 50, places=2)
        self.assertAlmostEqual(customer.tailoring_outstanding, 50, places=2)
        self.assertAlmostEqual(customer.tailoring_remaining_balance, 50, places=2)

    def test_invoice_company_follows_order_not_current_company(self):
        order = self.order(company=self.other)
        # The current environment is the primary company but the order belongs
        # to the second allowed company. No posted records are relabelled.
        order = order.with_env(self.env).with_context(allowed_company_ids=[self.company.id, self.other.id])
        order.action_create_invoice()
        self.assertEqual(order.invoice_id.company_id, self.other)
        self.assertEqual(order.invoice_id.journal_id.company_id, self.other)
        self.assertEqual(order.invoice_id.currency_id, order.currency_id)

    def test_receipt_parser_keeps_pages_styles_unicode_and_void_elements(self):
        order = self.order()
        controller = TailoringReceiptPrintController()
        source = '<html><body><div class="page extra"><style>.x {color:gold}</style><p>پیمائش 34 1/2</p><img src="/logo.png"/></div><div class="page"><p>Second</p></div></body></html>'
        result = controller._build_printable_document([('Tailor', source)], order, 'tailor')
        self.assertEqual(result.count('class="page'), 2)
        self.assertIn('پیمائش 34 1/2', result)
        self.assertIn('.x {color:gold}', result)
        self.assertIn('src="/logo.png"', result)

    def test_latest_order_search_cannot_infer_another_company_state(self):
        main = self.order()
        branch = self.order(company=self.other)
        self.assertEqual(main.partner_id, branch.partner_id)
        branch.action_cancel()
        staff = new_test_user(self.env, login='nx_currency_search_staff',
                              groups='base.group_user,nx_tailoring_management.group_tailoring_user',
                              company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        Customer = self.env['res.partner'].with_user(staff).with_context(
            allowed_company_ids=self.company.ids, skip_measurement_profile_sync=True)
        self.assertEqual(Customer.browse(main.partner_id.id).tailoring_latest_order_state, 'pending')
        self.assertFalse(Customer.search([('id', '=', main.partner_id.id), ('tailoring_latest_order_state', '=', 'cancelled')]))
        self.assertTrue(Customer.search([('id', '=', main.partner_id.id), ('tailoring_latest_order_id', '=', main.id)]))

    def test_active_invoice_uniqueness_is_enforced_by_database(self):
        from psycopg2.errors import UniqueViolation
        first = self.order()
        second = self.order()
        for order in first | second:
            order.with_context(default_journal_id=self.sales.id).action_create_invoice()
        # Bypass the Python constraint only in this rolled-back fixture update
        # to prove PostgreSQL itself rejects a concurrent duplicate owner.
        with self.assertRaises(UniqueViolation), self.cr.savepoint():
            self.env.cr.execute('UPDATE account_move SET tailoring_order_id=%s WHERE id=%s',
                                (first.id, second.invoice_id.id))
        self.assertEqual(second.invoice_id.tailoring_order_id, second)
        first.invoice_id.button_cancel()
        replacement = self.env['account.move'].create({'partner_id': first.partner_id.id,
            'journal_id': self.sales.id, 'move_type': 'out_invoice', 'tailoring_order_id': first.id})
        self.assertTrue(replacement.exists())

    def test_unproven_orphan_audit_is_retained_but_not_exposed(self):
        log = self.env['tailoring.order.reset.log'].create({
            'order_reference': 'LEGACY-UNKNOWN-COMPANY', 'operation': 'reset', 'previous_state': 'pending',
            'administrator_id': self.env.user.id, 'reason': 'Unknown legacy company',
        })
        admin = new_test_user(self.env, login='nx_currency_orphan_admin', groups='base.group_system',
                              company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        self.assertTrue(log.exists())
        visible = self.env['tailoring.order.reset.log'].with_user(admin).with_context(allowed_company_ids=self.company.ids).search([('id', '=', log.id)])
        self.assertFalse(visible)

    def test_uniqueness_preflight_stops_without_rewriting_duplicates(self):
        from importlib.util import spec_from_file_location, module_from_spec
        from pathlib import Path
        module_path = Path(__file__).resolve().parents[1] / 'migrations/19.0.2.0.42/pre-migrate.py'
        spec = spec_from_file_location('nx_invoice_uniqueness_preflight', module_path)
        migration = module_from_spec(spec)
        spec.loader.exec_module(migration)

        class DuplicateCursor:
            def __init__(self): self.statements = []
            def execute(self, query): self.statements.append(query)
            def fetchone(self): return (1,)
            def fetchall(self): return [(12, [34, 56])]

        cursor = DuplicateCursor()
        with self.assertRaisesRegex(RuntimeError, 'No invoices were modified'):
            migration.migrate(cursor, '19.0.2.0.41')
        self.assertTrue(all(query.lstrip().startswith('SELECT') for query in cursor.statements))

    def test_cutting_history_append_only_for_staff_manager_and_admin(self):
        from odoo.exceptions import AccessError
        order = self.order()
        cutter = self.env['tailoring.cutter'].create({'name': 'Audit cutting actor'})
        fabric = order.fabric_line_ids
        fabric.cutter_id = cutter
        for role, groups in [('staff', 'nx_tailoring_management.group_tailoring_user'),
                             ('manager', 'nx_tailoring_management.group_tailoring_manager'),
                             ('admin', 'base.group_system')]:
            user = new_test_user(self.env, login='nx_append_' + role, groups='base.group_user,' + groups,
                                 company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
            history_model = self.env['tailoring.fabric.cutting.history'].with_user(user)
            with self.assertRaises(AccessError):
                history_model.with_context(_cutting_history_token=True).create({'fabric_line_id': fabric.id, 'cutter_id': cutter.id})
            fabric.with_user(user).action_confirm_cutting_completed()
            before = fabric.cutting_history_ids.read(['cutter_id', 'cutting_status', 'cutting_date', 'confirmed_by_id', 'notes'])
            newest = fabric.cutting_history_ids[:1]
            self.assertEqual(newest.confirmed_by_id, user)
            with self.assertRaises(AccessError):
                newest.with_user(user).write({'notes': 'Forged edit'})
            with self.assertRaises(AccessError):
                newest.with_user(user).unlink()
            fabric.with_user(user).action_revoke_cutting()
            self.assertEqual(len(fabric.cutting_history_ids), len(before) + 1)
            self.assertEqual(self.env['tailoring.fabric.cutting.history'].browse([row['id'] for row in before]).read(
                ['cutter_id', 'cutting_status', 'cutting_date', 'confirmed_by_id', 'notes']), before)
        other = self.order()
        with self.assertRaises(UserError), self.cr.savepoint():
            fabric.order_line_id = other.order_line_ids
        with self.assertRaises(UserError), self.cr.savepoint():
            order.order_line_ids.order_id = other

    def test_inactive_legacy_default_does_not_brick_or_relabel_history(self):
        historical = self.order()
        key = 'nx_tailoring_management.tailoring_currency_id.%s' % self.company.id
        self.env['ir.config_parameter'].set_param(key, False)
        self.env['ir.config_parameter'].set_param('nx_tailoring_management.tailoring_currency_id', self.pkr.id)
        self.pkr.active = False
        new = self.order()
        self.assertEqual(new.currency_id, self.company.currency_id)
        self.assertEqual(historical.currency_id, self.usd)
        self.env['ir.config_parameter'].set_param(key, self.pkr.id)
        with self.assertRaisesRegex(UserError, 'inactive'):
            self.order()
        self.assertEqual(self.env['res.config.settings'].create({'company_id': self.company.id}).get_values()['tailoring_currency_id'], self.company.currency_id.id)
        self.assertEqual(historical.partner_id.with_context(skip_measurement_profile_sync=True).tailoring_currency_id, self.company.currency_id)

    def test_customer_profile_read_does_not_sync_hidden_company_measurements(self):
        main = self.order()
        branch = self.order(company=self.other)
        definition = self.env['tailoring.measurement.type'].create({'name': 'Scoped revision dimension', 'unit': 'inch'})
        self.garment.measurement_type_ids = [Command.link(definition.id)]
        for order in main | branch:
            self.env['tailoring.measurement.line'].create({
                'order_line_id': order.order_line_ids.id, 'measurement_type_id': definition.id, 'value_input': '34 1/2',
            })
        Profile = self.env['tailoring.customer.measurement.profile']
        self.assertFalse(Profile.search([('source_line_id', 'in', (main | branch).order_line_ids.ids)]))
        for role, groups in [('staff', 'nx_tailoring_management.group_tailoring_user'),
                             ('manager', 'nx_tailoring_management.group_tailoring_manager'),
                             ('admin', 'base.group_system')]:
            user = new_test_user(self.env, login='nx_scope_sync_' + role, groups='base.group_user,' + groups,
                                 company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
            customer = main.partner_id.with_user(user).with_context(allowed_company_ids=self.company.ids)
            customer.read(['tailoring_order_count', 'tailoring_profile_count'])
            self.assertTrue(Profile.search([('source_line_id', '=', main.order_line_ids.id)]))
            self.assertFalse(Profile.search([('source_line_id', '=', branch.order_line_ids.id)]))
            self.assertFalse(self.env['tailoring.order'].with_user(user).search([('id', '=', branch.id)]))
