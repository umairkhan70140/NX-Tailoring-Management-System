"""Department-aware selection using the existing garment/template configuration."""
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class GarmentType(models.Model):
    _inherit = 'tailoring.garment.type'

    def _department_templates(self, department, profile=None):
        self.ensure_one()
        templates = self.measurement_template_ids.filtered('active')
        # An unchanged historical garment retains its own configuration when the
        # order department is corrected; selection domains only govern new choices.
        effective = self.gender if self.gender != 'both' else department
        common = templates.filtered(lambda t: t.gender == 'both')
        eligible = templates if effective not in ('gents', 'ladies') else templates.filtered(
            lambda t: t.gender in (effective, 'both'))
        if profile and profile in eligible:
            if not profile.line_ids.filtered(lambda e: e.active and e.group_id.active and e.measurement_type_id.active):
                return templates.browse(), _('The selected measurement profile has no active definitions. Review its configuration.')
            return profile, False
        warning = _('The saved measurement profile does not match this department; choose an applicable profile.') if profile else False
        specific = eligible - common
        if effective not in ('gents', 'ladies') and specific:
            return templates.browse(), _('Select a measurement profile for this Both-department garment line.')
        chosen = specific | common
        if not chosen:
            if self.gender == 'both' and not templates and self.measurement_type_ids:
                return chosen, _('No department-specific template is configured; using the manually configured shared measurements.')
            if self.gender == 'both' or templates:
                return chosen, _('No applicable measurement template is configured for this department and garment.')
            return chosen, False  # Existing manual measurement definitions remain supported.
        seen = set()
        for entry in chosen.line_ids.filtered(lambda e: e.active and e.group_id.active and e.measurement_type_id.active):
            key = (entry.measurement_type_id.id, entry.group_id.id)
            if key in seen:
                return templates.browse(), _('Conflicting measurement templates: select one explicit measurement profile.')
            seen.add(key)
        if not seen:
            return templates.browse(), _('No active measurement definitions are configured for this garment and department.')
        if self.gender == 'both' and effective in ('gents', 'ladies') and not specific:
            warning = warning or _('No department-specific profile is configured; using the configured shared Both measurements.')
        return chosen, warning


class TailoringOrder(models.Model):
    _inherit = 'tailoring.order'

    def write(self, vals):
        result = super().write(vals)
        if 'gender' in vals:
            self.order_line_ids._initialize_configuration()
        return result

    @api.onchange('gender')
    def _onchange_department_warning(self):
        result = super()._onchange_department_warning()
        self.order_line_ids._initialize_configuration()
        return result


class TailoringOrderLine(models.Model):
    _inherit = 'tailoring.order.line'

    measurement_profile_id = fields.Many2one(
        'tailoring.measurement.template', string='Measurement Profile', ondelete='restrict',
        domain="[('id', 'in', available_measurement_profile_ids)]",
        help='Select a configured profile when the order department or template mapping is ambiguous.',
    )
    available_measurement_profile_ids = fields.Many2many(
        'tailoring.measurement.template', compute='_compute_department_configuration',
    )
    measurement_configuration_warning = fields.Text(compute='_compute_department_configuration')
    measurement_effective_gender = fields.Selection(
        [('gents', 'Gents'), ('ladies', 'Ladies'), ('both', 'Both')],
        compute='_compute_department_configuration',
    )

    @api.depends('order_id.gender', 'garment_type_id', 'garment_type_id.gender',
                 'garment_type_id.measurement_template_ids', 'garment_type_id.measurement_template_ids.gender',
                 'garment_type_id.measurement_template_ids.active', 'measurement_profile_id')
    def _compute_department_configuration(self):
        for line in self:
            garment = line.garment_type_id
            department = garment.gender if garment and garment.gender != 'both' else line.order_id.gender
            candidates = garment.measurement_template_ids.filtered('active')
            line.available_measurement_profile_ids = candidates.filtered(
                lambda t: department not in ('gents', 'ladies') or t.gender in (department, 'both'))
            line.measurement_effective_gender = (
                line.measurement_profile_id.gender if line.measurement_profile_id._origin.id in line.available_measurement_profile_ids._origin.ids
                else department or 'both')
            line.measurement_configuration_warning = garment._department_templates(
                line.order_id.gender, line.measurement_profile_id)[1] if garment else False

    def _check_new_garment_selection(self):
        for line in self:
            garment = line.garment_type_id
            department = line.order_id.gender
            if garment and department not in ('gents', 'ladies', 'both'):
                raise ValidationError(_('Please select Department / Suit Type first.'))
            if garment and (not garment.active or department in ('gents', 'ladies')
                            and garment.gender not in (department, 'both')):
                raise ValidationError(_('Choose an active garment classified for this department or Both.'))

    def _check_new_measurement_profile(self):
        for line in self:
            if line.measurement_profile_id and line.measurement_profile_id._origin.id not in line.available_measurement_profile_ids._origin.ids:
                raise ValidationError(_('Choose an active measurement profile assigned to this garment and department.'))

    def _measurement_specs(self):
        self.ensure_one()
        garment = self.garment_type_id
        if not garment:
            return {}
        templates, warning = garment._department_templates(self.order_id.gender, self.measurement_profile_id)
        if not templates and warning and (garment.measurement_template_ids or not garment.measurement_type_ids):
            return {}
        return self._specs_for_garment(garment, templates=templates)

    @api.model
    def default_get(self, fields_list):
        result = super().default_get(fields_list)
        if 'measurement_line_ids' in fields_list and 'default_measurement_line_ids' not in self.env.context:
            values = {key: value for key, value in result.items() if key != 'measurement_line_ids'}
            values.setdefault('order_id', self.env.context.get('default_order_id'))
            line = self.new(values)
            if line.garment_type_id:
                result['measurement_line_ids'] = self._new_measurement_commands(
                    line.garment_type_id, specs=line._measurement_specs())
        return result

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            values = dict(vals)
            values.setdefault('order_id', self.env.context.get('default_order_id'))
            if not values.get('garment_type_id') and values.get('order_id'):
                values['garment_type_id'] = self.env['tailoring.order'].browse(values['order_id']).garment_type_id.id
            line = self.new(values)
            line._check_new_garment_selection()
            line._check_new_measurement_profile()
            if line.garment_type_id and 'measurement_line_ids' not in vals:
                line.garment_type_id._ensure_measurement_templates()
                vals['measurement_line_ids'] = self._new_measurement_commands(line.garment_type_id, specs=line._measurement_specs())
        return super().create(vals_list)

    def write(self, vals):
        changed = self.filtered(lambda line: 'garment_type_id' in vals and line.garment_type_id.id != vals['garment_type_id'])
        profile_changed = self.filtered(lambda line: 'measurement_profile_id' in vals
                                        and line.measurement_profile_id.id != vals['measurement_profile_id'])
        result = super().write(vals)
        changed._check_new_garment_selection()
        if 'measurement_profile_id' in vals:
            profile_changed._check_new_measurement_profile()
            self._initialize_configuration()
        return result

    @api.onchange('measurement_profile_id')
    def _onchange_measurement_profile(self):
        self._initialize_configuration()
