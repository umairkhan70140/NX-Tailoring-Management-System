from collections import Counter
from math import isfinite
import re

from odoo import api, fields, models, Command
from odoo.exceptions import ValidationError
from odoo.tools.float_utils import float_compare, float_round


def convert_measurement(value, source_unit, target_unit):
    if source_unit == target_unit:
        return value
    if {source_unit, target_unit} != {'inch', 'cm'}:
        raise ValidationError('A valid source and target measurement unit are required.')
    return round(value * 2.54 if source_unit == 'inch' else value / 2.54, 4)


def format_measurement_value(val):
    if val is None or val is False or not isfinite(val):
        return ''
    round_val = float_round(val, precision_digits=2)
    if round_val == 0:
        return ''
    int_part = int(round_val)
    dec_part = float_round(abs(round_val - int_part), precision_digits=2)
    if abs(dec_part - 0.5) < 0.0001:
        return f"{int_part} 1/2" if int_part else "1/2"
    if dec_part == 0:
        return str(int_part)
    formatted = f"{round_val:.2f}".rstrip('0').rstrip('.')
    return formatted


NEGATIVE_MEASUREMENT = 'Negative measurements are not allowed. Please enter a positive measurement.'


def parse_measurement_input(text):
    """Return the numeric value and canonical, lossless display intent."""
    text = str(text or '').strip().replace(',', '.').replace('½', ' 1/2').strip()
    if text.startswith('-'):
        raise ValidationError(NEGATIVE_MEASUREMENT)
    if not text:
        return 0.0, ''
    # Match the frontend's narrowly defined compact half notation.
    text = re.sub(r'^([1-9]\d+)1/2$', r'\1 1/2', text)
    fraction = re.fullmatch(r'(?:(\d+)[\s-]+)?(\d+)/(\d+)', text)
    if fraction:
        whole, numerator, denominator = (int(v or 0) for v in fraction.groups())
        if not denominator or numerator >= denominator:
            raise ValidationError('Enter a measurement such as 34 or 34 1/2.')
        value = whole + numerator / denominator
        canonical = ('%s ' % whole if whole else '') + '%s/%s' % (numerator, denominator)
    elif re.fullmatch(r'(?:\d+(?:\.\d*)?|\.\d+)', text):
        value = float(text)
        if not isfinite(value):
            raise ValidationError('Measurements must be finite numbers.')
        canonical = ('%.2f' % float_round(value, precision_digits=2)).rstrip('0').rstrip('.')
    else:
        raise ValidationError('Enter a measurement such as 34 or 34 1/2.')
    if not isfinite(value):
        raise ValidationError('Measurements must be finite numbers.')
    rounded = float_round(value, precision_digits=2)
    return rounded, canonical if rounded else ''


def measurement_representation(value, unit, text=None, input_unit=None):
    if text and input_unit == unit:
        return text
    if text and '/' not in text:
        return ('%.2f' % float_round(value, precision_digits=2)).rstrip('0').rstrip('.') if value else ''
    # Historical numeric records retain the existing half-inch convention.
    return format_measurement_value(value)


class GarmentMeasurementLine(models.Model):
    _inherit = 'tailoring.measurement.line'

    value = fields.Float(string='Measurement Value', required=True, digits=(16, 4), default=0.0)
    value_display = fields.Char(
        string='Measurement Display', compute='_compute_value_display',
        help='Formatted measurement value (e.g. 40 1/2 for 40.5, 40 for 40.00). Original numeric value is unchanged.',
    )
    inch_value = fields.Float(
        string='Numeric Measurement (Inches)', compute='_compute_inch_value', inverse='_inverse_inch_value',
        digits=(16, 2), help='Inches; edits round to two decimals. Recorded units and historical precision are preserved.',
    )

    input_text = fields.Char(copy=True, string='Entered Measurement')
    input_unit = fields.Selection([('inch', 'Inches'), ('cm', 'Centimeters')], copy=True)
    value_input = fields.Char(compute='_compute_measurement_inputs', inverse='_inverse_value_input', string='Measurement Entry (Selected Unit)')
    inch_input = fields.Char(compute='_compute_measurement_inputs', inverse='_inverse_inch_input', string='Measurement Entry (Inches)')

    @api.depends('value', 'unit', 'input_text', 'input_unit')
    def _compute_measurement_inputs(self):
        for measurement in self:
            measurement.value_input = measurement._display_in_unit(measurement.unit or 'inch')
            measurement.inch_input = measurement._display_in_unit('inch')

    @api.model
    def _combine_tailor_print_values(self, primary, secondary=False, third=False):
        """Read-only print composition; notation is never parsed as a number."""
        result = '' if primary is False or primary is None else str(primary)
        for value in (secondary, third):
            text = '' if value is False or value is None else str(value)
            if not text:
                continue
            # Quotes attach to the preceding value. Existing boundary whitespace
            # is retained, and ordinary notation gets exactly one separator.
            separator = '' if not result or result[-1].isspace() or text[0].isspace() or text[0] in "\"'" else ' '
            result += separator + text
        return result

    def _tailor_print_value(self, unit=None):
        self.ensure_one()
        return self._combine_tailor_print_values(
            self._display_in_unit(unit or self.unit or 'inch'), self.measurement_2, self.measurement_3)

    def _display_in_unit(self, unit):
        self.ensure_one()
        value = convert_measurement(self.value, self.unit or 'inch', unit)
        return measurement_representation(value, unit, self.input_text, self.input_unit)

    def _set_measurement_input(self, text, unit):
        value, canonical = parse_measurement_input(text)
        vals = {'value': convert_measurement(value, unit, self.unit or 'inch'),
                'input_text': canonical, 'input_unit': unit}
        self._update_measurement_values(vals)

    def _update_measurement_values(self, vals):
        # Persist the numeric value and its provenance together. update() writes
        # stored records one field at a time and can trigger the consistency
        # constraint before input_unit has been saved.
        if isinstance(self.id, int):
            self.write(vals)
        else:
            self.update(vals)

    def _inverse_value_input(self):
        for measurement in self:
            measurement._set_measurement_input(measurement.value_input, measurement.unit or 'inch')

    def _inverse_inch_input(self):
        for measurement in self:
            measurement._set_measurement_input(measurement.inch_input, 'inch')

    @api.onchange('value_input')
    def _onchange_value_input(self):
        self._inverse_value_input()

    @api.onchange('inch_input')
    def _onchange_inch_input(self):
        self._inverse_inch_input()

    @api.depends('value', 'unit', 'input_text', 'input_unit')
    def _compute_value_display(self):
        for measurement in self:
            measurement.value_display = measurement._display_in_unit(measurement.unit or 'inch')

    @api.depends('value', 'unit')
    def _compute_inch_value(self):
        for measurement in self:
            measurement.inch_value = convert_measurement(measurement.value, measurement.unit or 'inch', 'inch')

    def _inverse_inch_value(self):
        for measurement in self:
            if measurement.inch_value < 0:
                raise ValidationError(NEGATIVE_MEASUREMENT)
            if not isfinite(measurement.inch_value):
                raise ValidationError('Measurements must be finite numbers.')
            inches = float_round(measurement.inch_value, precision_digits=2)
            value = convert_measurement(inches, 'inch', measurement.unit or 'inch')
            if float_compare(value, measurement.value, precision_digits=4):
                measurement.value = value
    # A stored snapshot replaces the old related unit. Configuration changes must
    # never reinterpret already recorded numbers.
    unit = fields.Selection([('inch', 'Inches'), ('cm', 'Centimeters')], related=False, store=True, readonly=True, string='Recorded Unit')
    template_line_id = fields.Many2one('tailoring.measurement.template.line', ondelete='set null', index=True)
    group_id = fields.Many2one('tailoring.measurement.group', ondelete='restrict', readonly=True)
    label_snapshot = fields.Char(readonly=True)
    urdu_snapshot = fields.Char(readonly=True)
    group_name_snapshot = fields.Char(readonly=True)
    group_urdu_snapshot = fields.Char(readonly=True)
    selected = fields.Boolean(
        string='Selected', default=True,
        help='Show this measurement for entry. Unchecking keeps its recorded value. Selection is saved with this garment line.',
    )
    measurement_label = fields.Char(compute='_compute_presentation')
    measurement_urdu = fields.Char(compute='_compute_presentation')
    measurement_group = fields.Char(compute='_compute_presentation')
    measurement_group_urdu = fields.Char(compute='_compute_presentation')
    measurement_required = fields.Boolean(compute='_compute_presentation')
    measurement_help = fields.Text(compute='_compute_presentation')
    measurement_sequence = fields.Integer(compute='_compute_presentation')
    measurement_key = fields.Char(compute='_compute_presentation')
    measurement_applicable = fields.Boolean(compute='_compute_presentation')

    _template_entry_unique = models.Constraint(
        'UNIQUE(order_line_id, template_line_id)', 'This component measurement already exists on this garment line.',
    )

    def _identity_key(self):
        self.ensure_one()
        entry = self.template_line_id
        definition = entry.measurement_type_id or self.measurement_type_id
        group_id = (self.group_id or entry.group_id).id or False
        return definition.id, group_id

    @api.depends('template_line_id', 'template_line_id.english_label', 'template_line_id.urdu_label',
                 'template_line_id.active', 'template_line_id.required', 'template_line_id.sequence',
                 'template_line_id.help_text', 'template_line_id.group_id.active',
                 'template_line_id.group_id.sequence', 'template_line_id.template_id.active',
                 'measurement_type_id.name', 'measurement_type_id.urdu_label', 'measurement_type_id.help_text',
                 'measurement_type_id.active', 'order_line_id.order_id.gender', 'order_line_id.measurement_profile_id',
                 'order_line_id.garment_type_id.measurement_template_ids',
                 'order_line_id.garment_type_id.measurement_type_ids', 'group_id.name', 'group_id.urdu_label')
    def _compute_presentation(self):
        keys_by_line = {line: line._measurement_specs() for line in self.order_line_id}
        for measurement in self:
            entry = measurement.template_line_id
            group = measurement.group_id or entry.group_id
            measurement.measurement_label = entry.english_label or measurement.label_snapshot or measurement.measurement_type_id.name
            measurement.measurement_urdu = entry.urdu_label or measurement.urdu_snapshot or measurement.measurement_type_id.urdu_label
            measurement.measurement_group = group.name or measurement.group_name_snapshot or 'Additional Measurements'
            measurement.measurement_group_urdu = group.urdu_label or measurement.group_urdu_snapshot
            measurement.measurement_required = bool(entry.required)
            measurement.measurement_help = entry.help_text or measurement.measurement_type_id.help_text
            measurement.measurement_sequence = (group.sequence * 10000 + entry.sequence) if (entry and group) else 999999
            key = measurement._identity_key()
            measurement.measurement_key = f'{key[0]}:{key[1] or 0}'
            specs = keys_by_line.get(measurement.order_line_id, {})
            measurement.measurement_applicable = key in specs and (
                not entry or bool(specs[key]) and specs[key].id == entry.id)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._validate_inch_input(vals)
            entry = self.env['tailoring.measurement.template.line'].browse(vals.get('template_line_id'))
            definition = self.env['tailoring.measurement.type'].browse(vals.get('measurement_type_id'))
            garment = self.env['tailoring.order.line'].browse(vals.get('order_line_id')).garment_type_id
            vals.setdefault('selected', bool(vals.get('value')) or self._default_selected(entry, garment))
            if entry:
                vals.setdefault('group_id', entry.group_id.id)
                vals.setdefault('group_name_snapshot', entry.group_id.name)
                vals.setdefault('group_urdu_snapshot', entry.group_id.urdu_label)
            vals.setdefault('unit', entry.unit or definition.unit or 'inch')
            vals.setdefault('label_snapshot', entry.english_label or definition.name)
            vals.setdefault('urdu_snapshot', entry.urdu_label or definition.urdu_label)
        return super().create(vals_list)

    @api.model
    def _default_selected(self, entry, garment):
        return entry.default_checked if entry else not any(garment.measurement_template_ids.mapped('selection_profile'))

    def write(self, vals):
        vals = dict(vals)
        if {'value', 'inch_value'} & vals.keys() and 'input_text' not in vals:
            vals.update(input_text=False, input_unit=False)
        self._validate_inch_input(vals)
        if vals.get('template_line_id'):
            entry = self.env['tailoring.measurement.template.line'].browse(vals['template_line_id'])
            if any(measurement.group_id and measurement.group_id != entry.group_id for measurement in self):
                raise ValidationError('A recorded measurement cannot move to another component.')
            # Onchange payloads can omit readonly metadata. Resolve the component
            # on the server as well, without changing the recorded number/unit.
            vals = dict(vals)
            if not vals.get('group_id'):
                vals['group_id'] = entry.group_id.id
            vals.setdefault('group_name_snapshot', entry.group_id.name)
            vals.setdefault('group_urdu_snapshot', entry.group_id.urdu_label)
        for measurement in self:
            if 'unit' in vals and measurement.unit and vals['unit'] != measurement.unit:
                expected = convert_measurement(measurement.value, measurement.unit, vals['unit'])
                if 'value' not in vals or float_compare(vals['value'], expected, precision_digits=4):
                    raise ValidationError('Use Convert Unit to change a recorded measurement unit without changing its physical size.')
            if 'measurement_type_id' in vals and measurement.value and vals['measurement_type_id'] != measurement.measurement_type_id.id:
                raise ValidationError('A recorded measurement cannot change definition. Add a new measurement instead.')
        return super().write(vals)

    @api.model
    def _validate_inch_input(self, vals):
        if 'inch_value' in vals:
            value = float(vals['inch_value'] or 0)
            if value < 0:
                raise ValidationError(NEGATIVE_MEASUREMENT)
            if not isfinite(value):
                raise ValidationError('Measurements must be finite numbers.')
        if 'value' in vals:
            value = float(vals['value'] or 0)
            if value < 0:
                raise ValidationError(NEGATIVE_MEASUREMENT)
            if not isfinite(value):
                raise ValidationError('Measurements must be finite numbers.')

    @api.constrains('value')
    def _check_finite_measurement(self):
        for measurement in self:
            if measurement.value < 0:
                raise ValidationError(NEGATIVE_MEASUREMENT)
            if not isfinite(measurement.value):
                raise ValidationError('Measurements must be finite numbers.')

    @api.constrains('input_text', 'input_unit', 'value', 'unit')
    def _check_input_representation(self):
        for measurement in self.filtered('input_text'):
            value, canonical = parse_measurement_input(measurement.input_text)
            expected = convert_measurement(value, measurement.input_unit, measurement.unit or 'inch')
            if canonical != measurement.input_text or float_compare(expected, measurement.value, precision_digits=4):
                raise ValidationError('Measurement text must match its numeric value and recorded unit.')

    @api.constrains('template_line_id', 'group_id')
    def _check_component(self):
        for measurement in self:
            if measurement.template_line_id and measurement.group_id != measurement.template_line_id.group_id:
                raise ValidationError('The recorded measurement component must match its configured entry.')

    def action_convert_unit(self):
        for measurement in self:
            target = 'cm' if measurement.unit == 'inch' else 'inch'
            measurement.with_context(convert_measurement_unit=True).write({
                'value': convert_measurement(measurement.value, measurement.unit, target), 'unit': target,
                'input_text': measurement.input_text, 'input_unit': measurement.input_unit,
            })
        return False


class TailoringOrderLine(models.Model):
    _inherit = 'tailoring.order.line'

    show_measurement_guide = fields.Boolean(compute='_compute_show_measurement_guide')
    gents_measurement_input = fields.Boolean(compute='_compute_gents_measurement_input')
    coat_measurement_input = fields.Boolean(compute='_compute_coat_measurement_input')
    pant_measurement_input = fields.Boolean(compute='_compute_pant_measurement_input')
    shirt_measurement_input = fields.Boolean(compute='_compute_shirt_measurement_input')
    garment_guide_image = fields.Char(related='garment_type_id.guide_image_filename', readonly=True)
    has_configured_guide_image = fields.Boolean(related='garment_type_id.has_configured_guide_image', readonly=True)
    garment_write_date = fields.Datetime(string='Garment Configuration Updated On', related='garment_type_id.write_date', readonly=True)
    garment_has_custom_diagram = fields.Boolean(compute='_compute_garment_has_custom_diagram')
    measurement_diagram = fields.Image(related='garment_type_id.measurement_diagram', readonly=True)
    measurement_guide_image = fields.Image(related='garment_type_id.measurement_guide_image', readonly=True)

    @api.depends('garment_type_id', 'garment_type_id.has_configured_guide_image', 'garment_type_id.has_custom_diagram', 'garment_type_id.measurement_diagram', 'garment_type_id.measurement_guide_image')
    def _compute_garment_has_custom_diagram(self):
        for line in self:
            has_custom = False
            gt = line.garment_type_id
            if gt and (gt.has_configured_guide_image or gt.has_custom_diagram):
                try:
                    has_custom = bool(gt.measurement_guide_image or gt.measurement_diagram)
                except Exception:
                    has_custom = False
            line.garment_has_custom_diagram = has_custom

    @api.depends('garment_type_id')
    def _compute_pant_measurement_input(self):
        pant = self.env.ref('nx_tailoring_management.garment_pant', raise_if_not_found=False)
        ladies_trouser = self.env.ref('nx_tailoring_management.garment_ladies_trouser', raise_if_not_found=False)
        pants = (pant | ladies_trouser).filtered(lambda g: g)
        for line in self:
            name = (line.garment_type_id.name or '').strip().casefold() if line.garment_type_id else ''
            line.pant_measurement_input = bool(
                (pants and line.garment_type_id in pants)
                or name in ('pant', 'trouser', 'trousers', 'ladies trouser', 'ladies trousers')
                or 'pant' in name or 'trouser' in name
            )

    @api.depends('garment_type_id')
    def _compute_shirt_measurement_input(self):
        shirt = self.env.ref('nx_tailoring_management.garment_shirt', raise_if_not_found=False)
        for line in self:
            name = (line.garment_type_id.name or '').strip().casefold() if line.garment_type_id else ''
            line.shirt_measurement_input = bool(
                (shirt and line.garment_type_id == shirt)
                or name in ('shirt', 'gents shirt', 'شرٹ')
                or ('shirt' in name and not any(k in name for k in ('plain', 'ladies', 'shalwar', 'kameez', 't-shirt')))
            )

    @api.depends('garment_type_id')
    def _compute_coat_measurement_input(self):
        coat = self.env.ref('nx_tailoring_management.garment_coat', raise_if_not_found=False)
        for line in self:
            line.coat_measurement_input = bool(coat and line.garment_type_id == coat)

    @api.depends('garment_type_id')
    def _compute_gents_measurement_input(self):
        gents = self.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents', raise_if_not_found=False)
        for line in self:
            line.gents_measurement_input = bool(gents and line.garment_type_id == gents)

    @api.depends('garment_type_id', 'garment_type_id.name',
                 'garment_type_id.measurement_template_ids.line_ids.group_id',
                 'garment_type_id.measurement_template_ids.line_ids.active',
                 'garment_type_id.measurement_template_ids.active', 'order_id.gender', 'measurement_profile_id')
    def _compute_show_measurement_guide(self):
        required_groups = set()
        for key in ('kameez', 'shalwar'):
            ref = self.env.ref('nx_tailoring_management.measurement_group_' + key, raise_if_not_found=False)
            if ref:
                required_groups.add(ref.id)
        for line in self:
            groups = {entry.group_id.id for entry in line._measurement_specs().values() if entry}
            garment_name = (line.garment_type_id.name or '').lower() if line.garment_type_id else ''
            is_sk = bool('shalwar' in garment_name or 'kameez' in garment_name or 'kurta' in garment_name)
            line.show_measurement_guide = bool((required_groups and required_groups.issubset(groups)) or is_sk)

    configured_measurement_type_ids = fields.Many2many('tailoring.measurement.type', related=False, compute='_compute_configured_measurement_types')

    @api.model
    def _new_measurement_commands(self, garment, specs=None):
        return [Command.create({
            'measurement_type_id': key[0], 'value': 0.0,
            'selected': self.env['tailoring.measurement.line']._default_selected(entry, garment),
            **({'template_line_id': entry.id, 'group_id': entry.group_id.id, 'unit': entry.unit,
                'label_snapshot': entry.english_label, 'urdu_snapshot': entry.urdu_label,
                'group_name_snapshot': entry.group_id.name, 'group_urdu_snapshot': entry.group_id.urdu_label} if entry else {}),
        }) for key, entry in (self._specs_for_garment(garment) if specs is None else specs).items()]

    @api.model
    def default_get(self, fields_list):
        result = super().default_get(fields_list)
        garment_id = result.get('garment_type_id') or self.env.context.get('default_garment_type_id')
        if garment_id and 'measurement_line_ids' in fields_list and 'default_measurement_line_ids' not in self.env.context:
            result['measurement_line_ids'] = self._new_measurement_commands(self.env['tailoring.garment.type'].browse(garment_id))
        return result

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            garment_id = vals.get('garment_type_id')
            if not garment_id and vals.get('order_id'):
                garment_id = self.env['tailoring.order'].browse(vals['order_id']).garment_type_id.id
            if garment_id and 'measurement_line_ids' not in vals:
                garment = self.env['tailoring.garment.type'].browse(garment_id)
                garment._ensure_measurement_templates()
                vals['measurement_line_ids'] = self._new_measurement_commands(garment)
        return super().create(vals_list)

    @api.depends('garment_type_id.measurement_type_ids', 'garment_type_id.measurement_type_ids.active',
                 'garment_type_id.measurement_template_ids', 'garment_type_id.measurement_template_ids.line_ids.active',
                 'order_id.gender', 'measurement_profile_id')
    def _compute_configured_measurement_types(self):
        for line in self:
            line.configured_measurement_type_ids = self.env['tailoring.measurement.type'].browse(
                list({key[0] for key in line._measurement_specs()}))

    def _measurement_specs(self):
        self.ensure_one()
        return self._specs_for_garment(self.garment_type_id)

    @api.model
    def _specs_for_garment(self, garment, templates=None):
        result = {}
        if not garment:
            return result
        entries = garment._active_measurement_entries() if templates is None else templates.line_ids.filtered(
            lambda e: e.active and e.group_id.active and e.measurement_type_id.active
        ).sorted(lambda e: (e.template_id.sequence, e.group_id.sequence, e.sequence, e.id))
        for entry in entries:
            result.setdefault((entry.measurement_type_id.id, entry.group_id.id), entry)
        all_entries = garment.with_context(active_test=False).measurement_template_ids.line_ids
        represented = all_entries.measurement_type_id | garment.template_measurement_type_ids
        aliases = {alias.strip().casefold() for entry in all_entries for alias in (entry.legacy_names or '').splitlines()}
        for definition in garment.measurement_type_ids.filtered('active') - represented:
            if definition.name.strip().casefold() not in aliases:
                result[(definition.id, False)] = False
        return result

    def _measurement_configuration_commands(self):
        self.ensure_one()
        specs = self._measurement_specs()
        existing = self.measurement_line_ids
        commands, claimed = [], set()
        # Only adopt an old row when its component is unambiguous. Repeated Waist
        # values without component information remain explicitly historical.
        compatibility = {}
        for measurement in existing.filtered(lambda item: not item.template_line_id and not item.group_id):
            matches = []
            for key, entry in specs.items():
                if not entry:
                    continue
                aliases = {alias.strip().casefold() for alias in (entry.legacy_names or '').splitlines()}
                if measurement.measurement_type_id == entry.measurement_type_id or measurement.measurement_type_id.name.strip().casefold() in aliases:
                    matches.append(key)
            compatibility[measurement.id] = matches
        match_counts = Counter(keys[0] for keys in compatibility.values() if len(keys) == 1)
        for key, entry in specs.items():
            if existing.filtered(lambda item: item._identity_key() == key and (
                    item.template_line_id == entry if entry else not item.template_line_id)):
                continue
            candidates = existing.filtered(lambda item: compatibility.get(item.id) == [key] and item.id not in claimed
                and not (self.garment_type_id.gender == 'both' and item.value))
            if entry and len(candidates) == 1 and match_counts[key] == 1:
                measurement = candidates[0]
                claimed.add(measurement.id)
                commands.append(Command.update(measurement.id, {
                    'template_line_id': entry.id, 'group_id': entry.group_id.id,
                    'label_snapshot': entry.english_label, 'urdu_snapshot': entry.urdu_label,
                    'group_name_snapshot': entry.group_id.name, 'group_urdu_snapshot': entry.group_id.urdu_label,
                }))
            else:
                commands.append(Command.create({
                    'measurement_type_id': key[0], 'value': 0.0,
                    'selected': self.env['tailoring.measurement.line']._default_selected(entry, self.garment_type_id),
                    **({'template_line_id': entry.id, 'group_id': entry.group_id.id, 'unit': entry.unit,
                        'label_snapshot': entry.english_label, 'urdu_snapshot': entry.urdu_label,
                        'group_name_snapshot': entry.group_id.name, 'group_urdu_snapshot': entry.group_id.urdu_label} if entry else {}),
                }))
        return commands

    def _history_values(self, source):
        """Match by component and definition, including unambiguous old labels."""
        self.ensure_one()
        specs = self._measurement_specs()
        values = {}
        for measurement in source.measurement_line_ids.filtered(lambda item: isfinite(item.value) and item.value > 0):
            key = measurement._identity_key()
            if key not in specs and not measurement.group_id:
                matches = [candidate for candidate, entry in specs.items() if entry and (
                    measurement.measurement_type_id == entry.measurement_type_id
                    or measurement.measurement_type_id.name.strip().casefold() in {
                        alias.strip().casefold() for alias in (entry.legacy_names or '').splitlines()
                    }
                )]
                if len(matches) != 1:
                    continue
                key = matches[0]
            if key in specs:
                target_entry = specs[key]
                if measurement.template_line_id and target_entry and measurement.template_line_id != target_entry:
                    continue
                if self.garment_type_id.gender == 'both' and not measurement.template_line_id:
                    if source.order_id.gender != self.order_id.gender or source.measurement_profile_id != self.measurement_profile_id:
                        continue
                values[key] = measurement
        return values

    def _previous_measurement_line(self):
        self.ensure_one()
        if not self.partner_id or not self.garment_type_id:
            return self.browse()
        domain = [
            ('order_id.partner_id', '=', self.partner_id.id), ('garment_type_id', '=', self.garment_type_id.id),
            ('order_id', '!=', self.order_id.id), ('measurement_line_ids.value', '>', 0),
            ('order_id.order_date', '<=', self.order_id.order_date),
        ]
        if isinstance(self.id, int):
            domain.append(('id', '<', self.id))
        for source in self.search(domain, order='save_as_measurement_template desc, id desc'):
            if self._history_values(source):
                return source
        return self.browse()

    def get_measurement_history(self):
        self.ensure_one()
        self.check_access('read')
        source = self._previous_measurement_line()
        if not source:
            return False
        values = self._history_values(source)
        targets = {measurement._identity_key(): measurement for measurement in self.measurement_line_ids if measurement.measurement_applicable}
        return {
            'source_id': source.id, 'order': source.order_id.name,
            'date': fields.Date.to_string(source.order_id.order_date), 'is_template': source.save_as_measurement_template,
            'measurements': [{
                'key': f'{key[0]}:{key[1] or 0}', 'type_id': key[0], 'group_id': key[1] or 0,
                'label': targets[key].measurement_label, 'group': targets[key].measurement_group,
                'value': convert_measurement(measurement.value, measurement.unit, targets[key].unit),
                'value_display': measurement._display_in_unit(targets[key].unit),
                'input_text': measurement.input_text, 'input_unit': measurement.input_unit,
                'measurement_2': measurement.measurement_2, 'measurement_3': measurement.measurement_3,
                'unit': targets[key].unit, 'source_value': measurement.value,
                'source_value_display': measurement.value_display,
                'source_unit': measurement.unit,
            } for key, measurement in values.items() if key in targets],
        }

    def action_load_measurements(self):
        self.ensure_one()
        self.check_access('write')
        self._initialize_configuration()
        source = self._previous_measurement_line()
        if not source:
            return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
                'message': 'No previous compatible customer measurements were found.', 'type': 'info',
            }}
        values = self._history_values(source)
        applied = False
        for measurement in self.measurement_line_ids:
            previous = values.get(measurement._identity_key())
            if previous and measurement.measurement_applicable and (measurement.classic_row or previous.measurement_2):
                extras = {name: previous[name] for name in ('measurement_2', 'measurement_3') if previous[name] and not measurement[name]}
                if extras:
                    measurement.write(extras)
                    applied = True
            if previous and measurement.measurement_applicable and measurement.value and not measurement.selected:
                # Explicit Load Previous enables a compatible filled optional
                # row, including values already prefilled on order creation.
                # Never replace an amount the user has entered.
                measurement.selected = True
                applied = True
            if previous and measurement.measurement_applicable and not measurement.value:
                measurement.write({'value': convert_measurement(previous.value, previous.unit, measurement.unit), 'selected': True,
                                   'input_text': previous.input_text, 'input_unit': previous.input_unit})
                applied = True
        if applied:
            self.measurement_source_line_id = source
        return {'type': 'ir.actions.client', 'tag': 'reload'}
