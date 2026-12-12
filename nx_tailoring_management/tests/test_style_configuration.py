from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase, new_test_user
from odoo.tools.convert import convert_file


@tagged('post_install', '-at_install', 'style_configuration')
class TestStyleConfiguration(TransactionCase):
    def test_bilingual_style_payload_preserves_saved_ids_and_measurements(self):
        line = self._order().order_line_ids
        question = self.env.ref('nx_tailoring_management.style_gents_collar')
        answer = line.style_answer_ids.filtered(lambda item: item.option_id == question)
        before = answer.read(['choice_id', 'question_label', 'choice_label'])
        line.measurement_line_ids[0].value = 33.5
        display = answer.bilingual_style
        self.assertEqual(display['question_urdu'], 'کالر کا اسٹائل')
        self.assertEqual(display['saved_choice_urdu'], 'بین کالر')
        self.assertEqual(display['choices'][0]['id'], answer.choice_id.id)
        self.assertEqual(display['choices'][0]['name_urdu'], 'بین کالر')
        self.assertEqual(answer.read(['choice_id', 'question_label', 'choice_label']), before)
        self.assertEqual(line.measurement_line_ids[0].value, 33.5)

    def test_custom_bilingual_options_and_missing_translation(self):
        question = self.env['tailoring.style.option'].create({
            'name': 'Custom question', 'name_urdu': 'اپنا سوال', 'gender': 'gents',
            'garment_type_ids': [Command.set(self.gents.ids)],
            'choice_ids': [Command.create({'name': 'Custom answer', 'name_urdu': 'اپنا جواب'}),
                           Command.create({'name': 'Untranslated'})],
        })
        question.default_choice_id = question.choice_ids[0]
        line = self._order().order_line_ids
        answer = line.style_answer_ids.filtered(lambda item: item.option_id == question)
        self.assertEqual(answer.bilingual_style['question_urdu'], 'اپنا سوال')
        self.assertEqual(answer.bilingual_style['choices'][1]['name'], 'Untranslated')
        self.assertFalse(answer.bilingual_style['choices'][1]['name_urdu'])
        self.assertNotIn(question, self._order(garments=self.coat).order_line_ids.style_answer_ids.option_id)

    def test_archived_and_renamed_choices_keep_historical_english_fallback(self):
        answer = self._order().order_line_ids.style_answer_ids[0]
        original = answer.question_label, answer.choice_label
        answer.option_id.write({'name': 'Different question', 'active': False})
        answer.choice_id.write({'name': 'Different answer', 'active': False})
        self.assertFalse(answer.bilingual_style['question_urdu'])
        self.assertFalse(answer.bilingual_style['saved_choice_urdu'])
        selected = next(item for item in answer.bilingual_style['choices'] if item['id'] == answer.choice_id.id)
        self.assertEqual(selected['name'], original[1])
        self.assertFalse(selected['active'])
        self.assertEqual((answer.question_label, answer.choice_label), original)

    def test_urdu_initialization_preserves_custom_labels_and_saved_answers(self):
        line = self._order().order_line_ids
        option = self.env.ref('nx_tailoring_management.style_gents_collar')
        option.name_urdu = 'صارف کا کالر'
        before = line.style_answer_ids.read(['choice_id', 'question_label', 'choice_label'])
        for unused in range(2):
            convert_file(self.env, 'nx_tailoring_management', 'data/style_translation_data.xml', {}, mode='update', noupdate=False)
        self.assertEqual(option.name_urdu, 'صارف کا کالر')
        self.assertEqual(line.style_answer_ids.read(['choice_id', 'question_label', 'choice_label']), before)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.gents = cls.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents')
        cls.ladies = cls.env.ref('nx_tailoring_management.garment_shalwar_kameez_ladies')
        cls.coat = cls.env.ref('nx_tailoring_management.garment_coat')
        cls.pant = cls.env.ref('nx_tailoring_management.garment_pant')
        cls.shirt = cls.env.ref('nx_tailoring_management.garment_shirt')
        cls.ghagra = cls.env.ref('nx_tailoring_management.garment_ghagra')
        cls.garments = cls.gents | cls.ladies | cls.coat | cls.pant | cls.shirt | cls.ghagra
        cls.income = cls.env['account.account'].create({
            'name': 'NX Style Test Revenue', 'code': 'NXSTYLE700', 'account_type': 'income',
        })
        cls.receivable = cls.env['account.account'].create({
            'name': 'NX Style Test Receivable', 'code': 'NXSTYLE110',
            'account_type': 'asset_receivable', 'reconcile': True,
        })
        cls.journal = cls.env['account.journal'].create({
            'name': 'NX Style Test Sales', 'code': 'NXST', 'type': 'sale',
            'default_account_id': cls.income.id,
        })
        for garment in cls.garments:
            garment.action_load_default_measurements()
            product = garment._get_or_create_service_product()
            product.write({'property_account_income_id': cls.income.id, 'taxes_id': [Command.clear()]})
        cls.partner = cls.env['res.partner'].create({
            'name': 'NX Style Test Customer', 'phone': '0300-1112233',
            'property_account_receivable_id': cls.receivable.id,
        })

    def _order(self, gender='gents', garments=None, partner=None, **extra):
        partner = partner or self.partner
        return self.env['tailoring.order'].with_context(default_journal_id=self.journal.id).create({
            'customer_name': partner.name, 'customer_phone': partner.phone,
            'gender': gender, 'garment_type_id': (garments or self.gents)[0].id,
            'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({
                'garment_type_id': garment.id, 'quantity': 1, 'price_unit': 250.0,
            }) for garment in (garments or self.gents)],
            **extra,
        })

    def test_gents_and_ladies_questions_and_measurements(self):
        for gender, garment, expected, excluded in [
            ('gents', self.gents, 'Collar Style', 'Neck Design'),
            ('ladies', self.ladies, 'Neck Design', 'Collar Style'),
        ]:
            line = self._order(gender, garment).order_line_ids
            labels = line.style_answer_ids.mapped('question_label')
            self.assertIn(expected, labels)
            self.assertNotIn(excluded, labels)
            # Grouped templates can reuse one definition in several components;
            # the legacy flat relation also retains historical spelling aliases.
            self.assertEqual(set(line._measurement_specs()), {
                measurement._identity_key() for measurement in line.measurement_line_ids if measurement.measurement_applicable
            })
            self.assertTrue(all(answer.choice_id for answer in line.style_answer_ids))
            offered = self.env['tailoring.garment.type'].search([('gender', 'in', [gender, 'both'])])
            self.assertIn(garment, offered)
            self.assertNotIn(self.ladies if gender == 'gents' else self.gents, offered)

    def test_multiple_garments_keep_independent_answers(self):
        order = self._order(garments=self.gents | self.coat)
        first, second = order.order_line_ids
        answer = first.style_answer_ids[0]
        choice = answer.option_id.choice_ids[-1]
        answer.choice_id = choice
        first.measurement_line_ids[0].value = 42.0
        second.measurement_line_ids[0].value = 19.0
        for unused in range(3):
            first._initialize_configuration()
            second._initialize_configuration()
        self.assertEqual(answer.choice_id, choice)
        self.assertEqual(first.measurement_line_ids[0].value, 42.0)
        self.assertEqual(second.measurement_line_ids[0].value, 19.0)
        self.assertIn('Lapel Style', second.style_answer_ids.mapped('question_label'))
        self.assertNotIn('Lapel Style', first.style_answer_ids.mapped('question_label'))

    def test_custom_question_appears_without_code_change(self):
        line = self._order().order_line_ids
        option = self.env['tailoring.style.option'].create({
            'name': 'Client Configured Detail', 'garment_type_ids': [Command.set(self.gents.ids)],
            'gender': 'gents', 'choice_ids': [Command.create({'name': 'First'}), Command.create({'name': 'Second'})],
        })
        option.default_choice_id = option.choice_ids[-1]
        line._initialize_configuration()
        answer = line.style_answer_ids.filtered(lambda answer: answer.option_id == option)
        self.assertEqual(answer.choice_id, option.default_choice_id)
        answer.choice_id = option.choice_ids[0]
        line._initialize_configuration()
        self.assertEqual(answer.choice_id, option.choice_ids[0])

    def test_history_preview_apply_and_template_idempotence(self):
        source = self._order().order_line_ids
        source.measurement_line_ids[0].value = 42.5
        source.save_as_measurement_template = True
        count = self.env['tailoring.measurement.line'].search_count([])
        source.write({'save_as_measurement_template': True})
        source.write({'save_as_measurement_template': True})
        self.assertEqual(self.env['tailoring.measurement.line'].search_count([]), count)
        line = self._order().order_line_ids
        preview = line.get_measurement_history()
        self.assertEqual(preview['source_id'], source.id)
        self.assertTrue(preview['is_template'])
        self.assertEqual(preview['measurements'][0]['value'], 42.5)
        line.measurement_line_ids.write({'value': 0.0})
        self.assertFalse(any(line.measurement_line_ids.mapped('value')))
        wizard = self.env['tailoring.measurement.history.wizard'].create({'order_line_id': line.id})
        wizard.action_apply()
        self.assertEqual(line.measurement_line_ids[0].value, 42.5)
        self.assertEqual(line.measurement_source_line_id, source)
        line.measurement_line_ids[0].value = 44.0
        line.action_load_measurements()
        self.assertEqual(line.measurement_line_ids[0].value, 44.0)
        # A later line in the same order must not become its own history source.
        sibling = self.env['tailoring.order.line'].create({
            'order_id': line.order_id.id, 'garment_type_id': self.gents.id, 'price_unit': 250.0,
        })
        sibling.measurement_line_ids[0].value = 99.0
        self.assertEqual(line.get_measurement_history()['source_id'], source.id)

    def test_history_never_uses_other_customer_or_later_order(self):
        other = self.env['res.partner'].create({
            'name': 'Another NX Customer', 'phone': '0300-2223344',
            'property_account_receivable_id': self.receivable.id,
        })
        other_line = self._order(partner=other).order_line_ids
        other_line.measurement_line_ids[0].value = 88.0
        current = self._order().order_line_ids
        later = self._order().order_line_ids
        later.measurement_line_ids[0].value = 77.0
        self.assertFalse(current.get_measurement_history())
        with self.assertRaises(ValidationError), self.cr.savepoint():
            current.measurement_source_line_id = other_line

    def test_department_changes_preserve_configuration_and_warn(self):
        order = self._order(suit_details='Keep these historical instructions')
        line = order.order_line_ids
        line.measurement_line_ids[0].value = 41.0
        before = line.style_answer_ids.read(['question_label', 'choice_id', 'choice_label'])
        order.gender = 'ladies'
        self.assertTrue(order.department_warning)
        self.assertIn('preserved', order.department_warning)
        self.assertEqual(line.style_answer_ids.read(['question_label', 'choice_id', 'choice_label']), before)
        self.assertEqual(line.measurement_line_ids[0].value, 41.0)
        self.assertEqual(order.suit_details, 'Keep these historical instructions')
        order.gender = 'both'
        self.assertFalse(order.department_warning)
        self.assertTrue(line._applicable_style_options())

    def test_archived_and_renamed_style_answers_remain_readable(self):
        line = self._order().order_line_ids
        answer = line.style_answer_ids[0]
        original = answer.question_label, answer.choice_label
        answer.option_id.write({'name': 'Renamed Question', 'active': False})
        answer.choice_id.write({'name': 'Renamed Choice', 'active': False})
        self.assertEqual((answer.question_label, answer.choice_label), original)
        self.assertFalse(answer.applicable)
        self.assertTrue(answer.choice_id.exists())

    def test_order_copy_owns_independent_style_and_measurement_records(self):
        order = self._order()
        original = order.order_line_ids
        original.measurement_line_ids[0].value = 45.0
        duplicate = order.copy().order_line_ids
        self.assertFalse(original.style_answer_ids & duplicate.style_answer_ids)
        self.assertFalse(original.measurement_line_ids & duplicate.measurement_line_ids)
        self.assertEqual(original.style_answer_ids.mapped('choice_id'), duplicate.style_answer_ids.mapped('choice_id'))
        duplicate.measurement_line_ids[0].value = 46.0
        self.assertEqual(original.measurement_line_ids[0].value, 45.0)

    def test_style_choices_defaults_required_and_cross_line_protection(self):
        line = self._order().order_line_ids
        other = self._order(garments=self.coat).order_line_ids
        answer = line.style_answer_ids[0]
        with self.assertRaises(ValidationError), self.cr.savepoint():
            answer.choice_id = other.style_answer_ids[0].choice_id
        with self.assertRaises(ValidationError), self.cr.savepoint():
            answer.order_line_id = other
        with self.assertRaises(ValidationError), self.cr.savepoint():
            line.measurement_line_ids[0].order_line_id = other
        answer.option_id.required = True
        with self.assertRaises(ValidationError), self.cr.savepoint():
            answer.choice_id = False
        with self.assertRaises(ValidationError), self.cr.savepoint():
            answer.option_id.default_choice_id = other.style_answer_ids[0].choice_id

    def test_configuration_access_is_not_granted_to_order_users(self):
        user = new_test_user(
            self.env(context={**self.env.context, 'no_reset_password': True}),
            login='nx_style_order_user', groups='base.group_user,nx_tailoring_management.group_tailoring_user',
        )
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['tailoring.style.option'].with_user(user).create({'name': 'Unauthorized'})
        line = self._order().order_line_ids.with_user(user)
        answer = line.style_answer_ids[0]
        answer.choice_id = answer.option_id.choice_ids[-1]
        self.assertTrue(answer.choice_id)

    def test_double_data_reload_preserves_defaults_and_historical_notes(self):
        order = self._order(suit_details='Existing client style notes')
        options = self.env['tailoring.style.option'].with_context(active_test=False).search([])
        options[0].write({'name': 'Client Renamed Question'})
        before = options.read(['name', 'active', 'default_choice_id', 'choice_ids', 'write_date'])
        for unused in range(2):
            convert_file(self.env, 'nx_tailoring_management', 'data/style_option_data.xml', {}, mode='update', noupdate=False)
        self.assertEqual(options.read(['name', 'active', 'default_choice_id', 'choice_ids', 'write_date']), before)
        self.assertEqual(self.env['tailoring.style.option'].with_context(active_test=False).search([]), options)
        self.assertEqual(order.suit_details, 'Existing client style notes')

    def test_invoice_totals_and_all_receipt_actions_are_unchanged(self):
        order = self._order(advance_payment=100.0)
        self.assertEqual((order.amount_total, order.remaining_balance), (250.0, 150.0))
        invoice = order.invoice_id
        before = invoice.read(['partner_id', 'invoice_line_ids', 'amount_total', 'name'])
        answer = order.order_line_ids.style_answer_ids[0]
        answer.choice_id = answer.option_id.choice_ids[-1]
        self.assertEqual(invoice.read(['partner_id', 'invoice_line_ids', 'amount_total', 'name']), before)
        self.assertEqual(order.amount_total, 250.0)
        invoice.action_post()
        for kind in ('counter', 'customer', 'tailor', 'all'):
            action = getattr(order, f'action_print_{kind}_receipt' + ('s' if kind == 'all' else ''))()
            self.assertEqual(action['tag'], 'tailoring_print_receipt')
        for kind in ('counter', 'customer', 'tailor'):
            docs = order.order_line_ids if kind == 'tailor' else order
            html = self.env['ir.qweb']._render(f'nx_tailoring_management.report_tailoring_{kind}_receipt', {'docs': docs})
            self.assertTrue(html)

    def test_native_order_form_department_and_new_line_onchange(self):
        with Form(self.env['tailoring.order'].with_context(default_journal_id=self.journal.id)) as form:
            form.customer_name = self.partner.name
            form.customer_phone = self.partner.phone
            form.gender = 'both'
            form.delivery_date = fields.Date.today()
            with form.order_line_ids.new() as line:
                line.garment_type_id = self.gents
                line.price_unit = 250.0
                for index in range(len(line.measurement_line_ids)):
                    with line.measurement_line_ids.edit(index) as measurement:
                        measurement.value = 34.0
        self.assertTrue(form.record.order_line_ids.style_answer_ids)
        self.assertTrue(form.record.order_line_ids.measurement_line_ids)

    def test_coat_independent_style_configuration_options(self):
        line = self._order(garments=self.coat).order_line_ids
        questions = line.style_answer_ids.mapped('question_label')
        # Dedicated 10 Coat options
        expected_coat_questions = [
            'Lapel Style', 'Button Style', 'Button Count', 'Pocket Style',
            'Chest Pocket', 'Side Vents', 'Coat Fit', 'Back Style',
            'Sleeve Buttons', 'Lining',
        ]
        for q in expected_coat_questions:
            self.assertIn(q, questions, f"Coat must have style question: {q}")

        # Coat must NEVER have Shalwar Kameez questions
        shalwar_kameez_questions = [
            'Cuff Style', 'Front Style', 'Side Pockets', 'Shalwar Style',
        ]
        for q in shalwar_kameez_questions:
            self.assertNotIn(q, questions, f"Coat must NOT have Shalwar Kameez question: {q}")

        # Check Coat choices
        lapel_ans = line.style_answer_ids.filtered(lambda a: a.question_label == 'Lapel Style')
        lapel_choices = lapel_ans.option_id.choice_ids.mapped('name')
        for c in ['Notch', 'Peak', 'Shawl']:
            self.assertTrue(any(c in choice for choice in lapel_choices), f"Lapel choices must contain {c}")

        count_ans = line.style_answer_ids.filtered(lambda a: a.question_label == 'Button Count')
        count_choices = count_ans.option_id.choice_ids.mapped('name')
        for c in ['1', '2', '3', '4', '6']:
            self.assertIn(c, count_choices)

        lining_ans = line.style_answer_ids.filtered(lambda a: a.question_label in ('Lining', 'Lining Style'))
        lining_choices = lining_ans.option_id.choice_ids.mapped('name')
        for c in ['Full', 'Half', 'Unlined']:
            self.assertTrue(any(c in choice for choice in lining_choices), f"Lining choices must contain {c}")

    def test_garment_type_switch_clears_other_garment_styles(self):
        order = self._order(garments=self.gents)
        line = order.order_line_ids[0]
        self.assertIn('Collar Style', line.style_answer_ids.mapped('question_label'))
        self.assertNotIn('Lapel Style', line.style_answer_ids.mapped('question_label'))

        # Switch garment from Shalwar Kameez to Coat
        line.garment_type_id = self.coat
        line._onchange_garment_type_id()

        labels = line.style_answer_ids.mapped('question_label')
        self.assertIn('Lapel Style', labels)
        self.assertIn('Button Style', labels)
        self.assertIn('Coat Fit', labels)
        self.assertNotIn('Collar Style', labels)
        self.assertNotIn('Shalwar Style', labels)

    def test_pant_and_shirt_independent_style_configurations(self):
        pant_line = self._order(garments=self.pant).order_line_ids[0]
        pant_questions = pant_line.style_answer_ids.mapped('question_label')
        self.assertIn('Fitting / Loose', pant_questions)
        self.assertIn('Waist Style', pant_questions)
        self.assertNotIn('Lapel Style', pant_questions)
        self.assertNotIn('Collar Style', pant_questions)

        shirt_line = self._order(garments=self.shirt).order_line_ids[0]
        shirt_questions = shirt_line.style_answer_ids.mapped('question_label')
        expected_shirt_questions = [
            'Collar Style', 'Cuff Style', 'Front Style', 'Pocket Style',
            'Side Pocket', 'Bottom Style',
        ]
        for q in expected_shirt_questions:
            self.assertIn(q, shirt_questions)
        self.assertNotIn('Lapel Style', shirt_questions)
        self.assertNotIn('Shalwar Style', shirt_questions)

        # Check default choices match reference design
        collar_ans = shirt_line.style_answer_ids.filtered(lambda a: a.question_label == 'Collar Style')
        self.assertEqual(collar_ans.choice_label, 'Classic Point')
        cuff_ans = shirt_line.style_answer_ids.filtered(lambda a: a.question_label == 'Cuff Style')
        self.assertEqual(cuff_ans.choice_label, 'Single Button')
        front_ans = shirt_line.style_answer_ids.filtered(lambda a: a.question_label == 'Front Style')
        self.assertEqual(front_ans.choice_label, 'Standard (Plain)')
        pocket_ans = shirt_line.style_answer_ids.filtered(lambda a: a.question_label == 'Pocket Style')
        self.assertEqual(pocket_ans.choice_label, 'Single Pocket')
        side_pocket_ans = shirt_line.style_answer_ids.filtered(lambda a: a.question_label == 'Side Pocket')
        self.assertEqual(side_pocket_ans.choice_label, 'No')
        bottom_ans = shirt_line.style_answer_ids.filtered(lambda a: a.question_label == 'Bottom Style')
        self.assertEqual(bottom_ans.choice_label, 'Round (Curved)')

    def test_ghagra_style_configuration_options_and_choices(self):
        """Verify all 6 Ghagra categories and 49 choices exist with bilingual labels."""
        ghagra_options = self.env['tailoring.style.option'].search([('garment_type_ids', 'in', self.ghagra.id)])
        expected_categories = [
            'Ghagra Silhouette',
            'Choli Neckline',
            'Sleeve Design',
            'Back Design',
            'Embroidery & Decoration',
            'Dupatta Style',
        ]
        self.assertEqual(len(ghagra_options), 6)
        for cat in expected_categories:
            opt = ghagra_options.filtered(lambda o: o.name == cat)
            self.assertTrue(opt, f"Ghagra must have category: {cat}")
            self.assertTrue(opt.name_urdu, f"Category {cat} must have Urdu translation")
            self.assertTrue(opt.default_choice_id, f"Category {cat} must have default choice")

        # Verify Silhouette choices (10 choices)
        silhouette = ghagra_options.filtered(lambda o: o.name == 'Ghagra Silhouette')
        self.assertEqual(len(silhouette.choice_ids), 10)
        self.assertIn('Circular / Full Flare Ghagra', silhouette.choice_ids.mapped('name'))
        self.assertIn('A-Line Ghagra', silhouette.choice_ids.mapped('name'))
        self.assertIn('Kalidar / Panelled Ghagra', silhouette.choice_ids.mapped('name'))
        self.assertIn('Tiered / Layered Ghagra', silhouette.choice_ids.mapped('name'))
        self.assertIn('Mermaid / Fishtail Ghagra', silhouette.choice_ids.mapped('name'))
        self.assertIn('Straight-Cut Ghagra', silhouette.choice_ids.mapped('name'))
        self.assertIn('Bridal Ghagra', silhouette.choice_ids.mapped('name'))
        self.assertIn('Chaniya Choli', silhouette.choice_ids.mapped('name'))
        self.assertIn('Jacket-Style Ghagra', silhouette.choice_ids.mapped('name'))
        self.assertIn('Trail-Cut Ghagra', silhouette.choice_ids.mapped('name'))

        # Verify Neckline choices (9 choices)
        neckline = ghagra_options.filtered(lambda o: o.name == 'Choli Neckline')
        self.assertEqual(len(neckline.choice_ids), 9)

        # Verify Sleeves choices (8 choices)
        sleeves = ghagra_options.filtered(lambda o: o.name == 'Sleeve Design')
        self.assertEqual(len(sleeves.choice_ids), 8)

        # Verify Back choices (7 choices)
        back = ghagra_options.filtered(lambda o: o.name == 'Back Design')
        self.assertEqual(len(back.choice_ids), 7)

        # Verify Embroidery choices (9 choices)
        embroidery = ghagra_options.filtered(lambda o: o.name == 'Embroidery & Decoration')
        self.assertEqual(len(embroidery.choice_ids), 9)

        # Verify Dupatta choices (6 choices)
        dupatta = ghagra_options.filtered(lambda o: o.name == 'Dupatta Style')
        self.assertEqual(len(dupatta.choice_ids), 6)

        # Verify Garment Type relation and stat button
        self.assertEqual(self.ghagra.style_option_count, 6)
        action = self.ghagra.action_view_style_options()
        self.assertEqual(action['res_model'], 'tailoring.style.option')
        self.assertEqual(action['domain'], [('garment_type_ids', 'in', self.ghagra.id)])

    def test_ghagra_order_line_initialization_and_saving(self):
        """Selecting Ghagra creates 6 style answers which persist upon save."""
        order = self._order(gender='ladies', garments=self.ghagra)
        line = order.order_line_ids[0]
        self.assertEqual(len(line.style_answer_ids), 6)

        # Verify default choices
        silhouette_ans = line.style_answer_ids.filtered(lambda a: a.question_label == 'Ghagra Silhouette')
        self.assertEqual(silhouette_ans.choice_label, 'Circular / Full Flare Ghagra')

        # Update style choices
        new_silhouette = silhouette_ans.option_id.choice_ids.filtered(lambda c: c.name == 'A-Line Ghagra')
        silhouette_ans.choice_id = new_silhouette
        silhouette_ans.choice_label = new_silhouette.name

        neckline_ans = line.style_answer_ids.filtered(lambda a: a.question_label == 'Choli Neckline')
        new_neckline = neckline_ans.option_id.choice_ids.filtered(lambda c: c.name == 'Sweetheart Neck')
        neckline_ans.choice_id = new_neckline
        neckline_ans.choice_label = new_neckline.name

        # Reload from DB
        reloaded_line = self.env['tailoring.order.line'].browse(line.id)
        self.assertEqual(
            reloaded_line.style_answer_ids.filtered(lambda a: a.question_label == 'Ghagra Silhouette').choice_label,
            'A-Line Ghagra'
        )
        self.assertEqual(
            reloaded_line.style_answer_ids.filtered(lambda a: a.question_label == 'Choli Neckline').choice_label,
            'Sweetheart Neck'
        )

    def test_ghagra_and_coat_multi_line_independence(self):
        """Multi-garment lines in same order remain independent without crosstalk."""
        order = self._order(gender='both', garments=self.ghagra | self.coat)
        ghagra_line = order.order_line_ids.filtered(lambda l: l.garment_type_id == self.ghagra)
        coat_line = order.order_line_ids.filtered(lambda l: l.garment_type_id == self.coat)

        ghagra_labels = ghagra_line.style_answer_ids.mapped('question_label')
        coat_labels = coat_line.style_answer_ids.mapped('question_label')

        self.assertIn('Ghagra Silhouette', ghagra_labels)
        self.assertIn('Choli Neckline', ghagra_labels)
        self.assertNotIn('Lapel Style', ghagra_labels)
        self.assertNotIn('Coat Fit', ghagra_labels)

        self.assertIn('Lapel Style', coat_labels)
        self.assertIn('Coat Fit', coat_labels)
        self.assertNotIn('Ghagra Silhouette', coat_labels)
        self.assertNotIn('Choli Neckline', coat_labels)

    def test_ghagra_switch_to_coat_clears_ghagra_styles(self):
        """Switching garment line from Ghagra to Coat clears Ghagra styles and loads Coat styles."""
        order = self._order(gender='both', garments=self.ghagra)
        line = order.order_line_ids[0]
        self.assertIn('Ghagra Silhouette', line.style_answer_ids.mapped('question_label'))

        line.garment_type_id = self.coat
        line._onchange_garment_type_id()

        labels = line.style_answer_ids.mapped('question_label')
        self.assertIn('Lapel Style', labels)
        self.assertIn('Coat Fit', labels)
        self.assertNotIn('Ghagra Silhouette', labels)
        self.assertNotIn('Choli Neckline', labels)

    def test_ghagra_choice_reference_image_and_description_in_bilingual_payload(self):
        """Bilingual payload includes reference image and description when present."""
        order = self._order(gender='ladies', garments=self.ghagra)
        line = order.order_line_ids[0]
        silhouette_ans = line.style_answer_ids.filtered(lambda a: a.question_label == 'Ghagra Silhouette')

        # Add image and description to the choice
        choice = silhouette_ans.choice_id
        choice.description = 'Full flare circular ghagra with maximum volume.'
        # 1x1 transparent GIF in base64
        choice.reference_image = 'R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7'

        silhouette_ans._compute_bilingual_style()
        bilingual = silhouette_ans.bilingual_style
        self.assertTrue(bilingual['selected_image_url'])
        self.assertIn(f'id={choice.id}', bilingual['selected_image_url'])
        self.assertEqual(bilingual['selected_description'], 'Full flare circular ghagra with maximum volume.')

        matching_choice = next(c for c in bilingual['choices'] if c['id'] == choice.id)
        self.assertTrue(matching_choice['has_image'])
        self.assertTrue(matching_choice['image_url'])
        self.assertEqual(matching_choice['description'], 'Full flare circular ghagra with maximum volume.')
