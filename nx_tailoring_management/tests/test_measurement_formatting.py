import importlib.util
from pathlib import Path

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user
from odoo.tools.convert import convert_file
from .phone_fixture import fixture_phone


@tagged('post_install', '-at_install', 'measurement_formatting', 'pakistani_measurements')
class TestMeasurementFormatting(TransactionCase):
    def _line(self, name='Shalwar Kameez (Gents)', gender='gents', garment=None, customer='Measurement Test Customer'):
        if not garment:
            garment = self.env['tailoring.garment.type'].search([('name', '=', name), ('gender', '=', gender)], limit=1)
            if name == 'Shirt' and garment:
                template = self.env.ref('nx_tailoring_management.measurement_template_shirt', raise_if_not_found=False)
                if template:
                    garment.write({'measurement_template_ids': [Command.set(template.ids)]})
            elif not garment:
                garment = self.env['tailoring.garment.type'].create({'name': name, 'gender': gender})
        order = self.env['tailoring.order'].create({
            'customer_name': customer, 'customer_phone': fixture_phone(customer),
            'gender': gender, 'garment_type_id': garment.id, 'delivery_date': fields.Date.today(),
            'suit_details': 'Preserve measurement test instructions',
        })
        # Isolate measurement tests from accounting; invoice regression is covered
        # by the existing style/garment suites executed alongside this suite.
        return self.env['tailoring.order.line'].create({
            'order_id': order.id, 'garment_type_id': garment.id, 'price_unit': 250.0,
        })

    def _active(self, line, group=None, label=None):
        return line.measurement_line_ids.filtered(lambda item: item.measurement_applicable
            and (not group or item.measurement_group == group)
            and (not label or item.measurement_label == label))

    def test_gents_kameez_shalwar_groups_and_independent_waists(self):
        line = self._line()
        self.assertEqual(len(self._active(line, 'Kameez')), 17)
        self.assertEqual(len(self._active(line, 'Shalwar')), 11)
        self.assertEqual(len(line.measurement_line_ids), 28)
        kameez = self._active(line, 'Kameez', 'Waist')
        shalwar = self._active(line, 'Shalwar', 'Waist')
        self.assertEqual(kameez.measurement_type_id, shalwar.measurement_type_id)
        self.assertNotEqual(kameez.measurement_key, shalwar.measurement_key)
        kameez.value, shalwar.value = 32.25, 36.75
        line._initialize_configuration()
        self.assertEqual((kameez.value, shalwar.value), (32.25, 36.75))
        self.assertEqual(len(line.measurement_line_ids), 28)

    def test_ladies_kameez_configuration(self):
        line = self._line('Shalwar Kameez (Ladies)', 'ladies')
        self.assertEqual(len(self._active(line)), 28)
        self.assertIn('Front Neck Depth', self._active(line, 'Kameez').mapped('measurement_label'))
        self.assertIn('Back Neck Depth', self._active(line, 'Kameez').mapped('measurement_label'))
        self.assertTrue(all(item.unit == 'inch' for item in self._active(line)))

    def test_waistcoat_is_dedicated(self):
        line = self._line('Waistcoat')
        self.assertEqual(len(self._active(line)), 18)
        self.assertEqual(set(self._active(line).mapped('measurement_group')), {'Waistcoat'})
        self.assertIn('Across Back', self._active(line).mapped('measurement_label'))
        self.assertNotIn('Shalwar Length', self._active(line).mapped('measurement_label'))

    def test_ghagra_optional_blouse_and_dupatta_package(self):
        line = self._line('Ghagra', 'ladies')
        self.assertEqual(len(self._active(line)), 10)
        self.assertEqual(set(self._active(line).mapped('measurement_group')), {'Ghagra'})
        waist = self._active(line, 'Ghagra', 'Waist')
        waist.value = 31.5
        line.garment_type_id.write({'measurement_template_ids': [
            Command.link(self.env.ref('nx_tailoring_management.measurement_template_blouse').id),
            Command.link(self.env.ref('nx_tailoring_management.measurement_template_dupatta').id),
        ]})
        line._initialize_configuration()
        self.assertEqual(len(self._active(line)), 25)
        self.assertEqual(set(self._active(line).mapped('measurement_group')), {'Ghagra', 'Blouse / Choli', 'Dupatta'})
        self.assertEqual(waist.value, 31.5)
        self.assertFalse(self._active(line, 'Blouse / Choli', 'Waist').value)

    def test_gharara_is_not_ghagra_or_shalwar(self):
        line = self._line('Gharara', 'ladies')
        self.assertEqual(set(self._active(line).mapped('measurement_group')), {'Gharara'})
        self.assertIn('Joint Circumference', self._active(line).mapped('measurement_label'))
        self.assertIn('Knee Position', self._active(line).mapped('measurement_label'))
        self.assertNotIn('Shalwar Length', self._active(line).mapped('measurement_label'))

    def test_blouse_dupatta_pant_shirt_defaults(self):
        for name, gender, group, count in [
            ('Blouse / Choli', 'ladies', 'Blouse / Choli', 12),
            ('Dupatta', 'ladies', 'Dupatta', 3),
            ('Pant', 'gents', 'Pant / Trouser', 13),
            ('Ladies Trouser', 'ladies', 'Pant / Trouser', 11),
            ('Shirt', 'gents', 'Shirt', 8),
        ]:
            line = self._line(name, gender)
            self.assertEqual(len(self._active(line)), count, name)
            self.assertEqual(set(self._active(line).mapped('measurement_group')), {group})

    def test_custom_definition_appears_and_can_be_archived_without_data_loss(self):
        line = self._line('Waistcoat')
        template = line.garment_type_id.measurement_template_ids
        definition = self.env['tailoring.measurement.type'].create({'name': 'Client Back Detail', 'urdu_label': 'پشت کی پیمائش'})
        entry = self.env['tailoring.measurement.template.line'].create({
            'template_id': template.id, 'group_id': template.line_ids[0].group_id.id,
            'measurement_type_id': definition.id, 'sequence': 1, 'required': False,
        })
        line._initialize_configuration()
        value = line.measurement_line_ids.filtered(lambda item: item.template_line_id == entry)
        self.assertTrue(value.measurement_applicable)
        self.assertEqual(value.measurement_urdu, 'پشت کی پیمائش')
        value.value = 12.75
        entry.active = False
        self.assertFalse(value.measurement_applicable)
        self.assertEqual(value.value, 12.75)
        entry.unlink()
        self.assertTrue(value.exists())
        self.assertEqual(value.value, 12.75)
        self.assertEqual(value.measurement_label, 'Client Back Detail')

    def test_urdu_labels_and_required_metadata(self):
        line = self._line()
        self.assertEqual(self._active(line, 'Kameez', 'Kameez Length').measurement_urdu, 'لمبائی')
        self.assertEqual(self._active(line, 'Shalwar', 'Thigh').measurement_urdu, 'ران')
        self.assertEqual(self._active(line, 'Kameez').mapped('measurement_group_urdu')[0], 'قمیض')
        self.assertTrue(self._active(line, 'Kameez', 'Kameez Length').measurement_required)
        self.assertFalse(self._active(line, 'Kameez', 'Back Neck Depth').measurement_required)

    def test_multiple_garment_lines_do_not_share_values(self):
        first = self._line()
        second = self.env['tailoring.order.line'].create({
            'order_id': first.order_id.id, 'garment_type_id': first.garment_type_id.id, 'price_unit': 250.0,
        })
        self._active(first, 'Kameez', 'Chest').value = 41.5
        self.assertFalse(self._active(second, 'Kameez', 'Chest').value)

    def test_history_matches_components_customer_and_preserves_input(self):
        source = self._line()
        self._active(source, 'Kameez', 'Waist').value = 32.25
        self._active(source, 'Shalwar', 'Waist').value = 36.75
        source.save_as_measurement_template = True
        other = self._line(garment=source.garment_type_id, customer='Unrelated Customer')
        self._active(other, 'Kameez', 'Waist').value = 99.0
        target = self._line(garment=source.garment_type_id)
        self._active(target, 'Kameez', 'Waist').value = 33.5
        preview = target.get_measurement_history()
        self.assertEqual(preview['source_id'], source.id)
        self.assertEqual(len({item['key'] for item in preview['measurements']}), 2)
        target.action_load_measurements()
        self.assertEqual(self._active(target, 'Kameez', 'Waist').value, 33.5)
        self.assertEqual(self._active(target, 'Shalwar', 'Waist').value, 36.75)

    def test_units_are_snapshotted_and_conversion_is_numerically_correct(self):
        source = self._line('Waistcoat')
        value = self._active(source, 'Waistcoat', 'Chest')
        value.value = .25
        value.template_line_id.unit = 'cm'
        self.assertEqual((value.value, value.unit), (.25, 'inch'))
        target = self._line('Waistcoat', garment=source.garment_type_id)
        current = self._active(target, 'Waistcoat', 'Chest')
        self.assertEqual(current.unit, 'cm')
        target.action_load_measurements()
        self.assertAlmostEqual(current.value, .635, places=4)
        current.action_convert_unit()
        self.assertEqual((current.value, current.unit), (.25, 'inch'))
        with self.assertRaises(ValidationError), self.cr.savepoint():
            current.write({'unit': 'cm'})
        current.invalidate_recordset()
        self.assertEqual(current.value, .25)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            current.value = -1

    def test_legacy_migration_preserves_numeric_values(self):
        line = self._line('Waistcoat')
        value = self._active(line, 'Waistcoat', 'Chest')
        value.value = 40.75
        self.env.flush_all()
        self.cr.execute('UPDATE tailoring_measurement_line SET unit = NULL WHERE id = %s', [value.id])
        migration_path = Path(__file__).resolve().parents[1] / 'migrations/19.0.1.4.0/post-migrate.py'
        spec = importlib.util.spec_from_file_location('nx_unit_migration', migration_path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        migration.migrate(self.cr, '19.0.1.3.1')
        value.invalidate_recordset()
        self.assertEqual((value.value, value.unit), (40.75, value.measurement_type_id.unit))
        self.assertEqual(line.order_id.suit_details, 'Preserve measurement test instructions')

    def test_repeated_seed_preserves_custom_configuration_and_counts(self):
        template = self.env.ref('nx_tailoring_management.measurement_template_waistcoat')
        template.name = 'Client Waistcoat Template'
        template.line_ids[0].write({'english_label': 'Client Label', 'urdu_label': 'صارف کی پیمائش'})
        models = ['tailoring.measurement.template', 'tailoring.measurement.template.line', 'tailoring.measurement.type', 'tailoring.measurement.group']
        before = {name: self.env[name].with_context(active_test=False).search([]).ids for name in models}
        labels = template.line_ids.read(['english_label', 'urdu_label', 'unit', 'active', 'sequence'])
        for unused in range(2):
            convert_file(self.env, 'nx_tailoring_management', 'data/measurement_template_data.xml', {}, mode='update', noupdate=False)
        self.assertEqual({name: self.env[name].with_context(active_test=False).search([]).ids for name in models}, before)
        self.assertEqual(template.line_ids.read(['english_label', 'urdu_label', 'unit', 'active', 'sequence']), labels)
        self.assertEqual(template.name, 'Client Waistcoat Template')

    def test_ambiguous_legacy_waist_remains_historical(self):
        garment = self.env['tailoring.garment.type'].create({'name': 'Manual Historical Garment', 'gender': 'gents'})
        waist = self.env.ref('nx_tailoring_management.measurement_definition_waist')
        garment.measurement_type_ids = [Command.set(waist.ids)]
        line = self._line(garment=garment)
        historical = line.measurement_line_ids
        historical.value = 35.5
        garment.write({'measurement_template_ids': [
            Command.link(self.env.ref('nx_tailoring_management.measurement_template_kameez').id),
            Command.link(self.env.ref('nx_tailoring_management.measurement_template_shalwar').id),
        ]})
        line._initialize_configuration()
        self.assertEqual(historical.value, 35.5)
        self.assertFalse(historical.template_line_id)
        self.assertFalse(historical.measurement_applicable)
        self.assertFalse(self._active(line, 'Kameez', 'Waist').value)
        self.assertFalse(self._active(line, 'Shalwar', 'Waist').value)

    def test_staff_enter_values_but_template_management_remains_restricted(self):
        user = new_test_user(self.env(context={**self.env.context, 'no_reset_password': True}),
                             login='nx_measurement_staff', groups='base.group_user,nx_tailoring_management.group_tailoring_user')
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['tailoring.measurement.template'].with_user(user).create({'name': 'Unauthorized Template'})
        line = self._line('Waistcoat').with_user(user)
        value = self._active(line, 'Waistcoat', 'Chest')
        value.value = 40.25
        self.assertEqual(value.value, 40.25)
        value.action_convert_unit()
        self.assertAlmostEqual(value.value, 102.235, places=4)

    def test_missing_measurements_block_stitching(self):
        line = self._line()
        self.assertFalse(any(self._active(line).mapped('value')))
        with self.assertRaisesRegex(UserError, 'Cannot start stitching'):
            line.order_id.action_start_stitching()
        self.assertEqual(line.order_id.state, 'pending')

    def test_copy_template_creates_independent_configuration(self):
        template = self.env.ref('nx_tailoring_management.measurement_template_kameez')
        duplicate = template.copy()
        self.assertTrue(duplicate.name.endswith('(copy)'))
        self.assertEqual(len(duplicate.line_ids), len(template.line_ids))
        self.assertFalse(duplicate.line_ids & template.line_ids)
        self.assertFalse(duplicate.garment_type_ids)
        self.assertFalse(duplicate.alias_names)

    def test_legacy_adoption_payload_can_omit_readonly_component(self):
        garment = self.env['tailoring.garment.type'].create({'name': 'Historical Custom Kameez', 'gender': 'gents'})
        definition = self.env.ref('nx_tailoring_management.measurement_definition_length_kameez')
        garment.measurement_type_ids = [Command.set(definition.ids)]
        line = self._line(garment=garment)
        value = line.measurement_line_ids
        value.value = 40.25
        entry = self.env.ref('nx_tailoring_management.measurement_template_kameez').line_ids.filtered(
            lambda item: item.measurement_type_id == definition)
        value.write({'template_line_id': entry.id})
        self.assertEqual(value.group_id, entry.group_id)
        self.assertEqual((value.value, value.unit), (40.25, 'inch'))

    def test_intentional_template_removal_is_not_reinitialized(self):
        garment = self.env['tailoring.garment.type'].create({'name': 'Manually Configured Garment', 'gender': 'gents'})
        garment.write({'measurement_template_ids': [Command.link(
            self.env.ref('nx_tailoring_management.measurement_template_waistcoat').id)]})
        self.assertTrue(garment.measurement_templates_initialized)
        garment.write({'measurement_template_ids': [Command.clear()], 'name': 'Waistcoat'})
        garment._ensure_measurement_templates()
        self.assertFalse(garment.measurement_template_ids)
        self.assertFalse(garment.measurement_type_ids)
