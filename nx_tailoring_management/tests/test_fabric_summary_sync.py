from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.addons.nx_tailoring_management.models.fabric_summary import summarize_fabric


@tagged('post_install', '-at_install', 'fabric_summary_sync')
class TestFabricSummarySync(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Fabric = cls.env['tailoring.order.line.fabric']
        cls.garment = cls.env['tailoring.garment.type'].create({'name': 'Summary sync Shirt', 'gender': 'both'})
        cls.requirement = cls.env['tailoring.garment.fabric.requirement'].create({
            'garment_type_id': cls.garment.id, 'component_name': 'Shirt Fabric', 'suggested_length': 2, 'length_unit': 'meter'})
        cls.fabric_type = cls.env['tailoring.fabric.type'].create({'name': 'Summary sync cotton'})
        cls.cutter = cls.env['tailoring.cutter'].create({'name': 'Summary sync cutter'})

    def order(self):
        order = self.env['tailoring.order'].create({'customer_name': 'Fabric summary customer', 'customer_phone': '03009994567',
            'gender': 'both', 'garment_type_id': self.garment.id, 'delivery_date': fields.Date.today()})
        line = self.env['tailoring.order.line'].create({'order_id': order.id, 'garment_type_id': self.garment.id, 'price_unit': 100})
        return order, line

    def receipt(self, line, received=2.5, requirement=None, **extra):
        requirement = requirement or self.requirement
        values = {'order_line_id': line.id, 'name': requirement.component_name,
                  'suggested_length': requirement._suggested_length_for_line(line), 'length_unit': requirement.length_unit,
                  'length_received': received, 'fabric_name': 'Saved fabric brand', 'fabric_type_id': self.fabric_type.id,
                  'custom_color': 'Navy', 'width': 56, 'cutter_id': self.cutter.id, **extra}
        fabric = self.Fabric.with_context(fabric_registration=True, fabric_order_id=line.order_id.id).create(values)
        fabric.action_confirm_cutting()
        return fabric

    def assert_summary(self, order, required, received, shortage):
        self.assertAlmostEqual(order.fabric_required_m, required, places=4)
        self.assertAlmostEqual(order.fabric_received_m, received, places=4)
        self.assertAlmostEqual(order.fabric_shortage_m, shortage, places=4)

    def test_01_popup_fills_empty_generated_slot_without_a_second_record(self):
        order, line = self.order()
        placeholder = line.fabric_line_ids
        self.assertEqual(len(placeholder), 1)
        fabric = self.receipt(line)
        self.assertEqual(fabric, placeholder)
        self.assertEqual(line.fabric_line_ids, fabric)
        self.assertEqual(order.registered_fabric_ids, fabric)
        self.assertEqual(fabric.registration_origin, 'popup')
        self.assert_summary(order, 2, 2.5, 0)
        self.assertEqual(fabric.fabric_shortage_m, 0)
        self.assertEqual(order.fabric_readiness, 'ready')

    def test_02_existing_duplicate_placeholder_is_retained_but_not_counted_twice(self):
        order, line = self.order()
        placeholder = line.fabric_line_ids
        # Simulate a saved receipt created by the old implementation, which
        # never filled its generated slot. No migration or deletion is needed.
        fabric = self.receipt(line, registration_origin=False)
        fabric.registration_origin = 'popup'
        raw = summarize_fabric([f._fabric_summary_input() for f in line.fabric_line_ids])
        self.assertEqual((raw['required_m'], raw['received_m'], raw['shortage_m']), (4, 2.5, 2))
        self.assertEqual(len(line.fabric_line_ids), 2)
        self.assertTrue(placeholder.exists())
        self.assert_summary(order, 2, 2.5, 0)
        self.assertEqual(order.fabric_readiness, 'ready')
        self.assertFalse(order._stitching_blocking_reasons())

    def test_03_single_component_numbers_agree_with_popup_fields(self):
        for required, received, shortage in ((2, 2.5, 0), (2, 1.5, .5), (4, 2.5, 1.5)):
            with self.subTest(required=required, received=received):
                self.requirement.suggested_length = required
                order, line = self.order()
                fabric = self.receipt(line, received=received)
                self.assertAlmostEqual(fabric.fabric_shortage_m, shortage)
                self.assert_summary(order, required, received, shortage)
                self.env.flush_all()
                self.env.invalidate_all()
                self.assert_summary(order, required, received, shortage)

    def test_04_distinct_components_and_widths_never_offset_shortages(self):
        order, line = self.order()
        self.receipt(line, received=2.5)
        lining = self.env['tailoring.garment.fabric.requirement'].create({
            'garment_type_id': self.garment.id, 'component_name': 'Separate Lining', 'suggested_length': 4})
        second = self.receipt(line, received=2.5, requirement=lining, width=58)
        self.assertEqual(second.fabric_shortage_m, 1.5)
        self.assert_summary(order, 6, 5, 1.5)
        self.assertEqual(order.fabric_readiness, 'short')

    def test_05_edit_recomputes_and_history_cannot_be_deleted(self):
        order, line = self.order()
        fabric = self.receipt(line)
        self.assert_summary(order, 2, 2.5, 0)
        fabric.length_received = 1.5
        self.assert_summary(order, 2, 1.5, .5)
        fabric.length_received = 2.5
        self.assert_summary(order, 2, 2.5, 0)
        with self.assertRaises(UserError), self.cr.savepoint():
            fabric.unlink()
        self.assert_summary(order, 2, 2.5, 0)

    def test_06_deleting_an_unused_slot_retains_the_configured_requirement(self):
        order, line = self.order()
        line.fabric_line_ids.unlink()
        self.assertFalse(order.fabric_line_ids)
        self.assert_summary(order, 2, 0, 2)
        self.assertNotEqual(order.fabric_readiness, 'ready')

    def test_07_multiple_real_receipts_are_not_merged_or_hidden(self):
        order, line = self.order()
        first = self.receipt(line, received=1.5, width=56)
        second = self.receipt(line, received=2.5, width=58)
        self.assertNotEqual(first, second)
        self.assertEqual(len(line.fabric_line_ids), 2)
        self.assert_summary(order, 4, 4, .5)
        self.assertEqual(order.fabric_readiness, 'short')

    def test_08_yards_normalize_identically_in_popup_and_parent(self):
        order, line = self.order()
        fabric = self.receipt(line, received=2.5 / .9144, suggested_length=2 / .9144, length_unit='yard')
        self.assertAlmostEqual(fabric.suggested_length_m, 2, places=2)
        self.assertAlmostEqual(fabric.received_length_m, 2.5, places=2)
        self.assertAlmostEqual(order.fabric_required_m, fabric.suggested_length_m)
        self.assertAlmostEqual(order.fabric_received_m, fabric.received_length_m)
        self.assertEqual(order.fabric_shortage_m, fabric.fabric_shortage_m)

    def test_09_popup_records_receipt_without_inventing_cutting_approval(self):
        order, line = self.order()
        fabric = self.Fabric.with_context(fabric_registration=True, fabric_order_id=order.id).create({
            'order_line_id': line.id, 'name': self.requirement.component_name, 'suggested_length': 2,
            'length_received': 2.5, 'fabric_name': 'Saved brand', 'fabric_type_id': self.fabric_type.id,
            'custom_color': 'Navy', 'width': 56})
        self.assertIn(fabric.status, ('received', 'ready'))
        self.assertFalse(fabric.cutting_confirmed)
        self.assertIn(order.fabric_readiness, ('review', 'pending', 'ready'))
        self.assert_summary(order, 2, 2.5, 0)
        fabric.action_confirm_cutting()
        self.assertEqual(order.fabric_readiness, 'ready')
