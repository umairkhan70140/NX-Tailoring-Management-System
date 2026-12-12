"""One default fabric per garment line; legacy fabric history remains intact."""
from collections import Counter

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase

from .phone_fixture import fixture_phone
from .workflow_fixture import confirm_cutting


@tagged('post_install', '-at_install', 'fabric_initialization')
class TestFabricInitialization(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Order = cls.env['tailoring.order'].with_context(skip_auto_invoice=True)
        cls.Line = cls.env['tailoring.order.line']
        cls.Fabric = cls.env['tailoring.order.line.fabric']
        cls.Requirement = cls.env['tailoring.garment.fabric.requirement']
        cls.garments = cls.env['tailoring.garment.type'].search([('active', '=', True)])
        cls.shirt = cls.env.ref('nx_tailoring_management.garment_shirt')
        cls.ghagra = cls.garments.filtered(lambda g: g.name == 'Ghagra')
        cls.partner = cls.env['res.partner'].create({
            'name': 'Fabric initialization regression',
            'phone': fixture_phone('Fabric initialization regression'),
        })

    def order(self, garment, department=None):
        return self.Order.create({
            'customer_name': self.partner.name, 'customer_phone': self.partner.phone,
            'partner_id': self.partner.id, 'gender': department or garment.gender,
            'garment_type_id': garment.id, 'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({'garment_type_id': garment.id})],
        })

    def expected(self, garment):
        return ['Fabric']

    def assert_initialized(self, line):
        self.assertEqual(Counter(line.fabric_line_ids.mapped('name')),
                         Counter(self.expected(line.garment_type_id)))
        self.assertEqual(line.fabric_line_ids.order_id, line.order_id)
        self.assertEqual(line.order_id.registered_fabric_ids,
                         line.order_id.fabric_line_ids)

    def form_order(self, garment, department):
        with Form(self.Order, view='nx_tailoring_management.view_tailoring_order_form') as form:
            form.customer_name = self.partner.name
            form.customer_phone = self.partner.phone
            form.gender = department
            form.delivery_date = fields.Date.today()
            with form.order_line_ids.new() as child:
                child.garment_type_id = garment
                # Respect the real form-save measurement validation.
                for index in range(len(child.measurement_line_ids)):
                    with child.measurement_line_ids.edit(index) as measurement:
                        measurement.value_input = '34'
        return form.record

    def test_all_active_garments_each_supported_department(self):
        self.assertTrue(self.garments)
        for department in ('gents', 'ladies', 'both'):
            for garment in self.garments.filtered(
                    lambda g: department == 'both' or g.gender in (department, 'both')):
                with self.subTest(department=department, garment=garment.name):
                    line = self.order(garment, department).order_line_ids
                    self.assert_initialized(line)
                    original = line.fabric_line_ids
                    for _ in range(3):
                        line.action_initialize_fabric()
                        line.write({'garment_type_id': garment.id})
                        line.order_id.write({'delivery_date': fields.Date.today()})
                        self.env.flush_all()
                        self.env.invalidate_all()
                        self.assertEqual(line.fabric_line_ids, original)
                        self.assert_initialized(line)

    def test_ghagra_has_one_fabric_and_no_virtual_component_shortages(self):
        self.assertTrue(self.ghagra)
        line = self.order(self.ghagra, 'ladies').order_line_ids
        self.assert_initialized(line)
        names = line.fabric_line_ids.mapped('name')
        self.assertEqual(names, ['Fabric'])
        fabric = line.fabric_line_ids
        required_m = fabric.suggested_length * (0.9144 if fabric.length_unit == 'yard' else 1.0)
        self.assertAlmostEqual(line.order_id.fabric_required_m, required_m)
        original = line.fabric_line_ids
        for _ in range(4):
            line.action_initialize_fabric()
            line.order_id._onchange_department_warning()
        self.assertEqual(line.fabric_line_ids, original)

    def test_actual_form_create_save_reopen_all_garments(self):
        for garment in self.garments:
            department = garment.gender if garment.gender != 'both' else 'both'
            with self.subTest(garment=garment.name):
                order = self.form_order(garment, department)
                line = order.order_line_ids
                self.assert_initialized(line)
                ids = line.fabric_line_ids.ids
                for _ in range(2):
                    with Form(order, view='nx_tailoring_management.view_tailoring_order_form') as reopened:
                        reopened.delivery_date = fields.Date.today()
                    self.env.flush_all()
                    self.env.invalidate_all()
                    self.assertEqual(line.fabric_line_ids.ids, ids)
                    self.assert_initialized(line)
        # Both is a department selector, not a second initialization mechanism.
        both = self.form_order(self.ghagra, 'both')
        self.assert_initialized(both.order_line_ids)

    def test_repeated_virtual_onchanges_and_explicit_payload(self):
        for garment in self.garments:
            with self.subTest(garment=garment.name):
                order = self.order(garment)
                virtual = self.Line.new({'order_id': order.id, 'garment_type_id': garment.id})
                virtual._onchange_garment_type_fabric()
                slots = virtual.fabric_line_ids
                for _ in range(5):
                    virtual._onchange_garment_type_fabric()
                    virtual._onchange_quantity_fabric()
                    self.assertEqual(virtual.fabric_line_ids, slots)
                commands = virtual._prepare_default_fabric_components()
                line = self.Line.create({'order_id': order.id,
                                         'garment_type_id': garment.id,
                                         'fabric_line_ids': commands})
                self.assert_initialized(line)
                self.assertEqual(len(line.fabric_line_ids), len(commands))

    def test_multiple_lines_and_later_addition_have_separate_slots(self):
        order = self.order(self.ghagra, 'both')
        original = order.order_line_ids.fabric_line_ids
        second = self.Line.create({'order_id': order.id, 'garment_type_id': self.shirt.id})
        third = self.Line.create({'order_id': order.id, 'garment_type_id': self.ghagra.id})
        for line in order.order_line_ids:
            self.assert_initialized(line)
        self.assertFalse(original & second.fabric_line_ids)
        self.assertFalse(original & third.fabric_line_ids)
        self.assertEqual(len(order.fabric_line_ids), sum(len(l.fabric_line_ids) for l in order.order_line_ids))

    def test_single_fabric_preserves_units_and_quantity_basis(self):
        garment = self.env['tailoring.garment.type'].create({
            'name': 'Single fabric mixed-unit fixture', 'gender': 'both'})
        self.Requirement.create([
            {'garment_type_id': garment.id, 'component_name': 'Legacy main',
             'suggested_length': 2, 'length_unit': 'meter', 'calculation_basis': 'per_garment'},
            {'garment_type_id': garment.id, 'component_name': 'Legacy lining',
             'suggested_length': 1, 'length_unit': 'yard', 'calculation_basis': 'per_line'},
        ])
        line = self.order(garment).order_line_ids
        self.assert_initialized(line)
        # Fabric lengths retain the existing two-decimal storage precision.
        self.assertEqual(line.fabric_line_ids.suggested_length, 2.91)
        line.quantity = 3
        line._onchange_quantity_fabric()
        self.assertEqual(len(line.fabric_line_ids), 1)
        self.assertEqual(line.fabric_line_ids.suggested_length, 6.91)
        self.assertAlmostEqual(line.order_id.fabric_required_m, 6.91)

    def test_repeated_upgrade_backfill_preserves_initialized_components(self):
        lines = self.Line.browse()
        for garment in self.garments:
            lines |= self.order(garment).order_line_ids
        original = {line.id: line.fabric_line_ids.ids for line in lines}
        for _ in range(2):
            self.Order._backfill_existing_order_line_fabrics()
            self.env.flush_all()
            self.env.invalidate_all()
            for line in lines:
                self.assertEqual(line.fabric_line_ids.ids, original[line.id])
                self.assert_initialized(line)

    def test_department_switches_preserve_existing_fabric_ids(self):
        garment = self.env['tailoring.garment.type'].create({
            'name': 'Initialization both-department fixture', 'gender': 'both'})
        order = self.order(garment, 'both')
        original = order.fabric_line_ids
        for department in ('gents', 'ladies', 'both', 'ladies', 'gents'):
            order.write({'gender': department})
            order._onchange_department_warning()
            order.order_line_ids.action_initialize_fabric()
            self.assertEqual(order.fabric_line_ids, original)
            self.assert_initialized(order.order_line_ids)

    def test_popup_reuses_slot_manual_extra_and_edits_are_preserved(self):
        line = self.order(self.shirt).order_line_ids
        slot = line.fabric_line_ids
        fabric = self.Fabric.with_context(fabric_registration=True).create({
            'order_line_id': line.id, 'name': slot.name,
            'length_received': 3, 'fabric_name': 'Initialization cotton',
            'custom_color': 'Navy', 'width': 56,
        })
        self.assertEqual(fabric, slot)
        extra = self.Fabric.create({'order_line_id': line.id,
                                   'name': 'Intentional additional fabric',
                                   'registration_origin': 'popup', 'custom_color': 'White'})
        fabric.write({'custom_color': 'Charcoal', 'length_received': 3.5})
        fields_to_keep = ['name', 'fabric_name', 'custom_color', 'length_received',
                          'suggested_length', 'width', 'tailor_id', 'cutter_id',
                          'status', 'cutting_status', 'cutting_date']
        before = fabric.read(fields_to_keep)
        ids = line.fabric_line_ids.ids
        for _ in range(3):
            line.action_initialize_fabric()
            line.write({'garment_type_id': self.shirt.id})
        self.assertEqual(line.fabric_line_ids.ids, ids)
        self.assertEqual(fabric.read(fields_to_keep), before)
        extra.unlink()
        self.assertEqual(line.fabric_line_ids, fabric)
        with self.assertRaises(UserError), self.cr.savepoint():
            fabric.unlink()  # Received material remains protected.

    def test_intentional_second_receipt_for_same_component_remains_supported(self):
        line = self.order(self.shirt).order_line_ids
        name = line.fabric_line_ids.name
        receipts = self.Fabric.browse()
        for color in ('Navy', 'Maroon'):
            receipts |= self.Fabric.with_context(fabric_registration=True).create({
                'order_line_id': line.id, 'name': name,
                'fabric_name': 'Intentional separate piece',
                'custom_color': color, 'length_received': 2,
            })
        self.assertEqual(len(receipts), 2)
        self.assertEqual(line.fabric_line_ids, receipts)
        line.action_initialize_fabric()
        self.assertEqual(line.fabric_line_ids, receipts)

    def test_deletion_stays_deleted_until_explicit_initialization(self):
        line = self.order(self.shirt).order_line_ids
        line.fabric_line_ids.unlink()
        for _ in range(3):
            line.order_id.write({'delivery_date': fields.Date.today()})
            line.write({'sequence': 15})
        self.assertFalse(line.fabric_line_ids)
        line.action_initialize_fabric()
        self.assert_initialized(line)
        original = line.fabric_line_ids
        line.action_initialize_fabric()
        self.assertEqual(line.fabric_line_ids, original)

    def test_partial_component_deletion_is_not_silently_undone(self):
        line = self.order(self.ghagra).order_line_ids
        line.fabric_line_ids.unlink()
        # Simulate legacy component rows without deleting or merging them.
        self.Fabric.create([
            {'order_line_id': line.id, 'name': name, 'suggested_length': length}
            for name, length in [('Main Ghagra Fabric', 4.5), ('Inner Lining Fabric', 3.5)]
        ])
        removed = line.fabric_line_ids[-1]
        kept = line.fabric_line_ids - removed
        removed.unlink()
        line.action_initialize_fabric()
        line.order_id.write({'delivery_date': fields.Date.today()})
        self.assertEqual(line.fabric_line_ids, kept)

    def test_cutting_history_worker_assignments_and_quantities_are_untouched(self):
        order = self.order(self.ghagra)
        line = order.order_line_ids
        tailor = self.env['tailoring.tailor'].search([('active', '=', True)], limit=1)
        line.tailor_id = tailor
        confirm_cutting(order)
        fabrics = line.fabric_line_ids
        fields_to_keep = ['name', 'suggested_length', 'length_received', 'length_used',
                          'width', 'custom_color', 'tailor_id', 'cutter_id',
                          'cutting_date', 'cutting_status', 'cutting_confirmed',
                          'cutting_history_ids']
        before = fabrics.read(fields_to_keep)
        for _ in range(4):
            line.action_initialize_fabric()
            line._onchange_garment_type_fabric()
            line.order_id._onchange_department_warning()
        self.assertEqual(line.fabric_line_ids, fabrics)
        self.assertEqual(fabrics.read(fields_to_keep), before)
        self.assertEqual(line.tailor_id, tailor)

    def test_legacy_duplicates_are_neither_deleted_nor_hidden(self):
        line = self.order(self.shirt).order_line_ids
        duplicate = self.Fabric.create({'order_line_id': line.id,
                                       'name': line.fabric_line_ids.name})
        original = line.fabric_line_ids
        self.assertEqual(len(original), 2)
        line.action_initialize_fabric()
        self.assertEqual(line.fabric_line_ids, original)
        self.assertIn(duplicate, line.order_id.registered_fabric_ids)
