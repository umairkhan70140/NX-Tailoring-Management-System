from lxml import html
from odoo.tools.profiler import Profiler
from odoo.addons.nx_tailoring_management.models.classic_interface import _classic_references
from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'classic_interface')
class TestClassicInterface(TransactionCase):
    @staticmethod
    def _printed_value(box):
        # Stacked numerator/denominator nodes represent their aria-labelled value.
        copy = html.fromstring(html.tostring(box))
        for fraction in copy.xpath('.//*[@aria-label and (contains(@class,"nx_tailor_stacked_fraction") or contains(@class,"nx_report_half"))]'):
            label = fraction.get('aria-label')
            for child in list(fraction):
                fraction.remove(child)
            fraction.text = label
        return ' '.join(''.join(copy.itertext()).split())

    def _line(self, garment=None):
        garment = garment or self.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents')
        order = self.env['tailoring.order'].create({
            'customer_name': 'Classic Test', 'customer_phone': '03009991234',
            'gender': 'gents', 'garment_type_id': garment.id, 'delivery_date': fields.Date.today(),
        })
        return self.env['tailoring.order.line'].create({'order_id': order.id, 'garment_type_id': garment.id})

    def test_nineteen_values_modes_and_notes(self):
        line = self._line()
        self.assertTrue(line.classic_available)
        self.assertEqual(line.interface_mode, 'classic')
        rows = line._classic_measurement_rows()
        self.assertEqual(len(rows), 9)
        self.assertEqual(sum(row['boxes'] for row in rows), 19)
        self.assertEqual(len(line.measurement_line_ids.filtered('selected')), 9)
        self.assertTrue(all(row['measurement'] for row in rows))
        expected = {}
        for index, row in enumerate(rows):
            m = row['measurement']
            vals = {'inch_input': str(30 + index) + ' 1/2', 'measurement_2': str(50 + index)}
            if row['boxes'] == 3:
                vals['measurement_3'] = '401/2'
            m.write(vals)
            expected[m.id] = (m.inch_input, m.measurement_2, m.measurement_3)
        line.order_id.suit_details = 'Classic notes\nSecond line'
        ids = line.measurement_line_ids.ids
        for lang in ('ur', 'en'):
            for mode in ('modern', 'classic'):
                line.write({'measurement_lang': lang, 'interface_mode': mode})
                self.env.flush_all()
                self.env.invalidate_all()
                self.assertEqual(line.interface_mode, mode)
                self.assertEqual(line.measurement_lang, lang)
                self.assertEqual(line.measurement_line_ids.ids, ids)
                self.assertEqual(line.order_id.suit_details, 'Classic notes\nSecond line')
                for m in line.measurement_line_ids.filtered('classic_row'):
                    self.assertEqual((m.inch_input, m.measurement_2, m.measurement_3), expected[m.id])
        self.assertEqual(rows[7]['measurement'].measurement_3, '40 1/2')
        for invalid in ('-34', '-34 1/2', '1/0', 'invalid'):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                rows[0]['measurement'].inch_input = invalid

    def test_second_column_unrestricted_text(self):
        samples = ['"', "'", "''", "''''", '1"', '1/2', '33.5', 'ABC', '331/2', '  ABC / xyz  ', '-34', '<script>']
        for garment in ('garment_shalwar_kameez_gents', 'garment_waistcoat', 'garment_coat', 'garment_shirt', 'garment_pant'):
            line = self._line(self.env.ref('nx_tailoring_management.' + garment))
            for measurement in line.measurement_line_ids.filtered('measurement_applicable'):
                measurement.value_input = '34 1/2'
            measurement = line._classic_measurement_rows()[0]['measurement']
            for text in samples:
                measurement.measurement_2 = text
                for mode in ('modern', 'classic'):
                    line.interface_mode = mode
                    self.env.flush_all()
                    measurement.invalidate_recordset()
                    self.assertEqual(measurement.measurement_2, text)
                    self.assertEqual(measurement.value_input, '34 1/2')
                if garment != 'garment_shirt':
                    rendered = self.env['ir.qweb']._render('nx_tailoring_management.report_tailoring_tailor_receipt', {'docs': line})
                    doc = html.fromstring(rendered)
                    box = doc.xpath('//*[@data-measurement-box=$key]', key=line._classic_measurement_rows()[0]['key'])[0]
                    self.assertIn(text.strip(), self._printed_value(box))
                    self.assertFalse(box.xpath('.//script'))
            measurement.measurement_2 = '  ABC / xyz  '
            line.action_save_customer_measurements()
            self.assertTrue(any(v.get('measurement_2') == measurement.measurement_2 for v in line._customer_measurement_profile().values_snapshot))
            target = self.env['tailoring.order.line'].create({'order_id': line.order_id.id, 'garment_type_id': line.garment_type_id.id})
            self.assertEqual(target._classic_measurement_rows()[0]['measurement'].measurement_2, measurement.measurement_2)
            line.order_id.order_line_ids.fabric_line_ids.write({'custom_color': 'Test shade'})
            repeat = self.env['tailoring.order'].browse(line.order_id._create_repeat_order()['res_id']).order_line_ids[:1]
            self.assertEqual(repeat._classic_measurement_rows()[0]['measurement'].measurement_2, measurement.measurement_2)

    def test_category_validation_and_long_measurements(self):
        for garment in ('garment_shalwar_kameez_gents', 'garment_waistcoat', 'garment_coat', 'garment_shirt', 'garment_pant'):
            line = self._line(self.env.ref('nx_tailoring_management.' + garment))
            line.measurement_line_ids.write({'value_input': '', 'measurement_2': False})
            classic = line._category_measurements()
            self.assertTrue(classic)
            for index, measurement in enumerate(classic):
                text = ('100', '125', '33.5', '125 1/2')[index % 4]
                measurement.write({'value_input': text, 'measurement_2': '"\' ABC'})
                self.assertEqual(measurement.value_input, text)
            inactive = line.measurement_line_ids.filtered('measurement_applicable') - classic
            self.assertFalse(any(inactive.mapped('value')))
            line.action_save_customer_measurements()
            self.assertFalse(any('required measurements missing' in issue for issue in line.order_id._measurement_blocking_reasons()))
            required = line._category_required_measurements()
            if required:
                sample = required[0]
                old = sample.value_input
                sample.write({'value_input': '', 'selected': False})
                with self.assertRaises(UserError), self.cr.savepoint():
                    line.action_save_customer_measurements()
                sample.write({'value_input': old, 'selected': True})
            before = {m.id: (m.value_input, m.measurement_2) for m in line.measurement_line_ids}
            line.interface_mode = 'modern'
            modern_required = line._category_required_measurements()
            if any(not m.value for m in modern_required):
                with self.assertRaises(UserError), self.cr.savepoint():
                    line.action_save_customer_measurements()
            modern_required.write({'value_input': '125 1/2'})
            line.action_save_customer_measurements()
            # Shared compatible definitions are one value; Classic-only optional
            # records are not made mandatory in Modern.
            classic_only = classic - modern_required
            classic_only.write({'value_input': ''})
            line.action_save_customer_measurements()
            for measurement in classic_only:
                measurement.write({'value_input': before[measurement.id][0]})
            saved = {m.id: (m.value_input, m.measurement_2) for m in line.measurement_line_ids}
            for mode in ('classic', 'modern', 'classic'):
                line.interface_mode = mode
                self.env.flush_all()
                self.env.invalidate_all()
                self.assertEqual(saved, {m.id: (m.value_input, m.measurement_2) for m in line.measurement_line_ids})

    def test_form_save_category_validation_and_rollback(self):
        specification = {'id': {}, 'suit_details': {}}
        for garment in ('garment_shalwar_kameez_gents', 'garment_waistcoat', 'garment_coat', 'garment_shirt', 'garment_pant'):
            line = self._line(self.env.ref('nx_tailoring_management.' + garment))
            order = line.order_id
            line.measurement_line_ids.write({'value_input': ''})
            old_notes = order.suit_details
            with self.assertRaisesRegex(UserError, 'Missing Classic measurements') as failure:
                order.web_save({'suit_details': 'Must roll back'}, specification)
            if garment == 'garment_pant':
                self.assertIn('گوڈا', str(failure.exception))
                self.assertIn('پانچہ', str(failure.exception))
                self.assertNotIn('ران', str(failure.exception))
                self.assertNotIn('بیرونی لمبائی', str(failure.exception))
            self.assertEqual(order.suit_details, old_notes)
            classic = line._category_measurements()
            classic.write({'value_input': '125 1/2', 'measurement_2': "'' notation"})
            inactive = line.measurement_line_ids.filtered('measurement_applicable') - classic
            self.assertFalse(any(inactive.mapped('value')))
            order.web_save({'suit_details': 'Valid Classic save'}, specification)
            self.assertEqual(order.suit_details, 'Valid Classic save')
            required = line._category_required_measurements()[0]
            payload = {'order_line_ids': [fields.Command.update(line.id, {
                'measurement_line_ids': [fields.Command.update(required.id, {'value_input': '', 'selected': False})]})]}
            with self.assertRaisesRegex(UserError, 'Missing Classic measurements'):
                order.web_save(payload, specification)
            self.assertEqual(required.value_input, '125 1/2')
            line.interface_mode = 'modern'
            modern = line._category_required_measurements()
            modern[0].value_input = ''
            with self.assertRaisesRegex(UserError, 'Missing Modern measurements'):
                order.web_save({'suit_details': 'Invalid Modern save'}, specification)
            modern.write({'value_input': '100'})
            (classic - modern).write({'value_input': ''})
            order.web_save({'suit_details': 'Valid Modern save'}, specification)
            self.assertEqual(order.suit_details, 'Valid Modern save')
            self.assertEqual(required.measurement_2, "'' notation")

    def test_form_save_batch_is_atomic(self):
        valid, invalid = self._line(), self._line()
        valid._category_required_measurements().write({'value_input': '100'})
        invalid.measurement_line_ids.write({'value_input': ''})
        orders = valid.order_id | invalid.order_id
        previous = orders.mapped('suit_details')
        with self.assertRaisesRegex(UserError, 'Missing Classic measurements'):
            orders.web_save_multi([{'suit_details': 'First update'}, {'suit_details': 'Second update'}], {'id': {}})
        self.assertEqual(orders.mapped('suit_details'), previous)
        Order = self.env['tailoring.order']
        before = Order.search_count([])
        garment = self.env.ref('nx_tailoring_management.garment_pant')
        with self.assertRaisesRegex(UserError, 'Missing Classic measurements'):
            Order.web_save({
                'customer_name': 'Incomplete form creation', 'customer_phone': '03009874421',
                'gender': 'gents', 'garment_type_id': garment.id, 'delivery_date': fields.Date.today(),
                'order_line_ids': [fields.Command.create({'garment_type_id': garment.id})],
            }, {'id': {}})
        self.assertEqual(Order.search_count([]), before)

    def test_all_styles_and_printed_cells(self):
        line = self._line()
        schema = line.classic_schema
        vals = {flag['field']: True for flag in schema['flags']}
        vals['classic_shalwar_zip'] = True
        for row in schema['table']:
            vals.update({field: field for field in row['fields']})
        for group in schema['groups']:
            for option in group['options']:
                line[group['field']] = option['value']
                self.assertEqual(line[group['field']], option['value'])
            vals[group['field']] = group['options'][0]['value']
        line.write(vals)
        line.order_id.suit_details = 'Classic print notes'
        self.env.flush_all()
        self.env.invalidate_all()
        for field, value in vals.items():
            self.assertEqual(line[field], value)
        self.assertEqual(line._classic_copy_values()['classic_shalwar_zip'], True)
        self.assertEqual(len(schema['dropdowns']), 2)
        for dropdown in schema['dropdowns']:
            answer = line.style_answer_ids.filtered(lambda a: a.option_id.id == dropdown['option_id'])
            self.assertTrue(answer)
            answer.choice_id = answer.option_id.choice_ids[:1]
        rendered = self.env['ir.qweb']._render('nx_tailoring_management.report_tailoring_tailor_receipt', {'docs': line})
        self.assertIn('Classic print notes', rendered)
        doc = html.fromstring(rendered)
        self.assertEqual(len(doc.xpath('//*[@data-measurement-box]')), 9)
        self.assertEqual(len(doc.xpath('//*[@data-design-cell]')), 12)

        for row in schema['table']:
            for field in row['fields']:
                self.assertIn(field, rendered)
        line.interface_mode = 'modern'
        rendered = self.env['ir.qweb']._render('nx_tailoring_management.report_tailoring_tailor_receipt', {'docs': line})
        self.assertIn('nx_tailor_measurement_heading', rendered)
        self.assertNotIn('data-design-cell', rendered)

    def test_combined_print_notation_examples(self):
        combine = self.env['tailoring.measurement.line']._combine_tailor_print_values
        for primary, secondary, expected in [
                ('33', '"', '33"'), ('39', "'", "39'"), ('39', '1/2', '39 1/2'),
                ('39', False, '39'), ('', '"', '"'), ('', '', ''),
                ('33.5', 'ABC', '33.5 ABC'), ('39', '  note  ', '39  note  '),
                ('34 1/2', "''", "34 1/2''"), ('39 ', 'note', '39 note')]:
            self.assertEqual(combine(primary, secondary), expected)
        self.assertEqual(combine('39', '"', '41 1/2'), '39" 41 1/2')

    def test_measurements_and_design_only_on_tailor_copy(self):
        reports = [('report_tailoring_tailor_receipt', 'line'),
                   ('report_tailoring_customer_receipt', 'order'),
                   ('report_tailoring_counter_receipt', 'order')]
        for garment in ('garment_shalwar_kameez_gents', 'garment_waistcoat', 'garment_coat', 'garment_shirt', 'garment_pant'):
            line = self._line(self.env.ref('nx_tailoring_management.' + garment))
            for row in line._classic_measurement_rows():
                row['measurement'].write({'value_input': '33 1/2', 'measurement_2': '"'})
            schema = line.classic_schema
            if schema['flags']:
                line[schema['flags'][0]['field']] = True
                self.assertFalse(line[schema['flags'][-1]['field']])
            for group in schema['groups']:
                line[group['field']] = group['options'][0]['value']
            before = line.measurement_line_ids.read(['value', 'input_text', 'measurement_2', 'measurement_3', 'selected'])
            for language in ('ur', 'en'):
                line.measurement_lang = language
                for report, source in reports:
                    doc = html.fromstring(self.env['ir.qweb']._render('nx_tailoring_management.' + report, {'docs': line if source == 'line' else line.order_id}))
                    if source == 'order':
                        self.assertFalse(doc.xpath('//*[@data-nx-classic-two-column or @data-measurement-box or @data-selected-style]'))
                        self.assertFalse(doc.xpath('//table[contains(@class, "nx_tailor_measurements")]'))
                        continue
                    table = doc.xpath('//*[@data-nx-classic-two-column]')[0]
                    self.assertEqual(len(table.xpath('./thead/tr/th')), 2)
                    self.assertEqual(len(table.xpath('.//*[@data-measurement-box]')), len(line._classic_measurement_rows()))
                    self.assertFalse(table.xpath('.//input'))
                    self.assertNotIn('○', ''.join(table.itertext()))
                    if schema['flags']:
                        self.assertTrue(table.xpath('.//*[@data-selected-style=$key]', key=schema['flags'][0]['field']))
                        self.assertFalse(table.xpath('.//*[@data-selected-style=$key]', key=schema['flags'][-1]['field']))
                    if garment == 'garment_waistcoat':
                        self.assertEqual(len(table.xpath('.//*[@data-selected-style]')), 2)
                    if garment == 'garment_pant':
                        self.assertEqual(len(table.xpath('.//*[@data-selected-style]')), 5)
            self.assertEqual(line.measurement_line_ids.read(['value', 'input_text', 'measurement_2', 'measurement_3', 'selected']), before)
            line.interface_mode = 'modern'
            for report, source in reports:
                doc = html.fromstring(self.env['ir.qweb']._render('nx_tailoring_management.' + report, {'docs': line if source == 'line' else line.order_id}))
                self.assertFalse(doc.xpath('//*[@data-nx-classic-two-column]'))
                if source == 'order':
                    self.assertFalse(doc.xpath('//*[@data-measurement-box or @data-selected-style]'))
                else:
                    self.assertTrue(doc.xpath('//*[@data-measurement-box]'))

    def test_single_print_box_all_configured_garments(self):
        samples = [('33', '"', '33"'), ('39', "'", "39'"), ('39', '1/2', '39 1/2'),
                   ('39', False, '39'), ('', '"', '"')]
        garments = self.env['tailoring.garment.type'].search([])
        self.assertTrue(garments.filtered(lambda g: g.gender == 'ladies'))
        for garment in garments:
            order = self.env['tailoring.order'].create({
                'customer_name': 'Print Test ' + garment.name, 'customer_phone': '0300' + str(garment.id).zfill(7),
                'gender': 'ladies' if garment.gender == 'ladies' else 'gents',
                'garment_type_id': garment.id, 'delivery_date': fields.Date.today()})
            line = self.env['tailoring.order.line'].create({'order_id': order.id, 'garment_type_id': garment.id})
            modes = ('classic', 'modern') if line.classic_available else ('modern',)
            for mode in modes:
                line.interface_mode = mode
                measurements = (self.env['tailoring.measurement.line'].concat(*[r['measurement'] for r in line._classic_measurement_rows()])
                                if mode == 'classic' else line.measurement_line_ids.filtered('measurement_applicable').sorted('measurement_sequence'))
                measurements.write({'value_input': '', 'measurement_2': False, 'measurement_3': False, 'selected': True})
                for measurement, (primary, secondary, expected) in zip(measurements, samples):
                    measurement.write({'value_input': primary, 'measurement_2': secondary})
                before = measurements.read(['value', 'input_text', 'input_unit', 'measurement_2', 'measurement_3', 'selected'])
                for language in ('ur', 'en'):
                    line.measurement_lang = language
                    rendered = self.env['ir.qweb']._render('nx_tailoring_management.report_tailoring_tailor_receipt', {'docs': line})
                    doc = html.fromstring(rendered)
                    boxes = doc.xpath('//*[@data-measurement-box]')
                    expected_count = len(measurements) if mode == 'classic' else min(len(measurements), len(samples))
                    self.assertEqual(len(boxes), expected_count, (garment.name, mode))
                    for box, sample in zip(boxes, samples):
                        self.assertEqual(self._printed_value(box), sample[2], (garment.name, mode, language))
                        self.assertEqual(len(box.xpath('.//*[@class="nx_combined_measurement"]')), 1)
                        self.assertFalse(box.xpath('.//small'))
                    self.assertEqual(measurements.read(['value', 'input_text', 'input_unit', 'measurement_2', 'measurement_3', 'selected']), before)
                profile = line._sync_to_customer_measurement_profile()
                self.assertTrue(profile)
                sheet = html.fromstring(self.env['ir.qweb']._render('nx_tailoring_management.customer_measurement_sheet', {'docs': line.partner_id}))
                self.assertIn('39 1/2', [self._printed_value(box) for box in sheet.xpath('//*[@data-measurement-box]')])
    def test_history_preserves_extra_positions(self):
        line = self._line()
        for row in line._classic_measurement_rows():
            row['measurement'].write({'inch_input': '34 1/2', 'measurement_2': '33 1/2'})
        line._classic_measurement_rows()[7]['measurement'].measurement_3 = '40.5'
        line.action_save_customer_measurements()
        profile = line._customer_measurement_profile()
        self.assertTrue(profile)
        self.assertTrue(any(v.get('measurement_2') == '33 1/2' for v in profile.values_snapshot))
        target = self.env['tailoring.order.line'].create({'order_id': line.order_id.id, 'garment_type_id': line.garment_type_id.id})
        self.assertEqual(target._classic_measurement_rows()[0]['measurement'].measurement_2, '33 1/2')
        self.assertEqual(target._classic_measurement_rows()[7]['measurement'].measurement_3, '40.5')

    def test_other_garments_and_legacy_mode(self):
        for name in ('Other Gents Test',):
            line = self._line(self.env['tailoring.garment.type'].create({'name': name, 'gender': 'gents'}))
            self.assertFalse(line.classic_available)
            self.assertFalse(line.interface_mode)
            self.assertFalse(line.measurement_line_ids.filtered('classic_row'))
        historical = self._line()
        historical.interface_mode = False  # Existing rows have no stored mode after upgrade.
        self.assertFalse(historical.interface_mode)
        self.assertTrue(historical.classic_available)

    def test_company_protection(self):
        line = self._line()
        other = self.env['res.company'].create({'name': 'Classic Other Company'})
        user = self.env['res.users'].create({
            'name': 'Classic Restricted', 'login': 'classic_restricted_test',
            'company_id': other.id, 'company_ids': [(6, 0, other.ids)],
            'group_ids': [(6, 0, [self.env.ref('nx_tailoring_management.group_tailoring_user').id])],
        })
        shirt = self._line(self.env.ref('nx_tailoring_management.garment_shirt'))
        pant = self._line(self.env.ref('nx_tailoring_management.garment_pant'))
        for record in (line, line.measurement_line_ids[:1], shirt, shirt.measurement_line_ids[:1], pant, pant.measurement_line_ids[:1]):
            with self.assertRaises(AccessError), self.cr.savepoint():
                record.with_user(user).with_context(allowed_company_ids=other.ids).read()

    def test_waistcoat_classic_mapping_and_persistence(self):
        line = self._line(self.env.ref('nx_tailoring_management.garment_waistcoat'))
        self.assertTrue(line.classic_available)
        self.assertEqual(line.interface_mode, 'classic')
        rows = line._classic_measurement_rows()
        self.assertEqual([r['ur'] for r in rows], ['لمبائی','چھاتی','کمر','ہپ','تیرا','موڑا','گلا','کراس بیک'])
        self.assertEqual(sum(r['boxes'] for r in rows),16)
        for row in rows:
            self.assertTrue(row['measurement'])
            row['measurement'].write({'inch_input':'34 1/2','measurement_2':'33 1/2'})
        vals={f['field']:True for f in line.classic_schema['flags']}
        vals['wc_gala']='u'
        line.write(vals)
        line.interface_mode='modern'
        self.env.flush_all()
        self.env.invalidate_all()
        line.interface_mode='classic'
        self.assertEqual(line.wc_gala,'u')
        for row in line._classic_measurement_rows():
            self.assertEqual(row['measurement'].inch_input,'34 1/2')
            self.assertEqual(row['measurement'].measurement_2,'33 1/2')
        rendered=self.env['ir.qweb']._render('nx_tailoring_management.report_tailoring_tailor_receipt',{'docs':line})
        doc=html.fromstring(rendered)
        self.assertEqual(len(doc.xpath('//*[@data-measurement-box]')),8)
        self.assertNotIn('Design #',rendered)
        self.assertNotIn('Shalwar Zip',rendered)
        self.assertTrue(line._classic_copy_values()['wc_zip_pocket'])
        line.action_save_customer_measurements()
        self.assertTrue(any(v.get('measurement_2') == '33 1/2' for v in line._customer_measurement_profile().values_snapshot))
        line.fabric_line_ids.write({'custom_color': 'Test shade'})
        repeat_action = line.order_id._create_repeat_order()
        repeated = self.env['tailoring.order'].browse(repeat_action['res_id']).order_line_ids[:1]
        self.assertEqual(repeated.wc_gala, 'u')
        self.assertTrue(repeated.wc_zip_pocket)
        self.assertEqual(repeated._classic_measurement_rows()[0]['measurement'].measurement_2, '33 1/2')

    def test_other_gents_toggle_without_classic_layout(self):
        for name in ('Other Gents Toggle',):
            line=self._line(self.env['tailoring.garment.type'].create({'name': name, 'gender': 'gents'}))
            self.assertTrue(line.gents_toggle_available)
            self.assertFalse(line.classic_available)

    def test_coat_classic_persistence_history_repeat_and_print(self):
        line = self._line(self.env.ref('nx_tailoring_management.garment_coat'))
        self.assertTrue(line.classic_available)
        self.assertEqual(line.interface_mode, 'classic')
        rows = line._classic_measurement_rows()
        self.assertEqual([r['ur'] for r in rows], ['لمبائی','چھاتی','کمر','ہپ','آستین','تیرا','ہاف بیک','موڑا','کالر'])
        self.assertEqual(len(rows),9)
        self.assertEqual(len({r['measurement'].id for r in rows}),9)
        for row in rows:
            self.assertTrue(row['measurement'])
            row['measurement'].write({'inch_input':'34 1/2','measurement_2':'33 1/2'})
        for field,(_,choices) in line._coat_choice_map().items():
            for value in choices:
                line[field]=value
                self.env.flush_all()
                self.env.invalidate_all()
                self.assertEqual(line[field],value)
        line.write({'coat_gala':'sherwani','coat_damn':'gol','coat_style':'double','coat_buttons':'5'})
        for lang in ('ur','en'):
            for mode in ('classic','modern'):
                line.write({'measurement_lang':lang,'interface_mode':mode})
                self.assertEqual(line.coat_buttons,'5')
                self.assertEqual(line._classic_measurement_rows()[0]['measurement'].inch_input,'34 1/2')
        line.interface_mode='classic'
        rendered=self.env['ir.qweb']._render('nx_tailoring_management.report_tailoring_tailor_receipt',{'docs':line})
        self.assertEqual(len(html.fromstring(rendered).xpath('//*[@data-measurement-box]')),9)
        self.assertNotIn('Design #',rendered)
        self.assertNotIn('Shalwar Zip',rendered)
        line.action_save_customer_measurements()
        self.assertTrue(any(v.get('measurement_2')=='33 1/2' for v in line._customer_measurement_profile().values_snapshot))
        line.fabric_line_ids.write({'custom_color':'Test shade'})
        repeated=self.env['tailoring.order'].browse(line.order_id._create_repeat_order()['res_id']).order_line_ids[:1]
        self.assertEqual(repeated.coat_gala,'sherwani')
        self.assertEqual(repeated.coat_buttons,'5')
        self.assertEqual(repeated._classic_measurement_rows()[0]['measurement'].measurement_2,'33 1/2')

    def test_coat_additional_button_value(self):
        line = self._line(self.env.ref('nx_tailoring_management.garment_coat'))
        self.assertEqual(line.coat_button_value, 0)
        line.write({'coat_buttons': '4', 'coat_button_value': 7})
        for language in ('ur', 'en'):
            for mode in ('modern', 'classic'):
                line.write({'measurement_lang': language, 'interface_mode': mode})
                self.env.flush_all()
                line.invalidate_recordset()
                self.assertEqual((line.coat_buttons, line.coat_button_value), ('4', 7))
        self.assertEqual(line._classic_copy_values()['coat_button_value'], 7)

    def test_shirt_configuration_persistence_history_repeat_and_print(self):
        line = self._line(self.env.ref('nx_tailoring_management.garment_shirt'))
        self.assertTrue(line.classic_available)
        self.assertEqual(line.interface_mode, 'classic')
        original_ids = line.measurement_line_ids.ids
        rows = line._classic_measurement_rows()
        self.assertEqual([r['ur'] for r in rows[:7]], ['لمبائی', 'چھاتی', 'بازو', 'تیرا', 'کالر', 'کمر', 'دامن'])
        self.assertEqual(len(rows), len(line.measurement_line_ids.filtered('measurement_applicable')))
        self.assertTrue(all(r['boxes'] == 1 for r in rows))
        fields = {f['field']: True for f in line.classic_schema['flags']}
        fields.update({name: name for r in line.classic_schema['table'] for name in r['fields']})
        fields.update(classic_gala='half_bain', classic_cut='french', shirt_measurement_8='331/2')
        line.write(fields)
        for r in rows:
            r['measurement'].value_input = '34 1/2'
            self.assertTrue(r['measurement'].selected)
        line.order_id.suit_details = 'Shirt notes'
        for key in ('shirt_collar', 'shirt_front'):
            option = self.env.ref('nx_tailoring_management.style_' + key)
            line.style_answer_ids.filtered(lambda a: a.option_id == option).choice_id = option.choice_ids[-1]
        for mode in ('modern', 'classic'):
            for language in ('en', 'ur'):
                line.write({'interface_mode': mode, 'measurement_lang': language})
                self.env.flush_all()
                line.invalidate_recordset()
                self.assertEqual(line.measurement_line_ids.ids, original_ids)
                self.assertTrue(line.shirt_dobat)
                self.assertEqual(line.classic_cut, 'french')
                self.assertTrue(all(r['measurement'].value_input == '34 1/2' for r in line._classic_measurement_rows()))
        rendered = self.env['ir.qweb']._render('nx_tailoring_management.report_tailoring_tailor_receipt', {'docs': line})
        parsed = html.fromstring(rendered)
        self.assertEqual(len(parsed.xpath('//*[@data-measurement-box]')), len(rows))
        self.assertEqual(len(parsed.xpath('//*[@data-design-cell]')), 12)
        self.assertIn('Shirt notes', rendered)
        self.assertNotIn('Shalwar Zip', rendered)
        line.action_save_customer_measurements()
        profile = line._customer_measurement_profile()
        self.assertTrue(profile.values_snapshot[0]['shirt_classic']['shirt_dobat'])
        self.assertEqual([v['classic_urdu'] for v in profile.values_snapshot[:7]], ['لمبائی', 'چھاتی', 'بازو', 'تیرا', 'کالر', 'کمر', 'دامن'])
        sheet = self.env['ir.qweb']._render('nx_tailoring_management.customer_measurement_sheet', {'docs': line.partner_id})
        self.assertIn('Shirt notes', sheet)
        self.assertIn('classic_sleeve_design', sheet)
        target = self.env['tailoring.order.line'].create({'order_id': line.order_id.id, 'garment_type_id': line.garment_type_id.id})
        self.assertEqual(target.shirt_measurement_8, '33 1/2')
        self.assertTrue(target.shirt_dobat)
        self.assertEqual(target.classic_gala, 'half_bain')
        self.assertEqual(target.classic_cut, 'french')
        self.assertTrue(all(r['measurement'].value_input == '34 1/2' for r in target._classic_measurement_rows()))
        line.order_id.order_line_ids.fabric_line_ids.write({'custom_color': 'Test shade'})
        repeated_order = self.env['tailoring.order'].browse(line.order_id._create_repeat_order()['res_id'])
        repeated = repeated_order.order_line_ids[:1]
        self.assertEqual(repeated.shirt_measurement_8, '33 1/2')
        self.assertTrue(repeated.shirt_dobat)
        self.assertEqual(repeated.classic_gala, 'half_bain')
        self.assertEqual(repeated.classic_sleeve_design, 'classic_sleeve_design')
        self.assertEqual(repeated.order_id.suit_details, 'Shirt notes')
        line.interface_mode = 'modern'
        rendered = self.env['ir.qweb']._render('nx_tailoring_management.report_tailoring_tailor_receipt', {'docs': line})
        self.assertNotIn('data-design-cell', rendered)

    def test_shirt_configuration_is_dynamic_and_unit_safe(self):
        line = self._line(self.env.ref('nx_tailoring_management.garment_shirt'))
        profile = line.measurement_profile_id
        if not profile:
            profile = self.env.ref('nx_tailoring_management.measurement_profile_shirt')
        definition = self.env['tailoring.measurement.type'].create({'name': 'Configured Shirt Test', 'unit': 'cm'})
        entry = self.env['tailoring.measurement.template.line'].create({
            'template_id': profile.id, 'measurement_type_id': definition.id,
            'group_id': self.env.ref('nx_tailoring_management.measurement_group_shirt').id,
            'english_label': 'Configured Shirt Test', 'urdu_label': 'اضافی پیمائش', 'unit': 'cm',
            'classic_sequence': 15,
        })
        line._initialize_configuration()
        rows = line._classic_measurement_rows()
        row = next(r for r in rows if r['measurement'].template_line_id == entry)
        self.assertEqual(row['ur'], 'اضافی پیمائش')
        self.assertEqual(rows[1]['key'], row['key'])
        row['measurement'].value_input = '34 1/2'
        self.assertEqual(row['measurement'].value, 34.5)
        self.assertEqual(row['measurement'].unit, 'cm')
        self.assertEqual(row['measurement'].value_input, '34 1/2')
        before = len(rows)
        entry.active = False
        self.assertEqual(len(line._classic_measurement_rows()), before - 1)
        self.assertEqual(row['measurement'].value_input, '34 1/2')
        line.garment_type_id.measurement_template_ids = [fields.Command.clear()]
        line.garment_type_id.measurement_type_ids = [fields.Command.clear()]
        self.assertFalse(line._classic_measurement_rows())

    def test_shirt_classic_exact_display_and_neutral_eighth_value(self):
        line = self._line(self.env.ref('nx_tailoring_management.garment_shirt'))
        self.assertEqual(len(line.classic_schema['rows']), 7)
        measurements = {m.measurement_key: m for m in line.measurement_line_ids}
        self.assertEqual([measurements[r['key']].classic_urdu_label for r in line.classic_schema['rows']],
                         ['لمبائی', 'چھاتی', 'بازو', 'تیرا', 'کالر', 'کمر', 'دامن'])
        ids = line.measurement_line_ids.ids
        self.assertGreater(len(ids), 7)
        self.assertFalse(line.shirt_measurement_8)
        line.shirt_measurement_8 = '401/2'
        for mode in ('modern', 'classic'):
            line.interface_mode = mode
            self.env.flush_all()
            line.invalidate_recordset()
            self.assertEqual(line.shirt_measurement_8, '40 1/2')
            self.assertEqual(line.measurement_line_ids.ids, ids)
        self.assertEqual(line._classic_copy_values()['shirt_measurement_8'], '40 1/2')
        # Visibility changes do not remove additional configuration or printed rows.
        self.assertEqual(len(line._classic_measurement_rows()), len(ids))
        for invalid in ('-34', '-34 1/2', '1/0'):
            with self.assertRaises(ValidationError), self.cr.savepoint():
                line.shirt_measurement_8 = invalid

    def test_pant_classic_persistence_history_repeat_and_print(self):
        line = self._line(self.env.ref('nx_tailoring_management.garment_pant'))
        self.assertTrue(line.classic_available)
        self.assertEqual(line.interface_mode, 'classic')
        rows = line._classic_measurement_rows()
        self.assertEqual([r['ur'] for r in rows], ['کمر','ہپ','لمبائی','پانچہ','گیدری','گوڈا'])
        self.assertEqual(len({r['measurement'].id for r in rows}), 6)
        self.assertEqual([g['category_ur'] for g in line.classic_schema['groups']],
                         ['پلوی','پانچہ سٹائل','پاکٹ','بیک پاکٹ','بیلٹ'])
        self.assertEqual([[o['en'] for o in g['options']] for g in line.classic_schema['groups']], [
            ['Plain Pant','Single Paloi','Double Paloi'], ['Plain','Turn','Bell Bottom'],
            ['Sedha','Cross'], ['1','2'], ['1"','1.5"','1.75"','2"','2.25"']])

        self.assertTrue(all(r['boxes'] == 2 and not r['measurement'].measurement_2 for r in rows))
        for r in rows:
            r['measurement'].measurement_2 = '33 1/2'
        ids = line.measurement_line_ids.ids
        for measurement in line.measurement_line_ids.filtered('measurement_applicable'):
            measurement.value_input = '34 1/2'
        values = {'pant_type':'double','pant_bottom_style':'bell','pant_cutting':'cross','pant_quantity_style':'2','pant_opening_style':'1.75'}
        for group in line.classic_schema['groups']:
            for option in group['options']:
                line[group['field']] = option['value']
                self.env.flush_all()
                line.invalidate_recordset()
                self.assertEqual(line[group['field']],option['value'])
        line.write(values)
        line.order_id.suit_details = 'Saved Pant notes'
        for lang in ('ur','en'):
            for mode in ('modern','classic'):
                line.write({'measurement_lang':lang,'interface_mode':mode})
                self.env.flush_all()
                line.invalidate_recordset()
                self.assertEqual(line.measurement_line_ids.ids,ids)
                self.assertTrue(all(r['measurement'].value_input=='34 1/2' for r in line._classic_measurement_rows()))
                self.assertTrue(all(r['measurement'].measurement_2 == '33 1/2' for r in line._classic_measurement_rows()))
                for name,value in values.items():
                    self.assertEqual(line[name],value)
        line.measurement_lang='ur'
        rendered=self.env['ir.qweb']._render('nx_tailoring_management.report_tailoring_tailor_receipt',{'docs':line})
        doc=html.fromstring(rendered)
        self.assertEqual(len(doc.xpath('//*[@data-measurement-box]')),6)
        for row in rows:
            combined = doc.xpath('//*[@data-measurement-box=$key]', key=row['key'])[0]
            self.assertEqual(self._printed_value(combined), '34 1/2 33 1/2')
        self.assertEqual(len(doc.xpath("//*[@data-selected-style and starts-with(@data-selected-style, 'pant_')]")),5)
        self.assertIn('Saved Pant notes',rendered)
        self.assertNotIn('Design #',rendered)
        line.action_save_customer_measurements()
        self.assertEqual(line._customer_measurement_profile().values_snapshot[0]['pant_classic']['pant_cutting'],'cross')
        target=self.env['tailoring.order.line'].create({'order_id':line.order_id.id,'garment_type_id':line.garment_type_id.id})
        self.assertTrue(all(r['measurement'].measurement_2 == '33 1/2' for r in target._classic_measurement_rows()))
        for name,value in values.items():
            self.assertEqual(target[name],value)
        self.assertTrue(all(r['measurement'].value_input=='34 1/2' for r in target._classic_measurement_rows()))
        line.order_id.order_line_ids.fabric_line_ids.write({'custom_color':'Test shade'})
        repeated_order=self.env['tailoring.order'].browse(line.order_id._create_repeat_order()['res_id'])
        repeated=repeated_order.order_line_ids[:1]
        for name,value in values.items():
            self.assertEqual(repeated[name],value)
        self.assertTrue(all(r['measurement'].measurement_2 == '33 1/2' for r in repeated._classic_measurement_rows()))
        self.assertEqual(repeated_order.suit_details,'Saved Pant notes')
        self.assertEqual(repeated._classic_measurement_rows()[4]['measurement'].value_input,'34 1/2')
        line.interface_mode='modern'
        rendered=self.env['ir.qweb']._render('nx_tailoring_management.report_tailoring_tailor_receipt',{'docs':line})
        self.assertNotIn('data-pant-style',rendered)

    def test_pant_configuration_idempotence_and_legacy_choices(self):
        line=self._line(self.env.ref('nx_tailoring_management.garment_pant'))
        profile=self.env.ref('nx_tailoring_management.measurement_profile_pant')
        ids=profile.line_ids.ids
        self.env['tailoring.measurement.template']._ensure_pant_classic()
        self.assertEqual(profile.line_ids.ids,ids)
        option=self.env.ref('nx_tailoring_management.style_pant_bottom')
        answer=line.style_answer_ids.filtered(lambda a:a.option_id==option)
        choice=self.env.ref('nx_tailoring_management.style_pant_bottom_choice_2')
        answer.choice_id=choice
        self.assertFalse(line.pant_bottom_style)
        for mode in ('classic','modern'):
            line.interface_mode=mode
            self.assertEqual(answer.choice_id,choice)
        gedri=line._classic_measurement_rows()[4]['measurement']
        self.assertEqual(gedri.measurement_type_id,self.env.ref('nx_tailoring_management.measurement_definition_pant_gedri'))
        self.assertNotEqual(gedri.measurement_type_id,self.env.ref('nx_tailoring_management.measurement_definition_crotch'))

    def test_pant_gidri_spelling_upgrade_preserves_identity_and_values(self):
        line = self._line(self.env.ref('nx_tailoring_management.garment_pant'))
        measurement = line._classic_measurement_rows()[4]['measurement']
        measurement.value_input = '34 1/2'
        definition = measurement.measurement_type_id
        entry = measurement.template_line_id
        ids = line.measurement_line_ids.ids
        definition.urdu_label = 'گیڈری'
        entry.urdu_label = 'کیدری'
        self.env['tailoring.measurement.template']._ensure_pant_classic()
        self.assertEqual(definition.urdu_label, 'گیدری')
        self.assertEqual(entry.urdu_label, 'گیدری')
        self.assertEqual(measurement.measurement_urdu, 'گیدری')
        self.assertEqual(line.measurement_line_ids.ids, ids)
        self.assertEqual(measurement.value_input, '34 1/2')
        self.assertEqual([r['ur'] for r in line._classic_measurement_rows()][3:6], ['پانچہ', 'گیدری', 'گوڈا'])
        rendered = self.env['ir.qweb']._render('nx_tailoring_management.report_tailoring_tailor_receipt', {'docs': line})
        self.assertIn('گیدری', rendered)
        self.assertNotIn('گیڈری', rendered)
        entry.active = False
        self.env['tailoring.measurement.template']._ensure_pant_classic()
        self.assertEqual(entry.urdu_label, 'گیدری')
        self.assertFalse(entry.active)
        self.assertEqual(line.measurement_line_ids.ids, ids)
        self.assertEqual(measurement.value_input, '34 1/2')

    def test_classic_pant_selected_profile_uses_configured_component(self):
        line = self._line(self.env.ref('nx_tailoring_management.garment_pant'))
        original = self.env.ref('nx_tailoring_management.measurement_profile_pant')
        line.write({'measurement_profile_id': original.id})
        old_rows = line._classic_measurement_rows()
        for row in old_rows:
            row['measurement'].write({'inch_input': '34 1/2', 'measurement_2': '33 1/2'})
        original_values = {r['measurement'].id: (r['measurement'].value, r['measurement'].measurement_2) for r in old_rows}
        old_keys = [r['key'] for r in line.classic_schema['rows']]
        alternate = original.copy({'name': 'Configured alternate Pant profile'})
        group = self.env['tailoring.measurement.group'].create({'name': 'Alternate Pant component', 'urdu_label': 'پینٹ'})
        alternate.line_ids.write({'group_id': group.id})
        line.garment_type_id.measurement_template_ids = [fields.Command.link(alternate.id)]
        # An explicit valid profile must work on a new line as well as a saved one.
        created = self.env['tailoring.order.line'].create({'order_id': line.order_id.id,
            'garment_type_id': line.garment_type_id.id, 'measurement_profile_id': alternate.id})
        self.assertEqual(created.measurement_profile_id, alternate)
        line.write({'measurement_profile_id': alternate.id})
        self.assertNotEqual([r['key'] for r in line.classic_schema['rows']], old_keys)
        rows = line._classic_measurement_rows()
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r['measurement'] and r['measurement'].group_id == group for r in rows))
        self.assertTrue(all(not r.get('configuration_error') for r in rows))
        self.assertTrue(all(r['measurement'].template_line_id.template_id == alternate for r in rows))
        self.assertEqual({r['measurement'].id: r['measurement'].classic_row for r in rows},
                         {r['measurement'].id: r['classic_role'] for r in rows})
        for row in rows:
            row['measurement'].write({'inch_input': '36 1/2', 'measurement_2': '35'})
        ids = line.measurement_line_ids.ids
        line._initialize_configuration()
        self.assertEqual(line.measurement_line_ids.ids, ids)
        line.write({'measurement_profile_id': original.id})
        self.assertEqual([r['key'] for r in line.classic_schema['rows']], old_keys)
        for row in line._classic_measurement_rows():
            self.assertEqual((row['measurement'].value, row['measurement'].measurement_2), original_values[row['measurement'].id])
        line.write({'measurement_profile_id': alternate.id})
        self.assertTrue(all(r['measurement'].inch_input == '36 1/2' and r['measurement'].measurement_2 == '35' for r in line._classic_measurement_rows()))
        self.assertTrue(all(self.env['tailoring.measurement.line'].browse(mid).classic_row for mid in original_values))
        unrelated = self.env['tailoring.measurement.template'].create({'name': 'Unassigned profile', 'gender': 'gents'})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['tailoring.order.line'].create({'order_id': line.order_id.id,
                'garment_type_id': line.garment_type_id.id, 'measurement_profile_id': unrelated.id})
        alternate.active = False
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['tailoring.order.line'].create({'order_id': line.order_id.id,
                'garment_type_id': line.garment_type_id.id, 'measurement_profile_id': alternate.id})


    def test_classic_configuration_does_not_guess_from_labels(self):
        line = self._line(self.env.ref('nx_tailoring_management.garment_pant'))
        original = self.env.ref('nx_tailoring_management.measurement_profile_pant')
        alternate = original.copy({'name': 'Pant with unrelated definition'})
        entry = alternate.line_ids.filtered(lambda e: e.measurement_type_id == self.env.ref('nx_tailoring_management.measurement_definition_waist'))
        different = self.env['tailoring.measurement.type'].create({'name': 'Different definition', 'unit': 'inch'})
        entry.write({'measurement_type_id': different.id, 'english_label': 'Waist', 'urdu_label': 'کمر'})
        line.garment_type_id.measurement_template_ids = [fields.Command.link(alternate.id)]
        line.write({'measurement_profile_id': alternate.id})
        row = line.classic_schema['rows'][0]
        self.assertFalse(row['measurement_key'])
        self.assertIn('does not configure', row['configuration_error'])

    def test_receipt_logo_uses_order_company_and_bundled_fallback(self):
        import base64
        import io
        from PIL import Image
        image = io.BytesIO()
        Image.new('RGB', (160, 48), '#b87d18').save(image, format='PNG')
        line = self._line()
        company = line.order_id.company_id
        company.logo = base64.b64encode(image.getvalue())
        other = self.env['res.company'].create({'name': 'Other receipt company'})
        qweb = self.env['ir.qweb'].with_company(other).with_context(allowed_company_ids=[company.id, other.id])
        for mode in ('classic', 'modern'):
            line.interface_mode = mode
            for report, docs in [('tailor', line), ('customer', line.order_id), ('counter', line.order_id)]:
                doc = html.fromstring(qweb._render('nx_tailoring_management.report_tailoring_' + report + '_receipt', {'docs': docs}))
                logos = doc.xpath('//img[@data-company-logo]')
                self.assertEqual(len(logos), 1)
                self.assertEqual(logos[0].get('data-company-logo'), str(company.id))
                self.assertEqual(base64.b64decode(logos[0].get('src').split(',', 1)[1]), base64.b64decode(company.logo))
        company.logo = company._get_logo()
        for report, docs in [('tailor', line), ('customer', line.order_id), ('counter', line.order_id)]:
            doc = html.fromstring(qweb._render('nx_tailoring_management.report_tailoring_' + report + '_receipt', {'docs': docs}))
            logos = doc.xpath('//img[@data-company-logo]')
            self.assertEqual(len(logos), 1)
            self.assertEqual(base64.b64decode(logos[0].get('src').split(',', 1)[1]), base64.b64decode(company._tailoring_receipt_logo()))
            self.assertNotIn('jinah_fabrics_logo.png', html.tostring(doc).decode())

    def test_half_display_in_customer_measurement_sheet_preserves_other_text(self):
        for text in ['33 1/2', '34 1/2', '23 1/2', '33½', '34 1/2"', "34 1/2''", '33, 1/2 · note']:
            rendered = self.env['ir.qweb']._render('nx_tailoring_management.tailor_measurement_print_value', {'print_value':text})
            doc = html.fromstring(rendered)
            fractions = doc.xpath('.//*[@class="nx_report_half"]')
            self.assertEqual(len(fractions),1)
            self.assertEqual(fractions[0].get('aria-label'),'1/2')
            self.assertIn('border-bottom: 1px solid',fractions[0][0].get('style'))
            self.assertEqual(self._printed_value(doc),text.replace('½',' 1/2'))
        for text in ['33', '34.5', '34,5', '34 1/4', '11/2', '12/20']:
            rendered = self.env['ir.qweb']._render('nx_tailoring_management.tailor_measurement_print_value', {'print_value':text})
            doc=html.fromstring(rendered)
            self.assertFalse(doc.xpath('.//*[@class="nx_report_half"]'))
            self.assertEqual(''.join(doc.itertext()),text)


    def test_batched_classic_references_preserve_missing_and_deleted_records(self):
        xmlid = 'nx_tailoring_management.measurement_group_pant'
        record = self.env.ref(xmlid)
        dangling = self.env['ir.model.data'].create({
            'module': 'nx_tailoring_management', 'name': 'test_dangling_classic_reference',
            'model': record._name, 'res_id': 2147483647,
        })
        missing = 'nx_tailoring_management.test_missing_classic_reference'
        deleted = f'{dangling.module}.{dangling.name}'
        references = _classic_references(self.env, [xmlid, xmlid, missing, deleted])
        self.assertEqual(references[xmlid], record)
        self.assertIsNone(references[missing])
        self.assertIsNone(references[deleted])
        self.assertEqual(set(references), {xmlid, missing, deleted})

    def test_classic_reference_existence_queries_are_batched(self):
        xmlids = ['nx_tailoring_management.' + suffix for suffix in (
            'measurement_definition_waist', 'measurement_definition_chest',
            'measurement_group_pant', 'measurement_group_kameez',
        )]
        expected = {xmlid: self.env.ref(xmlid) for xmlid in xmlids}
        # Prime Odoo's XML-ID identifier cache; existence must still be checked
        # afresh, but in batches rather than once per repeated reference.
        with Profiler(collectors=['sql'], db=None) as profile:
            actual = _classic_references(self.env, xmlids * 10)
        self.assertEqual(actual, expected)
        queries = profile.collectors[0].entries
        self.assertEqual(len(queries), 2)

    def test_report_branding_single_black_credit_and_company_scope(self):
        line = self._line()
        company = line.order_id.company_id
        company.name = 'Jinnah Fabric & Tailoring'
        logo = company.logo
        other = self.env['res.company'].create({'name': 'Other Branding Company'})
        qweb = self.env['ir.qweb'].with_company(other).with_context(allowed_company_ids=[company.id, other.id])
        credit = 'Software System developed by NerithonX Technologies (Pvt.) Ltd.'
        for mode in ('classic', 'modern'):
            line.interface_mode = mode
            for lang in ('ur', 'en'):
                line.measurement_lang = lang
                for kind, docs in [('tailor', line), ('customer', line.order_id), ('counter', line.order_id)]:
                    doc = html.fromstring(qweb._render('nx_tailoring_management.report_tailoring_' + kind + '_receipt', {'docs': docs}))
                    text = ''.join(doc.itertext())
                    self.assertIn(company.name, text)
                    self.assertIn('Bespoke Tailoring', text)
                    self.assertNotIn(other.name, text)
                    self.assertEqual(text.count(credit), 1)
                    self.assertEqual(text.count('www.nerithonx.com'), 1)
                    blocks = doc.xpath('//*[contains(concat(" ", normalize-space(@class), " "), " nx_receipt_software_credit ")]')
                    self.assertEqual(len(blocks), 1)
                    for element in [blocks[0], *blocks[0]]:
                        self.assertIn('color: #000000 !important', element.get('style'))
                        self.assertIn('opacity: 1 !important', element.get('style'))
        self.assertEqual(company.logo, logo)
        sheet = html.fromstring(qweb.with_company(company)._render('nx_tailoring_management.customer_measurement_sheet', {'docs': line.order_id.partner_id}))
        self.assertEqual(''.join(sheet.itertext()).count(credit), 1)
        self.assertIn(company.name, ''.join(sheet.itertext()))
        self.assertNotIn('MY COMPANY', ''.join(sheet.itertext()).upper())

    def test_branding_all_standard_garments_modes_languages_and_copies(self):
        company = self.env.company
        company.name = 'Jinnah Fabric & Tailoring'
        other = self.env['res.company'].create({'name': 'Independent Tailoring Company'})
        qweb = self.env['ir.qweb'].with_company(other).with_context(allowed_company_ids=[company.id, other.id])
        names = ('shalwar_kameez_gents', 'waistcoat', 'coat', 'shirt', 'pant',
                 'shalwar_kameez_ladies', 'ladies_trouser', 'plain_ladies_shirt', 'ghagra')
        for name in names:
            garment = self.env.ref('nx_tailoring_management.garment_' + name)
            order = self.env['tailoring.order'].create({
                'customer_name': 'Branding matrix ' + name, 'customer_phone': '03009876123',
                'company_id': company.id, 'gender': garment.gender, 'delivery_date': fields.Date.today(),
            })
            line = self.env['tailoring.order.line'].create({'order_id': order.id, 'garment_type_id': garment.id})
            for mode in ('classic', 'modern'):
                line.interface_mode = mode
                for lang in ('ur', 'en'):
                    line.measurement_lang = lang
                    order.measurement_lang = lang
                    for kind, docs in [('customer', order), ('counter', order), ('tailor', line)]:
                        with self.subTest(garment=name, mode=mode, lang=lang, copy=kind):
                            doc = html.fromstring(qweb._render('nx_tailoring_management.report_tailoring_' + kind + '_receipt', {'docs': docs}))
                            text = ' '.join(''.join(doc.itertext()).split())
                            self.assertIn(company.name, text)
                            self.assertNotIn(other.name, text)
                            self.assertNotIn('MY COMPANY', text.upper())
                            self.assertIn('Bespoke Tailoring', text)
                            self.assertEqual(text.count('Software System developed by NerithonX Technologies (Pvt.) Ltd.'), 1)
                            self.assertEqual(text.count('www.nerithonx.com'), 1)
                            logos = doc.xpath('//img[@data-company-logo]')
                            self.assertEqual(len(logos), 1)
                            self.assertEqual(logos[0].get('data-company-logo'), str(company.id))
                            header = logos[0].getparent()
                            self.assertIn(company.name, ''.join(header.itertext()))
                            self.assertIn('text-transform: uppercase', logos[0].getnext().get('style'))
                            credit = doc.xpath('//*[contains(@class,"nx_receipt_software_credit")]')
                            self.assertEqual(len(credit), 1)
                            self.assertIn('color: #000000 !important', credit[0].get('style'))
        other_order = self.env['tailoring.order'].with_company(other).create({
            'customer_name': 'Independent branding customer', 'customer_phone': '03007891234',
            'company_id': other.id, 'gender': 'gents', 'delivery_date': fields.Date.today(),
        })
        other_line = self.env['tailoring.order.line'].with_company(other).create({
            'order_id': other_order.id, 'garment_type_id': self.env.ref('nx_tailoring_management.garment_pant').id,
        })
        for kind, docs in [('customer', other_order), ('counter', other_order), ('tailor', other_line)]:
            doc = html.fromstring(qweb.with_company(company)._render('nx_tailoring_management.report_tailoring_' + kind + '_receipt', {'docs': docs}))
            text = ''.join(doc.itertext())
            self.assertIn(other.name, text)
            self.assertNotIn(company.name, text)
            self.assertEqual(doc.xpath('//img[@data-company-logo]')[0].get('data-company-logo'), str(other.id))
