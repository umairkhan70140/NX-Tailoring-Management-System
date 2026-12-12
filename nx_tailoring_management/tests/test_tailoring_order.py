from .workflow_fixture import confirm_cutting
from .phone_fixture import fixture_phone
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, UserError
from odoo import Command, fields


class TestTailoringOrder(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        cls.GarmentType = cls.env['tailoring.garment.type']
        cls.Tailor = cls.env['tailoring.tailor']
        cls.Order = cls.env['tailoring.order']
        cls.Product = cls.env['product.product']

        # A genuinely fresh database has no configured chart/sales journal.
        # Provision only this fixture's accounting prerequisites; never suppress
        # automatic invoice creation to make order tests pass.
        income = cls.env['account.account'].create({
            'name': 'Order test income', 'code': 'NXTO700', 'account_type': 'income',
        })
        receivable = cls.env['account.account'].create({
            'name': 'Order test receivable', 'code': 'NXTO110',
            'account_type': 'asset_receivable', 'reconcile': True,
        })
        cls.sales = cls.env['account.journal'].create({
            'name': 'Order test sales', 'code': 'NXTO', 'type': 'sale',
            'default_account_id': income.id,
        })
        cls.env['ir.default'].set('res.partner', 'property_account_receivable_id', receivable.id,
                                  company_id=cls.env.company.id)
        cls.Order = cls.Order.with_context(default_journal_id=cls.sales.id)

        # Create service product for stitching
        cls.stitching_product = cls.Product.create({
            'name': 'Shalwar Kameez Stitching',
            'type': 'service',
            'list_price': 2500.0,
            'property_account_income_id': income.id,
        })

        # Create garment type
        cls.garment_type = cls.GarmentType.create({
            'name': 'Shalwar Kameez',
            'gender': 'gents',
            'product_id': cls.stitching_product.id,
        })

        # Load default measurements
        cls.garment_type.action_load_default_measurements()

        # Create tailor
        cls.tailor = cls.Tailor.create({
            'name': 'Master Rashid',
            'phone': '0300-1112233',
            'specialization': 'gents',
        })

    def test_01_create_tailoring_order(self):
        """Test creating a tailoring order with sequence, partner, and order_line_count."""
        order = self.Order.create({
            'customer_name': 'Ali Hassan',
            'customer_phone': '0321-9876543',
            'gender': 'gents',
            'garment_type_id': self.garment_type.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.garment_type.id,
                    'tailor_id': self.tailor.id,
                    'quantity': 2,
                    'price_unit': 2500.0,
                })
            ]
        })

        self.assertTrue(order.name.startswith('TAIL/'))
        self.assertEqual(order.partner_id.name, 'Ali Hassan')
        self.assertEqual(order.amount_total, 5000.0)
        self.assertEqual(order.remaining_balance, 5000.0)
        self.assertEqual(order.state, 'pending')
        self.assertEqual(order.order_line_count, 1)

    def test_02_advance_payment_validation(self):
        """Test advance payment constraint and balance calculation."""
        order = self.Order.create({
            'customer_name': 'Zain Malik',
            'customer_phone': '0333-5556677',
            'gender': 'gents',
            'garment_type_id': self.garment_type.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.garment_type.id,
                    'quantity': 1,
                    'price_unit': 3000.0,
                })
            ],
            'advance_payment': 1000.0,
        })

        self.assertEqual(order.remaining_balance, 2000.0)

        # Advance payment cannot exceed order total
        with self.assertRaises(ValidationError):
            order.write({'advance_payment': 4000.0})

        # Advance payment cannot be negative
        with self.assertRaises(ValidationError):
            order.write({'advance_payment': -100.0})

        # Fully paid
        order.write({'advance_payment': 3000.0})
        self.assertEqual(order.remaining_balance, 0.0)

    def test_03_order_workflow_transitions(self):
        """Test state transitions across the 4 stages: pending -> stitching -> done -> delivered."""
        order = self.Order.create({
            'customer_name': 'Usman Tariq', 'customer_phone': fixture_phone('Usman Tariq'),
            'gender': 'gents',
            'garment_type_id': self.garment_type.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.garment_type.id,
                    'quantity': 1,
                    'price_unit': 2000.0,
                })
            ]
        })

        self.assertEqual(order.state, 'pending')

        # Empty measurements must block stitching
        with self.assertRaises(UserError):
            order.action_start_stitching()

        order.order_line_ids.measurement_line_ids.value = 40.0
        # Fabric is optional once measurements and other order requirements are met.
        with self.assertRaisesRegex(UserError, 'Cutting'):
            order._validate_stitching_readiness()
        self.assertEqual(order.state, 'pending')

        fab = self.env['tailoring.order.line.fabric'].create({
            'order_line_id': order.order_line_ids[0].id,
            'name': 'Suit Fabric',
            'fabric_source': 'customer',
            'custom_color': 'White',
            'registration_origin': 'popup',
        })
        # Cutting pending must also block stitching
        with self.assertRaises(UserError):
            order.action_start_stitching()

        cutter = self.env['tailoring.cutter'].create({'name': 'Test Cutter', 'code': 'TC01'})
        fab.cutter_id = cutter
        confirm_cutting(order)
        order.action_start_stitching()
        self.assertEqual(order.state, 'stitching')

        order.action_mark_done()
        self.assertEqual(order.state, 'done')

        order.with_context(skip_delivery_payment_validation=True).action_mark_delivered()
        self.assertEqual(order.state, 'delivered')

        # Invalid transition: cannot start stitching once delivered
        with self.assertRaises(UserError):
            order.action_start_stitching()

    def test_04_customer_measurements_copy(self):
        """Test copying measurements from past orders."""
        order1 = self.Order.create({
            'customer_name': 'Hamza Ahmed',
            'customer_phone': '0345-1234567',
            'gender': 'gents',
            'garment_type_id': self.garment_type.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.garment_type.id,
                    'quantity': 1,
                    'price_unit': 2500.0,
                })
            ]
        })

        line1 = order1.order_line_ids[0]
        # Populate template measurements on line1 and set a value
        line1.action_load_measurements()
        kameez1 = line1.measurement_line_ids.filtered(
            lambda m: m.measurement_type_id.name == 'Kameez Length'
        )
        self.assertTrue(kameez1)
        kameez1.write({'value': 42.5})

        # Create second order for the same customer
        order2 = self.Order.create({
            'customer_name': 'Hamza Ahmed',
            'customer_phone': '0345-1234567',
            'gender': 'gents',
            'garment_type_id': self.garment_type.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.garment_type.id,
                    'quantity': 1,
                    'price_unit': 2500.0,
                })
            ]
        })

        line2 = order2.order_line_ids[0]
        # Load previous measurements
        line2.action_load_measurements()

        kameez_length = line2.measurement_line_ids.filtered(
            lambda m: m.measurement_type_id.name == 'Kameez Length'
        )
        self.assertTrue(kameez_length)
        self.assertEqual(kameez_length[0].value, 42.5)

    def test_05_reports_rendering(self):
        """Test that all three thermal reports render cleanly without QWeb or formatting errors."""
        order = self.Order.create({
            'customer_name': 'Bilal Farooq',
            'customer_phone': '0300-9988776',
            'gender': 'gents',
            'garment_type_id': self.garment_type.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.garment_type.id,
                    'tailor_id': self.tailor.id,
                    'quantity': 1,
                    'price_unit': 2500.0,
                    'notes': 'Double stitch on shoulders',
                })
            ],
            'advance_payment': 1000.0,
        })

        Report = self.env['ir.actions.report']

        # 1. Counter receipt
        pdf_counter, _ = Report._render_qweb_pdf(
            'nx_tailoring_management.action_report_tailoring_counter', [order.id]
        )
        self.assertTrue(len(pdf_counter) > 0)

        # 2. Customer receipt
        pdf_customer, _ = Report._render_qweb_pdf(
            'nx_tailoring_management.action_report_tailoring_customer', [order.id]
        )
        self.assertTrue(len(pdf_customer) > 0)

        # 3. Tailor work copy
        pdf_tailor, _ = Report._render_qweb_pdf(
            'nx_tailoring_management.action_report_tailoring_tailor', [order.order_line_ids[0].id]
        )
        self.assertTrue(len(pdf_tailor) > 0)

    def test_06_kanban_fields_and_stage_skipping_prevention(self):
        """Test Kanban computed fields and strict stage progression rules (no stage skipping)."""
        order = self.Order.create({
            'customer_name': 'Kamran Akmal', 'customer_phone': fixture_phone('Kamran Akmal'),
            'gender': 'gents',
            'garment_type_id': self.garment_type.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.garment_type.id,
                    'tailor_id': self.tailor.id,
                    'quantity': 3,
                    'price_unit': 1500.0,
                })
            ]
        })

        # Verify Kanban card fields exist and compute correctly
        self.assertEqual(order.quantity, 3)
        self.assertEqual(order.tailor_id, self.tailor)
        self.assertEqual(order.tailor_name, self.tailor.name)
        self.assertFalse(order.is_overdue)

        # 1. Attempt to skip from Pending -> Done (must fail)
        with self.assertRaises(UserError):
            order.write({'state': 'done'})

        # 2. Attempt to skip from Pending -> Delivered (must fail)
        with self.assertRaises(UserError):
            order.write({'state': 'delivered'})

        # 3. Valid drag: Pending -> Stitching (must succeed)
        confirm_cutting(order)
        order.with_context(skip_stitching_validation=True).write({'state': 'stitching'})
        self.assertEqual(order.state, 'stitching')

        # 4. Attempt to skip from Stitching -> Delivered (must fail)
        with self.assertRaises(UserError):
            order.write({'state': 'delivered'})

        # 5. Attempt backward move Stitching -> Pending (must fail)
        with self.assertRaises(UserError):
            order.write({'state': 'pending'})

        # 6. Valid drag: Stitching -> Done (must succeed)
        order.write({'state': 'done'})
        self.assertEqual(order.state, 'done')

        # 7. Attempt backward move Done -> Stitching or Pending (must fail)
        with self.assertRaises(UserError):
            order.write({'state': 'stitching'})
        with self.assertRaises(UserError):
            order.write({'state': 'pending'})

        # 8. Valid drag: Done -> Delivered (must succeed)
        order.with_context(skip_delivery_payment_validation=True).write({'state': 'delivered'})
        self.assertEqual(order.state, 'delivered')

        # 9. Order delivered cannot move to any other state
        with self.assertRaises(UserError):
            order.write({'state': 'done'})
        with self.assertRaises(UserError):
            order.write({'state': 'pending'})

    def test_07_auto_fetch_garment_type_and_price(self):
        """Test auto-fetching garment type and price into order lines and subtotal calculation."""
        # 1. Test default_get with view context (simulating Add a line)
        LineModel = self.env['tailoring.order.line'].with_context(
            default_garment_type_id=self.garment_type.id,
            default_price_unit=5000.0,
        )
        defaults = LineModel.default_get([
            'garment_type_id', 'price_unit', 'quantity', 'measurement_line_ids'
        ])
        self.assertEqual(defaults.get('garment_type_id'), self.garment_type.id)
        self.assertEqual(defaults.get('price_unit'), 5000.0)
        self.assertEqual(defaults.get('quantity', 1), 1)
        self.assertTrue(len(defaults.get('measurement_line_ids', [])) > 0)

        # 2. Test order creation with auto-populated line values and subtotal
        order = self.Order.create({
            'customer_name': 'Tariq Mehmood',
            'customer_phone': '0300-7766554',
            'gender': 'gents',
            'garment_type_id': self.garment_type.id,
            'price': 5000.0,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'tailor_id': self.tailor.id,
                    'quantity': 2,
                    # price_unit and garment_type_id intentionally omitted to test auto-population fallback
                })
            ]
        })

        line1 = order.order_line_ids[0]
        self.assertEqual(line1.garment_type_id, self.garment_type)
        self.assertEqual(line1.price_unit, 2200.0)
        self.assertEqual(line1.quantity, 2)
        self.assertEqual(line1.price_subtotal, 4400.0)
        self.assertEqual(order.amount_total, 4400.0)
        self.assertEqual(line1.tailor_id, self.tailor)
        self.assertTrue(len(line1.measurement_line_ids) > 0)

        # 3. Add a second line with custom price and different tailor; ensure line 1 is not modified
        tailor2 = self.Tailor.create({
            'name': 'Master Babar',
            'phone': '0300-9998881',
            'specialization': 'gents',
        })

        order.write({
            'order_line_ids': [
                Command.create({
                    'tailor_id': tailor2.id,
                    'quantity': 1,
                    'price_unit': 3500.0,
                })
            ]
        })

        self.assertEqual(len(order.order_line_ids), 2)
        # Line 1 remains intact
        self.assertEqual(line1.tailor_id, self.tailor)
        self.assertEqual(line1.quantity, 2)
        self.assertEqual(line1.price_unit, 2200.0)
        self.assertEqual(line1.price_subtotal, 4400.0)

        # Line 2 has its own tailor and subtotal
        line2 = order.order_line_ids - line1
        self.assertEqual(line2.tailor_id, tailor2)
        self.assertEqual(line2.price_unit, 3500.0)
        self.assertEqual(line2.price_subtotal, 3500.0)
        self.assertEqual(order.amount_total, 7900.0)

        # Legacy values remain writable for compatibility, without quick-edit
        # onchange handlers modifying independently entered garment lines.
        order.price = 6000.0
        self.assertTrue(self.Order._fields['price'].readonly)
        self.assertTrue(self.Order._fields['garment_type_id'].readonly)
        self.assertEqual(line1.price_unit, 2200.0)
        self.assertEqual(line2.price_unit, 3500.0)

    def test_create_from_garment_lines_without_quick_setup(self):
        order = self.Order.create({
            'customer_name': 'Line-based garment entry', 'customer_phone': fixture_phone('Line-based garment entry'),
            'gender': 'gents',
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': self.garment_type.id,
                'quantity': 2,
                'price_unit': 1250,
            }), Command.create({
                'garment_type_id': self.garment_type.id,
                'quantity': 1,
                'price_unit': 750,
            })],
        })
        self.assertEqual(order.garment_type_id, self.garment_type)
        self.assertEqual(order.amount_total, 3250)
        self.assertEqual(order.order_line_ids.mapped('price_unit'), [1250, 750])
        self.assertTrue(order.invoice_id)
        self.assertEqual(sum(order.invoice_id.invoice_line_ids.mapped('price_subtotal')), 3250)

    def test_08_browser_print_actions(self):
        """Test that all four receipt buttons return client print actions without downloading files."""
        order = self.Order.create({
            'customer_name': 'Rashid Mahmood',
            'customer_phone': '0300-1122334',
            'gender': 'gents',
            'garment_type_id': self.garment_type.id,
            'price': 2500.0,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.garment_type.id,
                    'tailor_id': self.tailor.id,
                    'quantity': 1,
                    'price_unit': 2500.0,
                })
            ]
        })

        # Populate measurements on line
        line = order.order_line_ids[0]
        line.action_load_measurements()

        # 1. Print Counter Copy
        act_counter = order.action_print_counter_receipt()
        self.assertEqual(act_counter.get('type'), 'ir.actions.client')
        self.assertEqual(act_counter.get('tag'), 'tailoring_print_receipt')
        self.assertEqual(act_counter.get('params', {}).get('url'), f'/tailoring/print/counter/{order.id}')

        # 2. Print Customer Copy
        act_customer = order.action_print_customer_receipt()
        self.assertEqual(act_customer.get('type'), 'ir.actions.client')
        self.assertEqual(act_customer.get('tag'), 'tailoring_print_receipt')
        self.assertEqual(act_customer.get('params', {}).get('url'), f'/tailoring/print/customer/{order.id}')

        # 3. Print Tailor Copy
        act_tailor = order.action_print_tailor_receipt()
        self.assertEqual(act_tailor.get('type'), 'ir.actions.client')
        self.assertEqual(act_tailor.get('tag'), 'tailoring_print_receipt')
        self.assertEqual(act_tailor.get('params', {}).get('url'), f'/tailoring/print/tailor/{order.id}')

        # 4. Print All 3
        act_all = order.action_print_all_receipts()
        self.assertEqual(act_all.get('type'), 'ir.actions.client')
        self.assertEqual(act_all.get('tag'), 'tailoring_print_receipt')
        self.assertEqual(act_all.get('params', {}).get('url'), f'/tailoring/print/all/{order.id}')

    def test_09_invoice_sequential_numbering(self):
        """Verify invoices remain unnumbered in draft, and receive journal-specific sequential numbering upon posting."""
        order = self.Order.create({
            'customer_name': 'Seq Test Customer', 'customer_phone': fixture_phone('Seq Test Customer'),
            'gender': 'gents',
            'garment_type_id': self.garment_type.id,
            'order_date': fields.Date.today(),
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.garment_type.id,
                    'quantity': 1,
                    'price_unit': 2000.0,
                })
            ]
        })
        invoice = order.invoice_id
        self.assertTrue(invoice, "Invoice should be automatically created for order")
        self.assertEqual(invoice.state, 'draft')
        self.assertIn(invoice.name, (False, '/', ''))

        # Odoo uses the configured sales journal code, not a universal INV prefix.
        invoice.action_post()
        self.assertEqual(invoice.state, 'posted')
        self.assertEqual(invoice.journal_id, self.sales)
        self.assertTrue(invoice.name and invoice.name.startswith(self.sales.code + '/'),
                        f"Posted invoice must use its sales journal sequence, got {invoice.name}")
        self.assertTrue(invoice.sequence_number >= 1, f"Sequence number should be positive, got {invoice.sequence_number}")


