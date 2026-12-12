from odoo import api, fields, models
from odoo.exceptions import ValidationError


class TailoringStyleOption(models.Model):
    _name = 'tailoring.style.option'
    _description = 'Garment Style Question'
    _order = 'sequence, id'

    name = fields.Char(string='English Question Label', required=True)
    name_urdu = fields.Char(string='Urdu Question Label')
    description = fields.Text(string='Description')
    reference_image = fields.Image(
        string='Reference Image',
        max_width=1024,
        max_height=1024,
        help='Optional visual reference image for this style category.',
    )
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    garment_type_ids = fields.Many2many('tailoring.garment.type', string='Applicable Garments', required=True)
    gender = fields.Selection([
        ('gents', 'Gents'), ('ladies', 'Ladies'), ('both', 'Both'),
    ], required=True, default='both', string='Department')
    required = fields.Boolean(string='Answer Required')
    choice_ids = fields.One2many('tailoring.style.choice', 'option_id', string='Choices', copy=True)
    choice_count = fields.Integer(string='Choices Count', compute='_compute_choice_count')
    default_choice_id = fields.Many2one(
        'tailoring.style.choice', string='Default Choice', ondelete='set null', copy=False,
        domain="[('option_id', '=', id), ('active', '=', True)]",
    )

    @api.depends('choice_ids')
    def _compute_choice_count(self):
        for option in self:
            option.choice_count = len(option.choice_ids)

    @api.constrains('default_choice_id', 'choice_ids')
    def _check_default_choice(self):
        for option in self:
            if option.default_choice_id and option.default_choice_id.option_id != option:
                raise ValidationError('The default choice must belong to this style question.')

    @api.model
    def _ensure_starter_options(self, definitions):
        """Create editable starter examples once, including their default choices."""
        for sequence, (key, label, garment_xmlid, gender, names) in enumerate(definitions, 1):
            xmlid = f'nx_tailoring_management.style_{key}'
            existing = self.env.ref(xmlid, raise_if_not_found=False)
            garment_rec = self.env.ref(garment_xmlid, raise_if_not_found=False)
            garment_ids = [garment_rec.id] if garment_rec else []
            option = self._load_records([{
                'xml_id': xmlid, 'noupdate': True,
                'values': {} if existing else {
                    'name': label, 'gender': gender,
                    'garment_type_ids': [fields.Command.set(garment_ids)],
                    'sequence': sequence * 10,
                },
            }], update=True)
            if existing:
                existing_choice_names = set(existing.choice_ids.mapped('name'))
                for index, name in enumerate(names, 1):
                    choice_xmlid = f'{xmlid}_choice_{index}'
                    choice_existing = self.env.ref(choice_xmlid, raise_if_not_found=False)
                    if not choice_existing and name not in existing_choice_names:
                        self.env['tailoring.style.choice']._load_records([{
                            'xml_id': choice_xmlid, 'noupdate': True,
                            'values': {'name': name, 'option_id': existing.id, 'sequence': index * 10},
                        }], update=True)
                continue
            choices = self.env['tailoring.style.choice']._load_records([{
                'xml_id': f'{xmlid}_choice_{index}', 'noupdate': True,
                'values': {'name': name, 'option_id': option.id, 'sequence': index * 10},
            } for index, name in enumerate(names, 1)], update=True)
            if choices and not option.default_choice_id:
                option.default_choice_id = choices[0]

    @api.model
    def _ensure_urdu_labels(self, translations):
        """Fill only empty starter labels; keep client wording and existing IDs."""
        for xmlid, english, urdu in translations:
            record = self.env.ref(xmlid, raise_if_not_found=False)
            if (record and record._name in ('tailoring.style.option', 'tailoring.style.choice')
                    and not (record.name_urdu or '').strip()
                    and ' '.join(record.name.split()).casefold() == ' '.join(english.split()).casefold()):
                record.name_urdu = urdu


class TailoringStyleChoice(models.Model):
    _name = 'tailoring.style.choice'
    _description = 'Garment Style Choice'
    _order = 'sequence, id'

    name = fields.Char(string='English Choice Label', required=True)
    name_urdu = fields.Char(string='Urdu Choice Label')
    description = fields.Text(string='Description')
    reference_image = fields.Image(
        string='Reference Image',
        max_width=1024,
        max_height=1024,
        help='Optional visual reference image for this style option.',
    )
    option_id = fields.Many2one('tailoring.style.option', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    @api.constrains('option_id')
    def _check_question_reassignment(self):
        for choice in self:
            answers = self.env['tailoring.style.answer'].search([('choice_id', '=', choice.id)])
            if any(answer.option_id != choice.option_id for answer in answers):
                raise ValidationError('A choice used in an order cannot be moved to another question. Archive it instead.')


class TailoringStyleAnswer(models.Model):
    _name = 'tailoring.style.answer'
    _description = 'Garment Line Style Answer'
    _order = 'sequence, id'

    order_line_id = fields.Many2one('tailoring.order.line', required=True, ondelete='cascade', index=True)
    option_id = fields.Many2one('tailoring.style.option', required=True, ondelete='restrict', index=True)
    choice_id = fields.Many2one(
        'tailoring.style.choice', ondelete='restrict', string='Style Choice',
        domain="[('option_id', '=', option_id), ('active', '=', True)]",
    )
    question_label = fields.Char(required=True, string='Question', copy=True)
    choice_label = fields.Char(string='Saved Choice', copy=True)
    bilingual_style = fields.Json(compute='_compute_bilingual_style', string='Bilingual Style Display')
    sequence = fields.Integer(related='option_id.sequence', store=True)
    is_required = fields.Boolean(related='option_id.required')
    applicable = fields.Boolean(compute='_compute_applicable')

    _line_question_unique = models.Constraint(
        'UNIQUE(order_line_id, option_id)', 'A garment line can have only one answer per style question.',
    )

    @api.depends('question_label', 'choice_label', 'choice_id',
                 'choice_id.reference_image', 'choice_id.description',
                 'option_id.reference_image', 'option_id.description',
                 'option_id.name', 'option_id.name_urdu', 'option_id.choice_ids.name',
                 'option_id.choice_ids.name_urdu', 'option_id.choice_ids.active',
                 'option_id.choice_ids.sequence', 'option_id.choice_ids.reference_image',
                 'option_id.choice_ids.description')
    def _compute_bilingual_style(self):
        for answer in self:
            option = answer.option_id
            choices = option.with_context(active_test=False).choice_ids.sorted(lambda c: (c.sequence, c.id))
            # Snapshot labels survive renaming/archiving. Never translate an old
            # label using a different, renamed choice's current translation.
            saved = choices.filtered(lambda c: c.name == answer.choice_label)
            saved_urdu = saved.name_urdu if len(saved) == 1 else False
            display_choices = []
            for choice in choices:
                if not choice.active and choice != answer.choice_id:
                    continue
                historical = choice == answer.choice_id and not choice.active and answer.choice_label
                name = answer.choice_label if historical else choice.name
                display_choices.append({
                    'id': choice.id,
                    'name': name,
                    'active': choice.active,
                    'name_urdu': choice.name_urdu if name == choice.name else False,
                    'has_image': bool(choice.reference_image),
                    'image_url': f'/web/image?model=tailoring.style.choice&id={choice.id}&field=reference_image' if choice.reference_image else False,
                    'description': choice.description or False,
                })
            selected_choice = answer.choice_id or (saved[:1] if saved else False)
            selected_image_url = (
                f'/web/image?model=tailoring.style.choice&id={selected_choice.id}&field=reference_image'
                if selected_choice and selected_choice.reference_image
                else (f'/web/image?model=tailoring.style.option&id={option.id}&field=reference_image' if option.reference_image else False)
            )
            selected_description = (
                selected_choice.description if selected_choice and selected_choice.description
                else (option.description or False)
            )
            answer.bilingual_style = {
                'question_urdu': option.name_urdu if answer.question_label == option.name else False,
                'saved_choice_urdu': saved_urdu,
                'choices': display_choices,
                'selected_image_url': selected_image_url,
                'selected_description': selected_description,
                'option_has_image': bool(option.reference_image),
                'option_image_url': f'/web/image?model=tailoring.style.option&id={option.id}&field=reference_image' if option.reference_image else False,
            }

    @api.depends('option_id.active', 'option_id.gender', 'option_id.garment_type_ids',
                 'order_line_id.garment_type_id', 'order_line_id.order_id.gender')
    def _compute_applicable(self):
        options_by_line = {line: line._applicable_style_options() for line in self.order_line_id}
        for answer in self:
            answer.applicable = answer.option_id in options_by_line.get(answer.order_line_id, self.env['tailoring.style.option'])

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            option = self.env['tailoring.style.option'].browse(vals.get('option_id'))
            if not vals.get('choice_id') and option:
                default = option.default_choice_id.filtered('active') or option.choice_ids.filtered('active')[:1]
                if default:
                    vals['choice_id'] = default.id
            choice = self.env['tailoring.style.choice'].browse(vals.get('choice_id'))
            vals.setdefault('question_label', option.name)
            vals.setdefault('choice_label', choice.name or False)
        return super().create(vals_list)

    def write(self, vals):
        if 'option_id' in vals and any(answer.option_id.id != vals['option_id'] for answer in self):
            raise ValidationError('Existing answers cannot be moved to another style question.')
        if 'order_line_id' in vals and any(answer.order_line_id.id != vals['order_line_id'] for answer in self):
            raise ValidationError('Existing answers cannot be moved to another garment line.')
        if 'choice_id' in vals:
            vals = dict(vals, choice_label=self.env['tailoring.style.choice'].browse(vals['choice_id']).name or False)
        return super().write(vals)

    @api.constrains('option_id', 'choice_id')
    def _check_choice(self):
        for answer in self:
            if answer.choice_id and answer.choice_id.option_id != answer.option_id:
                raise ValidationError('Select a choice from the corresponding style question.')
            if answer.applicable and answer.is_required and not answer.choice_id:
                raise ValidationError('Please answer the required style question: ' + answer.question_label)
