from .workflow_fixture import confirm_cutting
from copy import deepcopy
from lxml import etree

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged('post_install', '-at_install', 'customer_history')
class TestCustomerHistory(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Order = cls.env['tailoring.order']
        cls.Line = cls.env['tailoring.order.line']
        cls.customer = cls.env['res.partner'].create({
            'name': 'Repeat customer', 'phone': '0300-1234567', 'is_tailoring_customer': True,
            'tailoring_department': 'gents'})
        cls.measurement = cls.env['tailoring.measurement.type'].create({'name': 'Repeat test chest', 'unit': 'inch'})
        cls.suit = cls.env['tailoring.garment.type'].create({
            'name': 'Repeat test suit', 'gender': 'gents', 'counts_as_suit': True,
            'measurement_type_ids': [Command.set(cls.measurement.ids)]})
        cls.coat = cls.env['tailoring.garment.type'].create({
            'name': 'Repeat test coat', 'gender': 'gents', 'measurement_type_ids': [Command.set(cls.measurement.ids)]})
        cls.staff = new_test_user(cls.env, login='nx_history_staff', groups='base.group_user,nx_tailoring_management.group_tailoring_user')
        cls.income = cls.env['account.account'].create({'name': 'History income', 'code': 'NXH700', 'account_type': 'income'})
        cls.receivable = cls.env['account.account'].create({'name': 'History receivable', 'code': 'NXH110', 'account_type': 'asset_receivable', 'reconcile': True})
        cls.bank = cls.env['account.account'].create({'name': 'History bank', 'code': 'NXH100', 'account_type': 'asset_cash'})
        cls.sales = cls.env['account.journal'].create({'name': 'History sales', 'code': 'NXHS', 'type': 'sale', 'default_account_id': cls.income.id})
        cls.bank_journal = cls.env['account.journal'].create({'name': 'History bank', 'code': 'NXHB', 'type': 'bank', 'default_account_id': cls.bank.id})
        cls.bank_journal.inbound_payment_method_line_ids.payment_account_id = cls.bank
        cls.customer.property_account_receivable_id = cls.receivable

    def order(self, customer=None):
        customer = customer or self.customer
        return self.Order.with_context(skip_stitching_validation=True, skip_delivery_payment_validation=True).create({
            'partner_id': customer.id, 'customer_name': customer.name,
            'customer_phone': customer.phone, 'gender': 'gents',
            'garment_type_id': self.suit.id, 'delivery_date': fields.Date.today()
        })

    def line(self, order, garment=None, quantity=1):
        return self.Line.create({'order_id': order.id, 'garment_type_id': (garment or self.suit).id,
                                 'quantity': quantity, 'price_unit': 100})

    def deliver(self, order):
        for line in order.order_line_ids:
            for m in line.measurement_line_ids:
                m.value = 38.0
        confirm_cutting(order)
        order.with_context(skip_stitching_validation=True, skip_delivery_payment_validation=True).action_start_stitching()
        order.with_context(skip_stitching_validation=True, skip_delivery_payment_validation=True).action_mark_done()
        order.with_context(skip_stitching_validation=True, skip_delivery_payment_validation=True).action_mark_delivered()

    def test_01_identity_normalizes_phone_and_preserves_collisions(self):
        first = self.order()
        second = self.Order.create({'customer_name': ' REPEAT Customer ', 'customer_phone': '03001234567',
                                    'gender': 'gents', 'garment_type_id': self.suit.id, 'delivery_date': fields.Date.today()})
        self.assertEqual(first.partner_id, second.partner_id)
        different = self.env['res.partner'].create({'name': 'Different person', 'phone': '03219994567', 'is_tailoring_customer': True})
        third = self.order(different)
        self.assertEqual(first.customer_id_code, third.customer_id_code)
        self.assertNotEqual(first.partner_id, third.partner_id)

    def test_02_ambiguous_contacts_require_explicit_choice(self):
        duplicate = self.customer.copy({'name': self.customer.name})
        with self.assertRaisesRegex(UserError, 'Several contacts'), self.cr.savepoint():
            self.Order.create({'customer_name': self.customer.name, 'customer_phone': self.customer.phone,
                               'gender': 'gents', 'garment_type_id': self.suit.id, 'delivery_date': fields.Date.today()})
        self.assertEqual(self.order(duplicate).partner_id, duplicate)

    def test_03_repeat_order_is_fresh_and_requires_delivery(self):
        original = self.order()
        suit_line = self.line(original, self.suit)
        coat_line = self.line(original, self.coat)
        # Register fabric on the suit line
        color = self.env['tailoring.fabric.color'].create({'name': 'Test Repeat Navy', 'color_code': '#000080'})
        cutter = self.env['tailoring.cutter'].create({'name': 'Test Cutter Khan', 'phone': '03001112233'})
        tailor = self.env['tailoring.tailor'].create({'name': 'Test Tailor Ali', 'phone': '03004445566'})
        self.env['tailoring.order.line.fabric'].create({
            'order_line_id': suit_line.id,
            'name': 'Main Fabric',
            'fabric_source': 'customer',
            'color_id': color.id,
            'suggested_length': 4.0,
            'length_received': 4.0,
            'cutter_id': cutter.id,
            'tailor_id': tailor.id,
            'registration_origin': 'popup',
        })
        self.deliver(original)
        before_state = original.state
        before_name = original.name
        before_lines = original.order_line_ids.ids

        # 1. Action repeat order from delivered order
        action = original.action_repeat_order()
        self.assertEqual(action.get('res_model'), 'tailoring.order')
        self.assertTrue(action.get('res_id'))

        repeat_order = self.Order.browse(action['res_id'])
        # Unique sequence
        self.assertNotEqual(repeat_order.name, before_name)
        self.assertEqual(repeat_order.state, 'pending')
        self.assertEqual(repeat_order.partner_id, self.customer)
        self.assertEqual(repeat_order.order_date, fields.Date.today())
        # Delivery date must remain empty on repeat order creation
        self.assertFalse(repeat_order.delivery_date)

        # Original order remains completely unchanged
        self.assertEqual(original.state, 'delivered')
        self.assertEqual(original.name, before_name)
        self.assertEqual(original.order_line_ids.ids, before_lines)

        # Garment order lines and measurements copied
        self.assertEqual(len(repeat_order.order_line_ids), 2)
        repeat_suit = repeat_order.order_line_ids.filtered(lambda l: l.garment_type_id == self.suit)
        self.assertTrue(repeat_suit)
        self.assertEqual(repeat_suit.measurement_line_ids.mapped('value'), [38.0])

        # Fabric details copied from historical order with operational status reset to pending
        repeat_fabric = repeat_suit.fabric_line_ids.filtered(lambda fabric: fabric.name == 'Main Fabric')
        self.assertEqual(len(repeat_fabric), 1)
        self.assertEqual(len(repeat_suit.fabric_line_ids), len(suit_line.fabric_line_ids))
        self.assertTrue(all(not fabric.cutting_confirmed for fabric in repeat_suit.fabric_line_ids))
        self.assertEqual(repeat_fabric.name, 'Main Fabric')
        self.assertEqual(repeat_fabric.color_id, color)
        self.assertEqual(repeat_fabric.suggested_length, 4.0)
        self.assertEqual(repeat_fabric.status, 'pending')
        self.assertEqual(repeat_fabric.length_received, 0.0)
        self.assertFalse(repeat_fabric.cutter_id)
        self.assertFalse(repeat_fabric.tailor_id)
        self.assertIn(repeat_fabric, repeat_order.registered_fabric_ids)
        # Tailor assignment NOT copied (requires fresh tailor selection)
        self.assertFalse(repeat_suit.tailor_id)

        # Editing measurements on repeat order does not affect original delivered order
        repeat_suit.measurement_line_ids.write({'value': 42.0})
        self.assertEqual(suit_line.measurement_line_ids.mapped('value'), [38.0])

        # Repeating from Customer profile
        customer_action = self.customer.action_repeat_order()
        self.assertEqual(customer_action.get('res_model'), 'tailoring.order')
        second_repeat = self.Order.browse(customer_action['res_id'])
        self.assertNotEqual(second_repeat.id, repeat_order.id)
        self.assertNotEqual(second_repeat.id, original.id)
        self.assertEqual(second_repeat.state, 'pending')

        # Customer Order History contains all orders separately
        customer_orders = self.customer.tailoring_order_ids
        self.assertIn(original, customer_orders)
        self.assertIn(repeat_order, customer_orders)
        self.assertIn(second_repeat, customer_orders)

    def test_04_measurement_revision_reuse_is_an_independent_snapshot(self):
        first = self.order()
        line = self.line(first)
        line.measurement_line_ids.write({'value': 38, 'selected': True})
        line.action_save_customer_measurements()
        profile = line._customer_measurement_profile()
        frozen = deepcopy(profile.values_snapshot)
        self.deliver(first)
        second = self.order()
        new = self.line(second)
        self.assertEqual(new.measurement_line_ids.value, 38)
        self.assertEqual(new.customer_measurement_revision_id, profile)
        new.measurement_line_ids.value = 40
        self.assertEqual(line.measurement_line_ids.value, 38)
        self.assertEqual(profile.values_snapshot, frozen)
        new.action_save_customer_measurements()
        self.assertEqual(len(self.customer.tailoring_profile_ids), 2)
        third = self.line(self.order())
        self.assertEqual(third.measurement_line_ids.value, 40)
        with self.assertRaises(UserError):
            profile.write({'values_snapshot': []})
        with self.assertRaises(UserError):
            profile.unlink()

    def test_05_reuse_is_customer_garment_and_department_specific(self):
        line = self.line(self.order())
        line.measurement_line_ids.value = 38
        line.action_save_customer_measurements()
        coat = self.line(self.order(), self.coat)
        self.assertEqual(coat.measurement_line_ids.value, 0)
        different = self.env['res.partner'].create({'name': 'Other', 'phone': '03331234567', 'is_tailoring_customer': True})
        other = self.line(self.order(different))
        self.assertEqual(other.measurement_line_ids.value, 0)
        self.suit.gender = 'both'
        ladies_order = self.order()
        ladies_order.gender = 'ladies'
        ladies_line = self.line(ladies_order)
        self.assertEqual(ladies_line.measurement_line_ids.value, 0)

    def test_06_units_and_archived_history_are_preserved(self):
        line = self.line(self.order())
        line.measurement_line_ids.value = 38
        line.measurement_line_ids.action_convert_unit()
        recorded = line.measurement_line_ids.value
        self.assertAlmostEqual(recorded, 96.52)
        line.action_save_customer_measurements()
        line.order_id.action_archive()
        new = self.line(self.order())
        self.assertEqual(new.measurement_line_ids.unit, 'inch')
        self.assertAlmostEqual(new.measurement_line_ids.value, 38)
        self.assertEqual(line.measurement_line_ids.value, recorded)

    def test_07_suit_and_item_totals_and_stage_counts(self):
        first = self.order()
        self.line(first)
        self.line(first, self.coat, 2)
        self.deliver(first)
        first.action_archive()
        second = self.order()
        self.line(second, self.coat, 2)
        second.order_line_ids.measurement_line_ids.value = 38.0
        confirm_cutting(second)
        second.with_context(skip_stitching_validation=True).action_start_stitching()
        cancelled = self.order()
        self.line(cancelled, quantity=5)
        cancelled._cancel_order('Customer history test', 'pending')
        self.customer.invalidate_recordset()
        self.assertEqual(self.customer.tailoring_order_count, 3)
        self.assertEqual(self.customer.tailoring_suit_count, 1)
        self.assertEqual(self.customer.tailoring_garment_count, 5)
        self.assertEqual(self.customer.tailoring_stitching_count, 1)
        self.assertEqual(self.customer.tailoring_delivered_count, 1)
        self.assertEqual(self.customer.tailoring_cancelled_count, 1)
        self.assertEqual(self.customer.tailoring_active_count, 1)
        self.assertEqual(self.customer.tailoring_total_ordered, 500)
        domain = self.customer.action_tailoring_orders()['domain']
        self.assertEqual(set(self.Order.with_context(active_test=False).search(domain).ids), {first.id, second.id, cancelled.id})

    def test_08_new_fabric_does_not_copy_or_change_old_fabric(self):
        first = self.order()
        line = self.line(first)
        fabric = self.env['tailoring.order.line.fabric'].create({'order_line_id': line.id, 'length_received': 4})
        before = fabric.read(['length_received', 'order_line_id'])
        self.deliver(first)
        new = self.line(self.order())
        self.assertTrue(new.fabric_line_ids)
        self.assertTrue(all(fabric.registration_origin == 'generated' and not fabric.length_received
                            and not fabric.cutting_confirmed for fabric in new.fabric_line_ids))
        self.assertNotIn(fabric, new.fabric_line_ids)
        self.env['tailoring.order.line.fabric'].create({'order_line_id': new.id, 'length_received': 3})
        self.assertEqual(fabric.read(['length_received', 'order_line_id']), before)

    def test_09_delivered_children_are_protected_for_staff(self):
        order = self.order()
        line = self.line(order)
        measurement = line.measurement_line_ids
        fabric = self.env['tailoring.order.line.fabric'].create({'order_line_id': line.id})
        self.deliver(order)
        for record, values in [(order, {'customer_name': 'Changed'}), (line, {'quantity': 2}),
                               (measurement, {'value': 42}), (fabric, {'length_received': 8})]:
            with self.subTest(model=record._name):
                with self.assertRaises(UserError), self.cr.savepoint():
                    record.with_user(self.staff).write(values)
        with self.assertRaises(UserError), self.cr.savepoint():
            self.Line.with_user(self.staff).create({'order_id': order.id, 'garment_type_id': self.suit.id, 'price_unit': 100})
        order.with_user(self.staff).action_archive()
        self.assertFalse(order.active)
        order.with_user(self.staff).action_unarchive()
        self.assertTrue(order.active)
        arch = etree.fromstring(order.with_user(self.staff).get_view(view_type='form')['arch'])
        self.assertIn("state == 'delivered'", arch.xpath("//field[@name='order_line_ids']")[0].get('readonly'))

    def test_10_migration_preserves_existing_links_and_business_snapshots(self):
        first = self.order()
        self.line(first)
        self.deliver(first)
        self.customer.is_tailoring_customer = False
        before = first.read(['name', 'state', 'customer_phone', 'partner_id', 'order_line_ids'])
        self.assertEqual(self.Order._initialize_customer_history(), [])
        self.assertTrue(self.customer.is_tailoring_customer)
        self.assertEqual(first.read(['name', 'state', 'customer_phone', 'partner_id', 'order_line_ids']), before)
        self.assertEqual(self.Order._initialize_customer_history(), [])

    def test_11_profile_publish_is_explicit_and_duplicate_saves_do_not_duplicate(self):
        line = self.line(self.order())
        line.measurement_line_ids.value = 38
        self.assertFalse(self.customer.tailoring_profile_ids)
        line.with_user(self.staff).action_save_customer_measurements()
        line.with_user(self.staff).action_save_customer_measurements()
        self.assertEqual(len(self.customer.tailoring_profile_ids), 1)
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['tailoring.customer.measurement.profile'].with_user(self.staff).create({'name': 'Fake'})

    def test_12_separate_invoices_and_posted_accounting_totals(self):
        orders = self.order() | self.order()
        for order in orders:
            self.line(order)
            product = self.suit._get_or_create_service_product()
            product.property_account_income_id = self.income
            order.with_context(default_journal_id=self.sales.id).action_create_invoice()
        self.assertEqual(len(orders.invoice_id), 2)
        invoices = orders.invoice_id
        for invoice in invoices:
            invoice.invoice_line_ids.tax_ids = [Command.clear()]
            invoice.action_post()
        self.customer.invalidate_recordset()
        self.assertEqual(self.customer.tailoring_total_ordered, 200)
        self.assertEqual(self.customer.tailoring_outstanding, 200)
        self.assertEqual(self.customer.tailoring_total_paid, 0)
        paid = invoices[0]
        payment = self.env['account.payment.register'].with_context(
            active_model='account.move', active_ids=paid.ids).create({
                'journal_id': self.bank_journal.id, 'amount': paid.amount_residual,
                'payment_date': fields.Date.today()})._create_payments()
        self.customer.invalidate_recordset()
        self.assertEqual(self.customer.tailoring_total_paid, 100)
        self.assertEqual(self.customer.tailoring_cash_paid, 100)
        self.assertEqual(self.customer.tailoring_outstanding, 100)
        self.assertIn(payment.id, self.customer._tailoring_payments().ids)
        self.assertEqual(invoices.partner_id, self.customer)
        self.assertEqual(len(invoices.tailoring_order_id), 2)

    def test_13_master_edits_do_not_rewrite_historical_order_snapshots(self):
        old = self.order()
        self.line(old)
        self.deliver(old)
        self.customer.write({'phone': '03009990001', 'name': 'Updated master'})
        self.assertEqual(old.customer_phone, '0300-1234567')
        self.assertEqual(old.customer_id_code, '4567')
        action = self.customer.action_create_tailoring_order()
        self.assertEqual(action['context']['default_customer_phone'], '0300-9990001')
        self.assertEqual(self.order().partner_id, old.partner_id)

    def test_14_legacy_ambiguous_links_are_reported_not_guessed(self):
        order = self.order()
        self.customer.copy({'name': self.customer.name})
        order.with_context(skip_tailoring_partner_sync=True).write({'partner_id': False})
        self.assertIn(order.name, self.Order._initialize_customer_history())
        self.assertFalse(order.partner_id)

    def test_15_delivered_styles_and_child_deletions_are_protected(self):
        order = self.order()
        line = self.line(order)
        option = self.env['tailoring.style.option'].create({
            'name': 'History test style', 'gender': 'gents', 'garment_type_ids': [Command.set(self.suit.ids)]})
        style = self.env['tailoring.style.answer'].create({'order_line_id': line.id, 'option_id': option.id})
        self.deliver(order)
        with self.assertRaises(UserError), self.cr.savepoint():
            style.with_user(self.staff).write({'question_label': 'Changed'})
        for child in (style, line.measurement_line_ids, line):
            with self.assertRaises(UserError), self.cr.savepoint():
                child.with_user(self.staff).unlink()

    def test_16_native_new_order_loads_profile_before_save(self):
        first = self.line(self.order())
        first.measurement_line_ids.value = 38
        first.action_save_customer_measurements()
        from odoo.tests import Form
        context = self.customer.action_create_tailoring_order()['context']
        form = Form(self.Order.with_context(**context))
        form.delivery_date = fields.Date.today()
        with form.order_line_ids.new() as line:
            line.garment_type_id = self.suit
            line.price_unit = 100
            with line.measurement_line_ids.edit(0) as measurement:
                self.assertEqual(measurement.value, 38)
        self.assertEqual(self.env.ref('nx_tailoring_management.action_tailoring_customers').read(['views'])[0]['views'][0][1], 'list')

    def test_17_existing_receipt_templates_render_customer_and_order(self):
        order = self.order()
        line = self.line(order)
        for xmlid, ids in [
            ('action_report_tailoring_counter', order.ids),
            ('action_report_tailoring_customer', order.ids),
            ('action_report_tailoring_tailor', line.ids),
        ]:
            with self.subTest(report=xmlid):
                html, _ = self.env['ir.actions.report']._render_qweb_html('nx_tailoring_management.' + xmlid, ids)
                self.assertIn(order.name.encode(), html)

    def test_18_dashboard_latest_records_reuse_existing_history(self):
        first = self.order()
        line = self.line(first)
        line.measurement_line_ids.value = 38
        line.action_save_customer_measurements()
        second = self.order()
        self.assertIn(second, self.customer._tailoring_orders())
        self.assertEqual(self.Order._read_group([('id', '=', second.id)], ['state'], ['__count']), [('pending', 1)])
        second_line = self.line(second)
        second_line.measurement_line_ids.value = 40
        second_line.action_save_customer_measurements()
        confirm_cutting(second)
        second.with_context(skip_stitching_validation=True).action_start_stitching()
        second.action_archive()
        self.customer.invalidate_recordset()
        self.assertEqual(self.customer.tailoring_latest_order_id, second)
        self.assertEqual(self.customer.tailoring_latest_order_state, 'stitching')
        self.assertIn(self.customer, self.env['res.partner'].search([('tailoring_latest_order_id', '=', second.id)]))
        self.assertIn(self.customer, self.env['res.partner'].search([('tailoring_latest_order_state', '=', 'stitching')]))
        self.assertEqual(len(self.customer.tailoring_profile_ids), 2)
        self.assertEqual(len(self.customer.tailoring_latest_profile_ids), 1)
        self.assertEqual(self.customer.tailoring_latest_profile_ids.source_line_id, second_line)
        self.assertEqual(line.measurement_line_ids.value, 38)
        self.assertEqual(self.customer.action_latest_tailoring_order()['res_id'], second.id)

    def test_19_customer_dashboard_menu_and_source_layout(self):
        from pathlib import Path
        action = self.env.ref('nx_tailoring_management.action_tailoring_customers')
        self.assertEqual([view_type for _, view_type in action.read(['views'])[0]['views']], ['list', 'form'])
        self.assertFalse(action.res_id)
        menu = self.env.ref('nx_tailoring_management.menu_tailoring_customers')
        self.assertEqual(menu.parent_id, self.env.ref('nx_tailoring_management.menu_tailoring_root'))
        source = etree.parse(str(Path(__file__).parents[1] / 'views/customer_history_views.xml'))
        listing = source.xpath("//record[@id='view_tailoring_customer_list']//list")[0]
        self.assertEqual(listing.xpath('./field[not(@optional)]/@name'), [
            'tailoring_customer_id', 'name', 'phone', 'tailoring_order_count',
            'tailoring_latest_order_id', 'tailoring_latest_order_state'])
        form = source.xpath("//record[@id='view_tailoring_customer_form']//form")[0]
        self.assertEqual(form.xpath('.//notebook/page[1]/@name'), ['order_history'])
        self.assertTrue(form.xpath(".//field[@name='tailoring_latest_profile_ids']"))
        self.assertTrue(form.xpath(".//button[@name='action_create_tailoring_order']"))

    def test_20_reference_profile_view_and_navigation(self):
        from pathlib import Path
        source = etree.parse(str(Path(__file__).parents[1] / 'views/customer_history_views.xml'))
        form = source.xpath("//record[@id='view_tailoring_customer_form']//form")[0]
        view = self.env['ir.ui.view'].create({
            'name': 'Reference profile validation', 'model': 'res.partner', 'type': 'form',
            'priority': 999, 'arch_db': etree.tostring(form, encoding='unicode')})
        validated = etree.fromstring(self.customer.get_view(view.id, 'form')['arch'])
        self.assertEqual(validated.get('js_class'), 'tailoring_customer_profile_form')
        self.assertTrue(validated.xpath(".//widget[@name='tailoring_customer_profile_search']"))
        # get_view extracts nested list architectures into relational field views.
        self.assertTrue(form.xpath(".//field[@name='name'][@widget='tailoring_customer_order_link']"))
        rendered, _ = self.customer._get_view(view.id, 'form')
        self.assertEqual(rendered.xpath(".//field[@name='tailoring_order_ids']/list/field[@name='name']/@widget"),
                         ['tailoring_customer_order_link'])
        action = self.customer.action_open_customer_list()
        self.assertEqual([kind for _, kind in action['views']], ['list', 'form'])
        order = self.order()
        self.assertEqual(order.action_open_history_order()['res_id'], order.id)

    def test_21_measurement_sheet_prints_saved_revisions(self):
        from pathlib import Path
        with self.assertRaises(UserError):
            self.customer.action_print_customer_measurements()
        line = self.line(self.order())
        line.measurement_line_ids.value = 38
        line.action_save_customer_measurements()
        profile = line._customer_measurement_profile()
        before = deepcopy(profile.values_snapshot)
        # Load only this report's metadata inside the rollback-only test. No
        # database upgrade or persistent view/configuration change is required.
        key = 'nx_tailoring_management.customer_measurement_sheet'
        if not self.env.ref(key, raise_if_not_found=False):
            source = etree.parse(str(Path(__file__).parents[1] / 'report/customer_measurement_sheet.xml'))
            node = source.xpath("//template[@id='customer_measurement_sheet']")[0]
            node.tag = 't'
            node.attrib.clear()
            node.set('t-name', key)
            view = self.env['ir.ui.view'].create({'name': key, 'key': key, 'type': 'qweb', 'arch_db': etree.tostring(node, encoding='unicode')})
            self.env['ir.model.data'].create({'module': 'nx_tailoring_management', 'name': 'customer_measurement_sheet', 'model': 'ir.ui.view', 'res_id': view.id})
        report_key = 'nx_tailoring_management.action_customer_measurement_sheet'
        if not self.env.ref(report_key, raise_if_not_found=False):
            report = self.env['ir.actions.report'].create({'name': 'Customer Measurement Sheet', 'model': 'res.partner', 'report_type': 'qweb-pdf', 'report_name': key})
            self.env['ir.model.data'].create({'module': 'nx_tailoring_management', 'name': 'action_customer_measurement_sheet', 'model': 'ir.actions.report', 'res_id': report.id})
        if not self.env.company.external_report_layout_id:
            self.env.company.external_report_layout_id = self.env.ref('web.external_layout_standard')
        self.assertEqual(self.customer.action_print_customer_measurements()['report_name'], key)
        html, _ = self.env['ir.actions.report']._render_qweb_html(report_key, self.customer.ids)
        self.assertIn(b'38', html)
        self.assertIn(b'data-measurement-box', html)
        self.assertNotIn(b'>inch<', html)
        self.assertIn(self.customer.name.encode(), html)
        self.assertEqual(profile.values_snapshot, before)

    def test_mandatory_measurement_validation_and_fraction_display(self):
        # 1. Gents Shalwar Kameez test
        shalwar_kameez = self.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents')
        line = self.line(self.order(), garment=shalwar_kameez)
        mandatory = line.measurement_line_ids.filtered('measurement_required')
        optional = line.measurement_line_ids.filtered(lambda m: not m.measurement_required)
        self.assertTrue(mandatory, "Mandatory measurements must exist.")
        self.assertTrue(optional, "Optional measurements must exist.")

        # Blocked when all mandatory are empty
        with self.assertRaises(UserError) as cm:
            line.action_save_customer_measurements()
        self.assertIn("Missing Classic measurements:", str(cm.exception))

        # Fill all mandatory except one
        for m in mandatory[1:]:
            m.value = 38.0
        mandatory[0].value = 0.0
        with self.assertRaises(UserError) as cm:
            line.action_save_customer_measurements()
        self.assertIn(mandatory[0].measurement_urdu, str(cm.exception))

        # Fill with fraction .50 and other decimals (.22, .25)
        mandatory[0].inch_value = 40.50
        self.assertEqual(mandatory[0].value_display, '40 1/2')
        if len(mandatory) > 1:
            mandatory[1].inch_value = 40.22
            self.assertEqual(mandatory[1].value_display, '40.22')
        if len(mandatory) > 2:
            mandatory[2].inch_value = 40.25
            self.assertEqual(mandatory[2].value_display, '40.25')

        # Optional measurements left empty -> saving allowed
        optional.write({'value': 0.0})
        line.action_save_customer_measurements()
        profile = line._customer_measurement_profile()
        self.assertTrue(profile, "Profile must be saved successfully when mandatory are complete.")
        self.assertEqual(profile.format_measurement(40.50), '40 1/2')
        self.assertEqual(profile.format_measurement(36.50), '36 1/2')
        self.assertEqual(profile.format_measurement(40.22), '40.22')
        self.assertEqual(profile.format_measurement(40.25), '40.25')
        self.assertEqual(profile.format_measurement(40.75), '40.75')
        self.assertEqual(profile.format_measurement(40.00), '40')

        # 2. Ladies Garment test
        ladies_order = self.order()
        ladies_order.gender = 'ladies'
        ladies_garment = self.env['tailoring.garment.type'].search([('name', 'ilike', 'Shalwar Kameez (Ladies)')], limit=1)
        if ladies_garment:
            ladies_line = self.line(ladies_order, ladies_garment)
            ladies_mand = ladies_line.measurement_line_ids.filtered('measurement_required')
            if ladies_mand:
                ladies_mand.write({'value': 0.0})
                with self.assertRaises(UserError):
                    ladies_line.action_save_customer_measurements()
                ladies_mand.write({'value': 36.50})
                self.assertEqual(ladies_mand[0].value_display, '36 1/2')
                ladies_line.action_save_customer_measurements()
                ladies_profile = ladies_line._customer_measurement_profile()
                self.assertTrue(ladies_profile)

    def test_22_customer_remaining_balance_calculation(self):
        """Test Customer Profile remaining balance: Total Amount Ordered - Total Amount Paid."""
        # 1. Order with advance payment before invoice
        order1 = self.order()
        self.line(order1, quantity=1)  # 100.0
        order1.write({'advance_payment': 30.0})
        self.customer.invalidate_recordset()
        self.assertEqual(self.customer.tailoring_total_ordered, 100.0)
        self.assertEqual(self.customer.tailoring_cash_paid, 30.0)
        self.assertEqual(self.customer.tailoring_remaining_balance, 70.0)

        # 2. Add second order in stitching status
        order2 = self.order()
        self.line(order2, quantity=2)  # 200.0
        order2.order_line_ids.measurement_line_ids.value = 38.0
        confirm_cutting(order2)
        order2.with_context(skip_stitching_validation=True).action_start_stitching()
        self.customer.invalidate_recordset()
        self.assertEqual(self.customer.tailoring_total_ordered, 300.0)
        self.assertEqual(self.customer.tailoring_remaining_balance, 270.0)

        # 3. Create, post and pay invoice for order 2
        product = self.suit._get_or_create_service_product()
        product.property_account_income_id = self.income
        order2.with_context(default_journal_id=self.sales.id).action_create_invoice()
        invoice2 = order2.invoice_id
        invoice2.invoice_line_ids.tax_ids = [Command.clear()]
        invoice2.action_post()
        self.env['account.payment.register'].with_context(
            active_model='account.move', active_ids=invoice2.ids).create({
                'journal_id': self.bank_journal.id, 'amount': 150.0,
                'payment_date': fields.Date.today()})._create_payments()
        self.customer.invalidate_recordset()
        # Order 1: 100 ordered, 30 advance paid -> 70 remaining
        # Order 2: 200 ordered, 150 invoice paid -> 50 remaining
        # Total ordered = 300, Total paid = 180, Remaining balance = 120
        self.assertEqual(self.customer.tailoring_total_ordered, 300.0)
        self.assertEqual(self.customer.tailoring_remaining_balance, 120.0)

        # 4. Pay remaining 50 on invoice 2
        self.env['account.payment.register'].with_context(
            active_model='account.move', active_ids=invoice2.ids).create({
                'journal_id': self.bank_journal.id, 'amount': 50.0,
                'payment_date': fields.Date.today()})._create_payments()
        self.customer.invalidate_recordset()
        self.assertEqual(self.customer.tailoring_remaining_balance, 70.0)

        # 5. Cancelled orders are excluded
        cancelled = self.order()
        self.line(cancelled, quantity=5)  # 500.0
        cancelled._cancel_order('Remaining balance test', 'pending')
        self.customer.invalidate_recordset()
        self.assertEqual(self.customer.tailoring_total_ordered, 300.0)
        self.assertEqual(self.customer.tailoring_remaining_balance, 70.0)

        # 6. Verify view card label and field
        view = self.env.ref('nx_tailoring_management.view_tailoring_customer_form')
        arch = view.arch
        self.assertIn('name="tailoring_remaining_balance"', arch)
        self.assertIn('>Remaining Balance<', arch)
        self.assertIn('class="nx_customer_balance"', arch)

    def test_28_tailoring_latest_order_search_and_dependency(self):
        partner_model = self.env['res.partner']
        state_field = partner_model._fields['tailoring_latest_order_state']
        latest_order_field = partner_model._fields['tailoring_latest_order_id']

        self.assertFalse(state_field.related, "tailoring_latest_order_state should not be related to avoid unsearchable traversal warning")
        self.assertTrue(latest_order_field.search, "tailoring_latest_order_id should be searchable")
        self.assertTrue(state_field.search, "tailoring_latest_order_state should be searchable")

        new_partner = partner_model.create({'name': 'Partner Without Order', 'phone': '03009999999'})
        empty_search = partner_model.search([('tailoring_latest_order_id', '=', False)])
        self.assertIn(new_partner, empty_search)
        empty_state_search = partner_model.search([('tailoring_latest_order_state', '=', False)])
        self.assertIn(new_partner, empty_state_search)


