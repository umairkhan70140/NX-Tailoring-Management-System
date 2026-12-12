from .workflow_fixture import confirm_cutting
from .phone_fixture import fixture_phone
from odoo import Command, fields
from odoo.exceptions import ValidationError, AccessError, UserError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged('post_install', '-at_install', 'fabric_management')
class TestFabricManagement(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Order = cls.env['tailoring.order']
        cls.OrderLine = cls.env['tailoring.order.line']
        cls.GarmentType = cls.env['tailoring.garment.type']
        cls.FabricType = cls.env['tailoring.fabric.type']
        cls.FabricColor = cls.env['tailoring.fabric.color']
        cls.FabricPattern = cls.env['tailoring.fabric.pattern']
        cls.LengthPreset = cls.env['tailoring.fabric.length.preset']
        cls.WidthPreset = cls.env['tailoring.fabric.width.preset']
        cls.Requirement = cls.env['tailoring.garment.fabric.requirement']
        cls.FabricComponent = cls.env['tailoring.order.line.fabric']

        # Ensure sale journal and income account exist for test database
        cls.sale_journal = cls.env['account.journal'].search([('type', '=', 'sale')], limit=1)
        if not cls.sale_journal:
            cls.income_account = cls.env['account.account'].create({
                'name': 'Tailoring Test Income',
                'code': 'NXTST700',
                'account_type': 'income',
            })
            cls.sale_journal = cls.env['account.journal'].create({
                'name': 'Customer Invoices Test',
                'type': 'sale',
                'code': 'NXT',
                'default_account_id': cls.income_account.id,
            })
        elif cls.sale_journal.default_account_id:
            cls.income_account = cls.sale_journal.default_account_id
        else:
            cls.income_account = cls.env['account.account'].search([('account_type', '=', 'income')], limit=1)
            if not cls.income_account:
                cls.income_account = cls.env['account.account'].create({
                    'name': 'Tailoring Test Income',
                    'code': 'NXTST700',
                    'account_type': 'income',
                })
            cls.sale_journal.write({'default_account_id': cls.income_account.id})

        # Ensure all existing garment products have income account set
        garment_products = cls.GarmentType.search([]).mapped('product_id')
        for prod in garment_products:
            if not prod.property_account_income_id:
                prod.write({'property_account_income_id': cls.income_account.id})

        cls.partner = cls.env['res.partner'].create({
            'name': 'Fabric Test Customer',
            'phone': '0300-1122334',
        })

        cls.user_staff = new_test_user(
            cls.env,
            login='tailor_staff_test',
            name='Tailoring Staff',
            groups='base.group_user,nx_tailoring_management.group_tailoring_user',
        )
        cls.cutter = cls.env['tailoring.cutter'].create({'name': 'Fabric Test Cutter', 'specialization': 'both'})

    def test_01_default_fabric_types_created(self):
        """Test 1: Verify all 20 default fabric types are created."""
        expected_types = [
            'Cotton', 'Latha', 'Wash & Wear', 'Boski', 'Silk', 'Lawn', 'Cambric',
            'Khaddar', 'Karandi', 'Linen', 'Wool', 'Suiting', 'Velvet', 'Jamawar',
            'Chiffon', 'Organza', 'Net', 'Georgette', 'Denim', 'Lining Fabric'
        ]
        for name in expected_types:
            record = self.FabricType.search([('name', '=', name)], limit=1)
            self.assertTrue(record, f"Expected default fabric type '{name}' to exist.")
            self.assertTrue(record.common_usage, f"Fabric type '{name}' should have common usage populated.")

    def test_02_custom_fabric_type_creation(self):
        """Test 2: Create a custom fabric type from configuration and select it."""
        custom_type = self.FabricType.create({
            'name': 'Pashmina Wool',
            'common_usage': 'Luxury winter shawls and waistcoats',
            'description': 'Pure Kashmiri pashmina wool fabric',
        })
        self.assertTrue(custom_type.id)
        self.assertEqual(custom_type.name, 'Pashmina Wool')

        # Test availability in fabric component
        garment = self.GarmentType.search([('name', 'ilike', 'Waistcoat')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 1500.0,
            })],
        })
        line = order.order_line_ids[0]
        fabric_comp = line.fabric_line_ids[0]
        fabric_comp.write({'fabric_type_id': custom_type.id})
        self.assertEqual(fabric_comp.fabric_type_id, custom_type)

    def test_03_gents_shalwar_kameez_fabric_presets(self):
        """Test 3: Gents Shalwar Kameez auto-suggests 4.0m requirement."""
        garment = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Gents)')], limit=1)
        self.assertTrue(garment, "Gents Shalwar Kameez garment type must exist.")

        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 1200.0,
            })],
        })
        line = order.order_line_ids[0]
        self.assertTrue(line.fabric_line_ids, "Fabric components should auto-load for Gents Shalwar Kameez.")
        comp = line.fabric_line_ids[0]
        self.assertEqual(comp.suggested_length, 4.0)
        self.assertEqual(comp.length_unit, 'meter')
        self.assertEqual(comp.cutting_suitability, 'not_reviewed')

    def test_04_ladies_shalwar_kameez_multiple_components(self):
        """Test 4: Ladies Shalwar Kameez prepares 3 components: Shirt, Trouser/Shalwar, Dupatta."""
        garment = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Ladies)')], limit=1)
        self.assertTrue(garment, "Ladies Shalwar Kameez garment type must exist.")

        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'ladies',
            'garment_type_id': garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 1800.0,
            })],
        })
        line = order.order_line_ids[0]
        self.assertEqual(len(line.fabric_line_ids), 3, "Ladies Shalwar Kameez should have 3 fabric components.")
        names = line.fabric_line_ids.mapped('name')
        self.assertTrue(any('Shirt' in n or 'Kameez' in n for n in names))
        self.assertTrue(any('Trouser' in n or 'Shalwar' in n for n in names))
        self.assertTrue(any('Dupatta' in n for n in names))
        for comp in line.fabric_line_ids:
            self.assertEqual(comp.suggested_length, 2.5)

    def test_05_waistcoat_outer_and_lining_components(self):
        """Test 5: Waistcoat configures Outer Fabric (1.5m) and Lining Fabric (1.5m) independently."""
        garment = self.GarmentType.search([('name', 'ilike', 'Waistcoat')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 2000.0,
            })],
        })
        line = order.order_line_ids[0]
        self.assertEqual(len(line.fabric_line_ids), 2)
        outer = line.fabric_line_ids.filtered(lambda f: 'Outer' in f.name)
        lining = line.fabric_line_ids.filtered(lambda f: 'Lining' in f.name)
        self.assertTrue(outer)
        self.assertTrue(lining)
        self.assertEqual(outer.suggested_length, 1.5)
        self.assertEqual(lining.suggested_length, 1.5)

        # Configure outer as customer provided, lining as shop provided
        outer.write({
            'fabric_source': 'customer',
            'length_received': 1.5,
            'status': 'received',
        })
        lining.write({
            'fabric_source': 'shop',
            'length_received': 1.5,
            'status': 'ready',
        })
        self.assertEqual(outer.fabric_source, 'customer')
        self.assertEqual(lining.fabric_source, 'shop')

    def test_06_fabric_colors_and_custom_color(self):
        """Test 6: Configurable fabric colors and custom color text support."""
        white = self.FabricColor.search([('name', '=', 'White')], limit=1)
        self.assertTrue(white)
        self.assertEqual(white.color_code, '#FFFFFF')

        garment = self.GarmentType.search([('name', 'ilike', 'Coat')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 4500.0,
            })],
        })
        outer = order.order_line_ids[0].fabric_line_ids[0]
        outer.write({
            'color_id': white.id,
            'custom_color': 'Warm pearl off-white with metallic sheen',
        })
        self.assertEqual(outer.color_id, white)
        self.assertEqual(outer.custom_color, 'Warm pearl off-white with metallic sheen')

    def test_07_custom_length_preset(self):
        """Test 7: Support decimal lengths that are not in default presets."""
        garment = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Gents)')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 1200.0,
            })],
        })
        comp = order.order_line_ids[0].fabric_line_ids[0]
        comp.write({'length_received': 4.35})
        self.assertAlmostEqual(comp.length_received, 4.35, places=2)

    def test_08_width_variations(self):
        """Test 8: Fabric width presets and custom width tracking."""
        garment = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Gents)')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 1200.0,
            })],
        })
        comp = order.order_line_ids[0].fabric_line_ids[0]
        w36 = self.WidthPreset.search([('width', '=', 36.0)], limit=1)
        comp.write({
            'width_preset_id': w36.id,
            'width': 36.0,
        })
        self.assertEqual(comp.width, 36.0)

    def test_09_fabric_shortage_warning_and_readiness(self):
        """Test 9: Shortage warning when received < requirement; tailor confirmation workflow."""
        garment = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Gents)')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 1200.0,
            })],
        })
        comp = order.order_line_ids[0].fabric_line_ids[0]
        # Required is 4.0m; customer brings 3.5m
        comp.write({'length_received': 3.5, 'custom_color': 'Navy Blue'})
        self.assertEqual(comp.cutting_suitability, 'short')
        self.assertIn("Fabric shortage: 3.5 meter received; configured requirement is 4 meter.", comp.shortage_warning)
        self.assertTrue(order.has_fabric_shortage)

        # Tailor reviews pattern and confirms cutting anyway (e.g. short customer or 3/4 sleeves)
        comp.action_confirm_cutting()
        self.assertTrue(comp.cutting_confirmed)
        self.assertEqual(comp.readiness, 'short')
        self.assertEqual(order.fabric_readiness, 'short')
        self.assertEqual(comp.status, 'ready')

        # Tailor revokes confirmation
        comp.action_revoke_cutting()
        self.assertFalse(comp.cutting_confirmed)
        self.assertEqual(comp.cutting_suitability, 'short')

    def test_10_existing_order_unaffected(self):
        """Test 10: Existing orders open normally with financial values preserved."""
        garment = self.GarmentType.search([('name', 'ilike', 'Pant')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': garment.id,
            'delivery_date': fields.Date.today(),
            'price': 1000.0,
            'advance_payment': 500.0,
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'quantity': 2,
                'price_unit': 1000.0,
            })],
        })
        self.assertEqual(order.amount_total, 2000.0)
        self.assertEqual(order.remaining_balance, 1500.0)
        self.assertEqual(order.order_line_count, 1)

    def test_11_multiple_garment_lines_independent_fabrics(self):
        """Test 11: Multiple garments in single order have independent fabric components."""
        kameez = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Gents)')], limit=1)
        waistcoat = self.GarmentType.search([('name', 'ilike', 'Waistcoat')], limit=1)

        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': kameez.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({'garment_type_id': kameez.id, 'price_unit': 1200.0}),
                Command.create({'garment_type_id': waistcoat.id, 'price_unit': 1500.0}),
            ],
        })
        self.assertEqual(len(order.order_line_ids), 2)
        line1 = order.order_line_ids[0]
        line2 = order.order_line_ids[1]

        self.assertEqual(len(line1.fabric_line_ids), 1)
        self.assertEqual(len(line2.fabric_line_ids), 2)
        self.assertEqual(len(order.fabric_line_ids), 3)

        # Ensure modifying line1 doesn't affect line2
        line1.fabric_line_ids[0].write({'length_received': 5.0})
        self.assertEqual(line2.fabric_line_ids[0].length_received, 0.0)

    def test_12_leftover_fabric_calculation(self):
        """Test 12: Calculate remaining fabric and validate against consumption errors."""
        garment = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Gents)')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 1200.0,
            })],
        })
        comp = order.order_line_ids[0].fabric_line_ids[0]
        comp.write({
            'length_received': 5.0,
            'length_used': 4.25,
            'leftover_returned': True,
            'return_date': fields.Date.today(),
            'return_notes': '0.75m returned with completed suit',
        })
        self.assertAlmostEqual(comp.length_remaining, 0.75, places=2)
        self.assertTrue(comp.leftover_returned)

        # Validation: length_used cannot exceed length_received
        with self.assertRaises(ValidationError):
            comp.write({'length_used': 5.5})

        # Validation: length_received cannot be negative
        with self.assertRaises(ValidationError):
            comp.write({'length_received': -1.0})

    def test_13_repeated_upgrade_idempotence(self):
        """Test 13: Seed methods can run repeatedly without creating duplicates."""
        self.FabricType._seed_default_fabric_types()
        self.FabricColor._seed_default_fabric_colors()
        self.Requirement._seed_default_requirements()

        initial_types = self.FabricType.search_count([])
        initial_colors = self.FabricColor.search_count([])
        initial_reqs = self.Requirement.search_count([])

        # Re-run seed methods
        self.FabricType._seed_default_fabric_types()
        self.FabricColor._seed_default_fabric_colors()
        self.Requirement._seed_default_requirements()

        self.assertEqual(self.FabricType.search_count([]), initial_types)
        self.assertEqual(self.FabricColor.search_count([]), initial_colors)
        self.assertEqual(self.Requirement.search_count([]), initial_reqs)

    def test_14_access_control(self):
        """Test 14: Regular user can manage order fabric but cannot create config records."""
        # Staff can record received fabric on order line
        garment = self.GarmentType.search([('name', 'ilike', 'Pant')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 800.0,
            })],
        })
        comp = order.order_line_ids[0].fabric_line_ids[0]
        comp.with_user(self.user_staff).write({'length_received': 1.5, 'status': 'received'})
        self.assertEqual(comp.length_received, 1.5)

        # Staff cannot create Fabric Type configuration
        with self.assertRaises(AccessError):
            self.FabricType.with_user(self.user_staff).create({
                'name': 'Unauthorized Fabric',
            })

    def test_15_regression_accounting_receipts_measurements(self):
        """Test 15: Ensure invoices, receipts, and customer measurements continue working."""
        garment = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Gents)')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 1500.0,
            })],
        })
        self.assertEqual(order.amount_total, 1500.0)

        # Invoice test: order auto-generates invoice linked via invoice_id
        invoice = order.invoice_id
        if not invoice:
            invoice = order.action_create_invoice()
        self.assertTrue(invoice)
        self.assertEqual(invoice.amount_total, 1500.0)

        # Thermal receipt wizard test
        wizard = self.env['tailoring.receipt.wizard'].create({
            'order_id': order.id,
            'receipt_type': 'counter',
        })
        action = wizard.action_print_receipt()
        self.assertTrue(action)

    def test_16_garment_quantity_multiplication(self):
        """Test 16: Suggested fabric multiplies with garment quantity for per-garment basis."""
        garment = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Gents)')], limit=1)
        # Quantity 2
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'quantity': 2,
                'price_unit': 1200.0,
            })],
        })
        line = order.order_line_ids[0]
        comp = line.fabric_line_ids[0]
        # Base is 4.0m * 2 = 8.0m
        self.assertEqual(comp.suggested_length, 8.0)

        # Update quantity on line via onchange
        line.quantity = 3
        line._onchange_quantity_fabric()
        self.assertEqual(comp.suggested_length, 12.0)

    def test_17_shop_provided_fabric_and_pos_reference(self):
        """Test 17: Shop-provided fabric references product and POS sale safely without double deductions."""
        garment = self.GarmentType.search([('name', 'ilike', 'Waistcoat')], limit=1)
        product = self.env['product.product'].search([('type', '=', 'consu')], limit=1)
        if not product:
            product = self.env['product.product'].create({
                'name': 'Test Shop Suiting Fabric',
                'type': 'consu',
            })
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 1500.0,
            })],
        })
        comp = order.order_line_ids[0].fabric_line_ids[0]
        comp.write({
            'fabric_source': 'shop',
            'product_id': product.id,
            'pos_reference': 'POS/2026/0892',
            'length_received': 1.5,
            'status': 'received',
        })
        self.assertEqual(comp.fabric_source, 'shop')
        self.assertEqual(comp.product_id, product)
        self.assertEqual(comp.pos_reference, 'POS/2026/0892')

    def test_18_returned_leftover_fabric_validation(self):
        """Test 18: Returned leftover length tracking and validation."""
        garment = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Gents)')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id,
                'price_unit': 1200.0,
            })],
        })
        comp = order.order_line_ids[0].fabric_line_ids[0]
        comp.write({
            'length_received': 5.0,
            'length_used': 4.0,
        })
        self.assertAlmostEqual(comp.length_remaining, 1.0, places=2)

        # Valid returned length: 0.8m
        comp.write({
            'leftover_returned': True,
            'returned_length': 0.8,
            'return_date': fields.Date.today(),
            'return_notes': '0.8m returned to customer',
        })
        self.assertEqual(comp.returned_length, 0.8)

        # Invalid: returned length exceeds leftover (1.5 > 1.0)
        with self.assertRaises(ValidationError):
            comp.write({'returned_length': 1.5})

        # Invalid: negative returned length
        with self.assertRaises(ValidationError):
            comp.write({'returned_length': -0.5})

    def test_19_garment_selector_filter(self):
        """Test 19: Order garment selector filters fabric components by garment line."""
        kameez = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Gents)')], limit=1)
        waistcoat = self.GarmentType.search([('name', 'ilike', 'Waistcoat')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': kameez.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({'garment_type_id': kameez.id, 'price_unit': 1200.0}),
                Command.create({'garment_type_id': waistcoat.id, 'price_unit': 1500.0}),
            ],
        })
        line1 = order.order_line_ids[0]
        line2 = order.order_line_ids[1]

        # Select line1 in Garment Selector
        order.selected_order_line_id = line1.id
        self.assertEqual(order.selected_order_line_id, line1)

        # Line 1 has 1 component, Line 2 has 2 components, total 3
        self.assertEqual(len(line1.fabric_line_ids), 1)
        self.assertEqual(len(line2.fabric_line_ids), 2)
        self.assertEqual(len(order.fabric_line_ids), 3)

    def test_20_preservation_of_entered_fabric_data(self):
        """Test 20: Changing garment type or re-running onchange preserves entered fabric."""
        kameez = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Gents)')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': kameez.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': kameez.id,
                'price_unit': 1200.0,
            })],
        })
        line = order.order_line_ids[0]
        comp = line.fabric_line_ids[0]
        comp.write({
            'length_received': 4.75,
            'custom_color': 'Navy Cotton',
        })

        # Re-trigger onchange_garment_type_fabric on existing line
        res = line._onchange_garment_type_fabric()
        self.assertTrue(res and 'warning' in res, "Should warn about preserving existing fabric.")
        self.assertEqual(comp.length_received, 4.75)
        self.assertEqual(comp.custom_color, 'Navy Cotton')
        self.assertEqual(len(line.fabric_line_ids), 1, "Should not duplicate fabric lines.")

    def test_21_unconfigured_garment_type_handling(self):
        """Test 21: An unconfigured garment has a cutting-only row without invented material requirements."""
        unconfigured_garment = self.GarmentType.create({
            'name': 'Custom Special Garment',
            'gender': 'gents',
            'product_id': self.GarmentType.search([], limit=1).product_id.id,
        })
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': unconfigured_garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': unconfigured_garment.id,
                'price_unit': 800.0,
            })],
        })
        line = order.order_line_ids[0]
        self.assertFalse(line.has_fabric_requirement, "Should detect absence of requirement profile.")
        self.assertEqual(len(line.fabric_line_ids), 1)
        self.assertEqual(line.fabric_line_ids.suggested_length, 0)
        self.assertEqual(line.fabric_line_ids.cutting_status, 'pending')
        self.assertEqual(order.cutting_readiness, 'pending')
        self.assertEqual(order.fabric_readiness, 'unconfigured')

    def test_22_active_panel_fields_mapping(self):
        """Test 22: TailoringOrder active fields map to selected_fabric_line_id and persist changes."""
        kameez = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Gents)')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': kameez.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': kameez.id,
                'price_unit': 1200.0,
            })],
        })
        order.selected_order_line_id = order.order_line_ids[0]
        self.assertTrue(order.selected_fabric_line_id)
        self.assertEqual(order.active_suggested_length, 4.0)

        # Write to active fields via order
        order.write({
            'active_length_received': 5.0,
            'active_custom_color': 'Royal Blue',
        })
        comp = order.selected_fabric_line_id
        self.assertEqual(comp.length_received, 5.0)
        self.assertEqual(comp.custom_color, 'Royal Blue')
        self.assertEqual(order.active_length_difference, 1.0)

        # Test cutting confirmation from order action
        order.action_confirm_active_cutting()
        self.assertTrue(comp.cutting_confirmed)
        self.assertTrue(order.active_cutting_confirmed)
        self.assertEqual(order.active_cutting_suitability, 'sufficient')

        # Test cutting revoke from order action
        order.action_revoke_active_cutting()
        self.assertFalse(comp.cutting_confirmed)
        self.assertFalse(order.active_cutting_confirmed)

    def test_23_backfill_existing_orders(self):
        """Test 23: Backfill method safely populates existing lines that lack fabric records."""
        kameez = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Gents)')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'garment_type_id': kameez.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': kameez.id,
                'price_unit': 1200.0,
            })],
        })
        line = order.order_line_ids[0]
        # Unlink fabric components to simulate legacy order created before module installation
        line.fabric_line_ids.unlink()
        self.assertEqual(len(line.fabric_line_ids), 0)

        # Run backfill
        self.Order._backfill_existing_order_line_fabrics()
        self.assertTrue(len(line.fabric_line_ids) > 0, "Backfill must recreate configured components.")
        self.assertTrue('Main Fabric' in line.fabric_line_ids[0].name)

    def _fabric_ui_order(self):
        garment = self.env.ref('nx_tailoring_management.garment_waistcoat')
        return self.Order.create({
            'partner_id': self.partner.id, 'customer_name': self.partner.name, 'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents', 'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({'garment_type_id': garment.id, 'price_unit': 100}),
                               Command.create({'garment_type_id': garment.id, 'price_unit': 100})],
        })

    def test_24_fabric_filters_are_read_only_and_restore_all_garments(self):
        order = self._fabric_ui_order()
        components = order.fabric_line_ids
        components[0].write({'length_received': 2, 'custom_pattern': 'Preserve this pattern'})
        order.selected_order_line_id = order.order_line_ids[0]
        order._onchange_selected_order_line_id()
        self.assertEqual(order.visible_fabric_line_ids, order.order_line_ids[0].fabric_line_ids)
        order.fabric_color_filter_id = self.env['tailoring.fabric.color'].search([], limit=1)
        self.assertFalse(order.visible_fabric_line_ids)
        order.write({'selected_order_line_id': False, 'fabric_color_filter_id': False})
        self.assertEqual(set(order.visible_fabric_line_ids.ids), set(components.ids))
        self.assertEqual(components[0].length_received, 2)
        self.assertEqual(components[0].custom_pattern, 'Preserve this pattern')

    def test_25_cross_order_selector_rejected(self):
        order = self._fabric_ui_order()
        other = self._fabric_ui_order()
        with self.assertRaises(ValidationError):
            order.write({'selected_order_line_id': other.order_line_ids[0].id})

    def test_26_add_and_edit_dialog_context(self):
        order = self._fabric_ui_order()
        action = order.action_add_fabric()
        self.assertEqual(action['target'], 'new')
        self.assertFalse(action['context']['default_order_line_id'])
        order.selected_order_line_id = order.order_line_ids[1]
        action = order.action_add_fabric()
        self.assertEqual(action['context']['default_order_line_id'], order.selected_order_line_id.id)
        fabric = self.FabricComponent.with_context(action['context']).create({
            'name': 'Extra fabric batch', 'order_line_id': order.selected_order_line_id.id,
            'custom_color': 'Navy Blue',
        })
        fabric.write({'custom_color': 'Edited in detail dialog', 'length_received': 1.25})
        self.assertEqual(fabric.order_id, order)
        self.assertEqual(fabric.action_edit_fabric()['res_id'], fabric.id)
        self.assertEqual(fabric.length_received, 1.25)

    def test_27_received_components_cannot_be_deleted(self):
        component = self._fabric_ui_order().fabric_line_ids[0]
        component.length_received = 1
        with self.assertRaises(UserError):
            component.unlink()

    def test_28_returns_and_usage_with_zero_receipt_rejected(self):
        component = self._fabric_ui_order().fabric_line_ids[0]
        for values in ({'returned_length': 1}, {'length_used': 1}):
            with self.assertRaises(ValidationError):
                with self.cr.savepoint():
                    component.write(values)

    def test_29_selector_changes_do_not_initialize_legacy_orders(self):
        order = self._fabric_ui_order()
        line = order.order_line_ids[0]
        line.fabric_line_ids.unlink()
        order.selected_order_line_id = line
        order._onchange_selected_order_line_id()
        self.assertFalse(line.fabric_line_ids)
        order.action_initialize_selected_line_fabric()
        ids = line.fabric_line_ids.ids
        order.action_initialize_selected_line_fabric()
        self.assertEqual(line.fabric_line_ids.ids, ids)

    def test_30_staff_can_edit_but_portal_cannot_access_fabric(self):
        component = self._fabric_ui_order().fabric_line_ids[0]
        component.with_user(self.user_staff).write({'custom_color': 'Staff color'})
        portal = new_test_user(self.env, login='fabric_ui_portal', groups='base.group_portal')
        with self.assertRaises(AccessError):
            component.with_user(portal).action_edit_fabric()

    def test_31_unsaved_order_and_cross_order_dialog_creation(self):
        unsaved = self.Order.new({'customer_name': 'Unsaved fabric order', 'customer_phone': fixture_phone('Unsaved fabric order')})
        with self.assertRaises(UserError):
            unsaved.action_add_fabric()
        order = self._fabric_ui_order()
        other = self._fabric_ui_order()
        with self.assertRaises(ValidationError):
            self.FabricComponent.with_context(fabric_order_id=order.id).create({
                'name': 'Wrong order', 'order_line_id': other.order_line_ids[0].id,
            })

    def test_32_type_color_filters_and_clear_preserve_receipt(self):
        order = self._fabric_ui_order()
        components = order.fabric_line_ids
        first_type, second_type = self.FabricType.search([], limit=2)
        first_color, second_color = self.FabricColor.search([], limit=2)
        components[0].write({'fabric_type_id': first_type.id, 'color_id': first_color.id,
                             'length_received': 1.25, 'custom_pattern': 'Keep this pattern'})
        components[1].write({'fabric_type_id': second_type.id, 'color_id': second_color.id})
        order.write({'fabric_type_filter_id': first_type.id, 'fabric_color_filter_id': first_color.id})
        self.assertEqual(order.visible_fabric_line_ids, components[0])
        order.fabric_color_filter_id = second_color
        self.assertFalse(order.visible_fabric_line_ids)
        order.selected_order_line_id = order.order_line_ids[0]
        order.action_clear_fabric_filters()
        self.assertFalse(order.selected_order_line_id)
        self.assertFalse(order.fabric_type_filter_id)
        self.assertFalse(order.fabric_color_filter_id)
        self.assertEqual(set(order.visible_fabric_line_ids.ids), set(components.ids))
        self.assertEqual(components[0].length_received, 1.25)
        self.assertEqual(components[0].custom_pattern, 'Keep this pattern')

    def test_33_zero_requirement_with_receipt_never_looks_ready(self):
        order = self._fabric_ui_order()
        order.fabric_line_ids.write({'suggested_length': 0, 'length_received': 4.5,
                                     'status': 'received', 'cutting_confirmed': True})
        self.assertEqual(order.fabric_required_m, 0)
        self.assertGreater(order.fabric_received_m, 0)
        self.assertIn(order.fabric_readiness, ('unconfigured', 'review'))
        self.assertFalse(order.fabric_cutting_ready)

    def test_34_delete_action_preserves_history_and_parent_records(self):
        order = self._fabric_ui_order()
        components = order.fabric_line_ids
        pending = components[0]
        action = pending.with_user(self.user_staff).action_delete_fabric()
        self.assertFalse(action)
        self.assertFalse(pending.exists())
        self.assertTrue(order.exists())
        self.assertEqual(order.fabric_line_ids, components - pending)
        protected = order.fabric_line_ids[0]
        protected.write({'length_received': 1.5, 'custom_color': 'Navy Physical'})
        with self.assertRaises(UserError):
            protected.with_user(self.user_staff).action_delete_fabric()
        self.assertTrue(protected.exists())
        self.assertEqual(protected.custom_color, 'Navy Physical')

    def test_35_delete_action_obeys_access_rights(self):
        component = self._fabric_ui_order().fabric_line_ids[0]
        portal = new_test_user(self.env, login='fabric_delete_portal', groups='base.group_portal')
        with self.assertRaises(AccessError):
            component.with_user(portal).action_delete_fabric()
        self.assertTrue(component.exists())

    def test_36_popup_defaults_presets_and_color_persistence(self):
        order = self._fabric_ui_order()
        shirt = self.env.ref('nx_tailoring_management.garment_shirt')
        line = self.OrderLine.create({'order_id': order.id, 'garment_type_id': shirt.id,
                                     'quantity': 2, 'price_unit': 0})
        order.selected_order_line_id = line
        context = order.action_add_fabric()['context']
        view = self.env.ref('nx_tailoring_management.view_tailoring_order_line_fabric_form')
        navy = self.FabricColor.search([('name', '=', 'Navy Blue')], limit=1)
        preset = self.WidthPreset.search([('width', '=', 56), ('unit', '=', 'inch')], limit=1)
        with Form(self.FabricComponent.with_context(context), view=view) as popup:
            self.assertEqual(popup.order_line_id, line)
            self.assertEqual(popup.suggested_length, 4)
            popup.color_id = navy
        component = popup.record
        component.write({'width_preset_id': preset.id, 'length_received': 3.5})
        self.assertEqual(component.color_id, navy)
        self.assertAlmostEqual(component.length_difference, -0.5)
        with Form(component, view=view) as reopened:
            self.assertEqual(reopened.color_id, navy)
        self.assertEqual(component.length_received, 3.5)

    def test_37_popup_does_not_choose_between_multiple_components(self):
        order = self._fabric_ui_order()
        order.selected_order_line_id = order.order_line_ids[0]
        view = self.env.ref('nx_tailoring_management.view_tailoring_order_line_fabric_form')
        popup = Form(self.FabricComponent.with_context(order.action_add_fabric()['context']), view=view)
        self.assertEqual(popup.suggested_length, 0)

    def test_38_popup_preserves_saved_dimensions_and_returns(self):
        component = self._fabric_ui_order().fabric_line_ids[0]
        component.write({'name': 'Historical custom piece', 'width': 47, 'suggested_length': 1.2,
                         'length_received': 1.5, 'length_used': 1, 'returned_length': 0.25,
                         'leftover_returned': True, 'return_date': fields.Date.today(),
                         'return_notes': 'Actual handover recorded'})
        before = component.read(['name', 'width', 'suggested_length', 'length_received',
                                 'length_used', 'returned_length', 'leftover_returned', 'return_notes'])[0]
        popup = Form(component, view=self.env.ref('nx_tailoring_management.view_tailoring_order_line_fabric_form'))
        popup.save()
        self.assertEqual(component.read(list(before.keys()))[0], before)

    def test_39_popup_profiles_search_by_component_name(self):
        garment = self.env.ref('nx_tailoring_management.garment_waistcoat')
        result = self.Requirement.with_user(self.user_staff).name_search(
            'Outer Fabric', domain=[('garment_type_id', '=', garment.id)])
        self.assertTrue(result)
        self.assertTrue(all('Outer Fabric' in name for _, name in result))

    def test_40_popup_garment_change_clears_incompatible_component(self):
        order = self._fabric_ui_order()
        waistcoat_line = order.order_line_ids[0]
        shirt = self.env.ref('nx_tailoring_management.garment_shirt')
        shirt_line = self.OrderLine.create({'order_id': order.id, 'garment_type_id': shirt.id,
                                           'quantity': 1, 'price_unit': 0})
        order.selected_order_line_id = shirt_line
        view = self.env.ref('nx_tailoring_management.view_tailoring_order_line_fabric_form')
        popup = Form(self.FabricComponent.with_context(order.action_add_fabric()['context']), view=view)
        popup.color_id = self.FabricColor.search([], limit=1)
        popup.order_line_id = waistcoat_line
        self.assertEqual(popup.suggested_length, 0)
        requirement = waistcoat_line.garment_type_id.fabric_requirement_ids.filtered('active')[0]
        component = popup.save()
        component.write({'name': requirement.component_name})
        self.assertEqual(component.name, requirement.component_name)

    def test_41_popup_component_search_is_garment_specific(self):
        garment = self.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents')
        profiles = garment.fabric_requirement_ids.filtered('active')
        self.assertTrue(profiles)
        result = self.Requirement.with_user(self.user_staff).name_search(
            '', domain=[('garment_type_id', '=', garment.id)], limit=100)
        self.assertEqual({item[0] for item in result}, set(profiles.ids))

    def test_42_popup_garment_change_preserves_received_values(self):
        order = self._fabric_ui_order()
        line = order.order_line_ids[0]
        shirt = self.env.ref('nx_tailoring_management.garment_shirt')
        requirement = shirt.fabric_requirement_ids.filtered('active')[0]
        component = self.FabricComponent.new({
            'order_line_id': line.id,
            'name': requirement.component_name, 'suggested_length': 2.75,
            'length_received': 1.25, 'width': 47,
        })
        component._onchange_popup_garment()
        self.assertEqual(component.length_received, 1.25)
        self.assertEqual(component.suggested_length, 2.75)
        self.assertEqual(component.width, 47)

    def test_43_custom_palette_colors_reuse_records_and_keep_permissions(self):
        palette = self.FabricColor.with_user(self.user_staff)
        first = palette.get_or_create_palette_color('  Counter custom blue  ', '#4169e2')
        again = palette.get_or_create_palette_color('counter custom blue', '#4169E2')
        alias = palette.get_or_create_palette_color('Another blue label', '#4169E2')
        self.assertEqual(first['id'], again['id'])
        self.assertEqual(first['id'], alias['id'])
        self.assertEqual(first['color_code'], '#4169E2')
        with self.assertRaises(ValidationError):
            palette.get_or_create_palette_color('Counter custom blue', '#112233')
        with self.assertRaises(ValidationError):
            palette.get_or_create_palette_color('Invalid HEX', 'red; color: red')
        with self.assertRaises(AccessError):
            palette.browse(first['id']).write({'name': 'Unauthorized rename'})
        color = self.FabricColor.browse(first['id'])
        color.active = False
        with self.assertRaises(ValidationError):
            palette.get_or_create_palette_color('Archived blue', '#4169E2')

    def test_44_component_suggestions_preserve_received_units(self):
        line = self._fabric_ui_order().order_line_ids[0]
        line.quantity = 2
        requirement = line.garment_type_id.fabric_requirement_ids.filtered('active')[0]
        preset = self.WidthPreset.search([('width', '=', 44), ('unit', '=', 'inch')], limit=1)
        fabric_type = self.FabricType.search([], limit=1)
        requirement.write({'suggested_length': 1.75, 'length_unit': 'meter',
                           'width_preset_id': preset.id,
                           'compatible_fabric_type_ids': [Command.set(fabric_type.ids)]})
        component = self.FabricComponent.new({'order_line_id': line.id,
                                              'name': requirement.component_name,
                                              'length_received': 3, 'length_unit': 'yard'})
        component._onchange_popup_garment()
        self.assertEqual(component.length_received, 3)
        self.assertEqual(component.length_unit, 'yard')
        self.assertEqual(component.suggested_length, round(3.5 / 0.9144, 2))
        self.assertEqual(component.width, 44)
        self.assertEqual(component.fabric_type_id, fabric_type)
        component.width = 47
        component._onchange_popup_garment()
        self.assertEqual(component.width, 47)

    def test_45_custom_source_saves_and_requires_a_name(self):
        order = self._fabric_ui_order()
        order.selected_order_line_id = order.order_line_ids[0]
        view = self.env.ref('nx_tailoring_management.view_tailoring_order_line_fabric_form')
        color = self.FabricColor.search([], limit=1)
        popup = Form(self.FabricComponent.with_context(order.action_add_fabric()['context']), view=view)
        popup.color_id = color
        popup.fabric_source = 'custom'
        with self.assertRaises(AssertionError):
            popup.save()
        popup.custom_source_name = 'Customer family supplier'
        popup.custom_color = 'Charcoal Shade'
        record = popup.save()
        with Form(record, view=view) as reopened:
            self.assertEqual(reopened.fabric_source, 'custom')
            self.assertEqual(reopened.custom_source_name, 'Customer family supplier')
            reopened.custom_color = 'Deep Navy'
        record.width = 47
        self.assertEqual(record.fabric_source, 'custom')
        self.assertEqual(record.custom_source_name, 'Customer family supplier')
        with self.assertRaises(ValidationError):
            self.FabricComponent.new({'fabric_source': 'custom', 'custom_source_name': '  '})._check_custom_source_name()

    def test_46_legacy_sources_survive_popup_editing(self):
        record = self._fabric_ui_order().fabric_line_ids[0]
        view = self.env.ref('nx_tailoring_management.view_tailoring_order_line_fabric_form')
        for source in ['customer', 'shop', 'store', 'purchased']:
            record.fabric_source = source
            with Form(record, view=view) as popup:
                popup.custom_color = 'Teal Shade'
            self.assertEqual(record.fabric_source, source)

    def test_48_automatic_defaults_do_not_guess_between_multiple_materials(self):
        line = self._fabric_ui_order().order_line_ids[0]
        self.assertFalse(self.FabricComponent._garment_fabric_defaults(line))
        profiles = line.garment_type_id.fabric_requirement_ids.filtered('active')
        profiles[0].active = False
        defaults = self.FabricComponent._garment_fabric_defaults(line)
        self.assertEqual(defaults['name'], profiles[1].component_name)
        self.assertEqual(defaults['suggested_length'], profiles[1]._suggested_length_for_line(line))
        line.garment_type_id = self.GarmentType.create({'name': 'No fabric requirements configured', 'gender': 'both'})
        self.assertFalse(self.FabricComponent._garment_fabric_defaults(line))

    def test_47_fabric_image_defaults_preserve_user_choices(self):
        import base64
        from io import BytesIO
        from PIL import Image

        buffer = BytesIO()
        Image.new('RGB', (48, 48), '#773388').save(buffer, format='PNG')
        product = self.env['product.product'].create({
            'name': 'Fabric with configured reference',
            'image_1920': base64.b64encode(buffer.getvalue()),
        })
        color = self.FabricColor.search([], limit=1)
        piece = self.FabricComponent.new({'product_id': product.id, 'color_id': color.id,
                                          'fabric_source': 'custom', 'custom_source_name': 'Family supplier'})
        piece._onchange_product_id()
        self.assertEqual(piece.photo, product.image_1920)
        buffer = BytesIO()
        Image.new('RGB', (48, 48), '#227744').save(buffer, format='PNG')
        uploaded = base64.b64encode(buffer.getvalue())
        piece.photo = uploaded
        piece._onchange_product_id()
        self.assertEqual(piece.photo, uploaded)
        self.assertEqual(piece.color_id, color)
        self.assertEqual(piece.fabric_source, 'custom')
        self.assertEqual(piece.custom_source_name, 'Family supplier')

    def test_49_fabric_notes_field_removed_completely(self):
        """Test 49: Fabric Notes field is completely removed from models."""
        self.assertNotIn('notes', self.env['tailoring.order.line.fabric']._fields)
        self.assertNotIn('active_notes', self.env['tailoring.order']._fields)

    def test_50_fabric_type_optional_on_save(self):
        """Test 50: Users can save fabric details without selecting a Fabric Type."""
        order = self._fabric_ui_order()
        line = order.order_line_ids[0]
        color = self.FabricColor.search([], limit=1)
        fabric = self.FabricComponent.create({
            'order_line_id': line.id,
            'name': 'Optional Type Fabric',
            'fabric_type_id': False,
            'color_id': color.id,
            'fabric_source': 'customer',
            'suggested_length': 3.5,
            'length_received': 3.5,
            'status': 'received',
        })
        self.assertTrue(fabric.id)
        self.assertFalse(fabric.fabric_type_id)

    def test_51_multi_garment_all_fabrics_appear_in_registered_fabrics(self):
        """Test 51: Multi-garment order loads all fabric components into registered_fabric_ids."""
        kameez = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Gents)')], limit=1)
        waistcoat = self.GarmentType.search([('name', 'ilike', 'Waistcoat')], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name,
            'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({'garment_type_id': kameez.id, 'price_unit': 1200.0}),
                Command.create({'garment_type_id': waistcoat.id, 'price_unit': 1500.0}),
            ],
        })
        # All fabric components across both garment lines must be in registered_fabric_ids
        self.assertEqual(len(order.order_line_ids), 2)
        total_fabrics = len(order.order_line_ids[0].fabric_line_ids) + len(order.order_line_ids[1].fabric_line_ids)
        self.assertGreaterEqual(total_fabrics, 2)
        self.assertEqual(len(order.registered_fabric_ids), total_fabrics)
        for fabric in order.order_line_ids[0].fabric_line_ids | order.order_line_ids[1].fabric_line_ids:
            self.assertIn(fabric, order.registered_fabric_ids)

    def test_52_repeat_order_copies_historical_fabric_details(self):
        """Test 52: Repeat order copies historical fabric details with status reset to pending."""
        kameez = self.GarmentType.search([('name', 'ilike', 'Shalwar Kameez (Gents)')], limit=1)
        color = self.FabricColor.search([], limit=1)
        order = self.Order.create({
            'partner_id': self.partner.id,
            'customer_name': self.partner.name,
            'customer_phone': self.partner.phone or fixture_phone(self.partner.name),
            'gender': 'gents',
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({'garment_type_id': kameez.id, 'price_unit': 1200.0}),
            ],
        })
        line = order.order_line_ids[0]
        comp = line.fabric_line_ids[0]
        comp.write({
            'color_id': color.id,
            'custom_pattern': 'Herringbone',
            'length_received': 4.0,
            'status': 'received',
            'cutting_status': 'completed',
            'cutting_confirmed': True,
        })
        for m in line.measurement_line_ids:
            m.value = 38.0
        confirm_cutting(order)
        order.with_context(skip_stitching_validation=True, skip_delivery_payment_validation=True).action_start_stitching()
        order.with_context(skip_stitching_validation=True, skip_delivery_payment_validation=True).action_mark_done()
        order.with_context(skip_stitching_validation=True, skip_delivery_payment_validation=True).action_mark_delivered()
        action = order.action_repeat_order()
        repeat_order = self.Order.browse(action['res_id'])
        repeat_line = repeat_order.order_line_ids[0]
        self.assertEqual(len(repeat_line.fabric_line_ids), 1)
        repeat_comp = repeat_line.fabric_line_ids[0]
        self.assertEqual(repeat_comp.color_id, color)
        self.assertEqual(repeat_comp.custom_pattern, 'Herringbone')
        self.assertEqual(repeat_comp.status, 'pending')
        self.assertEqual(repeat_comp.length_received, 0.0)
        self.assertFalse(repeat_comp.cutting_confirmed)
        self.assertIn(repeat_comp, repeat_order.registered_fabric_ids)


    def test_component_selector_removed_from_registry_schema_and_form(self):
        from lxml import etree
        obsolete = 'requirement_id'
        self.assertNotIn(obsolete, self.FabricComponent._fields)
        self.assertNotIn('requirement_notes', self.FabricComponent._fields)
        self.assertNotIn('compatible_fabric_type_ids', self.FabricComponent._fields)
        self.assertFalse(self.env['ir.model.fields'].search([
            ('model', '=', self.FabricComponent._name), ('name', '=', obsolete),
        ]))
        self.env.cr.execute('''SELECT 1 FROM information_schema.columns
                              WHERE table_schema = current_schema()
                                AND table_name = %s AND column_name = %s''',
                            (self.FabricComponent._table, obsolete))
        self.assertFalse(self.env.cr.fetchone())
        arch = etree.fromstring(self.FabricComponent.get_view(
            view_id=self.env.ref('nx_tailoring_management.view_tailoring_order_line_fabric_form').id,
            view_type='form')['arch'])
        self.assertFalse(arch.xpath(".//field[@name=$name]", name=obsolete))
        selection = arch.xpath(".//section[.//h3[text()='Fabric Selection']]")[0]
        rows = selection.xpath("./div[contains(@class, 'nx-popup-card-body')]/div")
        # The conditional Custom Source Name and legacy product display stay
        # available without adding another always-visible selection field.
        self.assertEqual([row.xpath('./label/@for')[0] for row in rows if not row.get('invisible')],
                         ['order_line_id', 'brand_id', 'fabric_type_id', 'fabric_source'])

    def test_save_and_repeat_without_selector_preserves_fabric_data(self):
        order = self._fabric_ui_order()
        order.selected_order_line_id = order.order_line_ids[0]
        line = order.selected_order_line_id
        color = self.FabricColor.search([], limit=1)
        fabric_type = self.FabricType.search([], limit=1)
        brand = self.env['tailoring.fabric.brand'].create({'name': 'Selector removal test brand'})
        fabric = self.FabricComponent.with_context(order.action_add_fabric()['context']).create({
            'order_line_id': line.id, 'brand_id': brand.id,
            'fabric_type_id': fabric_type.id, 'color_id': color.id, 'fabric_source': 'customer',
        })
        self.env.flush_all()
        self.env.invalidate_all()
        reopened = self.FabricComponent.browse(fabric.id)
        self.assertEqual((reopened.brand_id, reopened.fabric_type_id, reopened.color_id, reopened.fabric_source),
                         (brand, fabric_type, color, 'customer'))
        # Keep the real repeat-order path and its saved fabric fields covered.
        order.order_line_ids.measurement_line_ids.value = 40
        order.order_line_ids.tailor_id = self.env['tailoring.tailor'].search([('active', '=', True)], limit=1)
        order.fabric_line_ids.write({'color_id': color.id, 'cutter_id': self.cutter.id, 'length_received': 5})
        order.fabric_line_ids.action_confirm_cutting_completed()
        order.action_start_stitching()
        order.action_mark_done()
        order.with_context(skip_delivery_payment_validation=True).action_mark_delivered()
        action = order.action_repeat_order()
        repeat = self.Order.browse(action['res_id'])
        copied = repeat.fabric_line_ids.filtered(lambda row: row.brand_id == brand)
        self.assertTrue(copied)
        self.assertEqual(copied.fabric_type_id, fabric_type)
        self.assertEqual(copied.fabric_source, 'customer')
