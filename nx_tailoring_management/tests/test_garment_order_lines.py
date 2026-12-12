from .phone_fixture import fixture_phone
from odoo import Command, fields
from odoo.exceptions import ValidationError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase
from odoo.tools.safe_eval import safe_eval
from pathlib import Path
from types import SimpleNamespace
import xml.etree.ElementTree as ET


@tagged('post_install', '-at_install', 'garment_order_lines')
class TestGarmentOrderLines(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.GarmentType = cls.env['tailoring.garment.type']
        cls.Tailor = cls.env['tailoring.tailor']
        cls.Order = cls.env['tailoring.order']
        cls.Product = cls.env['product.product']

        # Ensure standard test master data
        cls.gents_garment = cls.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents')
        cls.ladies_garment = cls.env.ref('nx_tailoring_management.garment_shalwar_kameez_ladies')
        cls.coat_garment = cls.env.ref('nx_tailoring_management.garment_coat')

        # Create a Both garment type
        cls.both_garment = cls.GarmentType.create({
            'name': 'Test Unisex Scarf',
            'gender': 'both',
        })

        # Create a test tailor
        cls.tailor = cls.Tailor.create({
            'name': 'Master Usman',
            'phone': '0300-9988776',
            'specialization': 'both',
        })

    def _get_allowed_garments(self, order):
        """Helper evaluating the exact domain applied to order_line_ids.garment_type_id."""
        tree = ET.parse(Path(__file__).resolve().parents[1] / 'views/tailoring_order_views.xml')
        field = tree.find(".//field[@name='order_line_ids']/list/field[@name='garment_type_id']")
        domain = safe_eval(field.get('domain'), {'parent': SimpleNamespace(
            gender=order.gender, auto_garment_filter=order.auto_garment_filter)})
        return self.GarmentType.search(domain)

    def test_09_configuration_create_rename_archive_and_both(self):
        garment = self.GarmentType.create({
            'name': 'Sherwani', 'gender': 'gents', 'active': True,
            'product_id': self.gents_garment.product_id.id,
        })
        orders = {gender: self.Order.new({'customer_name': 'Dropdown regression', 'customer_phone': fixture_phone('Dropdown regression'),
                  'gender': gender, 'auto_garment_filter': True}) for gender in ('gents', 'ladies', 'both')}
        self.assertIn(garment, self._get_allowed_garments(orders['gents']))
        self.assertIn(garment, self._get_allowed_garments(orders['both']))
        self.assertNotIn(garment, self._get_allowed_garments(orders['ladies']))
        record_id = garment.id
        garment.name = 'Wedding Sherwani'
        matches = self.GarmentType.name_search('Wedding Sherwani', domain=[('active', '=', True)])
        self.assertIn((record_id, 'Wedding Sherwani'), matches)
        garment.gender = 'both'
        for order in orders.values():
            self.assertIn(garment, self._get_allowed_garments(order))
        garment.active = False
        for order in orders.values():
            self.assertNotIn(garment, self._get_allowed_garments(order))
        self.assertEqual(garment.id, record_id)

    def test_10_configuration_settings_and_archived_reference_preserved(self):
        measurement = self.gents_garment.measurement_type_ids[0]
        garment = self.GarmentType.create({
            'name': 'Custom Sherwani Profile', 'gender': 'gents',
            'product_id': self.gents_garment.product_id.id,
            'measurement_type_ids': [Command.set(measurement.ids)],
        })
        option = self.env['tailoring.style.option'].create({
            'name': 'Sherwani Detail', 'gender': 'gents',
            'garment_type_ids': [Command.set(garment.ids)],
            'choice_ids': [Command.create({'name': 'Traditional'})],
        })
        option.default_choice_id = option.choice_ids[0]
        requirement = self.env['tailoring.garment.fabric.requirement'].create({
            'garment_type_id': garment.id, 'component_name': 'Sherwani Outer', 'suggested_length': 3,
        })
        order = self.Order.create({'customer_name': 'Configuration link test', 'customer_phone': fixture_phone('Configuration link test'),
                                  'gender': 'gents', 'garment_type_id': garment.id,
                                  'delivery_date': fields.Date.today()})
        line = self.env['tailoring.order.line'].create({
            'order_id': order.id, 'garment_type_id': garment.id, 'price_unit': 0,
        })
        self.assertIn(measurement, line.measurement_line_ids.measurement_type_id)
        self.assertEqual(line.style_answer_ids.option_id, option)
        self.assertEqual(line.fabric_line_ids.name, requirement.component_name)
        self.assertEqual(line.product_id, garment.product_id)
        line.measurement_line_ids[0].value = 33.5
        before = (line.measurement_line_ids.ids, line.style_answer_ids.ids, line.fabric_line_ids.ids)
        line._initialize_configuration()
        line._onchange_garment_type_fabric()
        self.assertEqual((line.measurement_line_ids.ids, line.style_answer_ids.ids, line.fabric_line_ids.ids), before)
        garment.write({'name': 'Wedding Sherwani Profile', 'active': False})
        self.assertEqual(line.garment_type_id.id, garment.id)
        self.assertEqual(line.garment_type_id.name, 'Wedding Sherwani Profile')
        self.assertEqual(line.measurement_line_ids[0].value, 33.5)
        self.assertEqual(line.fabric_line_ids.name, requirement.component_name)

    def test_01_gents_order_garment_filtering(self):
        """Gents orders offer Gents and Both garments."""
        order = self.Order.create({
            'customer_name': 'Ahmad Khan', 'customer_phone': fixture_phone('Ahmad Khan'),
            'gender': 'gents',
            'garment_type_id': self.gents_garment.id,
            'delivery_date': fields.Date.today(),
            'auto_garment_filter': True,
        })
        allowed = self._get_allowed_garments(order)
        self.assertIn(self.gents_garment, allowed)
        self.assertIn(self.coat_garment, allowed)
        self.assertIn(self.both_garment, allowed)
        self.assertNotIn(self.ladies_garment, allowed)

    def test_02_ladies_order_garment_filtering(self):
        """Ladies orders offer Ladies and Both garments."""
        order = self.Order.create({
            'customer_name': 'Fatima Bibi', 'customer_phone': fixture_phone('Fatima Bibi'),
            'gender': 'ladies',
            'garment_type_id': self.ladies_garment.id,
            'delivery_date': fields.Date.today(),
            'auto_garment_filter': True,
        })
        allowed = self._get_allowed_garments(order)
        self.assertIn(self.ladies_garment, allowed)
        self.assertIn(self.both_garment, allowed)
        self.assertNotIn(self.gents_garment, allowed)
        self.assertNotIn(self.coat_garment, allowed)

    def test_03_both_department_filtering(self):
        """Test 3: Both department shows Gents, Ladies, and Both garments."""
        order = self.Order.create({
            'customer_name': 'Tariq & Co', 'customer_phone': fixture_phone('Tariq & Co'),
            'gender': 'both',
            'garment_type_id': self.both_garment.id,
            'delivery_date': fields.Date.today(),
            'auto_garment_filter': True,
        })
        allowed = self._get_allowed_garments(order)
        self.assertIn(self.gents_garment, allowed)
        self.assertIn(self.ladies_garment, allowed)
        self.assertIn(self.both_garment, allowed)

    def test_04_new_configuration_garment(self):
        """New active garments follow their configured department."""
        new_ladies_garment = self.GarmentType.create({
            'name': 'Custom Fancy Lehenga',
            'gender': 'ladies',
        })
        order = self.Order.create({
            'customer_name': 'Sara Noor', 'customer_phone': fixture_phone('Sara Noor'),
            'gender': 'ladies',
            'garment_type_id': self.ladies_garment.id,
            'delivery_date': fields.Date.today(),
        })
        allowed = self._get_allowed_garments(order)
        self.assertIn(new_ladies_garment, allowed)

        # It is excluded from Gents orders.
        order_gents = self.Order.create({
            'customer_name': 'Bilal Ali', 'customer_phone': fixture_phone('Bilal Ali'),
            'gender': 'gents',
            'garment_type_id': self.gents_garment.id,
            'delivery_date': fields.Date.today(),
        })
        self.assertNotIn(new_ladies_garment, self._get_allowed_garments(order_gents))

    def test_05_department_change_preserves_lines_and_warns(self):
        """Department changes preserve historical lines while updating available choices."""
        order = self.Order.create({
            'customer_name': 'Zubair Shah', 'customer_phone': fixture_phone('Zubair Shah'),
            'gender': 'gents',
            'garment_type_id': self.gents_garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.gents_garment.id,
                    'tailor_id': self.tailor.id,
                    'quantity': 1,
                    'price_unit': 2000.0,
                    'notes': 'Silk collar stitching',
                })
            ]
        })
        line = order.order_line_ids[0]
        self.assertEqual(line.garment_type_id, self.gents_garment)

        # Change department to ladies
        order.gender = 'ladies'
        # Line must not be deleted or modified
        self.assertEqual(len(order.order_line_ids), 1)
        self.assertEqual(order.order_line_ids[0].garment_type_id, self.gents_garment)
        self.assertEqual(order.order_line_ids[0].notes, 'Silk collar stitching')
        # Warning is computed
        self.assertTrue(order.department_warning)
        self.assertIn(self.gents_garment.name, order.department_warning)

        # Both departments remain available for new lines.
        allowed_after = self._get_allowed_garments(order)
        self.assertIn(self.ladies_garment, allowed_after)
        self.assertNotIn(self.coat_garment, allowed_after)

    def test_06_price_and_subtotal_calculation(self):
        """Test 6: Enter quantity 2 and stitching price 1,200. Subtotal is 2,400."""
        order = self.Order.create({
            'customer_name': 'Hamza Rafiq', 'customer_phone': fixture_phone('Hamza Rafiq'),
            'gender': 'gents',
            'garment_type_id': self.gents_garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.gents_garment.id,
                    'quantity': 2,
                    'price_unit': 1200.0,
                })
            ]
        })
        line = order.order_line_ids[0]
        self.assertEqual(line.price_subtotal, 2400.0)
        self.assertEqual(order.amount_total, 2400.0)

        # Update quantity and verify recomputation
        line.quantity = 3
        self.assertEqual(line.price_subtotal, 3600.0)
        self.assertEqual(order.amount_total, 3600.0)

    def test_07_existing_orders_integrity(self):
        """Test 7: Verify garment lines, prices, tailors, and instructions remain unchanged."""
        order = self.Order.create({
            'customer_name': 'Kashif Mehmood',
            'customer_phone': '0300-1234567',
            'gender': 'gents',
            'garment_type_id': self.coat_garment.id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.coat_garment.id,
                    'tailor_id': self.tailor.id,
                    'quantity': 1,
                    'price_unit': 5500.0,
                    'notes': 'Special Italian fabric, double vent',
                })
            ]
        })
        # Re-read from database
        read_order = self.Order.browse(order.id)
        line = read_order.order_line_ids[0]
        self.assertEqual(line.garment_type_id, self.coat_garment)
        self.assertEqual(line.tailor_id, self.tailor)
        self.assertEqual(line.quantity, 1)
        self.assertEqual(line.price_unit, 5500.0)
        self.assertEqual(line.price_subtotal, 5500.0)
        self.assertEqual(line.notes, 'Special Italian fabric, double vent')

    def test_08_auto_garment_filter_toggle(self):
        """Legacy toggle values cannot bypass department filtering."""
        order = self.Order.create({
            'customer_name': 'Zainab Qasim', 'customer_phone': fixture_phone('Zainab Qasim'),
            'gender': 'ladies',
            'garment_type_id': self.ladies_garment.id,
            'delivery_date': fields.Date.today(),
            'auto_garment_filter': False,
        })
        # The hidden legacy toggle does not bypass filtering.
        allowed = self._get_allowed_garments(order)
        self.assertNotIn(self.gents_garment, allowed)
        self.assertIn(self.ladies_garment, allowed)
        self.assertNotIn(self.coat_garment, allowed)

        # Existing True values use the same department rules.
        order.auto_garment_filter = True
        allowed_filtered = self._get_allowed_garments(order)
        self.assertIn(self.ladies_garment, allowed_filtered)
        self.assertNotIn(self.gents_garment, allowed_filtered)
        self.assertNotIn(self.coat_garment, allowed_filtered)

    def test_09_department_onchange_blocks_cross_switching_between_gents_and_ladies(self):
        """Selecting Gents with Gents garment cannot switch to Ladies (shows warning), but can switch to Both."""
        order = self.Order.create({
            'customer_name': 'Ali Khan', 'customer_phone': fixture_phone('Ali Khan'),
            'gender': 'gents',
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.gents_garment.id,
                    'quantity': 1,
                    'price_unit': 2000.0,
                })
            ]
        })

        # Try switching to Ladies in onchange
        order.gender = 'ladies'
        res = order._onchange_department_warning()
        self.assertTrue(res and 'warning' in res)
        self.assertEqual(order.gender, 'gents')
        self.assertIn('Cannot switch to Ladies', res['warning']['message'])

        # Switching to Both is allowed
        order.gender = 'both'
        res_both = order._onchange_department_warning()
        self.assertFalse(res_both)
        self.assertEqual(order.gender, 'both')

        # Now test with Ladies garment
        ladies_order = self.Order.create({
            'customer_name': 'Fatima Bibi', 'customer_phone': fixture_phone('Fatima Bibi'),
            'gender': 'ladies',
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.ladies_garment.id,
                    'quantity': 1,
                    'price_unit': 2500.0,
                })
            ]
        })

        # Try switching to Gents in onchange
        ladies_order.gender = 'gents'
        res_ladies = ladies_order._onchange_department_warning()
        self.assertTrue(res_ladies and 'warning' in res_ladies)
        self.assertEqual(ladies_order.gender, 'ladies')
        self.assertIn('Cannot switch to Gents', res_ladies['warning']['message'])

        # Switching to Both is allowed
        ladies_order.gender = 'both'
        res_ladies_both = ladies_order._onchange_department_warning()
        self.assertFalse(res_ladies_both)
        self.assertEqual(ladies_order.gender, 'both')

    def test_11_stitching_price_dropdown_and_subtotal(self):
        """Test stitching price defaults to PKR 2,200, handles presets, custom prices, and subtotal."""
        order = self.Order.create({
            'customer_name': 'Zafar Iqbal',
            'customer_phone': fixture_phone('Zafar Iqbal'),
            'gender': 'gents',
            'delivery_date': fields.Date.today(),
        })
        # 1. Default stitching price is 2200.0
        line1 = self.env['tailoring.order.line'].create({
            'order_id': order.id,
            'garment_type_id': self.gents_garment.id,
            'quantity': 1,
        })
        self.assertEqual(line1.price_unit, 2200.0)
        self.assertEqual(line1.price_subtotal, 2200.0)
        self.assertEqual(order.amount_total, 2200.0)

        # 2. Select predefined price PKR 1,400
        line1.price_unit = 1400.0
        self.assertEqual(line1.price_subtotal, 1400.0)
        self.assertEqual(order.amount_total, 1400.0)

        # 3. Select Custom Price PKR 2,000
        line1.write({'price_unit': 2000.0, 'is_custom_price': True})
        self.assertEqual(line1.price_unit, 2000.0)
        self.assertTrue(line1.is_custom_price)
        self.assertEqual(line1.price_subtotal, 2000.0)
        self.assertEqual(order.amount_total, 2000.0)

        # 4. Increase quantity to 3 -> subtotal is 6,000
        line1.quantity = 3
        self.assertEqual(line1.price_subtotal, 6000.0)
        self.assertEqual(order.amount_total, 6000.0)

        # 5. Add second garment line with quantity 2 and price 1,400 -> subtotal 2,800
        line2 = self.env['tailoring.order.line'].create({
            'order_id': order.id,
            'garment_type_id': self.gents_garment.id,
            'quantity': 2,
            'price_unit': 1400.0,
        })
        self.assertEqual(line2.price_subtotal, 2800.0)
        self.assertEqual(order.amount_total, 8800.0)

        # 6. Verify persistence after reloading
        order.invalidate_recordset()
        reloaded_order = self.Order.browse(order.id)
        self.assertEqual(reloaded_order.amount_total, 8800.0)
        lines = reloaded_order.order_line_ids
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0].price_unit, 2000.0)
        self.assertEqual(lines[0].price_subtotal, 6000.0)
        self.assertTrue(lines[0].is_custom_price)
        self.assertEqual(lines[1].price_unit, 1400.0)
        self.assertEqual(lines[1].price_subtotal, 2800.0)

    def test_12_default_tailor_configuration_and_assignment(self):
        """Test default tailor configuration, automatic assignment on lines, and manual override."""
        # Create two active tailors
        tailor_a = self.Tailor.create({
            'name': 'Master Rashid',
            'phone': '0300-1111222',
            'specialization': 'gents',
            'active': True,
        })
        tailor_b = self.Tailor.create({
            'name': 'Master Akram',
            'phone': '0300-3333444',
            'specialization': 'both',
            'active': True,
        })

        # Set tailor_a as default
        tailor_a.is_default = True
        self.assertEqual(self.Tailor._get_default_tailor(), tailor_a)

        # Setting tailor_b as default automatically unsets tailor_a
        tailor_b.is_default = True
        self.assertTrue(tailor_b.is_default)
        self.assertFalse(tailor_a.is_default)
        self.assertEqual(self.Tailor._get_default_tailor(), tailor_b)

        # Archiving tailor_b unsets default
        tailor_b.active = False
        self.assertFalse(tailor_b.is_default)
        self.assertFalse(self.Tailor._get_default_tailor())

        # Reset tailor_a as default
        tailor_a.is_default = True
        self.assertEqual(self.Tailor._get_default_tailor(), tailor_a)

        # Create an order and line: default tailor_a must be assigned automatically
        order = self.Order.create({
            'customer_name': 'Noman Tariq',
            'customer_phone': fixture_phone('Noman Tariq'),
            'gender': 'gents',
            'delivery_date': fields.Date.today(),
        })
        line1 = self.env['tailoring.order.line'].create({
            'order_id': order.id,
            'garment_type_id': self.gents_garment.id,
            'quantity': 1,
        })
        self.assertEqual(line1.tailor_id, tailor_a)

        # Add second line: automatically applies default tailor again
        line2 = self.env['tailoring.order.line'].create({
            'order_id': order.id,
            'garment_type_id': self.gents_garment.id,
            'quantity': 2,
        })
        self.assertEqual(line2.tailor_id, tailor_a)

        # Manually change tailor on line2 to another active tailor (cls.tailor)
        line2.tailor_id = self.tailor
        self.assertEqual(line2.tailor_id, self.tailor)
        self.assertEqual(line1.tailor_id, tailor_a)

        # Reload and verify persistence
        order.invalidate_recordset()
        reloaded = self.Order.browse(order.id)
        self.assertEqual(reloaded.order_line_ids[0].tailor_id, tailor_a)
        self.assertEqual(reloaded.order_line_ids[1].tailor_id, self.tailor)

        # Inactive tailor cannot be marked as default
        with self.assertRaises(ValidationError):
            tailor_b.is_default = True

