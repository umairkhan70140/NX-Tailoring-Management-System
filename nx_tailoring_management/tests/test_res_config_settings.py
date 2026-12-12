# -*- coding: utf-8 -*-
"""Unit tests for res.config.settings and default_tailor_id configuration in NX Tailoring Management."""

from odoo import Command
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install', 'tailoring_settings')
class TestResConfigSettings(TransactionCase):
    """Test suite verifying res.config.settings fields, defaults, and tailoring order integration."""

    def setUp(self):
        super().setUp()
        self.tailor_1 = self.env['tailoring.tailor'].create({
            'name': 'Settings Master Tailor 1',
            'phone': '0300-7771111',
            'active': True,
        })
        self.tailor_2 = self.env['tailoring.tailor'].create({
            'name': 'Settings Master Tailor 2',
            'phone': '0300-7772222',
            'active': True,
        })
        self.garment = self.env['tailoring.garment.type'].search([], limit=1)

    def test_01_classified_fields_no_exception(self):
        """Verify _get_classified_fields does not raise 'without attribute default_model'."""
        classified = self.env['res.config.settings']._get_classified_fields()
        defaults = dict((name, (model, field)) for name, model, field in classified['default'])
        self.assertIn('default_tailor_id', defaults)
        self.assertEqual(defaults['default_tailor_id'], ('tailoring.order.line', 'tailor_id'))

    def test_02_default_get_loads_settings_cleanly(self):
        """Verify default_get on res.config.settings executes without error and retrieves default tailor."""
        settings = self.env['res.config.settings'].create({'default_tailor_id': self.tailor_1.id})
        settings.set_values()

        values = self.env['res.config.settings'].default_get(['default_tailor_id'])
        self.assertEqual(values.get('default_tailor_id'), self.tailor_1.id)

    def test_03_default_tailor_assigned_to_new_order_lines(self):
        """Verify new tailoring order lines automatically inherit the configured default tailor."""
        settings = self.env['res.config.settings'].create({'default_tailor_id': self.tailor_1.id})
        settings.set_values()

        order = self.env['tailoring.order'].create({
            'customer_name': 'Settings Test Customer A',
            'customer_phone': '0300-7773333',
            'gender': 'gents',
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.garment.id,
                    'quantity': 1,
                    'price_unit': 1200.0,
                })
            ]
        })
        self.assertEqual(order.order_line_ids[0].tailor_id.id, self.tailor_1.id)

    def test_04_switching_default_tailor_preserves_existing_orders(self):
        """Verify changing default tailor affects new orders without altering existing order lines."""
        # Setup initial tailor
        settings = self.env['res.config.settings'].create({'default_tailor_id': self.tailor_1.id})
        settings.set_values()

        order_1 = self.env['tailoring.order'].create({
            'customer_name': 'Settings Test Customer B1',
            'customer_phone': '0300-7774444',
            'gender': 'gents',
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.garment.id,
                    'quantity': 1,
                    'price_unit': 1200.0,
                })
            ]
        })
        self.assertEqual(order_1.order_line_ids[0].tailor_id.id, self.tailor_1.id)

        # Switch default tailor
        settings_2 = self.env['res.config.settings'].create({'default_tailor_id': self.tailor_2.id})
        settings_2.set_values()

        order_2 = self.env['tailoring.order'].create({
            'customer_name': 'Settings Test Customer B2',
            'customer_phone': '0300-7775555',
            'gender': 'gents',
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.garment.id,
                    'quantity': 1,
                    'price_unit': 1200.0,
                })
            ]
        })
        # New order has tailor 2
        self.assertEqual(order_2.order_line_ids[0].tailor_id.id, self.tailor_2.id)
        # Existing order still has tailor 1
        self.assertEqual(order_1.order_line_ids[0].tailor_id.id, self.tailor_1.id)

    def test_05_clearing_default_tailor(self):
        """Verify clearing default tailor removes default without errors."""
        settings = self.env['res.config.settings'].create({'default_tailor_id': False})
        settings.set_values()

        values = self.env['res.config.settings'].default_get(['default_tailor_id'])
        self.assertFalse(values.get('default_tailor_id'))

