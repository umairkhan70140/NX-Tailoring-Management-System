from odoo import Command, fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'department_measurement')
class TestDepartmentMeasurement(TransactionCase):
    def order(self, department, garment):
        return self.env['tailoring.order'].create({
            'customer_name': 'Department mapping customer', 'customer_phone': '03009000001',
            'gender': department, 'garment_type_id': garment.id, 'delivery_date': fields.Date.today(),
        })

    def line(self, order, garment, **values):
        return self.env['tailoring.order.line'].create({
            'order_id': order.id, 'garment_type_id': garment.id, 'price_unit': 100, **values,
        })

    def shared(self):
        definition = self.env.ref('nx_tailoring_management.measurement_definition_waist')
        group = self.env.ref('nx_tailoring_management.measurement_group_kameez')
        profiles = self.env['tailoring.measurement.template']
        for department, unit in [('gents', 'inch'), ('ladies', 'cm')]:
            profiles |= profiles.create({
                'name': 'Shared suit ' + department, 'gender': department,
                'line_ids': [Command.create({'group_id': group.id, 'measurement_type_id': definition.id,
                    'english_label': 'Waist ' + department, 'unit': unit, 'default_checked': True})],
            })
        garment = self.env['tailoring.garment.type'].create({
            'name': 'Department test shared suit', 'gender': 'both',
            'measurement_template_ids': [Command.set(profiles.ids)],
        })
        return garment, profiles

    def test_explicit_garment_classification_is_required(self):
        self.assertFalse(self.env['tailoring.garment.type'].default_get(['gender']).get('gender'))
        self.assertTrue(self.env['tailoring.garment.type']._fields['gender'].required)

    def test_department_is_required_before_new_garment_selection(self):
        garment = self.env.ref('nx_tailoring_management.garment_coat')
        line = self.env['tailoring.order.line'].new({'garment_type_id': garment.id})
        with self.assertRaisesRegex(ValidationError, 'select Department / Suit Type first'):
            line._check_new_garment_selection()
        with self.assertRaisesRegex(ValidationError, 'select Department / Suit Type first'), self.cr.savepoint():
            self.env['tailoring.order.line'].create({'garment_type_id': garment.id, 'price_unit': 100})
        for department, garment in (
            ('gents', garment), ('ladies', self.env.ref('nx_tailoring_management.garment_ghagra')), ('both', garment),
        ):
            selected = self.line(self.order(department, garment), garment)
            self.assertEqual(selected.order_id.gender, department)
            self.assertEqual(selected.garment_type_id, garment)

    def test_new_selection_validation_and_historical_department_change(self):
        gents = self.env.ref('nx_tailoring_management.garment_coat')
        ladies = self.env.ref('nx_tailoring_management.garment_ghagra')
        order = self.order('gents', gents)
        line = self.line(order, gents)
        value = line.measurement_line_ids[0]
        value.write({'value': 34.25, 'selected': False})
        before = line.measurement_line_ids.read(['value', 'unit', 'group_id', 'selected', 'template_line_id'])
        order.gender = 'ladies'
        self.assertTrue(order.department_warning)
        self.assertEqual(line.garment_type_id, gents)
        self.assertEqual(line.measurement_line_ids.read(['value', 'unit', 'group_id', 'selected', 'template_line_id']), before)
        line.write({'garment_type_id': gents.id, 'quantity': 2})  # Unchanged historical ID is permitted.
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.line(order, gents)
        other = self.line(order, ladies)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            other.garment_type_id = gents
        self.assertEqual(value.value, 34.25)

    def test_canonical_department_measurements(self):
        for department, key in [('gents', 'shalwar_kameez_gents'), ('ladies', 'shalwar_kameez_ladies'),
                                ('gents', 'waistcoat'), ('ladies', 'ghagra')]:
            garment = self.env.ref('nx_tailoring_management.garment_' + key)
            line = self.line(self.order(department, garment), garment)
            active = line.measurement_line_ids.filtered('measurement_applicable')
            self.assertTrue(active)
            self.assertTrue(all(entry.template_line_id.template_id.gender in (department, 'both') for entry in active))

    def test_shared_department_mapping_preserves_old_values_units_and_selection(self):
        garment, profiles = self.shared()
        order = self.order('gents', garment)
        line = self.line(order, garment)
        old = line.measurement_line_ids
        self.assertEqual(old.template_line_id.template_id, profiles[0])
        old.write({'value': 32.5, 'selected': False})
        before = old.read(['value', 'unit', 'group_id', 'selected', 'template_line_id'])
        order.gender = 'ladies'
        current = line.measurement_line_ids.filtered('measurement_applicable')
        self.assertEqual(current.template_line_id.template_id, profiles[1])
        self.assertEqual(current.unit, 'cm')
        self.assertFalse(current.value)
        self.assertEqual(old.read(['value', 'unit', 'group_id', 'selected', 'template_line_id']), before)
        self.assertFalse(old.measurement_applicable)
        order.gender = 'gents'
        self.assertTrue(old.measurement_applicable)
        self.assertEqual(len(line.measurement_line_ids), 2)

    def test_both_order_requires_explicit_profile_and_persists_it(self):
        garment, profiles = self.shared()
        line = self.line(self.order('both', garment), garment)
        self.assertFalse(line.measurement_line_ids)
        self.assertIn('Select a measurement profile', line.measurement_configuration_warning)
        line.measurement_profile_id = profiles[1]
        self.assertEqual(line.measurement_line_ids.template_line_id.template_id, profiles[1])
        self.assertFalse(line.measurement_configuration_warning)
        line.invalidate_recordset()
        self.assertEqual(line.measurement_profile_id, profiles[1])
        self.assertEqual(line.measurement_line_ids.unit, 'cm')

    def test_missing_and_conflicting_configuration_warn_without_inventing_measurements(self):
        garment = self.env['tailoring.garment.type'].create({'name': 'Unconfigured shared garment', 'gender': 'both'})
        line = self.line(self.order('ladies', garment), garment)
        self.assertFalse(line.measurement_line_ids)
        self.assertIn('No applicable', line.measurement_configuration_warning)
        garment, profiles = self.shared()
        duplicate = profiles[0].copy({'name': 'Conflicting gents profile'})
        garment.measurement_template_ids = [Command.link(duplicate.id)]
        line = self.line(self.order('gents', garment), garment)
        self.assertIn('Conflicting', line.measurement_configuration_warning)
        self.assertFalse(line.measurement_line_ids)
        line.measurement_profile_id = profiles[0]
        self.assertEqual(len(line.measurement_line_ids), 1)

    def test_profile_cannot_select_unrelated_or_opposite_configuration(self):
        garment, profiles = self.shared()
        line = self.line(self.order('gents', garment), garment)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            line.measurement_profile_id = profiles[1]
        unrelated = self.env.ref('nx_tailoring_management.measurement_template_ghagra')
        with self.assertRaises(ValidationError), self.cr.savepoint():
            line.measurement_profile_id = unrelated

    def test_shared_garment_history_does_not_copy_opposite_profile_values(self):
        garment, profiles = self.shared()
        source = self.line(self.order('gents', garment), garment)
        source.measurement_line_ids.value = 36
        target = self.line(self.order('ladies', garment), garment)
        self.assertFalse(target._history_values(source))
        self.assertFalse(target.get_measurement_history())
        self.assertEqual(source.measurement_line_ids.value, 36)

    def test_manual_shared_definitions_remain_supported_with_configuration_warning(self):
        definition = self.env.ref('nx_tailoring_management.measurement_definition_waist')
        garment = self.env['tailoring.garment.type'].create({
            'name': 'Shared manual measurements', 'gender': 'both',
            'measurement_type_ids': [Command.set(definition.ids)],
        })
        line = self.line(self.order('gents', garment), garment)
        self.assertEqual(line.measurement_line_ids.measurement_type_id, definition)
        line.measurement_line_ids.value = 33
        line.order_id.gender = 'ladies'
        self.assertEqual(line.measurement_line_ids.value, 33)
        self.assertIn('manually configured shared', line.measurement_configuration_warning)
