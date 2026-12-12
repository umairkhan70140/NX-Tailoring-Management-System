"""Gents Classic presentation data; existing measurements remain the source of box 1."""
from copy import deepcopy

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from .measurement_value import parse_measurement_input

def _classic_references(env, xmlids):
    """Equivalent to optional env.ref calls, with one existence check per model.

    XML-ID identifiers use Odoo's own invalidated registry cache. Record existence
    is checked afresh in this environment; no records, values or access results
    are cached across requests/companies.
    """
    identifiers = {xmlid: env['ir.model.data']._xmlid_to_res_model_res_id(
        xmlid, raise_if_not_found=False) for xmlid in dict.fromkeys(xmlids)}
    by_model = {}
    for model, res_id in identifiers.values():
        if model and res_id:
            by_model.setdefault(model, set()).add(res_id)
    existing = {model: set(env[model].browse(ids).exists().ids)
                for model, ids in by_model.items()}
    return {xmlid: env[model].browse(res_id) if res_id in existing.get(model, ()) else None
            for xmlid, (model, res_id) in identifiers.items()}


CLASSIC_SCHEMA = {'rows': [{'key': 'length_kameez', 'en': 'Length', 'ur': 'لمبائی', 'group': 'kameez', 'boxes': 2},
          {'key': 'chest', 'en': 'Chest', 'ur': 'چھاتی', 'group': 'kameez', 'boxes': 2},
          {'key': 'sleeve', 'en': 'Sleeve', 'ur': 'بازو', 'group': 'kameez', 'boxes': 2},
          {'key': 'shoulder', 'en': 'Shoulder / Teera', 'ur': 'تیرا', 'group': 'kameez', 'boxes': 2},
          {'key': 'collar', 'en': 'Collar', 'ur': 'کالر', 'group': 'kameez', 'boxes': 2},
          {'key': 'waist', 'en': 'Waist', 'ur': 'کمر', 'group': 'kameez', 'boxes': 2},
          {'key': 'hem', 'en': 'Daman', 'ur': 'دامن', 'group': 'kameez', 'boxes': 2},
          {'key': 'length_shalwar',
           'en': 'Shalwar Length',
           'ur': 'شلوار لمبائی',
           'group': 'shalwar',
           'boxes': 3},
          {'key': 'bottom_ankle', 'en': 'Paancha', 'ur': 'پائنچہ', 'group': 'shalwar', 'boxes': 2}],
 'flags': [{'field': 'classic_nokdar_tera', 'en': 'Nokdar tera', 'ur': 'نوکدار تیرا'},
           {'field': 'classic_chalk_asteen', 'en': 'Chalk Asteen', 'ur': 'چاک آستین'},
           {'field': 'classic_kuf_dbl_kaj', 'en': 'Kuf Dbl Kaj', 'ur': 'کف ڈبل کاج'},
           {'field': 'classic_large_buttons', 'en': 'Large Buttons', 'ur': 'بڑے بٹن'},
           {'field': 'classic_kaf_dboty', 'en': 'Kaf Dboty', 'ur': 'کف ڈبوٹی'},
           {'field': 'classic_kaj_patti', 'en': 'Kaj Patti', 'ur': 'کاج پٹی'},
           {'field': 'classic_btn_dboty', 'en': 'Btn Dboty', 'ur': 'بٹن ڈبوٹی'},
           {'field': 'classic_five_btn', 'en': '5 Btn', 'ur': '۵ بٹن'},
           {'field': 'classic_no_lbl', 'en': 'No Lbl', 'ur': 'بغیر لیبل'},
           {'field': 'classic_two_jeb', 'en': '2 Jeb', 'ur': '۲ جیب'},
           {'field': 'classic_no_jeb', 'en': 'No Jeb', 'ur': 'بغیر جیب'}],
 'table': [{'key': 'sleeve',
            'en': 'Sleeve',
            'ur': 'بازو',
            'fields': ['classic_sleeve_design', 'classic_sleeve_size_1', 'classic_sleeve_size_2']},
           {'key': 'cuff',
            'en': 'Cuff',
            'ur': 'کف',
            'fields': ['classic_cuff_design', 'classic_cuff_size_1', 'classic_cuff_size_2']},
           {'key': 'button_patti',
            'en': 'Button Patti',
            'ur': 'بٹن پٹی',
            'fields': ['classic_button_patti_design',
                       'classic_button_patti_size_1',
                       'classic_button_patti_size_2']},
           {'key': 'pocket',
            'en': 'Pocket',
            'ur': 'جیب',
            'fields': ['classic_pocket_design', 'classic_pocket_size_1', 'classic_pocket_size_2']}],
 'groups': [{'field': 'classic_pocket',
             'en': 'Side Pockets',
             'ur': 'سائیڈ جیب',
             'options': [{'value': 'one', 'en': '1 Side Pocket', 'ur': '۱ سائیڈ جیب'},
                         {'value': 'two', 'en': '2 Side Pocket', 'ur': '۲ سائیڈ جیب'},
                         {'value': 'none', 'en': 'None', 'ur': 'کوئی نہیں'}]},
            {'field': 'classic_gala',
             'en': 'Gala',
             'ur': 'گلا',
             'options': [{'value': 'gool_bain', 'en': 'Gool Bain', 'ur': 'گول بین'},
                         {'value': 'sida_bain', 'en': 'Sida Bain', 'ur': 'سیدھا بین'},
                         {'value': 'half_bain', 'en': 'Half Bain', 'ur': 'ہاف بین'},
                         {'value': 'gol_gala', 'en': 'Gol Gala', 'ur': 'گول گلا'},
                         {'value': 'none', 'en': 'None', 'ur': 'کوئی نہیں'}]},
            {'field': 'classic_cut',
             'en': 'Color / Cut',
             'ur': 'کالر / کٹ',
             'options': [{'value': 'color', 'en': 'Color', 'ur': 'کالر'},
                         {'value': 'american', 'en': 'American Cut', 'ur': 'امریکن کٹ'},
                         {'value': 'english', 'en': 'English Cut', 'ur': 'انگلش کٹ'},
                         {'value': 'french', 'en': 'French Cut', 'ur': 'فرنچ کٹ'},
                         {'value': 'none', 'en': 'None', 'ur': 'کوئی نہیں'}]},
            {'field': 'classic_finish',
             'en': 'Additional Options',
             'ur': 'اضافی اختیارات',
             'options': [{'value': 'qurta', 'en': 'Qurta', 'ur': 'کرتا'},
                         {'value': 'sida_daman', 'en': 'Sida Daman', 'ur': 'سیدھا دامن'},
                         {'value': 'none', 'en': 'None', 'ur': 'کوئی نہیں'}]}]}


WAISTCOAT_SCHEMA = {'kind': 'waistcoat',
 'rows': [{'key': 'length_waistcoat', 'en': 'Length', 'ur': 'لمبائی', 'group': 'waistcoat', 'boxes': 2},
          {'key': 'chest', 'en': 'Chest', 'ur': 'چھاتی', 'group': 'waistcoat', 'boxes': 2},
          {'key': 'waist', 'en': 'Waist', 'ur': 'کمر', 'group': 'waistcoat', 'boxes': 2},
          {'key': 'hip', 'en': 'Hip', 'ur': 'ہپ', 'group': 'waistcoat', 'boxes': 2},
          {'key': 'shoulder', 'en': 'Shoulder / Teera', 'ur': 'تیرا', 'group': 'waistcoat', 'boxes': 2},
          {'key': 'moora', 'en': 'Moora', 'ur': 'موڑا', 'group': 'waistcoat', 'boxes': 2},
          {'key': 'neck', 'en': 'Gala', 'ur': 'گلا', 'group': 'waistcoat', 'boxes': 2},
          {'key': 'across_back', 'en': 'Cross Back', 'ur': 'کراس بیک', 'group': 'waistcoat', 'boxes': 2}],
 'flags': [{'field': 'wc_link_button', 'en': 'Link Button', 'ur': 'لنک بٹن'},
           {'field': 'wc_fusing', 'en': 'Mukamal Fusing Bukram', 'ur': 'مکمل فیوزنگ بکرم'},
           {'field': 'wc_sanja_back', 'en': 'Sanja Back', 'ur': 'سانجا بیک'},
           {'field': 'wc_inner_pocket', 'en': 'V ke Andr Pocket', 'ur': 'وی کے اندر پاکٹ'},
           {'field': 'wc_zip_pocket', 'en': 'Zip Pocket', 'ur': 'زپ پاکٹ'}],
 'groups': [{'field': 'wc_gala',
             'en': 'Gala',
             'ur': 'گلا',
             'options': [{'value': 'v', 'en': 'V Gala', 'ur': 'وی گلا'},
                         {'value': 'ban', 'en': 'Ban Gala', 'ur': 'بین گلا'},
                         {'value': 'u', 'en': 'U Gala', 'ur': 'یو گلا'}]}],
 'table': [],
 'dropdowns': []}

COAT_SCHEMA = {'kind': 'coat',
 'rows': [{'key': 'length_coat', 'en': 'Length', 'ur': 'لمبائی', 'group': 'coat', 'boxes': 2},
          {'key': 'chest', 'en': 'Chest', 'ur': 'چھاتی', 'group': 'coat', 'boxes': 2},
          {'key': 'waist', 'en': 'Waist', 'ur': 'کمر', 'group': 'coat', 'boxes': 2},
          {'key': 'hip', 'en': 'Hip', 'ur': 'ہپ', 'group': 'coat', 'boxes': 2},
          {'key': 'sleeve', 'en': 'Sleeve', 'ur': 'آستین', 'group': 'coat', 'boxes': 2},
          {'key': 'shoulder', 'en': 'Tera', 'ur': 'تیرا', 'group': 'coat', 'boxes': 2},
          {'key': 'half_back', 'en': 'Half Back', 'ur': 'ہاف بیک', 'group': 'coat', 'boxes': 2},
          {'key': 'moora', 'en': 'Moora', 'ur': 'موڑا', 'group': 'coat', 'boxes': 2},
          {'key': 'collar', 'en': 'Collar', 'ur': 'کالر', 'group': 'coat', 'boxes': 2}],
 'flags': [],
 'table': [],
 'dropdowns': [],
 'groups': [{'field': 'coat_gala',
             'en': 'Gala',
             'ur': 'گلا',
             'options': [{'value': 'ban', 'en': 'Ban Gala', 'ur': 'بین گلا'},
                         {'value': 'sherwani', 'en': 'Sherwani', 'ur': 'شیروانی'},
                         {'value': 'none', 'en': 'None', 'ur': 'کوئی نہیں'}]},
            {'field': 'coat_damn',
             'en': 'Damn',
             'ur': 'دامن',
             'options': [{'value': 'gol', 'en': 'Gol Damn', 'ur': 'گول دامن'},
                         {'value': 'sedha', 'en': 'Sedha Damn', 'ur': 'سیدھا دامن'}]},
            {'field': 'coat_style',
             'en': 'Style',
             'ur': 'اسٹائل',
             'options': [{'value': 'single', 'en': 'Single Bress', 'ur': 'سنگل بریس'},
                         {'value': 'double', 'en': 'Double Bress', 'ur': 'ڈبل بریس'},
                         {'value': 'none', 'en': 'None', 'ur': 'کوئی نہیں'}]},
            {'field': 'coat_buttons',
             'en': 'Button',
             'ur': 'بٹن',
             'options': [{'value': '1', 'en': '1', 'ur': '1'},
                         {'value': '2', 'en': '2', 'ur': '2'},
                         {'value': '3', 'en': '3', 'ur': '3'},
                         {'value': '4', 'en': '4', 'ur': '4'},
                         {'value': '5', 'en': '5', 'ur': '5'},
                         {'value': '6', 'en': '6', 'ur': '6'}]}]}


# Only presentation metadata is shared; every garment line stores its own values.
SHIRT_SCHEMA = deepcopy(CLASSIC_SCHEMA)
SHIRT_SCHEMA.update(kind='shirt', rows=[])
SHIRT_SCHEMA['flags'] = [dict(CLASSIC_SCHEMA['flags'][i]) for i in (0, 1, 2, 3, 5, 6, 7, 8, 9)]
for flag, label in zip(SHIRT_SCHEMA['flags'], ['Nokdar Tera', 'Chak Asteen', 'Kuf Double Kaj', 'Large Buttons', 'Kaj Patti', 'Dobat', '5 Btn', 'No Lbl', '2 Jeb']):
    flag['en'] = label
SHIRT_SCHEMA['flags'][5] = {'field': 'shirt_dobat', 'en': 'Dobat', 'ur': 'ڈوباٹ'}
SHIRT_SCHEMA['table'][2].update(en='Patti', ur='پٹی')
SHIRT_SCHEMA['groups'] = [deepcopy(CLASSIC_SCHEMA['groups'][i]) for i in (1, 2)]


PANT_SCHEMA = {'kind': 'pant', 'flags': [], 'table': [], 'dropdowns': [],
 'rows': [{'key': key, 'en': en, 'ur': ur, 'boxes': 2, 'group': 'pant'} for key, en, ur in [
     ('waist', 'Waist', 'کمر'), ('hip', 'Hip', 'ہپ'), ('outseam', 'Length', 'لمبائی'),
     ('bottom_opening', 'Bottom Opening', 'پانچہ'), ('pant_gedri', 'Gedri', 'گیدری'), ('knee', 'Knee', 'گوڈا')]],
 'groups': [
     {'field': 'pant_type', 'category_ur': 'پلوی', 'en': 'Pant Type', 'ur': 'پینٹ کی قسم', 'options': [
         {'value':'plain', 'en':'Plain Pant', 'ur':'پلین پینٹ'}, {'value':'single', 'en':'Single Paloi', 'ur':'سنگل پلائی'}, {'value':'double', 'en':'Double Paloi', 'ur':'ڈبل پلائی'}]},
     {'field': 'pant_bottom_style', 'category_ur': 'پانچہ سٹائل', 'en': 'Bottom Style', 'ur': 'پائنچے کا اسٹائل', 'options': [
         {'value':'plain', 'en':'Plain', 'ur':'سادہ'}, {'value':'turn', 'en':'Turn', 'ur':'ٹرن'}, {'value':'bell', 'en':'Bell Bottom', 'ur':'بیل باٹم'}]},
     {'field':'pant_cutting', 'category_ur': 'پاکٹ', 'en':'Cutting Style', 'ur':'کٹنگ اسٹائل', 'options': [
         {'value':'sedha', 'en':'Sedha', 'ur':'سیدھا'}, {'value':'cross', 'en':'Cross', 'ur':'کراس'}]},
     {'field':'pant_quantity_style', 'category_ur': 'بیک پاکٹ', 'en':'Quantity / Style Selection', 'ur':'تعداد / اسٹائل', 'options': [
         {'value':'1', 'en':'1', 'ur':'1'}, {'value':'2', 'en':'2', 'ur':'2'}]},
     {'field':'pant_opening_style', 'category_ur': 'بیلٹ', 'en':'Bottom Opening', 'ur':'پائنچے کا انتخاب', 'options': [
         {'value':v, 'en':v + '"', 'ur':v + '"'} for v in ('1','1.5','1.75','2','2.25')]},
 ]}

class ClassicOrderLine(models.Model):
    _inherit = 'tailoring.order.line'

    shirt_dobat = fields.Boolean(string='Shirt Dobat')

    coat_gala = fields.Selection([('ban', 'Ban Gala'), ('sherwani', 'Sherwani'), ('none', 'None')], compute='_compute_coat_styles', inverse='_inverse_coat_gala')
    coat_damn = fields.Selection([('gol', 'Gol Damn'), ('sedha', 'Sedha Damn')], compute='_compute_coat_styles', inverse='_inverse_coat_damn')
    coat_style = fields.Selection([('single', 'Single Bress'), ('double', 'Double Bress'), ('none', 'None')], compute='_compute_coat_styles', inverse='_inverse_coat_style')
    coat_button_value = fields.Integer(string='Coat Button Value', default=0, copy=True)
    coat_buttons = fields.Selection([('1', '1'), ('2', '2'), ('3', '3'), ('4', '4'), ('5', '5'), ('6', '6')], compute='_compute_coat_styles', inverse='_inverse_coat_buttons')
    gents_toggle_available = fields.Boolean(compute='_compute_classic_configuration')
    wc_gala = fields.Selection([('v', 'V Gala'), ('ban', 'Ban Gala'), ('u', 'U Gala')], compute='_compute_wc_gala', inverse='_inverse_wc_gala')
    wc_link_button = fields.Boolean(string='Link Button')
    wc_fusing = fields.Boolean(string='Mukamal Fusing Bukram')
    wc_sanja_back = fields.Boolean(string='Sanja Back')
    wc_inner_pocket = fields.Boolean(string='V ke Andr Pocket')
    wc_zip_pocket = fields.Boolean(string='Zip Pocket')
    classic_available = fields.Boolean(compute='_compute_classic_configuration')
    classic_schema = fields.Json(compute='_compute_classic_configuration')
    # No field default: upgrading preserves Modern on historical rows with NULL.
    interface_mode = fields.Selection([('classic', 'Classic'), ('modern', 'Modern')], copy=True)
    classic_nokdar_tera = fields.Boolean(string='Nokdar tera')
    classic_chalk_asteen = fields.Boolean(string='Chalk Asteen')
    classic_kuf_dbl_kaj = fields.Boolean(string='Kuf Dbl Kaj')
    classic_large_buttons = fields.Boolean(string='Large Buttons')
    classic_kaf_dboty = fields.Boolean(string='Kaf Dboty')
    classic_kaj_patti = fields.Boolean(string='Kaj Patti')
    classic_btn_dboty = fields.Boolean(string='Btn Dboty')
    classic_five_btn = fields.Boolean(string='5 Btn')
    classic_no_lbl = fields.Boolean(string='No Lbl')
    classic_two_jeb = fields.Boolean(string='2 Jeb')
    classic_no_jeb = fields.Boolean(string='No Jeb')
    classic_shalwar_zip = fields.Boolean(string='Shalwar Zip')
    classic_pocket = fields.Selection([('one', '1 Side Pocket'), ('two', '2 Side Pocket'), ('none', 'None')], string='Side Pockets')
    classic_gala = fields.Selection([('gool_bain', 'Gool Bain'), ('sida_bain', 'Sida Bain'), ('half_bain', 'Half Bain'), ('gol_gala', 'Gol Gala'), ('none', 'None')], string='Gala')
    classic_cut = fields.Selection([('color', 'Color'), ('american', 'American Cut'), ('english', 'English Cut'), ('french', 'French Cut'), ('none', 'None')], string='Color / Cut')
    classic_finish = fields.Selection([('qurta', 'Qurta'), ('sida_daman', 'Sida Daman'), ('none', 'None')], string='Additional Options')
    classic_sleeve_design = fields.Char(string='Sleeve Design')
    classic_sleeve_size_1 = fields.Char(string='Sleeve Size 1')
    classic_sleeve_size_2 = fields.Char(string='Sleeve Size 2')
    classic_cuff_design = fields.Char(string='Cuff Design')
    classic_cuff_size_1 = fields.Char(string='Cuff Size 1')
    classic_cuff_size_2 = fields.Char(string='Cuff Size 2')
    classic_button_patti_design = fields.Char(string='Button Patti Design')
    classic_button_patti_size_1 = fields.Char(string='Button Patti Size 1')
    classic_button_patti_size_2 = fields.Char(string='Button Patti Size 2')
    classic_pocket_design = fields.Char(string='Pocket Design')
    classic_pocket_size_1 = fields.Char(string='Pocket Size 1')
    classic_pocket_size_2 = fields.Char(string='Pocket Size 2')

    def _coat_choice_map(self):
        specs = {
            'coat_gala': ('coat_classic_gala', [('ban',1),('sherwani',2),('none',3)]),
            'coat_damn': ('coat_classic_damn', [('gol',1),('sedha',2)]),
            'coat_style': ('coat_button_style', [('single',1),('double',2),('none',3)]),
            'coat_buttons': ('coat_button_count', [('1',1),('2',2),('3',3),('4',4),('6',5),('5',6)]),
        }
        result = {}
        names = {
            'coat_gala': ['Ban Gala', 'Sherwani', 'None'],
            'coat_damn': ['Gol Damn', 'Sedha Damn'],
            'coat_style': ['Single Breasted', 'Double Breasted', 'None'],
            'coat_buttons': ['1', '2', '3', '4', '6', '5'],
        }
        for field, (key, values) in specs.items():
            option = self.env.ref('nx_tailoring_management.style_' + key, raise_if_not_found=False)
            choices = {}
            for value, index in values:
                choice = self.env.ref('nx_tailoring_management.style_' + key + '_choice_' + str(index), raise_if_not_found=False)
                if not choice and option:
                    # A client may already have added this exact choice before upgrade.
                    matches = option.choice_ids.filtered(lambda c: c.name == names[field][index - 1])
                    choice = matches if len(matches) == 1 else False
                choices[value] = choice
            result[field] = (option, choices)
        return result

    @api.depends('style_answer_ids.choice_id')
    def _compute_coat_styles(self):
        mapping = self._coat_choice_map()
        for line in self:
            for field,(option,choices) in mapping.items():
                answers = line.style_answer_ids.filtered(lambda a: a.option_id == option)
                line[field] = next((value for value,choice in choices.items() if choice and choice in answers.choice_id), False)

    def _set_coat_style(self, field):
        option,choices = self._coat_choice_map()[field]
        for line in self:
            choice = choices.get(line[field])
            if not option or not choice:
                continue
            answer = line.style_answer_ids.filtered(lambda a: a.option_id == option)
            if answer:
                answer.choice_id = choice
            else:
                line.update({'style_answer_ids':[fields.Command.create({'option_id':option.id,'choice_id':choice.id})]})

    @api.onchange('coat_gala')
    def _inverse_coat_gala(self):
        self._set_coat_style('coat_gala')

    @api.onchange('coat_damn')
    def _inverse_coat_damn(self):
        self._set_coat_style('coat_damn')

    @api.onchange('coat_style')
    def _inverse_coat_style(self):
        self._set_coat_style('coat_style')

    @api.onchange('coat_buttons')
    def _inverse_coat_buttons(self):
        self._set_coat_style('coat_buttons')

    def _wc_gala_choices(self):
        return {key: self.env.ref('nx_tailoring_management.style_waistcoat_collar_choice_' + str(index), raise_if_not_found=False)
                for key, index in [('ban', 1), ('v', 2), ('u', 4)]}

    @api.depends('style_answer_ids.choice_id')
    def _compute_wc_gala(self):
        choices = self._wc_gala_choices()
        for line in self:
            line.wc_gala = next((key for key, choice in choices.items() if choice and choice in line.style_answer_ids.choice_id), False)

    def _inverse_wc_gala(self):
        choices = self._wc_gala_choices()
        option = self.env.ref('nx_tailoring_management.style_waistcoat_collar', raise_if_not_found=False)
        for line in self:
            choice = choices.get(line.wc_gala)
            if not choice or not option:
                continue
            answer = line.style_answer_ids.filtered(lambda a: a.option_id == option)
            if answer:
                answer.choice_id = choice
            else:
                line.update({'style_answer_ids': [fields.Command.create({'option_id': option.id, 'choice_id': choice.id})]})

    @api.onchange('wc_gala')
    def _onchange_wc_gala(self):
        self._inverse_wc_gala()

    def _configured_classic_rows(self, schema):
        """Resolve presentation roles against this line's active configuration only.

        Definition identities are retained. A unique configured component may use
        a different group from the starter template; ambiguous matches are never
        guessed from translated labels.
        """
        self.ensure_one()
        specs = self._measurement_specs()
        resolved = []
        references = _classic_references(self.env, [
            'nx_tailoring_management.' + prefix + key
            for source in schema['rows'] for prefix, key in (
                ('measurement_definition_', source['key']),
                ('measurement_group_', source['group']),
                ('measurement_profile_', schema.get('kind', '') + '_' + source['key']))
        ])
        for source in schema['rows']:
            row = dict(source)
            role = source['key']
            definition = references['nx_tailoring_management.measurement_definition_' + role]
            group = references['nx_tailoring_management.measurement_group_' + source['group']]
            starter = references['nx_tailoring_management.measurement_profile_' + schema.get('kind', '') + '_' + role]
            definitions = {definition.id} if definition else set()
            if starter and starter._name == 'tailoring.measurement.template.line':
                definitions.add(starter.measurement_type_id.id)
            candidates = [key for key in specs if key[0] in definitions]
            preferred = (definition.id, group.id) if definition and group else None
            starter_key = (starter.measurement_type_id.id, starter.group_id.id) if starter and starter._name == 'tailoring.measurement.template.line' else None
            key = (starter_key if starter_key in candidates else preferred if preferred in candidates
                   else candidates[0] if len(candidates) == 1 else None)
            row.update(classic_role=role, measurement_key=f'{key[0]}:{key[1] or 0}' if key else False,
                       template_line_id=specs[key].id if key and specs[key] else False)
            if schema.get('kind') in ('pant', 'shirt'):
                row['key'] = row['measurement_key'] or role
            if not key:
                row['configuration_error'] = ('Multiple configured components match %s. Select an unambiguous profile.' if candidates
                                              else 'The selected profile does not configure %s. Review Measurement Templates.') % row['en']
            resolved.append(row)
        return resolved

    @api.depends('garment_type_id', 'garment_type_id.gender', 'order_id.gender', 'measurement_profile_id',
                 'garment_type_id.measurement_type_ids', 'garment_type_id.measurement_type_ids.active',
                 'garment_type_id.measurement_template_ids', 'garment_type_id.measurement_template_ids.active',
                 'garment_type_id.measurement_template_ids.gender',
                 'garment_type_id.measurement_template_ids.line_ids.active',
                 'garment_type_id.measurement_template_ids.line_ids.measurement_type_id',
                 'garment_type_id.measurement_template_ids.line_ids.measurement_type_id.active',
                 'garment_type_id.measurement_template_ids.line_ids.group_id',
                 'garment_type_id.measurement_template_ids.line_ids.group_id.active')
    def _compute_classic_configuration(self):
        garment = self.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents', raise_if_not_found=False)
        waistcoat = self.env.ref('nx_tailoring_management.garment_waistcoat', raise_if_not_found=False)
        coat = self.env.ref('nx_tailoring_management.garment_coat', raise_if_not_found=False)
        shirt = self.env.ref('nx_tailoring_management.garment_shirt', raise_if_not_found=False)
        pant = self.env.ref('nx_tailoring_management.garment_pant', raise_if_not_found=False)
        for line in self:
            line.gents_toggle_available = bool(line.garment_type_id and line.garment_type_id.gender in ('gents', 'both') and line.order_id.gender in ('gents', 'both'))
            line.classic_available = bool(garment and line.garment_type_id in (garment | waistcoat | coat | shirt | pant) and line.order_id.gender in ('gents', 'both'))
            schema = dict(PANT_SCHEMA if line.garment_type_id == pant else SHIRT_SCHEMA if line.garment_type_id == shirt else COAT_SCHEMA if line.garment_type_id == coat else WAISTCOAT_SCHEMA if line.garment_type_id == waistcoat else CLASSIC_SCHEMA)
            if line.garment_type_id == shirt:
                group = self.env.ref('nx_tailoring_management.measurement_group_shirt')
                # Classic visibility only; configured extras remain in Modern and reports.
                schema['rows'] = []
                for key in ('length_shirt', 'chest', 'sleeve', 'shoulder', 'collar', 'waist', 'hem'):
                    definition = self.env.ref('nx_tailoring_management.measurement_definition_' + key)
                    schema['rows'].append({'key': key, 'group': 'shirt', 'en': definition.name,
                                           'ur': definition.urdu_label or definition.name, 'boxes': 1})
            if line.classic_available:
                schema['rows'] = line._configured_classic_rows(schema)
            schema['dropdowns'] = []
            for key in (() if line.garment_type_id in (waistcoat | coat | pant) else ('shirt_collar', 'shirt_front') if line.garment_type_id == shirt else ('gents_collar', 'gents_front')):
                option = self.env.ref('nx_tailoring_management.style_' + key, raise_if_not_found=False)
                if option:
                    schema['dropdowns'].append({'option_id': option.id, 'en': option.name, 'ur': option.name_urdu or option.name})
            line.classic_schema = schema if line.classic_available else False

    @api.onchange('garment_type_id', 'order_id')
    def _onchange_classic_mode(self):
        for line in self:
            if not line._origin.id and line.classic_available and not line.interface_mode:
                line.interface_mode = 'classic'

    @api.model_create_multi
    def create(self, vals_list):
        # This applies to new records only, including ORM/import creation.
        garment = self.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents', raise_if_not_found=False)
        waistcoat = self.env.ref('nx_tailoring_management.garment_waistcoat', raise_if_not_found=False)
        coat = self.env.ref('nx_tailoring_management.garment_coat', raise_if_not_found=False)
        shirt = self.env.ref('nx_tailoring_management.garment_shirt', raise_if_not_found=False)
        pant = self.env.ref('nx_tailoring_management.garment_pant', raise_if_not_found=False)
        for vals in vals_list:
            order = self.env['tailoring.order'].browse(vals.get('order_id') or self.env.context.get('default_order_id'))
            garment_id = vals.get('garment_type_id') or order.garment_type_id.id
            if garment and garment_id in (garment | waistcoat | coat | shirt | pant).ids and order.gender in ('gents', 'both') and not vals.get('interface_mode'):
                vals['interface_mode'] = 'classic'
        return super().create(vals_list)

    def _classic_copy_values(self):
        self.ensure_one()
        if not self.classic_available:
            return {}
        if self.classic_schema.get('kind') == 'pant':
            return self._pant_classic_snapshot()
        if self.classic_schema.get('kind') == 'shirt':
            return self._shirt_classic_snapshot()
        if self.classic_schema.get('kind') == 'coat':
            return {name:self[name] for name in ['interface_mode','coat_gala','coat_damn','coat_style','coat_buttons','coat_button_value']}
        if self.classic_schema.get('kind') == 'waistcoat':
            return {name: self[name] for name in ['interface_mode', 'wc_gala'] + [f['field'] for f in WAISTCOAT_SCHEMA['flags']]}
        names = ['interface_mode', 'classic_shalwar_zip']
        names += [flag['field'] for flag in CLASSIC_SCHEMA['flags']]
        names += [group['field'] for group in CLASSIC_SCHEMA['groups']]
        names += [name for row in CLASSIC_SCHEMA['table'] for name in row['fields']]
        return {name: self[name] for name in names}

    def _classic_two_column_print_data(self):
        """Read-only report projection of this garment's existing Classic data."""
        self.ensure_one()
        language = self.measurement_lang or self.order_id.measurement_lang or 'ur'
        schema = self.classic_schema or {}
        digits = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', '01234567890123456789')
        def label(item):
            return str((item.get('category_ur') or item.get('ur') or item.get('en')) if language == 'ur' else item.get('en') or item.get('ur') or '').translate(digits)
        measurements = [dict(key=row['key'], label=label(row),
            value=row['measurement']._tailor_print_value(None if schema.get('kind') == 'shirt' else 'inch') if row['measurement'] else '')
            for row in self._classic_measurement_rows()]
        styles = []
        selected_groups = set()
        for group in schema.get('groups', []):
            choice = next((option for option in group['options'] if option['value'] == self[group['field']]), None)
            if choice:
                styles.append(dict(key=group['field'], label=label(group), value=label(choice)))
                selected_groups.add(group['field'])
        for flag in schema.get('flags', []):
            if self[flag['field']]:
                styles.append(dict(key=flag['field'], label=label(flag), value='ہاں' if language == 'ur' else 'Yes'))
        for row in schema.get('table', []):
            cells = [dict(key=name, label=(('ڈیزائن #', 'سائز 1', 'سائز 2') if language == 'ur' else ('Design #', 'Size 1', 'Size 2'))[index], value=self[name])
                     for index, name in enumerate(row['fields']) if self[name]]
            if cells:
                styles.append(dict(key=row['key'], label=label(row), value='', cells=cells))
        if schema.get('kind') not in ('waistcoat', 'coat', 'shirt', 'pant') and self.classic_shalwar_zip:
            styles.append(dict(key='classic_shalwar_zip', label='شلوار زپ' if language == 'ur' else 'Shalwar Zip', value='ہاں' if language == 'ur' else 'Yes'))
        if schema.get('kind') == 'coat' and self.coat_button_value:
            styles.append(dict(key='coat_button_value', label='بٹن کی مقدار' if language == 'ur' else 'Button Value', value=str(self.coat_button_value)))
        # Equivalent Classic selections and configured choices share the same
        # storage. Print them once; retain legacy choices for Classic controls.
        mapped = {}
        if schema.get('kind') == 'coat':
            mapped = {name: option.id for name, (option, choices) in self._coat_choice_map().items() if option}
        elif schema.get('kind') == 'pant':
            mapped = {name: option.id for name, (option, choices) in self._pant_choice_map().items() if option}
        elif schema.get('kind') == 'waistcoat':
            option = self.env.ref('nx_tailoring_management.style_waistcoat_collar', raise_if_not_found=False)
            if option:
                mapped = {'wc_gala': option.id}
        represented = {mapped[name] for name in selected_groups if name in mapped}
        classic_options = {item['option_id'] for item in schema.get('dropdowns', [])} | set(mapped.values())
        for answer in self.style_answer_ids.filtered(lambda a: a.applicable and a.option_id.id in classic_options and (a.choice_id or a.choice_label)):
            if answer.option_id.id in represented:
                continue
            bilingual = answer.bilingual_style or {}
            question = (bilingual.get('question_urdu') if language == 'ur' else False) or answer.question_label or answer.option_id.name
            choice = (bilingual.get('saved_choice_urdu') if language == 'ur' else False) or answer.choice_label or answer.choice_id.name
            styles.append(dict(key='option_' + str(answer.option_id.id), label=str(question).translate(digits), value=str(choice).translate(digits)))
        return dict(language=language, rows=[dict(measurement=measurements[index] if index < len(measurements) else False,
                    style=styles[index] if index < len(styles) else False) for index in range(max(len(measurements), len(styles)))],
                    notes=self.order_id.suit_details or '')

    def _category_measurements(self):
        """Existing configured records belonging to the saved active interface."""
        self.ensure_one()
        measurements = self.measurement_line_ids.filtered('measurement_applicable')
        if not self.classic_available or self.interface_mode != 'classic':
            return measurements
        rows = (self.classic_schema or {}).get('rows', [])
        identities = {(row.get('measurement_key'), row.get('template_line_id')) for row in rows if row.get('measurement_key')}
        return measurements.filtered(lambda m: (m.measurement_key, m.template_line_id.id or False) in identities)

    def _category_required_measurements(self):
        self.ensure_one()
        # Required configuration remains mandatory even if a checkbox was unset.
        return self._category_measurements().filtered('measurement_required')

    def _category_validation_errors(self):
        """Describe only active-category requirements; do not alter any values."""
        self.ensure_one()
        category = 'Classic' if self.classic_available and self.interface_mode == 'classic' else 'Modern'
        errors = []
        if self.classic_available and self.interface_mode == 'classic':
            configuration = [row['configuration_error'] for row in (self.classic_schema or {}).get('rows', []) if row.get('configuration_error')]
            if configuration:
                errors.append(_('%s measurement configuration: %s') % (category, ' '.join(configuration)))
        missing = self._category_required_measurements().filtered(lambda m: not m.value or m.value <= 0)
        if missing:
            language = self.measurement_lang or self.order_id.measurement_lang or 'ur'
            rows = {(row.get('measurement_key'), row.get('template_line_id')): row
                    for row in (self.classic_schema or {}).get('rows', [])} if category == 'Classic' else {}
            names = []
            for measurement in missing:
                row = rows.get((measurement.measurement_key, measurement.template_line_id.id or False), {})
                if category == 'Classic' and (self.classic_schema or {}).get('kind') == 'shirt':
                    label = measurement.classic_urdu_label if language == 'ur' else measurement.classic_english_label
                else:
                    label = row.get('ur' if language == 'ur' else 'en')
                names.append(label or (measurement.measurement_urdu if language == 'ur' else False)
                             or measurement.measurement_label or measurement.measurement_type_id.name)
            errors.append(_('Missing %s measurements: %s.') % (category, ', '.join(dict.fromkeys(names))))
        return errors

    def _classic_measurement_rows(self):
        """Exact component/definition mapping shared by the saved-data printout."""
        self.ensure_one()
        if self.classic_schema.get('kind') == 'shirt':
            return [dict(key=m.measurement_key, en=m.classic_english_label or m.measurement_label, ur=m.classic_urdu_label or m.measurement_urdu or m.measurement_label, boxes=1, unit=m.unit, measurement=m)
                    for m in self.measurement_line_ids.filtered('measurement_applicable').sorted(lambda m: m.classic_sequence or 10000 + m.measurement_sequence)]
        if self.classic_schema.get('kind') == 'pant':
            measurements = {m.measurement_key: m for m in self.measurement_line_ids if m.measurement_applicable}
            return [dict(row, measurement=measurements.get(row['key']), unit=measurements[row['key']].unit if row['key'] in measurements else 'inch') for row in self.classic_schema['rows']]
        measurements = {m.classic_row: m for m in self.measurement_line_ids if m.classic_row and m.measurement_applicable}
        return [dict(row, measurement=measurements.get(row['key'])) for row in self.classic_schema['rows']]


class ClassicOrderSave(models.Model):
    _inherit = 'tailoring.order'

    def _validate_gents_measurement_save(self):
        errors = []
        for line in self.order_line_ids.filtered('classic_available'):
            errors.extend('%s — %s: %s' % (line.order_id.name, line.display_name, error)
                          for error in line._category_validation_errors())
        if errors:
            raise UserError('\n'.join(errors))

    def web_save(self, vals, specification, next_id=None):
        # Child onchanges and progressive ORM edits may be incomplete. Validate
        # the complete form payload atomically at the actual save boundary.
        with self.env.cr.savepoint():
            result = super().web_save(vals, specification)
            saved = self or self.browse(result[0]['id'])
            saved._validate_gents_measurement_save()
            if next_id:
                return self.browse(next_id).with_context(bin_size=True).web_read(specification)
            return result

    def web_save_multi(self, vals_list, specification):
        with self.env.cr.savepoint():
            result = super().web_save_multi(vals_list, specification)
            self._validate_gents_measurement_save()
            return result


class ClassicMeasurement(models.Model):
    _inherit = 'tailoring.measurement.line'

    classic_row = fields.Char(compute='_compute_classic_row')
    # Position identifiers deliberately assign no unconfirmed tailoring meaning.
    # Position 2 is unrestricted text; position 3 retains inch validation.
    measurement_2 = fields.Char(string='Measurement 2', copy=True, trim=False)
    measurement_3 = fields.Char(string='Measurement 3 (in)', copy=True)

    @api.depends('measurement_type_id', 'group_id', 'template_line_id.group_id',
                 'order_line_id.classic_available', 'order_line_id.classic_schema')
    def _compute_classic_row(self):
        legacy = {}
        rows = CLASSIC_SCHEMA['rows'] + WAISTCOAT_SCHEMA['rows'] + COAT_SCHEMA['rows'] + PANT_SCHEMA['rows']
        references = _classic_references(self.env, [
            'nx_tailoring_management.' + prefix + row[key]
            for row in rows for prefix, key in (
                ('measurement_definition_', 'key'), ('measurement_group_', 'group'))
        ])
        for row in rows:
            definition = references['nx_tailoring_management.measurement_definition_' + row['key']]
            group = references['nx_tailoring_management.measurement_group_' + row['group']]
            if definition and group:
                legacy[f'{definition.id}:{group.id}'] = row['key']
        mappings = {line: {row.get('measurement_key'): row.get('classic_role', row['key'])
                          for row in (line.classic_schema or {}).get('rows', []) if row.get('measurement_key')}
                    for line in self.order_line_id}
        for measurement in self:
            group = measurement.group_id or measurement.template_line_id.group_id
            key = f'{measurement.measurement_type_id.id}:{group.id or 0}'
            # Retain the previous classification of historical starter-component
            # rows, even when another profile is currently selected.
            line = measurement.order_line_id
            mapping = mappings.get(line, {}) if (line.classic_schema or {}).get('kind') != 'shirt' else {}
            measurement.classic_row = mapping.get(key, legacy.get(key, False)) if line.classic_available else False

    @api.model
    def _canonical_classic_values(self, vals):
        vals = dict(vals)
        for name in ('measurement_3',):
            if name in vals:
                vals[name] = parse_measurement_input(vals[name])[1] or False
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._canonical_classic_values(vals) for vals in vals_list])

    def write(self, vals):
        return super().write(self._canonical_classic_values(vals))
