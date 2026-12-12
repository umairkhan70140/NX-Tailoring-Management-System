from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'stitching_fabric')
class TestStitchingFabric(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Order = cls.env['tailoring.order']
        cls.garment = cls.env['tailoring.garment.type'].create({'name': 'Readiness test garment', 'gender': 'both'})
        cls.unconfigured = cls.env['tailoring.garment.type'].create({'name': 'Unconfigured readiness garment', 'gender': 'both'})
        cls.requirements = cls.env['tailoring.garment.fabric.requirement'].create([
            {'garment_type_id': cls.garment.id, 'component_name': 'Main Fabric', 'suggested_length': 4, 'length_unit': 'meter'},
            {'garment_type_id': cls.garment.id, 'component_name': 'Lining', 'suggested_length': 2, 'length_unit': 'meter'},
        ])
        cls.brand = cls.env['tailoring.fabric.brand'].create({'name': 'Readiness test brand'})
        cls.fabric_type = cls.env['tailoring.fabric.type'].create({'name': 'Readiness test fabric type'})
        cls.cutter = cls.env['tailoring.cutter'].create({'name': 'Readiness test cutter'})
        cls.tailor = cls.env['tailoring.tailor'].create({'name': 'Readiness test tailor'})

    def order(self, configured=True):
        garment = self.garment if configured else self.unconfigured
        order = self.Order.create({'customer_name': 'Fabric readiness customer', 'customer_phone': '03008884567',
                                   'gender': 'both', 'garment_type_id': garment.id, 'delivery_date': fields.Date.today()})
        self.env['tailoring.order.line'].create({'order_id': order.id, 'garment_type_id': garment.id, 'price_unit': 100, 'tailor_id': self.tailor.id})
        return order

    def ready(self, fabrics):
        for fabric in fabrics:
            fabric.write({'brand_id': self.brand.id, 'fabric_type_id': self.fabric_type.id,
                          'custom_color': 'Navy', 'width': 56, 'length_received': fabric.suggested_length,
                          'cutter_id': self.cutter.id})
            fabric.action_confirm_cutting()

    def blocked(self, order, reason=None):
        for operation in (order.action_start_stitching, lambda: order.write({'state': 'stitching'})):
            with self.assertRaisesRegex(UserError, reason or 'Cannot start stitching'), self.cr.savepoint():
                operation()
            self.assertEqual(order.state, 'pending')

    def test_01_cutting_without_material_details_allows_button_and_direct_write(self):
        for direct in (False, True):
            order = self.order(configured=False)
            self.assertEqual(len(order.fabric_line_ids), 1)
            self.assertEqual(order.cutting_readiness, 'pending')
            self.blocked(order)
            order.fabric_line_ids.cutter_id = self.cutter
            order.fabric_line_ids.action_confirm_cutting_completed()
            self.assertFalse(order.fabric_line_ids.brand_id)
            self.assertFalse(order.fabric_line_ids.fabric_type_id)
            self.assertFalse(order.fabric_line_ids.custom_color)
            self.assertEqual(order.fabric_line_ids.length_received, 0)
            if direct:
                order.write({'state': 'stitching'})
            else:
                order.action_start_stitching()
            self.assertEqual(order.state, 'stitching')

    def test_02_complete_details_without_receipt_are_not_ready(self):
        order = self.order()
        order.fabric_line_ids.write({'brand_id': self.brand.id, 'fabric_type_id': self.fabric_type.id, 'custom_color': 'Navy'})
        self.assertEqual(order.fabric_readiness, 'pending')
        self.assertEqual(order.cutting_readiness, 'pending')
        self.blocked(order, 'Cutting is still pending')

    def test_03_shortage_cannot_be_offset_by_another_components_surplus(self):
        order = self.order()
        self.ready(order.fabric_line_ids)
        main = order.fabric_line_ids.filtered(lambda f: f.name == 'Main Fabric')
        lining = order.fabric_line_ids - main
        main.length_received = 3
        lining.length_received = 3
        self.assertEqual(order.fabric_required_m, 6)
        self.assertEqual(order.fabric_received_m, 6)
        self.assertEqual(order.fabric_shortage_m, 1)
        self.assertTrue(order.has_fabric_shortage)
        self.assertEqual(main.cutting_suitability, 'short')

    def test_04_all_components_ready_allow_stitching(self):
        order = self.order()
        self.ready(order.fabric_line_ids)
        self.assertEqual(order.fabric_readiness, 'ready')
        self.assertFalse(order._stitching_blocking_reasons())
        order.action_start_stitching()
        self.assertEqual(order.state, 'stitching')

    def test_05_optional_fabric_diagnostics_do_not_block_confirmed_cutting(self):
        for source in ('customer', 'store'):
            order = self.order()
            self.ready(order.fabric_line_ids)
            order.fabric_line_ids.write({'fabric_source': source, 'custom_color': False, 'color_id': False})
            self.assertNotEqual(order.fabric_readiness, 'ready')
            self.assertFalse(order._stitching_blocking_reasons())
            order.write({'state': 'stitching'})
            self.assertEqual(order.state, 'stitching')

    def test_06_generated_cutting_slots_require_confirmation(self):
        order = self.order()
        first = order.fabric_line_ids[:1]
        self.ready(first)
        second = order.fabric_line_ids[1]
        second.write({'custom_color': False, 'color_id': False})
        self.assertNotEqual(order.fabric_readiness, 'ready')
        self.assertEqual(order.cutting_readiness, 'pending')
        self.blocked(order)
        second.cutter_id = self.cutter
        second.action_confirm_cutting_completed()
        order.action_start_stitching()
        self.assertEqual(order.state, 'stitching')

    def test_07_fabric_diagnostics_optional_but_recorded_cutting_required(self):
        order = self.order()
        self.ready(order.fabric_line_ids)
        fabric = order.fabric_line_ids[:1]
        # Brand, fabric type, and width are optional: removing them does not block readiness
        fabric.write({'brand_id': False, 'fabric_name': False, 'fabric_type_id': False, 'width': 0.0})
        self.assertEqual(order.fabric_readiness, 'ready')
        self.assertFalse(order._stitching_blocking_reasons())
        # Color diagnostics stay visible without becoming a stitching gate.
        fabric.write({'custom_color': False, 'color_id': False})
        self.assertNotEqual(order.fabric_readiness, 'ready')
        self.assertFalse(order._stitching_blocking_reasons())
        fabric.custom_color = 'Navy'
        # And cutting confirmation is mandatory
        fabric.cutting_confirmed = False
        self.assertEqual(order.cutting_readiness, 'pending')
        self.blocked(order, 'Cutting is still pending')

    def test_08_forged_initial_state_and_combined_write_cannot_bypass(self):
        with self.assertRaises(UserError), self.cr.savepoint():
            self.Order.with_context(default_state='stitching').create({})
        order = self.order()
        self.ready(order.fabric_line_ids)
        with self.assertRaises(UserError), self.cr.savepoint():
            order.write({'state': 'stitching', 'order_line_ids': [Command.update(order.order_line_ids.id, {
                'fabric_line_ids': [Command.update(order.fabric_line_ids[0].id, {'cutting_confirmed': False})]})]})
        self.assertEqual(order.state, 'pending')

    def test_scenario_01_measurements_complete_no_fabric_added(self):
        """No material details are needed, but a cutting operation is mandatory."""
        garment = self.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents')
        order = self.Order.create({
            'customer_name': 'Scenario 1 Customer',
            'customer_phone': '03001112233',
            'gender': 'gents',
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 1500,
            })],
        })
        line = order.order_line_ids[0]
        required_measurements = line.measurement_line_ids.filtered('measurement_required')
        self.assertTrue(required_measurements)
        for m in required_measurements:
            m.value = 40.0
        line.fabric_line_ids.unlink()
        self.assertEqual(order.measurement_readiness, 'ready')
        self.assertEqual(order.fabric_readiness, 'pending')
        self.assertEqual(order.cutting_readiness, 'pending')
        self.blocked(order)
        line.action_initialize_fabric()
        line.fabric_line_ids.cutter_id = self.cutter
        line.fabric_line_ids.action_confirm_cutting_completed()
        line.tailor_id = self.tailor
        order.action_start_stitching()
        self.assertEqual(order.state, 'stitching')

    def test_scenario_02_fabric_added_measurements_missing(self):
        """Scenario 2: Fabric added, measurements missing -> show measurement warning."""
        garment = self.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents')
        order = self.Order.create({
            'customer_name': 'Scenario 2 Customer',
            'customer_phone': '03001112234',
            'gender': 'gents',
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 1500,
            })],
        })
        line = order.order_line_ids[0]
        for m in line.measurement_line_ids:
            m.value = 0.0
        self.env['tailoring.order.line.fabric'].create({
            'order_line_id': line.id,
            'name': 'Suit Fabric',
            'fabric_source': 'customer',
            'custom_color': 'Navy Blue',
            'registration_origin': 'popup',
        })
        self.assertEqual(order.fabric_readiness, 'pending')
        self.assertEqual(order.measurement_readiness, 'pending')

        with self.assertRaises(UserError) as cm:
            order.action_start_stitching()
        msg = str(cm.exception)
        self.assertIn('Customer Measurements: Incomplete', msg)
        self.assertNotIn('Fabric Details:', msg)

    def test_scenario_03_both_measurements_and_fabric_missing(self):
        """Scenario 3: Missing measurements block saving; absent fabric is not a prerequisite."""
        garment = self.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents')
        order = self.Order.create({
            'customer_name': 'Scenario 3 Customer',
            'customer_phone': '03001112235',
            'gender': 'gents',
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 1500,
            })],
        })
        line = order.order_line_ids[0]
        for m in line.measurement_line_ids:
            m.value = 0.0
        line.fabric_line_ids.unlink()

        self.assertEqual(order.measurement_readiness, 'pending')
        self.assertEqual(order.fabric_readiness, 'pending')

        with self.assertRaises(UserError) as cm:
            order.action_start_stitching()
        msg = str(cm.exception)
        self.assertIn('Customer Measurements: Incomplete', msg)
        self.assertNotIn('Fabric Details:', msg)
        self.assertIn('measurements are not recorded', msg)
        self.assertNotIn('Add fabric details for', msg)

    def test_scenario_04_measurements_and_fabric_complete_starts_stitching(self):
        """Scenario 4 / D: Measurements and fabric complete, cutting pending then completed -> starts stitching."""
        garment = self.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents')
        tailor = self.env['tailoring.tailor'].search([('active', '=', True)], limit=1)
        cutter = self.env['tailoring.cutter'].search([('active', '=', True)], limit=1)
        order = self.Order.create({
            'customer_name': 'Scenario 4 Customer',
            'customer_phone': '03001112236',
            'gender': 'gents',
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 1500,
                'tailor_id': tailor.id if tailor else False,
            })],
        })
        line = order.order_line_ids[0]
        for m in line.measurement_line_ids.filtered('measurement_required'):
            m.value = 40.0
        fabric = self.env['tailoring.order.line.fabric'].create({
            'order_line_id': line.id,
            'name': 'Suit Fabric',
            'fabric_source': 'customer',
            'custom_color': 'Emerald Green',
            'cutter_id': cutter.id if cutter else False,
            'tailor_id': tailor.id if tailor else False,
            'registration_origin': 'popup',
        })

        self.assertEqual(order.measurement_readiness, 'ready')
        self.assertEqual(order.fabric_readiness, 'pending')
        self.assertEqual(order.cutting_readiness, 'pending')

        # Scenario B check: Cutting pending blocks stitching
        with self.assertRaises(UserError) as cm:
            order.action_start_stitching()
        msg = str(cm.exception)
        self.assertIn('Customer Measurements: Complete', msg)
        self.assertNotIn('Fabric Details:', msg)
        self.assertIn('Cutting Operation: Pending', msg)
        self.assertIn('Cutting is still pending', msg)

        # Confirm cutting completed
        order.fabric_line_ids.cutter_id = cutter
        order.fabric_line_ids.action_confirm_cutting_completed()
        self.assertEqual(order.cutting_readiness, 'ready')
        self.assertFalse(order._cutting_blocking_reasons())

        # Scenario D: Everything complete -> stitching starts
        order.action_start_stitching()
        self.assertEqual(order.state, 'stitching')

    def test_scenario_05_multiple_garment_lines_validated_independently(self):
        """Scenario 5 / C: Multiple garment lines -> one cut, another pending identifies exact component."""
        suit = self.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents')
        shirt = self.env.ref('nx_tailoring_management.garment_shirt')
        cutter = self.env['tailoring.cutter'].search([('active', '=', True)], limit=1)
        order = self.Order.create({
            'customer_name': 'Scenario 5 Customer',
            'customer_phone': '03001112237',
            'gender': 'gents',
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({'garment_type_id': suit.id, 'price_unit': 1500}),
                Command.create({'garment_type_id': shirt.id, 'price_unit': 1200}),
            ],
        })
        line_suit = order.order_line_ids[0]
        line_shirt = order.order_line_ids[1]

        for m in (line_suit | line_shirt).measurement_line_ids.filtered('measurement_required'):
            m.value = 38.0

        line_suit.fabric_line_ids.unlink()
        line_shirt.fabric_line_ids.unlink()
        fab_suit = self.env['tailoring.order.line.fabric'].create({
            'order_line_id': line_suit.id,
            'name': 'Suit Fabric',
            'fabric_source': 'customer',
            'custom_color': 'Charcoal',
            'cutter_id': cutter.id if cutter else False,
            'registration_origin': 'popup',
        })
        fab_shirt = self.env['tailoring.order.line.fabric'].create({
            'order_line_id': line_shirt.id,
            'name': 'Shirt Fabric',
            'fabric_source': 'customer',
            'custom_color': 'Sky Blue',
            'cutter_id': cutter.id if cutter else False,
            'registration_origin': 'popup',
        })

        # Suit cutting is completed, Shirt cutting is still pending
        fab_suit.action_confirm_cutting_completed()
        self.assertEqual(fab_suit.cutting_status, 'completed')
        self.assertEqual(fab_shirt.cutting_status, 'pending')

        self.assertEqual(order.measurement_readiness, 'ready')
        self.assertEqual(order.fabric_readiness, 'pending')
        self.assertEqual(order.cutting_readiness, 'pending')

        with self.assertRaises(UserError) as cm:
            order.action_start_stitching()
        msg = str(cm.exception)
        self.assertIn(line_shirt.display_name, msg)
        self.assertIn('cutting is still pending', msg)
        self.assertNotIn(line_suit.display_name, msg)

    def test_scenario_06_optional_measurements_empty_does_not_block_stitching(self):
        """Scenario 6: Optional measurements empty -> cutting confirmed allows stitching."""
        shirt = self.env.ref('nx_tailoring_management.garment_shirt')
        cutter = self.env['tailoring.cutter'].search([('active', '=', True)], limit=1)
        order = self.Order.create({
            'customer_name': 'Scenario 6 Customer',
            'customer_phone': '03001112238',
            'gender': 'gents',
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({'garment_type_id': shirt.id, 'price_unit': 1200})],
        })
        line = order.order_line_ids[0]
        for m in line.measurement_line_ids.filtered('measurement_required'):
            m.value = 35.0
        for m in line.measurement_line_ids.filtered(lambda m: not m.measurement_required):
            m.value = 0.0

        line.fabric_line_ids.unlink()
        fab = self.env['tailoring.order.line.fabric'].create({
            'order_line_id': line.id,
            'name': 'Shirt Fabric',
            'fabric_source': 'customer',
            'custom_color': 'Sky Blue',
            'cutter_id': cutter.id if cutter else False,
            'registration_origin': 'popup',
        })
        fab.action_confirm_cutting_completed()

        self.assertEqual(order.measurement_readiness, 'ready')
        self.assertEqual(order.fabric_readiness, 'pending')
        self.assertEqual(order.cutting_readiness, 'ready')
        order.action_start_stitching()
        self.assertEqual(order.state, 'stitching')

    def test_scenario_07_repeat_order_validates_its_new_fabric_records(self):
        """Scenario 7: Repeat order resets cutting status to pending and requires new cutting confirmation."""
        garment = self.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents')
        cutter = self.env['tailoring.cutter'].search([('active', '=', True)], limit=1)
        partner = self.env['res.partner'].create({
            'name': 'Scenario 7 Repeat Customer',
            'phone': '03001112239',
        })
        first_order = self.Order.create({
            'customer_name': partner.name,
            'customer_phone': partner.phone,
            'partner_id': partner.id,
            'gender': 'gents',
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({'garment_type_id': garment.id, 'price_unit': 1500})],
        })
        line = first_order.order_line_ids[0]
        for m in line.measurement_line_ids.filtered('measurement_required'):
            m.value = 40.0
        first_fab = self.env['tailoring.order.line.fabric'].create({
            'order_line_id': line.id,
            'name': 'Original Fabric',
            'fabric_source': 'customer',
            'custom_color': 'Black',
            'cutter_id': cutter.id if cutter else False,
            'registration_origin': 'popup',
        })
        first_order.fabric_line_ids.cutter_id = cutter
        first_order.fabric_line_ids.action_confirm_cutting_completed()
        first_order.action_start_stitching()
        first_order.action_mark_done()
        first_order.with_context(skip_delivery_payment_validation=True).action_mark_delivered()
        self.assertEqual(first_order.state, 'delivered')

        repeat_action = first_order.action_repeat_order()
        repeat_order = self.Order.browse(repeat_action['res_id'])
        self.assertEqual(repeat_order.state, 'pending')

        self.assertFalse(repeat_order.delivery_date)
        repeat_line = repeat_order.order_line_ids[0]
        repeat_fab = repeat_line.fabric_line_ids
        self.assertTrue(repeat_fab)
        self.assertFalse(any(repeat_fab.mapped('cutting_confirmed')))
        repeat_fab.cutter_id = cutter.id
        self.assertEqual(repeat_order.cutting_readiness, 'pending')

        # Stitching blocked because cutting is pending
        with self.assertRaises(UserError) as cm:
            repeat_order.action_start_stitching()
        self.assertIn('cutting is still pending', str(cm.exception).lower())

        # Complete cutting
        repeat_fab.action_confirm_cutting_completed()

        # Stitching blocked if delivery date is still empty
        with self.assertRaises(UserError) as cm:
            repeat_order.action_start_stitching()
        self.assertIn('delivery date', str(cm.exception).lower())

        # Set delivery date and tailor assignment
        repeat_order.delivery_date = fields.Date.today()
        tailor = self.env['tailoring.tailor'].search([('active', '=', True)], limit=1)
        repeat_line.tailor_id = tailor.id if tailor else False

        # Now stitching succeeds
        repeat_order.action_start_stitching()
        self.assertEqual(repeat_order.state, 'stitching')

    def test_saved_zero_quantity_fabric_and_complete_cutting_allow_stitching(self):
        order = self.order()
        fabrics = order.fabric_line_ids
        fabrics.write({'brand_id': self.brand.id, 'fabric_type_id': self.fabric_type.id,
                       'fabric_source': 'customer', 'custom_color': 'Navy',
                       'cutter_id': self.cutter.id, 'tailor_id': self.tailor.id,
                       'cutting_notes': 'Completed without a stock receipt entry'})
        fabrics.action_confirm_cutting_completed()
        self.assertEqual(order.fabric_readiness, 'pending')
        self.assertEqual(order.cutting_readiness, 'ready')
        fields_to_check = ['order_id', 'order_line_id', 'brand_id', 'fabric_type_id',
                           'fabric_source', 'custom_color', 'cutter_id', 'tailor_id',
                           'cutting_status', 'cutting_notes', 'cutting_history_ids']
        before = fabrics.read(fields_to_check)
        order.action_start_stitching()
        self.assertEqual(order.state, 'stitching')
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertEqual(fabrics.read(fields_to_check), before)
        self.assertTrue(all(fabric.order_id == order and fabric.order_line_id in order.order_line_ids for fabric in fabrics))

    def test_without_fabric_tailor_and_delivery_date_remain_required(self):
        order = self.order(configured=False)
        order.order_line_ids.tailor_id = False
        order.delivery_date = False
        self.blocked(order, 'Tailor Assignment: Missing')
        order.order_line_ids.tailor_id = self.tailor
        self.blocked(order, 'Delivery Date: Missing')
        order.delivery_date = fields.Date.today()
        order.fabric_line_ids.cutter_id = self.cutter
        order.fabric_line_ids.action_confirm_cutting_completed()
        order.action_start_stitching()
        self.assertEqual(order.state, 'stitching')

    def test_repeat_without_registered_fabric_does_not_invent_required_material(self):
        order = self.order()
        self.assertTrue(all(row._is_unused_requirement_placeholder() for row in order.fabric_line_ids))
        order.fabric_line_ids.cutter_id = self.cutter
        order.fabric_line_ids.action_confirm_cutting_completed()
        order.action_start_stitching()
        order.action_mark_done()
        order.with_context(skip_delivery_payment_validation=True).action_mark_delivered()
        action = order.action_repeat_order()
        repeated = self.Order.browse(action['res_id'])
        self.assertFalse(repeated.fabric_line_ids.filtered(lambda row: row.registration_origin == 'popup'))
        repeated.order_line_ids.tailor_id = self.tailor
        repeated.delivery_date = fields.Date.today()
        self.blocked(repeated)
        repeated.fabric_line_ids.cutter_id = self.cutter
        repeated.fabric_line_ids.action_confirm_cutting_completed()
        repeated.action_start_stitching()
        self.assertEqual(repeated.state, 'stitching')

    def test_pending_in_progress_and_admin_context_cannot_bypass(self):
        order = self.order(configured=False)
        for status in ('pending', 'in_progress', 'completed'):
            order.fabric_line_ids.write({'cutting_status': status, 'cutter_id': self.cutter.id})
            self.blocked(order)
            with self.assertRaises(UserError), self.cr.savepoint():
                order.with_context(skip_stitching_validation=True).write({'state': 'stitching'})
            with self.assertRaises(UserError), self.cr.savepoint():
                order.with_context(skip_stitching_validation=True).action_start_stitching()
        order.fabric_line_ids.action_confirm_cutting_completed()
        order.action_start_stitching()

    def test_every_garment_must_be_cut(self):
        order = self.order(configured=False)
        self.env['tailoring.order.line'].create({
            'order_id': order.id, 'garment_type_id': self.unconfigured.id,
            'tailor_id': self.tailor.id, 'price_unit': 100,
        })
        first, second = order.order_line_ids
        first.fabric_line_ids.cutter_id = self.cutter
        first.fabric_line_ids.action_confirm_cutting_completed()
        self.blocked(order)
        second.fabric_line_ids.cutter_id = self.cutter
        second.fabric_line_ids.action_confirm_cutting_completed()
        order.action_start_stitching()
        self.assertTrue(order.stitching_started)

    def test_reopening_before_stitching_requires_reconfirmation(self):
        order = self.order(configured=False)
        fabric = order.fabric_line_ids
        fabric.cutter_id = self.cutter
        fabric.action_confirm_cutting_completed()
        fabric.action_revoke_cutting()
        self.assertEqual(fabric.cutting_status, 'pending')
        self.assertEqual(len(fabric.cutting_history_ids), 2)
        self.blocked(order)
        fabric.action_confirm_cutting_completed()
        order.action_start_stitching()
        history = fabric.cutting_history_ids
        for operation in (
            fabric.action_revoke_cutting,
            lambda: fabric.write({'cutting_status': 'in_progress'}),
            lambda: fabric.write({'cutting_confirmed': False}),
            lambda: fabric.write({'cutter_id': False}),
        ):
            with self.assertRaisesRegex(UserError, 'after stitching has started'), self.cr.savepoint():
                operation()
            self.assertEqual(fabric.cutting_status, 'completed')
            self.assertEqual(fabric.cutting_history_ids, history)
        order.action_mark_done()
        with self.assertRaises(UserError), self.cr.savepoint():
            fabric.action_revoke_cutting()
        self.assertEqual(order.state, 'done')
        self.assertEqual(fabric.cutting_history_ids, history)
