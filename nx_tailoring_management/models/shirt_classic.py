"""Shirt-only reuse of saved Classic controls and configuration-backed inputs."""
from odoo import api, fields, models
from .classic_interface import SHIRT_SCHEMA
from .measurement_value import parse_measurement_input


class ShirtClassicOrderLine(models.Model):
    _inherit = 'tailoring.order.line'

    shirt_measurement_8 = fields.Char(string='Shirt Classic Measurement 8', copy=True)

    shirt_classic_initialized = fields.Boolean(copy=True)

    def _is_shirt_classic(self):
        self.ensure_one()
        return self.garment_type_id == self.env.ref('nx_tailoring_management.garment_shirt') and self.order_id.gender in ('gents', 'both')

    def _shirt_classic_fields(self):
        return (['interface_mode', 'measurement_lang', 'shirt_measurement_8'] + [f['field'] for f in SHIRT_SCHEMA['flags']]
                + [g['field'] for g in SHIRT_SCHEMA['groups']]
                + [name for row in SHIRT_SCHEMA['table'] for name in row['fields']])

    def _shirt_classic_snapshot(self, include_details=False):
        self.ensure_one()
        if not self._is_shirt_classic():
            return {}
        values = {name: self[name] for name in self._shirt_classic_fields()}
        values['shirt_classic_initialized'] = True
        if include_details:
            options = self.env.ref('nx_tailoring_management.style_shirt_collar') | self.env.ref('nx_tailoring_management.style_shirt_front')
            values['dropdown_choices'] = {str(a.option_id.id): a.choice_id.id for a in self.style_answer_ids if a.option_id in options and a.choice_id}
            values['dropdown_labels'] = [dict(en=a.question_label or a.option_id.name,
                ur=(a.bilingual_style or {}).get('question_urdu') or a.question_label or a.option_id.name,
                choice_en=a.choice_label or a.choice_id.name,
                choice_ur=(a.bilingual_style or {}).get('saved_choice_urdu') or a.choice_label or a.choice_id.name)
                for a in self.style_answer_ids if a.option_id in options and a.choice_id]
            values['notes'] = self.order_id.suit_details or ''
        return values

    def _reuse_customer_measurements(self):
        result = super()._reuse_customer_measurements()
        for line in self:
            if (not line._is_shirt_classic() or line.shirt_classic_initialized or line.order_id.state == 'delivered'
                    or (line._origin.id and not self.env.context.get('nx_shirt_reuse_new'))):
                continue
            profile = line._customer_measurement_profile()
            snapshot = next((v.get('shirt_classic') for v in profile.values_snapshot or [] if v.get('shirt_classic')), {}) if profile else {}
            if not snapshot:
                source = line._previous_measurement_line()
                snapshot = source._shirt_classic_snapshot(include_details=True) if source else {}
            # Explicit selections on a new line win; source values never overwrite them.
            values = {name: value for name, value in snapshot.items()
                      if name in line._shirt_classic_fields() and name not in ('interface_mode', 'measurement_lang') and not line[name]}
            values['shirt_classic_initialized'] = True
            line.update(values)
            if snapshot.get('notes') and not line.order_id.suit_details:
                line.order_id.suit_details = snapshot['notes']
            for answer in line.style_answer_ids:
                choice_id = (snapshot.get('dropdown_choices') or {}).get(str(answer.option_id.id))
                choice = answer.option_id.choice_ids.filtered(lambda c: c.id == choice_id and c.active)
                if choice:
                    answer.choice_id = choice
        return result

    @api.model
    def _canonical_shirt_measurement(self, vals):
        vals = dict(vals)
        if 'shirt_measurement_8' in vals:
            vals['shirt_measurement_8'] = parse_measurement_input(vals['shirt_measurement_8'])[1] or False
        return vals

    def write(self, vals):
        return super().write(self._canonical_shirt_measurement(vals))

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [self._canonical_shirt_measurement(vals) for vals in vals_list]
        for vals in vals_list:
            if any(name in vals for name in self._shirt_classic_fields() if name not in ('interface_mode', 'measurement_lang')):
                vals.setdefault('shirt_classic_initialized', True)
        return super(ShirtClassicOrderLine, self.with_context(nx_shirt_reuse_new=True)).create(vals_list).with_env(self.env)

    def get_measurement_history(self):
        result = super().get_measurement_history()
        if result and self._is_shirt_classic():
            source = self._previous_measurement_line()
            result['shirt_classic'] = source._shirt_classic_snapshot(include_details=True) if source else {}
        return result


class ShirtClassicTemplateLine(models.Model):
    _inherit = 'tailoring.measurement.template.line'

    classic_english_label = fields.Char(string='Classic English Label')
    classic_urdu_label = fields.Char(string='Classic Urdu Label')
    classic_sequence = fields.Integer(string='Classic Sequence', default=0)


class ShirtClassicMeasurement(models.Model):
    _inherit = 'tailoring.measurement.line'

    classic_english_label = fields.Char(related='template_line_id.classic_english_label')
    classic_urdu_label = fields.Char(related='template_line_id.classic_urdu_label')
    classic_sequence = fields.Integer(related='template_line_id.classic_sequence')

    def _inverse_value_input(self):
        result = super()._inverse_value_input()
        for measurement in self:
            # Entering a Shirt Classic value makes it visible in Modern too.
            # An explicit later uncheck still preserves and hides that value.
            if measurement.value > 0 and measurement.order_line_id._is_shirt_classic():
                measurement.selected = True
        return result



class ShirtClassicConfiguration(models.Model):
    _inherit = 'tailoring.measurement.template'

    @api.model
    def _ensure_shirt_classic(self):
        profile = self.env.ref('nx_tailoring_management.measurement_profile_shirt')
        group = self.env.ref('nx_tailoring_management.measurement_group_shirt')
        # These are presentation defaults only; Modern labels and ordering stay intact.
        rows = [('length_shirt', 'Length', 'لمبائی'), ('chest', 'Chest', 'چھاتی'),
                ('sleeve', 'Sleeve', 'بازو'), ('shoulder', 'Tera', 'تیرا'),
                ('collar', 'Collar', 'کالر'), ('waist', 'Waist', 'کمر'), ('hem', 'Daman', 'دامن')]
        for index, (key, english, urdu) in enumerate(rows, 1):
            definition = self.env.ref('nx_tailoring_management.measurement_definition_' + key)
            entry = profile.line_ids.filtered(lambda r: r.group_id == group and r.measurement_type_id == definition)[:1]
            if not entry:
                entry = self.env['tailoring.measurement.template.line'].create({
                    'template_id': profile.id, 'group_id': group.id, 'measurement_type_id': definition.id,
                    'english_label': english, 'urdu_label': urdu, 'unit': profile.default_unit,
                    'required': False, 'default_checked': False, 'sequence': 2000 + index,
                })
            # Once installed, respect administrator edits on subsequent upgrades.
            if not self.env.ref('nx_tailoring_management.shirt_classic_labels_v1', raise_if_not_found=False):
                entry.write({'classic_english_label': english, 'classic_urdu_label': urdu, 'classic_sequence': index * 10})
        if not self.env.ref('nx_tailoring_management.shirt_classic_labels_v1', raise_if_not_found=False):
            self.env['ir.model.data']._update_xmlids([{'xml_id': 'nx_tailoring_management.shirt_classic_labels_v1', 'record': profile, 'noupdate': True}])


class ShirtClassicCustomerProfile(models.Model):
    _inherit = 'tailoring.customer.measurement.profile'

    def _shirt_classic_print_data(self):
        self.ensure_one()
        if self.garment_type_id != self.env.ref('nx_tailoring_management.garment_shirt'):
            return False
        values = next((m.get('shirt_classic') for m in self.values_snapshot or [] if m.get('shirt_classic')), {})
        return {'schema': SHIRT_SCHEMA, 'values': values, 'lang': values.get('measurement_lang') or 'ur'} if values else False
