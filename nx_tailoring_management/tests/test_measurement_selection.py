from odoo import Command, fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.tools.convert import convert_file


@tagged('post_install', '-at_install', 'measurement_selection')
class TestMeasurementSelection(TransactionCase):
    def test_gents_default_repair_restores_nine_without_changing_other_profiles(self):
        self.env['tailoring.measurement.template']._sync_required_measurement_defaults()
        profile = self._profile()
        others = self.env['tailoring.measurement.template.line'].search([('template_id', '!=', profile.id)])
        before_others = others.read(['default_checked', 'active', 'required', 'sequence'])
        self.env['ir.model.data'].search([
            ('module', '=', 'nx_tailoring_management'), ('name', '=', 'gents_nine_defaults_revision_2'),
        ]).unlink()
        core = profile.line_ids.filtered(lambda row: row.english_label == 'Kameez Length')
        core.write({'default_checked': False, 'active': False})
        saved = self._line()
        before_values = saved.measurement_line_ids.read(['value', 'selected', 'unit', 'write_date'])
        self.env['tailoring.measurement.template']._correct_gents_nine_defaults(revision=2)
        selected = self._line().measurement_line_ids.filtered('selected')
        self.assertEqual(len(selected.filtered(lambda row: row.measurement_group == 'Kameez')), 7)
        self.assertEqual(len(selected.filtered(lambda row: row.measurement_group == 'Shalwar')), 2)
        self.assertEqual(others.read(['default_checked', 'active', 'required', 'sequence']), before_others)
        self.assertEqual(saved.measurement_line_ids.read(['value', 'selected', 'unit', 'write_date']), before_values)

    def test_suit_panel_inch_input_rounds_without_rewriting_history(self):
        line = self._line()
        value = line.measurement_line_ids[0]
        for entered, expected_val, expected_display in [
            (24, 24, '24'),
            (24.5, 24.5, '24 1/2'),
            (40.50, 40.5, '40 1/2'),
            (36.50, 36.5, '36 1/2'),
            (40.22, 40.22, '40.22'),
            (40.25, 40.25, '40.25'),
            (40.75, 40.75, '40.75'),
            (40.00, 40, '40'),
        ]:
            value.inch_value = entered
            self.assertEqual(value.value, expected_val)
            self.assertEqual(value.value_display, expected_display)
        value.value = 24.25  # Historical precision remains intact until edited.
        value.selected = False
        self.assertEqual(value.value, 24.25)
        self.assertEqual(value.value_display, '24.25')
        with self.assertRaises(ValidationError), self.cr.savepoint():
            value.inch_value = -1
        with self.assertRaises(ValidationError), self.cr.savepoint():
            value.inch_value = -0.01

    def test_suit_panel_inch_input_converts_centimeters(self):
        value = self._line().measurement_line_ids[0]
        value.value = 24.2
        value.action_convert_unit()
        self.assertEqual(value.unit, 'cm')
        self.assertAlmostEqual(value.inch_value, 24.2, places=1)
        value.inch_value = 25.5
        self.assertEqual(value.unit, 'cm')
        self.assertAlmostEqual(value.value, 64.77, places=4)

    def test_suit_reference_is_scoped_to_composite_suits(self):
        self.assertTrue(self._line().show_measurement_guide)
        self.assertTrue(self._line('ladies').show_measurement_guide)
        self.assertTrue(self._line().gents_measurement_input)
        self.assertFalse(self._line('ladies').gents_measurement_input)
        coat = self.env.ref('nx_tailoring_management.garment_coat')
        self.assertFalse(self._line(garment=coat).show_measurement_guide)

    def _line(self, gender='gents', garment=None, partner=None):
        garment = garment or self.env.ref('nx_tailoring_management.garment_shalwar_kameez_' + gender)
        order_vals = {
            'customer_name': partner.name if partner else 'Selection Test Customer',
            'customer_phone': partner.phone if partner else '03001234567',
            'gender': gender, 'garment_type_id': garment.id, 'delivery_date': fields.Date.today(),
            'suit_details': 'Existing instructions retained',
        }
        if partner:
            order_vals['partner_id'] = partner.id
        order = self.env['tailoring.order'].create(order_vals)
        return self.env['tailoring.order.line'].create({'order_id': order.id, 'garment_type_id': garment.id, 'price_unit': 250.0})

    def _profile(self, gender='gents'):
        return self.env.ref('nx_tailoring_management.measurement_profile_shalwar_kameez_' + gender)

    def test_exact_gents_nine_and_ladies_ten_defaults(self):
        for gender in ('gents', 'ladies'):
            line = self._line(gender)
            selected = line.measurement_line_ids.filtered('selected')
            self.assertEqual(len(selected), 9 if gender == 'gents' else 10)
            if gender == 'gents':
                self.assertEqual(selected.sorted('measurement_sequence').mapped('measurement_label'), [
                    'Kameez Length', 'Chest', 'Sleeve Length', 'Shoulder / Teera', 'Collar', 'Waist',
                    'Daman / Hem', 'Shalwar Length', 'Bottom / Paancha',
                ])
                self.assertEqual(selected.sorted('measurement_sequence').mapped('measurement_urdu'), [
                    'لمبائی', 'چھاتی', 'بازو', 'تیرا', 'کالر', 'کمر', 'دامن', 'شلوار لمبائی', 'پائنچہ',
                ])
                self.assertTrue(all(selected.mapped('measurement_required')))
                self.assertFalse(any((line.measurement_line_ids - selected).mapped('measurement_required')))
                self.assertEqual(len(selected.filtered(lambda row: row.measurement_group == 'Kameez')), 7)
                self.assertEqual(len(selected.filtered(lambda row: row.measurement_group == 'Shalwar')), 2)
            else:
                self.assertEqual(selected.sorted('measurement_sequence').mapped('measurement_label'), [
                    'Neck', 'Shoulder', 'Armhole', 'Sleeve Length', 'Bicep / Arm Circumference',
                    'Chest / Bust', 'Waist', 'Hip', 'Shalwar Length', 'Bottom / Paancha',
                ])
                self.assertEqual(selected.sorted('measurement_sequence').mapped('measurement_urdu'), [
                    'گلا', 'کندھا', 'آرم ہول', 'بازو کی لمبائی', 'بازو کا گھیر',
                    'چھاتی', 'کمر', 'کولہے', 'شلوار کی لمبائی', 'پائنچہ',
                ])
                self.assertEqual(len(selected.filtered(lambda row: row.measurement_group == 'Kameez')), 8)
                self.assertEqual(len(selected.filtered(lambda row: row.measurement_group == 'Shalwar')), 2)

            self.assertFalse(any(line.measurement_line_ids.mapped('value')))
            extras = line.measurement_line_ids - selected
            if gender == 'ladies':
                self.assertIn('Kameez Length', extras.mapped('measurement_label'))
                self.assertIn('Daman / Hem', extras.mapped('measurement_label'))
            self.assertTrue(all(not row.selected for row in extras))

    def test_gents_history_values_do_not_override_new_checkbox_defaults(self):
        previous = self._line()
        collar = previous.measurement_line_ids.filtered(lambda row: row.measurement_label == 'Collar')
        optional = previous.measurement_line_ids.filtered(lambda row: row.measurement_label == 'Bicep')
        collar.write({'value': 15, 'selected': False})
        optional.write({'value': 14, 'selected': True})
        before = previous.measurement_line_ids.read(['value', 'selected', 'unit'])
        new = self._line()
        selected = new.measurement_line_ids.filtered('selected')
        self.assertEqual(len(selected), 9)
        self.assertTrue(all(selected.mapped('measurement_required')))
        new_optional = new.measurement_line_ids.filtered(lambda row: row.measurement_label == 'Bicep')
        self.assertFalse(new_optional.selected)
        self.assertEqual(new_optional.value, 14)
        new_optional.selected = True
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertTrue(new_optional.selected)
        self.assertEqual(previous.measurement_line_ids.read(['value', 'selected', 'unit']), before)
        self.env['tailoring.measurement.template']._sync_required_measurement_defaults()
        self.assertTrue(all(self._profile().line_ids.filtered('default_checked').mapped('required')))

    def test_additional_selection_and_value_survive_reopen_and_deselection(self):
        line = self._line()
        value = line.measurement_line_ids.filtered(lambda row: row.measurement_label == 'Bicep')
        self.assertFalse(value.selected)
        value.write({'selected': True, 'value': 14.25})
        self.env.flush_all()
        self.env.invalidate_all()
        value = self.env['tailoring.measurement.line'].browse(value.id)
        self.assertEqual((value.selected, value.value, value.unit), (True, 14.25, 'inch'))
        value.selected = False
        line._initialize_configuration()
        self.assertEqual((value.selected, value.value), (False, 14.25))
        value.selected = True
        self.assertEqual(value.value, 14.25)

    def test_gents_nine_labels_and_group_counts(self):
        line = self._line()
        selected = line.measurement_line_ids.filtered('selected').sorted('measurement_sequence')
        self.assertEqual(selected.mapped('measurement_urdu'), [
            'لمبائی', 'چھاتی', 'بازو', 'تیرا', 'کالر', 'کمر', 'دامن',
            'شلوار لمبائی', 'پائنچہ',
        ])
        self.assertEqual(len(selected.filtered(lambda row: row.measurement_group == 'Kameez')), 7)
        self.assertEqual(len(selected.filtered(lambda row: row.measurement_group == 'Shalwar')), 2)
        self.assertFalse(any(selected.mapped('value')))

    def test_gents_correction_backup_and_later_edits_are_preserved(self):
        import json
        import base64
        profile = self._profile()
        attachments = self.env['ir.attachment'].search([
            ('res_model', '=', profile._name), ('res_id', '=', profile.id),
            ('name', '=', 'Gents measurement defaults before nine-field correction.json'),
        ])
        self.assertEqual(len(attachments), 1)
        backup = json.loads(base64.b64decode(attachments.datas))
        self.assertTrue(all('required' in row and 'default_checked' in row for row in backup))
        profile.line_ids[0].default_checked = False
        line = self._line()
        line.measurement_line_ids[0].write({'value': 41.25, 'selected': False})
        before = line.measurement_line_ids.read(['selected', 'value', 'unit', 'write_date'])
        entries = self.env['tailoring.measurement.template.line'].with_context(active_test=False).search([])
        settings = entries.read(['default_checked', 'required', 'sequence', 'english_label', 'urdu_label'])
        for unused in range(2):
            self.env['tailoring.measurement.template']._correct_gents_nine_defaults()
        self.assertEqual(line.measurement_line_ids.read(['selected', 'value', 'unit', 'write_date']), before)
        self.assertEqual(entries.read(['default_checked', 'required', 'sequence', 'english_label', 'urdu_label']), settings)
        self.assertEqual(len(attachments.exists()), 1)

    def test_configuration_changes_only_future_orders_and_required_is_independent(self):
        line = self._line()
        entry = self._profile().line_ids.filtered(lambda row: row.english_label == 'Kameez Length')
        self.assertTrue(entry.required)
        self.assertTrue(entry.default_checked)
        before = line.measurement_line_ids.read(['selected', 'value', 'unit'])
        entry.default_checked = False
        line._initialize_configuration()
        self.assertEqual(line.measurement_line_ids.read(['selected', 'value', 'unit']), before)
        future = self._line()
        self.assertFalse(future.measurement_line_ids.filtered(lambda row: row.template_line_id == entry).selected)
        self.assertTrue(entry.required)
        self.assertEqual(len(self._line('ladies').measurement_line_ids.filtered('selected')), 10)

    def test_profiles_reuse_definitions_and_other_garments_are_unchanged(self):
        waistcoat = self.env.ref('nx_tailoring_management.garment_waistcoat')
        line = self._line(garment=waistcoat)
        # Waistcoat Classic added Moora as an optional configured dimension.
        # Existing enabled measurements retain their original defaults.
        moora = line.measurement_line_ids.filtered(lambda row: row.measurement_label == 'Moora')
        self.assertTrue(moora)
        self.assertFalse(moora.selected)
        self.assertTrue(all((line.measurement_line_ids - moora).mapped('selected')))
        original = self.env.ref('nx_tailoring_management.measurement_template_kameez')
        profile = self._profile()
        self.assertFalse(original.line_ids & profile.line_ids)
        self.assertEqual(set(original.line_ids.measurement_type_id.ids), set(profile.line_ids.filtered(
            lambda row: row.group_id == original.line_ids[0].group_id).measurement_type_id.ids))
        self.assertTrue(all(original.line_ids.mapped('default_checked')))
        self.assertNotEqual(profile, self._profile('ladies'))

    def test_custom_definition_and_bilingual_labels(self):
        profile = self._profile()
        definition = self.env['tailoring.measurement.type'].create({'name': 'Client Fitting Width', 'urdu_label': 'فٹنگ کی چوڑائی'})
        self.env['tailoring.measurement.template.line'].create({
            'template_id': profile.id, 'group_id': profile.line_ids[0].group_id.id,
            'measurement_type_id': definition.id,
            'required': False, 'sequence': 5,
        })
        line = self._line()
        value = line.measurement_line_ids.filtered(lambda row: row.measurement_type_id == definition)
        self.assertFalse(value.selected)
        self.assertEqual(value.measurement_urdu, 'فٹنگ کی چوڑائی')
        self.assertEqual(line.measurement_line_ids.filtered(
            lambda row: row.measurement_label == 'Shoulder / Teera').measurement_urdu, 'تیرا')

    def test_repeated_initialization_preserves_configuration_and_history(self):
        profile = self._profile()
        profile.line_ids[0].write({'default_checked': not profile.line_ids[0].default_checked, 'urdu_label': 'صارف کی پیمائش'})
        line = self._line()
        line.measurement_line_ids[0].write({'value': 40.75, 'selected': False})
        before_values = line.measurement_line_ids.read(['value', 'selected', 'unit', 'write_date'])
        before_entries = profile.with_context(active_test=False).line_ids.read(['default_checked', 'required', 'urdu_label', 'sequence'])
        models = ['tailoring.measurement.type', 'tailoring.measurement.template', 'tailoring.measurement.template.line']
        counts = {model: self.env[model].with_context(active_test=False).search_count([]) for model in models}
        for unused in range(2):
            convert_file(self.env, 'nx_tailoring_management', 'data/measurement_selection_data.xml', {}, mode='update', noupdate=False)
        self.assertEqual(line.measurement_line_ids.read(['value', 'selected', 'unit', 'write_date']), before_values)
        self.assertEqual(profile.with_context(active_test=False).line_ids.read(['default_checked', 'required', 'urdu_label', 'sequence']), before_entries)
        self.assertEqual({model: self.env[model].with_context(active_test=False).search_count([]) for model in models}, counts)

    def test_duplicate_order_retains_existing_fresh_measurement_behavior(self):
        line = self._line()
        size = line.measurement_line_ids.filtered(lambda row: row.measurement_label == 'Bicep')
        size.write({'selected': True, 'value': 13.75})
        income = self.env['account.account'].create({'name': 'Selection Test Sales', 'code': 'NXSEL700', 'account_type': 'income'})
        receivable = self.env['account.account'].create({
            'name': 'Selection Test Receivable', 'code': 'NXSEL110', 'account_type': 'asset_receivable', 'reconcile': True,
        })
        journal = self.env['account.journal'].create({
            'name': 'Selection Test Sales', 'code': 'NXSL', 'type': 'sale', 'default_account_id': income.id,
        })
        line.partner_id.property_account_receivable_id = receivable
        line.garment_type_id.product_id.write({'property_account_income_id': income.id, 'taxes_id': [Command.clear()]})
        duplicate = line.order_id.with_context(default_journal_id=journal.id).copy()
        copied = duplicate.order_line_ids.measurement_line_ids.filtered(lambda row: row.measurement_label == 'Bicep')
        self.assertEqual((copied.selected, copied.value), (False, 13.75))
        self.assertNotEqual(copied.id, size.id)
        copied.write({'selected': True, 'value': 14.25})
        self.assertTrue(size.selected)
        self.assertEqual(size.value, 13.75)

    def test_ladies_custom_configuration_is_preserved_when_profile_is_initialized(self):
        original = self._profile('ladies')
        definition = self.env['tailoring.measurement.type'].create({'name': 'Client Ladies Fitting Detail'})
        entry = self.env['tailoring.measurement.template.line'].create({
            'template_id': original.id, 'group_id': original.line_ids[0].group_id.id,
            'measurement_type_id': definition.id, 'english_label': 'Client Ladies Detail',
            'urdu_label': 'خواتین کی مخصوص پیمائش', 'required': True, 'sequence': 999, 'unit': 'cm',
        })
        line = self._line('ladies')
        saved = line.measurement_line_ids.filtered(lambda row: row.template_line_id == entry)
        saved.write({'selected': True, 'value': 11.5})
        before = saved.read(['value', 'selected', 'unit', 'write_date'])
        # Simulate an existing client profile before the new initializer's XML ID.
        self.env['ir.model.data'].search([
            ('module', '=', 'nx_tailoring_management'), ('name', '=', 'measurement_profile_shalwar_kameez_ladies'),
        ]).unlink()
        self.env['tailoring.measurement.template']._ensure_shalwar_kameez_default_profiles()
        profile = self._profile('ladies')
        copied = profile.line_ids.filtered(lambda row: row.measurement_type_id == definition)
        self.assertNotEqual(profile, original)
        self.assertEqual((copied.english_label, copied.urdu_label, copied.required, copied.sequence, copied.unit),
                         ('Client Ladies Detail', 'خواتین کی مخصوص پیمائش', False, 999, 'cm'))
        self.assertFalse(copied.default_checked)
        self.assertEqual(saved.read(['value', 'selected', 'unit', 'write_date']), before)

    def test_explicit_history_application_enables_filled_additional_measurements(self):
        source = self._line()
        previous = source.measurement_line_ids.filtered(lambda row: row.measurement_label == 'Bicep')
        previous.write({'value': 14.75, 'selected': True})
        source.save_as_measurement_template = True
        target = self._line()
        current = target.measurement_line_ids.filtered(lambda row: row.measurement_label == 'Bicep')
        self.assertEqual((current.selected, current.value), (False, 14.75))
        target.action_load_measurements()
        self.assertEqual((current.selected, current.value), (True, 14.75))

    def test_coat_exact_eight_in_reference_order(self):
        coat = self.env.ref('nx_tailoring_management.garment_coat')
        line = self._line(garment=coat)
        selected = line.measurement_line_ids.filtered('selected').sorted('measurement_sequence')
        self.assertEqual(selected.mapped('measurement_label'), [
            'Chest', 'Waist', 'Hip', 'Shoulder', 'Sleeve Opening', 'Sleeve Length', 'Back Length', 'Front Length',
        ])
        self.assertEqual(selected.mapped('measurement_urdu'), [
            'چھاتی', 'کمر', 'کولہے', 'کندھا', 'آستین کا کھلاؤ', 'بازو کی لمبائی', 'پچھلی لمبائی', 'اگلی لمبائی',
        ])
        self.assertFalse(any(line.measurement_line_ids.mapped('value')))
        extras = line.measurement_line_ids - selected
        self.assertIn('Neck', extras.mapped('measurement_label'))
        self.assertTrue(all(not row.selected for row in extras))
        self.assertEqual(len(line.measurement_line_ids), len(set(line.measurement_line_ids.mapped('measurement_key'))))

    def test_coat_reference_input_is_scoped_and_preserves_historical_precision(self):
        line = self._line(garment=self.env.ref('nx_tailoring_management.garment_coat'))
        self.assertTrue(line.coat_measurement_input)
        self.assertFalse(self._line().coat_measurement_input)
        self.assertFalse(self._line('ladies').coat_measurement_input)
        value = line.measurement_line_ids[0]
        value.value = 40.25
        value.selected = False
        self.assertEqual(value.value, 40.25)
        value.inch_value = 33.5
        self.assertEqual(value.value, 33.5)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            value.inch_value = -0.1

    def test_coat_reference_labels_preserve_custom_wording_and_saved_values(self):
        profile = self.env.ref('nx_tailoring_management.measurement_profile_coat')
        shoulder = self.env.ref('nx_tailoring_management.measurement_profile_coat_shoulder')
        sleeve = self.env.ref('nx_tailoring_management.measurement_profile_coat_sleeve_opening')
        self.env['ir.model.data'].search([
            ('module', '=', 'nx_tailoring_management'), ('name', '=', 'coat_reference_labels_revision_1'),
        ]).unlink()
        shoulder.urdu_label = 'صارف کا کندھا'
        sleeve.urdu_label = 'بازو کا کھلاؤ'
        line = self._line(garment=self.env.ref('nx_tailoring_management.garment_coat'))
        line.measurement_line_ids[0].value = 40.25
        before = line.measurement_line_ids.read(['value', 'unit', 'selected', 'write_date'])
        others = self.env['tailoring.measurement.template.line'].search([('template_id', '!=', profile.id)])
        other_labels = others.read(['urdu_label', 'required', 'default_checked'])
        self.env['tailoring.measurement.template']._update_coat_reference_labels()
        self.assertEqual(shoulder.urdu_label, 'صارف کا کندھا')
        self.assertEqual(sleeve.urdu_label, 'آستین کا کھلاؤ')
        self.assertEqual(line.measurement_line_ids.read(['value', 'unit', 'selected', 'write_date']), before)
        self.assertEqual(others.read(['urdu_label', 'required', 'default_checked']), other_labels)
        sleeve.urdu_label = 'صارف کا کھلاؤ'
        self.env['tailoring.measurement.template']._update_coat_reference_labels()
        self.assertEqual(sleeve.urdu_label, 'صارف کا کھلاؤ')

    def test_coat_selection_and_configuration_preserve_saved_values(self):
        coat = self.env.ref('nx_tailoring_management.garment_coat')
        line = self._line(garment=coat)
        neck = line.measurement_line_ids.filtered(lambda row: row.measurement_label == 'Neck')
        neck.write({'selected': True, 'value': 15.25})
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertEqual((neck.selected, neck.value), (True, 15.25))
        neck.selected = False
        profile = self.env.ref('nx_tailoring_management.measurement_profile_coat')
        waist = profile.line_ids.filtered(lambda row: row.english_label == 'Waist')
        required = waist.required
        waist.default_checked = False
        line._initialize_configuration()
        self.assertEqual((neck.selected, neck.value), (False, 15.25))
        self.assertTrue(line.measurement_line_ids.filtered(lambda row: row.measurement_label == 'Waist').selected)
        self.assertFalse(self._line(garment=coat).measurement_line_ids.filtered(lambda row: row.measurement_label == 'Waist').selected)
        self.assertEqual(waist.required, required)

    def test_coat_initializer_is_idempotent_and_other_profiles_unchanged(self):
        line = self._line(garment=self.env.ref('nx_tailoring_management.garment_coat'))
        line.measurement_line_ids[0].value = 40.5
        self.env.ref('nx_tailoring_management.measurement_profile_coat').line_ids[0].default_checked = False
        fields_to_check = ['value', 'selected', 'unit', 'write_date']
        before = line.measurement_line_ids.read(fields_to_check)
        entries = self.env['tailoring.measurement.template.line'].with_context(active_test=False).search([])
        configured = entries.read(['template_id', 'default_checked', 'required', 'english_label', 'urdu_label', 'sequence', 'unit'])
        types = self.env['tailoring.measurement.type'].with_context(active_test=False).search([])
        for unused in range(2):
            self.env['tailoring.measurement.template']._ensure_coat_default_profile()
        self.assertEqual(line.measurement_line_ids.read(fields_to_check), before)
        self.assertEqual(entries.read(['template_id', 'default_checked', 'required', 'english_label', 'urdu_label', 'sequence', 'unit']), configured)
        self.assertEqual(self.env['tailoring.measurement.type'].with_context(active_test=False).search([]), types)

    def test_exact_ladies_shalwar_kameez_measurement_design(self):
        """Verify Ladies Shalwar Kameez measurement configuration matches exact reference design."""
        self.env['ir.model.data'].search([
            ('module', '=', 'nx_tailoring_management'),
            ('name', '=', 'ladies_ten_defaults_revision_1'),
        ]).unlink()
        self.env['tailoring.measurement.template']._correct_ladies_ten_defaults()

        line = self._line('ladies')
        self.assertTrue(line.show_measurement_guide)

        selected = line.measurement_line_ids.filtered('selected')
        self.assertEqual(len(selected), 10, "Ladies Shalwar Kameez must have exactly 10 default checked measurements.")

        kameez = selected.filtered(lambda row: row.measurement_group == 'Kameez').sorted('measurement_sequence')
        self.assertEqual(len(kameez), 8, "Kameez must have exactly 8 default checked measurements.")
        self.assertEqual(kameez.mapped('measurement_label'), [
            'Neck', 'Shoulder', 'Armhole', 'Sleeve Length', 'Bicep / Arm Circumference',
            'Chest / Bust', 'Waist', 'Hip',
        ])
        self.assertEqual(kameez.mapped('measurement_urdu'), [
            'گلا', 'کندھا', 'آرم ہول', 'بازو کی لمبائی', 'بازو کا گھیر',
            'چھاتی', 'کمر', 'کولہے',
        ])

        shalwar = selected.filtered(lambda row: row.measurement_group == 'Shalwar').sorted('measurement_sequence')
        self.assertEqual(len(shalwar), 2, "Shalwar must have exactly 2 default checked measurements.")
        self.assertEqual(shalwar.mapped('measurement_label'), ['Shalwar Length', 'Bottom / Paancha'])
        self.assertEqual(shalwar.mapped('measurement_urdu'), ['شلوار کی لمبائی', 'پائنچہ'])

        # Additional measurements (unchecked)
        extras = line.measurement_line_ids - selected
        self.assertTrue(all(not row.selected for row in extras))
        self.assertIn('Kameez Length', extras.mapped('measurement_label'))
        self.assertIn('Daman / Hem', extras.mapped('measurement_label'))

        # Decimal values & one-decimal precision
        kameez[0].inch_value = 15.0
        kameez[1].inch_value = 17.5
        self.assertEqual(kameez[0].value, 15.0)
        self.assertEqual(kameez[1].value, 17.5)

        # Gents Shalwar Kameez remains untouched
        gents_line = self._line('gents')
        gents_selected = gents_line.measurement_line_ids.filtered('selected')
        self.assertEqual(len(gents_selected), 9, "Gents Shalwar Kameez defaults must remain strictly untouched.")

    def test_pant_default_profile_and_dynamic_configuration(self):
        """Verify Pant profile initializes 11 configurable defaults, assigns diagram, and updates dynamically."""
        self.env['tailoring.measurement.template']._ensure_pant_default_profile()
        pant = self.env.ref('nx_tailoring_management.garment_pant')
        self.assertTrue(bool(pant.measurement_diagram), "Pant garment must have default measurement diagram assigned.")
        profile = self.env.ref('nx_tailoring_management.measurement_profile_pant')
        self.assertIn(profile, pant.measurement_template_ids)

        line = self._line(garment=pant)
        self.assertTrue(line.pant_measurement_input)
        self.assertEqual(line.garment_guide_image, 'pant_measurement_guide.png')

        selected = line.measurement_line_ids.filtered('selected').sorted('measurement_sequence')
        self.assertEqual(len(selected), 11, "Pant must have exactly 11 default checked measurements.")

        expected_labels = [
            'Waist', 'Hip / Seat', 'Outseam / Full Length', 'Inseam',
            'Thigh', 'Knee', 'Bottom Opening', 'Front Rise', 'Back Rise',
            'Belt / Waistband', 'Pleat / Front Style',
        ]
        self.assertEqual(selected.mapped('measurement_label'), expected_labels)

        # 7 required, 4 optional
        required = selected.filtered('measurement_required')
        self.assertEqual(len(required), 7)
        self.assertEqual(required.mapped('measurement_label'), [
            'Waist', 'Hip / Seat', 'Outseam / Full Length', 'Inseam', 'Thigh', 'Knee', 'Bottom Opening',
        ])
        optional = selected - required
        self.assertEqual(len(optional), 4)

        # Dynamic configuration reflection from Configuration menu
        waist_line = profile.line_ids.filtered(lambda row: row.english_label == 'Waist')
        waist_line.write({'urdu_label': 'صارف کی کمر'})
        self.assertEqual(selected[0].measurement_urdu, 'صارف کی کمر')

        # Decimal measurement handling (.50 = 1/2)
        selected[0].inch_value = 34.50
        self.assertEqual(selected[0].value, 34.5)
        self.assertEqual(selected[0].value_display, '34 1/2')

    def test_shirt_default_profile_and_dynamic_configuration(self):
        """Verify Shirt profile initializes 12 configurable defaults, assigns diagram, and updates dynamically."""
        self.env['tailoring.measurement.template']._ensure_shirt_default_profile()
        shirt = self.env.ref('nx_tailoring_management.garment_shirt')
        self.assertTrue(bool(shirt.measurement_diagram), "Shirt garment must have default measurement diagram assigned.")
        profile = self.env.ref('nx_tailoring_management.measurement_profile_shirt')
        self.assertIn(profile, shirt.measurement_template_ids)

        line = self._line(garment=shirt)
        self.assertTrue(line.shirt_measurement_input)
        self.assertEqual(line.garment_guide_image, 'shirt_measurement_guide.png')

        selected = line.measurement_line_ids.filtered('selected').sorted('measurement_sequence')
        self.assertEqual(len(selected), 12, "Shirt must have exactly 12 default checked measurements.")

        expected_labels = [
            'Shirt Length', 'Chest', 'Waist', 'Shoulder', 'Sleeve Length',
            'Collar / Neck Size', 'Cuff', 'Armhole', 'Front (Placket)',
            'Collar Height', 'Hem / Hip', 'Pocket Height / Position',
        ]
        self.assertEqual(selected.mapped('measurement_label'), expected_labels)

        # 7 required, 5 optional
        required = selected.filtered('measurement_required')
        self.assertEqual(len(required), 7)
        self.assertEqual(required.mapped('measurement_label'), [
            'Shirt Length', 'Chest', 'Waist', 'Shoulder', 'Sleeve Length', 'Collar / Neck Size', 'Cuff',
        ])
        optional = selected - required
        self.assertEqual(len(optional), 5)
        self.assertEqual(optional.mapped('measurement_label'), [
            'Armhole', 'Front (Placket)', 'Collar Height', 'Hem / Hip', 'Pocket Height / Position',
        ])

        # Dynamic configuration reflection from Configuration menu
        chest_line = profile.line_ids.filtered(lambda row: row.english_label == 'Chest')
        chest_line.write({'urdu_label': 'سینہ خصوصی'})
        self.assertEqual(selected[1].measurement_urdu, 'سینہ خصوصی')

        # Decimal measurement handling (.50 = 1/2)
        selected[0].inch_value = 30.50
        self.assertEqual(selected[0].value, 30.5)
        self.assertEqual(selected[0].value_display, '30 1/2')

        # Customer measurement saving and loading on repeat order
        for req in required:
            if req != selected[0]:
                req.value = 25.0
        line.action_save_customer_measurements()
        customer_profile = self.env['tailoring.customer.measurement.profile'].search([
            ('partner_id', '=', line.partner_id.id),
            ('garment_type_id', '=', shirt.id),
        ], limit=1)
        self.assertTrue(customer_profile, "Customer measurement revision must be created for Shirt.")

        # Repeat order automatically inherits saved measurements
        repeat_line = self._line(garment=shirt, partner=line.partner_id)
        repeat_selected = repeat_line.measurement_line_ids.filtered('selected').sorted('measurement_sequence')
        self.assertEqual(repeat_selected[0].value, 30.5)


