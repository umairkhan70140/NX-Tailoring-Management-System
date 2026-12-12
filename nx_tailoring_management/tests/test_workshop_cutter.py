from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'workshop_cutter')
class TestWorkshopCutter(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Cutter = cls.env['tailoring.cutter']
        cls.Tailor = cls.env['tailoring.tailor']
        cls.Order = cls.env['tailoring.order']
        cls.GarmentType = cls.env['tailoring.garment.type']

        # 1. Create registered Workshop Cutter
        cls.cutter_master = cls.Cutter.create({
            'name': 'Master Qasim',
            'phone': '0300-5551234',
            'street': 'Workshop Lane 4, Cutting Hall A',
            'city': 'Lahore',
            'specialization': 'gents',
            'notes': 'Senior master cutter with 25 years shears experience',
        })

        cls.cutter_ladies = cls.Cutter.create({
            'name': 'Appa Zainab',
            'phone': '0321-7778899',
            'street': 'Workshop Hall B',
            'city': 'Lahore',
            'specialization': 'ladies',
            'notes': 'Expert in bridal cuts and fancy silhouettes',
        })

        # 2. Create registered Workshop Tailor
        cls.tailor = cls.Tailor.create({
            'name': 'Master Rashid',
            'phone': '0300-1112233',
            'specialization': 'gents',
        })

        # Garment types with fabric requirements
        cls.garment_kameez = cls.GarmentType.create({
            'name': 'Cutter Test Kameez',
            'gender': 'gents',
        })
        cls.req_main = cls.env['tailoring.garment.fabric.requirement'].create({
            'garment_type_id': cls.garment_kameez.id,
            'component_name': 'Main Fabric',
            'suggested_length': 4.0,
            'length_unit': 'meter',
        })
        cls.req_collar = cls.env['tailoring.garment.fabric.requirement'].create({
            'garment_type_id': cls.garment_kameez.id,
            'component_name': 'Contrast Collar Lining',
            'suggested_length': 0.5,
            'length_unit': 'meter',
        })

        cls.brand = cls.env['tailoring.fabric.brand'].create({'name': 'Pasha Fabrics'})
        cls.fabric_type = cls.env['tailoring.fabric.type'].create({'name': 'Boski Silk'})

    def _create_order(self):
        order = self.Order.create({
            'customer_name': 'Muhammad Tariq',
            'customer_phone': '0300-9876543',
            'gender': 'gents',
            'garment_type_id': self.garment_kameez.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.garment_kameez.id,
                    'tailor_id': self.tailor.id,
                    'quantity': 1,
                    'price_unit': 3500.0,
                })
            ]
        })
        return order

    def test_01_cutter_profile_creation_and_sequence(self):
        """Verify Cutter profile has automatic sequence, address, and specialization."""
        self.assertTrue(self.cutter_master.code.startswith('CUT/'), "Cutter ID must be auto-generated with CUT/ prefix.")
        self.assertEqual(self.cutter_master.specialization, 'gents')
        self.assertTrue(self.cutter_master.active)
        self.assertEqual(self.cutter_master.city, 'Lahore')

    def test_02_cutter_dropdown_and_assignment_to_fabric(self):
        """Verify Cutter is assigned to fabric component and displays registered cutters."""
        order = self._create_order()
        line = order.order_line_ids[0]
        self.assertTrue(line.fabric_line_ids, "Fabric requirements should auto-populate.")

        main_fabric = line.fabric_line_ids.filtered(lambda f: f.name == 'Main Fabric')
        self.assertEqual(main_fabric.cutting_status, 'pending')
        self.assertFalse(main_fabric.cutter_id)

        # Assign registered cutter
        main_fabric.write({
            'cutter_id': self.cutter_master.id,
            'brand_id': self.brand.id,
            'fabric_type_id': self.fabric_type.id,
            'custom_color': 'Ivory Cream',
            'width': 56,
            'length_received': 4.0,
        })
        self.assertEqual(main_fabric.cutter_id, self.cutter_master)
        self.assertEqual(main_fabric.cutter_phone, '0300-5551234')

    def test_03_cutting_confirmation_requires_cutter(self):
        """Confirming cutting without selecting a cutter must raise UserError."""
        order = self._create_order()
        line = order.order_line_ids[0]
        main_fabric = line.fabric_line_ids.filtered(lambda f: f.name == 'Main Fabric')
        main_fabric.write({'length_received': 4.0})

        # No cutter selected
        with self.assertRaisesRegex(UserError, 'select the responsible Workshop Cutter'):
            main_fabric.action_confirm_cutting_completed()

    def test_04_confirm_cutting_completed_saves_data_and_history(self):
        """Confirming cutting saves completion date, status, and creates immutable audit log."""
        order = self._create_order()
        line = order.order_line_ids[0]
        main_fabric = line.fabric_line_ids.filtered(lambda f: f.name == 'Main Fabric')
        main_fabric.write({
            'brand_id': self.brand.id,
            'fabric_type_id': self.fabric_type.id,
            'custom_color': 'Ivory Cream',
            'width': 56,
            'length_received': 4.0,
            'cutter_id': self.cutter_master.id,
            'cutting_notes': 'Cut with 1 inch seam allowance for side vents.',
        })

        main_fabric.action_confirm_cutting_completed()

        self.assertEqual(main_fabric.cutting_status, 'completed')
        self.assertTrue(main_fabric.cutting_confirmed)
        self.assertTrue(main_fabric.cutting_date)
        self.assertEqual(main_fabric.cutting_suitability, 'sufficient')

        # Check immutable history log
        self.assertEqual(len(main_fabric.cutting_history_ids), 1)
        history = main_fabric.cutting_history_ids[0]
        self.assertEqual(history.cutter_id, self.cutter_master)
        self.assertEqual(history.cutting_status, 'completed')
        self.assertEqual(history.confirmed_by_id, self.env.user)
        self.assertIn('1 inch seam allowance', history.notes)

    def test_04b_cutting_notes_is_optional_on_confirmation(self):
        """Cutting notes is an optional field and confirming cutting without notes succeeds."""
        order = self._create_order()
        line = order.order_line_ids[0]
        main_fabric = line.fabric_line_ids.filtered(lambda f: f.name == 'Main Fabric')
        main_fabric.write({
            'brand_id': self.brand.id,
            'fabric_type_id': self.fabric_type.id,
            'custom_color': 'Emerald Green',
            'width': 56,
            'length_received': 4.0,
            'cutter_id': self.cutter_master.id,
            'cutting_notes': False,  # Explicitly empty / not provided
        })

        # Confirming cutting completed must succeed without requiring cutting_notes
        main_fabric.action_confirm_cutting_completed()
        self.assertEqual(main_fabric.cutting_status, 'completed')
        self.assertTrue(main_fabric.cutting_confirmed)
        self.assertFalse(main_fabric.cutting_notes)
        self.assertEqual(len(main_fabric.cutting_history_ids), 1)
        self.assertTrue(main_fabric.cutting_history_ids[0].notes)

    def test_05_reopen_and_recutting_preserves_previous_history(self):
        """Reopening and logging repeated cutting creates separate records instead of overwriting."""
        order = self._create_order()
        line = order.order_line_ids[0]
        main_fabric = line.fabric_line_ids.filtered(lambda f: f.name == 'Main Fabric')
        main_fabric.write({
            'brand_id': self.brand.id,
            'fabric_type_id': self.fabric_type.id,
            'custom_color': 'Navy Blue',
            'width': 56,
            'length_received': 4.0,
            'cutter_id': self.cutter_master.id,
        })
        main_fabric.action_confirm_cutting_completed()
        first_date = main_fabric.cutting_date

        # Reopen / Revoke
        main_fabric.action_revoke_cutting()
        self.assertEqual(main_fabric.cutting_status, 'pending')
        self.assertFalse(main_fabric.cutting_confirmed)

        # Re-cut with another cutter
        main_fabric.write({
            'cutter_id': self.cutter_ladies.id,
            'cutting_notes': 'Second cutting after customer requested style modification.',
        })
        main_fabric.action_confirm_cutting_completed()

        # History must contain both initial cutting, reopen, and second cutting
        self.assertGreaterEqual(len(main_fabric.cutting_history_ids), 2)
        cutters_in_history = main_fabric.cutting_history_ids.mapped('cutter_id')
        self.assertIn(self.cutter_master, cutters_in_history)
        self.assertIn(self.cutter_ladies, cutters_in_history)

    def test_06_start_stitching_blocked_when_cutting_incomplete(self):
        """Start stitching must be strictly blocked by the backend when cutting is pending."""
        order = self._create_order()
        line = order.order_line_ids[0]
        # Set measurements so measurements don't block
        for m in line.measurement_line_ids:
            m.value = 40.0

        main_fabric = line.fabric_line_ids.filtered(lambda f: f.name == 'Main Fabric')
        collar_fabric = line.fabric_line_ids.filtered(lambda f: f.name == 'Contrast Collar Lining')

        main_fabric.write({
            'brand_id': self.brand.id,
            'fabric_type_id': self.fabric_type.id,
            'custom_color': 'White',
            'width': 56,
            'length_received': 4.0,
            'cutter_id': self.cutter_master.id,
        })
        # Main fabric is confirmed, but Collar is still pending cutting
        main_fabric.action_confirm_cutting_completed()

        collar_fabric.write({
            'brand_id': self.brand.id,
            'fabric_type_id': self.fabric_type.id,
            'custom_color': 'Black',
            'width': 44,
            'length_received': 0.5,
            # cutter not confirmed!
        })

        # Must be blocked by backend
        with self.assertRaisesRegex(UserError, 'Cannot start stitching'):
            order.action_start_stitching()

        self.assertEqual(order.state, 'pending')

        # Direct write must also be blocked
        with self.assertRaisesRegex(UserError, 'Cannot start stitching'):
            order.write({'state': 'stitching'})

    def test_07_start_stitching_allowed_when_all_cutting_completed(self):
        """Start stitching succeeds only when all garment components have confirmed cutting."""
        order = self._create_order()
        line = order.order_line_ids[0]
        for m in line.measurement_line_ids:
            m.value = 40.0

        for fabric in line.fabric_line_ids:
            fabric.write({
                'brand_id': self.brand.id,
                'fabric_type_id': self.fabric_type.id,
                'custom_color': 'White',
                'width': 56,
                'length_received': fabric.suggested_length,
                'cutter_id': self.cutter_master.id,
            })
            fabric.action_confirm_cutting_completed()

        self.assertEqual(order.fabric_readiness, 'ready')
        self.assertFalse(order._stitching_blocking_reasons())

        order.action_start_stitching()
        self.assertEqual(order.state, 'stitching')

        # Assigned tailor must be preserved
        self.assertEqual(order.order_line_ids[0].tailor_id, self.tailor)

    def test_08_fabric_field_mandate_and_optionality(self):
        """Verify Fabric Source, Color, Requirement and Cutting are mandatory, while Brand, Type, and Width are optional."""
        from odoo.exceptions import ValidationError

        order = self._create_order()
        line = order.order_line_ids[0]

        # 1. Color is mandatory for popup registration
        with self.assertRaisesRegex(ValidationError, 'Fabric Color is required'):
            self.env['tailoring.order.line.fabric'].create({
                'order_line_id': line.id,
                'registration_origin': 'popup',
                'fabric_source': 'customer',
                'suggested_length': 4.0,
                'color_id': False,
                'custom_color': False,
            })

        # 2. Suggested requirement length cannot be negative
        with self.assertRaisesRegex(ValidationError, r'Suggested fabric (requirement|length) cannot be negative'):
            self.env['tailoring.order.line.fabric'].create({
                'order_line_id': line.id,
                'registration_origin': 'popup',
                'fabric_source': 'customer',
                'custom_color': 'Emerald Green',
                'suggested_length': -1.0,
            })

        # 3. Successful popup registration with only mandatory fields (Brand, Type, Width left empty/optional)
        fabric = self.env['tailoring.order.line.fabric'].create({
            'order_line_id': line.id,
            'registration_origin': 'popup',
            'fabric_source': 'customer',
            'custom_color': 'Emerald Green',
            'suggested_length': 4.0,
            'brand_id': False,
            'fabric_name': False,
            'fabric_type_id': False,
            'width': 0.0,
        })
        self.assertTrue(fabric.id)
        self.assertFalse(fabric.brand_id)
        self.assertFalse(fabric.fabric_type_id)
        self.assertEqual(fabric.width, 0.0)

        # 4. Confirm cutting without requiring physical fabric receipt quantity (length_received = 0.0)
        fabric.write({
            'length_received': 0.0,
            'cutter_id': self.cutter_master.id,
        })
        fabric.action_confirm_cutting_completed()
        self.assertEqual(fabric.cutting_status, 'completed')
        self.assertTrue(fabric.cutting_confirmed)

    def test_13_auto_select_active_cutter_and_tailor(self):
        """Test automatic selection of first active cutter and tailor, editability, and empty fallback."""
        order = self._create_order()
        line = order.order_line_ids[0]

        # 1. default_get dynamically fetches the first active cutter and tailor
        defaults = self.env['tailoring.order.line.fabric'].with_context(
            default_order_line_id=line.id
        ).default_get(['cutter_id', 'tailor_id'])

        first_active_cutter = self.Cutter.search([('active', '=', True)], limit=1)
        first_active_tailor = self.Tailor.search([('active', '=', True)], limit=1)
        expected_tailor = line.tailor_id or first_active_tailor
        self.assertEqual(defaults.get('cutter_id'), first_active_cutter.id)
        self.assertEqual(defaults.get('tailor_id'), expected_tailor.id)

        # 2. action_add_fabric passes default cutter and tailor in context
        action = order.action_add_fabric()
        self.assertEqual(action['context'].get('default_cutter_id'), first_active_cutter.id)
        self.assertEqual(action['context'].get('default_tailor_id'), expected_tailor.id)

        # 3. Save selected cutter and tailor with fabric record
        fabric = self.env['tailoring.order.line.fabric'].create({
            'order_line_id': line.id,
            'registration_origin': 'popup',
            'fabric_source': 'customer',
            'custom_color': 'Navy Blue',
            'suggested_length': 4.0,
            'cutter_id': defaults.get('cutter_id'),
            'tailor_id': defaults.get('tailor_id'),
        })
        self.assertEqual(fabric.cutter_id, first_active_cutter)
        self.assertEqual(fabric.tailor_id, expected_tailor)

        # 4. Fields are editable: user can change to another cutter/tailor
        other_cutter = self.cutter_ladies
        fabric.write({'cutter_id': other_cutter.id})
        self.assertEqual(fabric.cutter_id, other_cutter)

        # 5. When no active cutter/tailor exists, fields remain empty/False
        self.Cutter.search([]).write({'active': False})
        self.Tailor.search([]).write({'active': False})
        empty_defaults = self.env['tailoring.order.line.fabric'].with_context(
            default_order_line_id=line.id
        ).default_get(['cutter_id', 'tailor_id'])
        self.assertFalse(empty_defaults.get('cutter_id'))
        self.assertFalse(empty_defaults.get('tailor_id'))



