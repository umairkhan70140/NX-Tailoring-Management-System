from odoo import api, fields, models, Command
from odoo.exceptions import UserError, ValidationError


class TailoringOrder(models.Model):
    _inherit = 'tailoring.order'

    department_warning = fields.Text(compute='_compute_department_warning')

    @api.depends('gender', 'order_line_ids.garment_type_id.gender')
    def _compute_department_warning(self):
        for order in self:
            conflicts = order.order_line_ids.filtered(
                lambda line: order.gender in ('gents', 'ladies')
                and line.garment_type_id.gender not in (order.gender, 'both')
            )
            order.department_warning = (
                'Existing garments do not match this department: '
                + ', '.join(conflicts.mapped('garment_type_id.name'))
                + '. Their styles and measurements have been preserved.'
            ) if conflicts else False

    @api.onchange('gender')
    def _onchange_department_warning(self):
        if not self.gender or not self.order_line_ids:
            return

        gents_conflicts = self.order_line_ids.filtered(
            lambda l: l.garment_type_id and l.garment_type_id.gender == 'gents'
        )
        ladies_conflicts = self.order_line_ids.filtered(
            lambda l: l.garment_type_id and l.garment_type_id.gender == 'ladies'
        )

        if self.gender == 'ladies' and gents_conflicts:
            prev_gender = self._origin.gender if (self._origin and self._origin.gender in ('gents', 'both')) else 'gents'
            self.gender = prev_gender
            names = ', '.join(dict.fromkeys(gents_conflicts.mapped('garment_type_id.name')))
            return {
                'warning': {
                    'title': 'Cannot Switch Department',
                    'message': (
                        f'Cannot switch to Ladies department because this order already contains Gents garment(s): {names}.\n\n'
                        'You can switch to "Both" to allow garments from both departments, '
                        'or remove the Gents garments before switching to Ladies.'
                    ),
                }
            }

        if self.gender == 'gents' and ladies_conflicts:
            prev_gender = self._origin.gender if (self._origin and self._origin.gender in ('ladies', 'both')) else 'ladies'
            self.gender = prev_gender
            names = ', '.join(dict.fromkeys(ladies_conflicts.mapped('garment_type_id.name')))
            return {
                'warning': {
                    'title': 'Cannot Switch Department',
                    'message': (
                        f'Cannot switch to Gents department because this order already contains Ladies garment(s): {names}.\n\n'
                        'You can switch to "Both" to allow garments from both departments, '
                        'or remove the Ladies garments before switching to Gents.'
                    ),
                }
            }

        if self.department_warning:
            return {'warning': {'title': 'Review garment departments', 'message': self.department_warning}}


class TailoringOrderLine(models.Model):
    _inherit = 'tailoring.order.line'

    style_answer_ids = fields.One2many('tailoring.style.answer', 'order_line_id', copy=True, string='Style Options')
    style_setup_requested = fields.Integer(store=False)
    configured_measurement_type_ids = fields.Many2many(related='garment_type_id.measurement_type_ids')
    save_as_measurement_template = fields.Boolean(
        string='Save as Customer Measurement Template', copy=False,
        help='Reuse this garment line as the customer template. Repeated saves update this same record.',
    )
    measurement_source_line_id = fields.Many2one(
        'tailoring.order.line', string='Historical Measurement Source', ondelete='set null', copy=False,
    )

    @api.depends('garment_type_id.name', 'order_id.name')
    def _compute_display_name(self):
        for line in self:
            reference = f'JOB/{line.id:05d}' if isinstance(line.id, int) else 'New garment line'
            line.display_name = f'{line.garment_type_id.name or "Garment"} — {line.order_id.name or "New"} · {reference}'

    def _applicable_style_options(self):
        self.ensure_one()
        if not self.garment_type_id:
            return self.env['tailoring.style.option']
        genders = {'gents', 'ladies', 'both'}
        if self.order_id.gender in ('gents', 'ladies'):
            genders &= {self.order_id.gender, 'both'}
        if self.garment_type_id.gender in ('gents', 'ladies'):
            genders &= {self.garment_type_id.gender, 'both'}
        return self.env['tailoring.style.option'].search([
            ('garment_type_ids', 'in', self.garment_type_id.ids), ('gender', 'in', list(genders)),
        ])

    def _initialize_configuration(self):
        """Append missing definitions only; never replace saved input or history."""
        for line in self:
            if not line.garment_type_id:
                continue
            line.garment_type_id._ensure_measurement_templates()
            options = line._applicable_style_options()
            if line.order_id.state in ('draft', 'pending', False):
                stale = line.style_answer_ids.filtered(
                    lambda a: a.option_id.garment_type_ids and line.garment_type_id not in a.option_id.garment_type_ids
                )
                if stale:
                    if isinstance(line.id, int):
                        stale.unlink()
                    else:
                        line.style_answer_ids -= stale
            existing_options = line.style_answer_ids.option_id
            style_commands = []
            previous_line = line._previous_measurement_line()
            previous_choices = {}
            if previous_line:
                for prev_ans in previous_line.style_answer_ids:
                    if prev_ans.choice_id and prev_ans.choice_id.active:
                        previous_choices[prev_ans.option_id.id] = prev_ans.choice_id

            for option in options - existing_options:
                prev_choice = previous_choices.get(option.id)
                default = prev_choice or option.default_choice_id.filtered('active') or option.choice_ids.filtered('active')[:1]
                style_commands.append(Command.create({
                    'option_id': option.id, 'question_label': option.name,
                    'choice_id': default.id or False, 'choice_label': default.name or False,
                }))
            for answer in line.style_answer_ids.filtered(lambda a: not a.choice_id and a.applicable):
                prev_choice = previous_choices.get(answer.option_id.id)
                default = prev_choice or answer.option_id.default_choice_id.filtered('active') or answer.option_id.choice_ids.filtered('active')[:1]
                if default:
                    answer.choice_id = default
                    answer.choice_label = default.name
            measurement_commands = line._measurement_configuration_commands()
            vals = {}
            if style_commands:
                vals['style_answer_ids'] = style_commands
            if measurement_commands:
                vals['measurement_line_ids'] = measurement_commands
            if vals:
                line.with_context(skip_style_initialization=True).update(vals)

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines._initialize_configuration()
        lines._validate_required_styles()
        return lines

    def write(self, vals):
        result = super().write(vals)
        if not self.env.context.get('skip_style_initialization'):
            if 'garment_type_id' in vals:
                self._initialize_configuration()
            if 'style_answer_ids' in vals or 'garment_type_id' in vals:
                self._validate_required_styles()
        return result

    def _validate_required_styles(self):
        for line in self:
            for answer in line.style_answer_ids.filtered(lambda a: not a.choice_id and a.applicable):
                default = answer.option_id.default_choice_id.filtered('active') or answer.option_id.choice_ids.filtered('active')[:1]
                if default:
                    answer.choice_id = default
                    answer.choice_label = default.name
            required_options = line._applicable_style_options().filtered('required')
            answered = line.style_answer_ids.filtered('choice_id').option_id
            missing = required_options - answered
            if missing:
                for option in missing:
                    default = option.default_choice_id.filtered('active') or option.choice_ids.filtered('active')[:1]
                    if default:
                        existing = line.style_answer_ids.filtered(lambda a: a.option_id == option)
                        if existing:
                            existing.choice_id = default
                            existing.choice_label = default.name
                        else:
                            line.style_answer_ids = [Command.create({
                                'option_id': option.id,
                                'question_label': option.name,
                                'choice_id': default.id,
                                'choice_label': default.name,
                            })]
                            missing -= option
                if missing:
                    raise ValidationError('Please answer the required style questions: ' + ', '.join(missing.mapped('name')))

    @api.onchange('style_setup_requested')
    def _onchange_style_setup(self):
        self._initialize_configuration()

    @api.onchange('garment_type_id')
    def _onchange_garment_type_id(self):
        for line in self:
            if not line.price_unit:
                line.price_unit = line.order_id.price or self.env.context.get('default_price_unit', 0.0)
            if line.garment_type_id:
                stale = line.style_answer_ids.filtered(
                    lambda a: a.option_id.garment_type_ids and line.garment_type_id not in a.option_id.garment_type_ids
                )
                if stale:
                    line.style_answer_ids -= stale
        self._initialize_configuration()

    def _previous_measurement_line(self):
        self.ensure_one()
        if not self.partner_id or not self.garment_type_id:
            return self.browse()
        domain = [
            ('order_id.partner_id', '=', self.partner_id.id),
            ('garment_type_id', '=', self.garment_type_id.id),
            ('order_id', '!=', self.order_id.id),
            ('measurement_line_ids', 'any', [
                ('value', '>', 0),
                ('measurement_type_id', 'in', self.garment_type_id.measurement_type_ids.ids),
            ]),
            ('order_id.order_date', '<=', self.order_id.order_date),
        ]
        if self.id and isinstance(self.id, int):
            domain.append(('id', '<', self.id))
        return self.search(domain, order='save_as_measurement_template desc, id desc', limit=1)

    @api.constrains('measurement_source_line_id', 'garment_type_id', 'order_id')
    def _check_measurement_source(self):
        for line in self:
            source = line.measurement_source_line_id
            if source and (source.partner_id != line.partner_id or source.garment_type_id != line.garment_type_id
                           or source.order_id == line.order_id or source.id >= line.id):
                raise ValidationError('Historical measurements must belong to an earlier order for the same customer and garment.')

    def get_measurement_history(self):
        self.ensure_one()
        self.check_access('read')
        source = self._previous_measurement_line()
        if not source:
            return False
        configured = self.garment_type_id.measurement_type_ids
        return {
            'source_id': source.id,
            'order': source.order_id.name,
            'date': fields.Date.to_string(source.order_id.order_date),
            'is_template': source.save_as_measurement_template,
            'measurements': [{
                'type_id': measurement.measurement_type_id.id,
                'label': measurement.measurement_type_id.name,
                'value': measurement.value,
                'unit': measurement.unit,
            } for measurement in source.measurement_line_ids
                if measurement.measurement_type_id in configured and measurement.value > 0],
        }

    def action_load_measurements(self):
        """Legacy entry point: fill empty values from compatible history only."""
        self.ensure_one()
        self.check_access('write')
        source = self._previous_measurement_line()
        if not source:
            return {
                'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'message': 'No previous compatible customer measurements were found.', 'type': 'info'},
            }
        self._initialize_configuration()
        source_values = {m.measurement_type_id.id: m.value for m in source.measurement_line_ids}
        for measurement in self.measurement_line_ids:
            if (measurement.measurement_type_id in self.garment_type_id.measurement_type_ids
                    and not measurement.value and source_values.get(measurement.measurement_type_id.id)):
                measurement.value = source_values[measurement.measurement_type_id.id]
        self.measurement_source_line_id = source
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def action_preview_measurements(self):
        self.ensure_one()
        self.check_access('read')
        if not self._previous_measurement_line():
            raise UserError('No previous compatible customer measurements were found.')
        return {
            'type': 'ir.actions.act_window', 'name': 'Previous Customer Measurements',
            'res_model': 'tailoring.measurement.history.wizard', 'view_mode': 'form', 'target': 'new',
            'context': {'default_order_line_id': self.id},
        }

    @api.model
    def _initialize_missing_style_answers(self):
        """Append style configuration to any draft/pending order lines that have none."""
        draft_lines = self.search([
            ('garment_type_id', '!=', False),
            ('order_id.state', 'in', ('draft', 'pending', False)),
        ])
        for line in draft_lines:
            applicable = line._applicable_style_options()
            if applicable and not line.style_answer_ids:
                line._initialize_configuration()


class GarmentMeasurementLine(models.Model):
    _inherit = 'tailoring.measurement.line'

    def write(self, vals):
        if 'order_line_id' in vals and any(line.order_line_id.id != vals['order_line_id'] for line in self):
            raise ValidationError('Measurements cannot be moved to another garment line.')
        return super().write(vals)
