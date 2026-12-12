"""Pant-only Classic selections, configuration and customer reuse."""
from odoo import api, fields, models
from .classic_interface import PANT_SCHEMA


class PantClassicOrderLine(models.Model):
    _inherit = 'tailoring.order.line'

    pant_type = fields.Selection([('plain','Plain Pant'),('single','Single Paloi'),('double','Double Paloi')], compute='_compute_pant_choices', inverse='_inverse_pant_type')
    pant_bottom_style = fields.Selection([('plain','Plain'),('turn','Turn'),('bell','Bell Bottom')], compute='_compute_pant_choices', inverse='_inverse_pant_bottom_style')
    pant_cutting = fields.Selection([('sedha','Sedha'),('cross','Cross')], copy=True)
    pant_quantity_style = fields.Selection([('1','1'),('2','2')], copy=True)
    pant_opening_style = fields.Selection([(v,v + '"') for v in ('1','1.5','1.75','2','2.25')], copy=True)
    pant_classic_initialized = fields.Boolean(copy=True)

    def _is_pant_classic(self):
        self.ensure_one()
        return self.garment_type_id == self.env.ref('nx_tailoring_management.garment_pant') and self.order_id.gender in ('gents','both')

    def _pant_choice_map(self):
        specs = {
            'pant_type': ('pant_pleat', [('plain',1,'Plain / Flat Front'),('single',2,'Single Pleat'),('double',3,'Double Pleat')]),
            'pant_bottom_style': ('pant_bottom', [('plain',4,'Plain'),('turn',3,'Turn-up / Cuff'),('bell',5,'Bell Bottom')]),
        }
        result = {}
        for field, (key, values) in specs.items():
            option = self.env.ref('nx_tailoring_management.style_' + key, raise_if_not_found=False)
            choices = {}
            for value, index, name in values:
                choice = self.env.ref('nx_tailoring_management.style_' + key + '_choice_' + str(index), raise_if_not_found=False)
                if not choice and option:
                    matches = option.choice_ids.filtered(lambda c: c.name == name)
                    choice = matches if len(matches) == 1 else False
                choices[value] = choice
            result[field] = (option, choices)
        return result

    @api.depends('style_answer_ids.choice_id')
    def _compute_pant_choices(self):
        mapping = self._pant_choice_map()
        for line in self:
            for name, (option, choices) in mapping.items():
                answers = line.style_answer_ids.filtered(lambda a: a.option_id == option)
                line[name] = next((v for v,c in choices.items() if c and c in answers.choice_id), False)

    def _set_pant_choice(self, name):
        option, choices = self._pant_choice_map()[name]
        for line in self:
            choice = choices.get(line[name])
            if not choice or not option:
                continue  # Preserve unmapped legacy Modern choices.
            answer = line.style_answer_ids.filtered(lambda a: a.option_id == option)
            if answer:
                answer.choice_id = choice
            else:
                line.update({'style_answer_ids':[fields.Command.create({'option_id':option.id,'choice_id':choice.id})]})

    @api.onchange('pant_type')
    def _inverse_pant_type(self):
        self._set_pant_choice('pant_type')

    @api.onchange('pant_bottom_style')
    def _inverse_pant_bottom_style(self):
        self._set_pant_choice('pant_bottom_style')

    def _pant_classic_fields(self):
        return ['interface_mode','measurement_lang'] + [group['field'] for group in PANT_SCHEMA['groups']]

    def _pant_classic_snapshot(self, include_notes=False):
        self.ensure_one()
        if not self._is_pant_classic():
            return {}
        values = {name:self[name] for name in self._pant_classic_fields()}
        values['pant_classic_initialized'] = True
        if include_notes:
            values['notes'] = self.order_id.suit_details or ''
        return values

    def _reuse_customer_measurements(self):
        result = super()._reuse_customer_measurements()
        for line in self:
            if (not line._is_pant_classic() or line.pant_classic_initialized or line.order_id.state == 'delivered'
                    or (line._origin.id and not self.env.context.get('nx_pant_reuse_new'))):
                continue
            profile = line._customer_measurement_profile()
            snapshot = next((v.get('pant_classic') for v in profile.values_snapshot or [] if v.get('pant_classic')), {}) if profile else {}
            if not snapshot:
                source = line._previous_measurement_line()
                snapshot = source._pant_classic_snapshot(include_notes=True) if source else {}
            values = {name:value for name,value in snapshot.items() if name in line._pant_classic_fields()
                      and name not in ('interface_mode','measurement_lang')
                      and (name in ('pant_type','pant_bottom_style') or not line[name])}
            values['pant_classic_initialized'] = True
            line.update(values)
            if snapshot.get('notes') and not line.order_id.suit_details:
                line.order_id.suit_details = snapshot['notes']
        return result

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if any(g['field'] in vals for g in PANT_SCHEMA['groups']):
                vals.setdefault('pant_classic_initialized', True)
        return super(PantClassicOrderLine, self.with_context(nx_pant_reuse_new=True)).create(vals_list).with_env(self.env)

    def get_measurement_history(self):
        result = super().get_measurement_history()
        if result and self._is_pant_classic():
            source = self._previous_measurement_line()
            result['pant_classic'] = source._pant_classic_snapshot(include_notes=True) if source else {}
        return result


class PantClassicConfiguration(models.Model):
    _inherit = 'tailoring.measurement.template'

    @api.model
    def _ensure_pant_classic(self):
        self._seed_measurement_templates([], [('pant_gedri','Gedri','گیدری',())], [])
        profile = self.env.ref('nx_tailoring_management.measurement_profile_pant')
        group = self.env.ref('nx_tailoring_management.measurement_group_pant')
        # Correct this existing definition in place so history and repeat orders
        # keep the same identity and all previously recorded numeric values.
        gidri = self.env.ref('nx_tailoring_management.measurement_definition_pant_gedri')
        if gidri.urdu_label != 'گیدری':
            gidri.urdu_label = 'گیدری'
        entries = profile.with_context(active_test=False).line_ids.filtered(
            lambda entry: entry.group_id == group and entry.measurement_type_id == gidri)
        entries.filtered(lambda entry: entry.urdu_label != 'گیدری').write({'urdu_label': 'گیدری'})

        for index,row in enumerate(PANT_SCHEMA['rows'], 1):
            definition = self.env.ref('nx_tailoring_management.measurement_definition_' + row['key'])
            if not profile.with_context(active_test=False).line_ids.filtered(lambda e: e.group_id == group and e.measurement_type_id == definition):
                self.env['tailoring.measurement.template.line'].create({'template_id':profile.id,'group_id':group.id,
                    'measurement_type_id':definition.id,'english_label':row['en'],'urdu_label':row['ur'],
                    'unit':profile.default_unit,'required':False,'default_checked':False,'sequence':2000+index})
        self.env['tailoring.style.option']._ensure_starter_options([
            ('pant_bottom','Bottom Style','nx_tailoring_management.garment_pant','both', ['Straight Bottom','Narrow Bottom','Turn-up / Cuff','Plain','Bell Bottom']),
        ])
        self.env['tailoring.style.option']._ensure_urdu_labels([
            ('nx_tailoring_management.style_pant_bottom_choice_4','Plain','سادہ'),
            ('nx_tailoring_management.style_pant_bottom_choice_5','Bell Bottom','بیل باٹم'),
        ])


class PantClassicMeasurement(models.Model):
    _inherit = 'tailoring.measurement.line'

    def _inverse_value_input(self):
        result = super()._inverse_value_input()
        for measurement in self:
            if measurement.value > 0 and measurement.order_line_id._is_pant_classic():
                measurement.selected = True
        return result

    def _inverse_inch_input(self):
        result = super()._inverse_inch_input()
        for measurement in self:
            if measurement.value > 0 and measurement.order_line_id._is_pant_classic():
                measurement.selected = True
        return result
