from odoo import api, fields, models, Command
from odoo.exceptions import ValidationError
import base64
import json


class MeasurementGroup(models.Model):
    _name = 'tailoring.measurement.group'
    _description = 'Tailoring Measurement Component'
    _order = 'sequence, id'

    name = fields.Char(required=True, string='English Heading')
    urdu_label = fields.Char(string='Urdu Heading')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)


class MeasurementTemplate(models.Model):
    _name = 'tailoring.measurement.template'
    _description = 'Tailoring Measurement Template'
    _order = 'sequence, id'

    name = fields.Char(required=True, copy=False)
    gender = fields.Selection([('gents', 'Gents'), ('ladies', 'Ladies'), ('both', 'Both')], default='both', required=True)
    default_unit = fields.Selection([('inch', 'Inches'), ('cm', 'Centimeters')], default='inch', required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    alias_names = fields.Text(string='Automatic Garment Names', copy=False, help='One exact garment name per line. No substring matching.')
    selection_profile = fields.Boolean(
        string='Use Checked Measurement Defaults', default=False,
        help='Use each definition’s Default Checked setting. Additional manually configured definitions start unchecked.',
    )
    line_ids = fields.One2many('tailoring.measurement.template.line', 'template_id', copy=True, string='Measurement Definitions')
    garment_type_ids = fields.Many2many(
        'tailoring.garment.type', 'tailoring_garment_template_rel', 'template_id', 'garment_type_id',
        string='Applicable Garments', copy=False,
    )

    def _sync_garments(self):
        self.garment_type_ids._sync_template_measurement_types()

    def copy(self, default=None):
        self.ensure_one()
        return super().copy(dict({'name': f'{self.name} (copy)'}, **(default or {})))

    def write(self, vals):
        before = self.garment_type_ids
        result = super().write(vals)
        if {'line_ids', 'active', 'garment_type_ids'} & vals.keys():
            (before | self.garment_type_ids)._sync_template_measurement_types()
        return result

    @api.model
    def _seed_measurement_templates(self, groups, definitions, templates):
        """Stable XML IDs; existing definitions/configuration are never rewritten."""
        prefix = 'nx_tailoring_management.'
        for index, (key, name, urdu) in enumerate(groups, 1):
            xmlid = prefix + 'measurement_group_' + key
            existing = self.env.ref(xmlid, raise_if_not_found=False)
            self.env['tailoring.measurement.group']._load_records([{
                'xml_id': xmlid, 'noupdate': True,
                'values': {} if existing else {'name': name, 'urdu_label': urdu, 'sequence': index * 10},
            }], update=True)
        Type = self.env['tailoring.measurement.type'].with_context(active_test=False)
        existing_types = Type.search([])
        for key, name, urdu, aliases in definitions:
            xmlid = prefix + 'measurement_definition_' + key
            record = self.env.ref(xmlid, raise_if_not_found=False)
            if not record:
                # Prefer a canonical spelling, then explicit aliases. Preserve
                # existing names, labels, units, archives and every historical ID.
                for candidate in (name, *aliases):
                    matches = existing_types.filtered(lambda item: item.name.strip().casefold() == candidate.casefold())
                    if matches:
                        record = matches.sorted('id')[0]
                        break
                if record:
                    self.env['ir.model.data']._update_xmlids([{'xml_id': xmlid, 'record': record, 'noupdate': True}])
            Type._load_records([{
                'xml_id': xmlid, 'noupdate': True,
                'values': {} if record else {'name': name, 'urdu_label': urdu, 'unit': 'inch'},
            }], update=True)
        for index, (key, name, gender, aliases, lines) in enumerate(templates, 1):
            xmlid = prefix + 'measurement_template_' + key
            existing = self.env.ref(xmlid, raise_if_not_found=False)
            template = self._load_records([{
                'xml_id': xmlid, 'noupdate': True,
                'values': {} if existing else {
                    'name': name, 'gender': gender, 'sequence': index * 10,
                    'alias_names': '\n'.join(aliases), 'default_unit': 'inch',
                },
            }], update=True)
            if existing:
                continue
            self.env['tailoring.measurement.template.line']._load_records([{
                'xml_id': xmlid + '_' + line_key, 'noupdate': True,
                'values': {
                    'template_id': template.id,
                    'group_id': self.env.ref(prefix + 'measurement_group_' + group_key).id,
                    'measurement_type_id': self.env.ref(prefix + 'measurement_definition_' + definition_key).id,
                    'english_label': label, 'urdu_label': urdu, 'sequence': sequence * 10,
                    'required': required, 'legacy_names': '\n'.join(legacy_names), 'unit': 'inch',
                },
            } for sequence, (line_key, group_key, definition_key, label, urdu, required, legacy_names)
                in enumerate(lines, 1)], update=True)
        # Upgrade legacy garments once, retaining all manually configured types.
        for garment in self.env['tailoring.garment.type'].with_context(active_test=False).search([
            ('measurement_templates_initialized', '=', False),
        ]):
            garment._ensure_measurement_templates(enrich_existing=True)

    @api.model
    def _seed_pakistani_templates(self, groups, definitions, templates):
        return self._seed_measurement_templates(groups, definitions, templates)

    @api.model
    def _ensure_coat_classic(self):
        self._seed_measurement_templates([], [('half_back','Half Back','ہاف بیک',())], [])
        profile = self.env.ref('nx_tailoring_management.measurement_profile_coat')
        group = self.env.ref('nx_tailoring_management.measurement_group_coat')
        for key,en,ur in [('half_back','Half Back','ہاف بیک'),('moora','Moora','موڑا'),('collar','Collar','کالر')]:
            definition = self.env.ref('nx_tailoring_management.measurement_definition_'+key)
            if not profile.line_ids.filtered(lambda e: e.group_id == group and e.measurement_type_id == definition):
                self.env['tailoring.measurement.template.line'].create({'template_id':profile.id,'group_id':group.id,'measurement_type_id':definition.id,
                    'english_label':en,'urdu_label':ur,'required':False,'default_checked':False,'sequence':2000,'unit':profile.default_unit})
        self.env['tailoring.style.option']._ensure_starter_options([
            ('coat_classic_gala','Gala','nx_tailoring_management.garment_coat','gents',['Ban Gala','Sherwani','None']),
            ('coat_classic_damn','Damn','nx_tailoring_management.garment_coat','gents',['Gol Damn','Sedha Damn']),
            ('coat_button_style','Button Style','nx_tailoring_management.garment_coat','gents',['Single Breasted','Double Breasted','None']),
            ('coat_button_count','Button Count','nx_tailoring_management.garment_coat','gents',['1','2','3','4','6','5']),
        ])


        self.env['tailoring.style.option']._ensure_urdu_labels([
            ('nx_tailoring_management.style_coat_classic_gala', 'Gala', 'گلا'),
            ('nx_tailoring_management.style_coat_classic_gala_choice_1', 'Ban Gala', 'بین گلا'),
            ('nx_tailoring_management.style_coat_classic_gala_choice_2', 'Sherwani', 'شیروانی'),
            ('nx_tailoring_management.style_coat_classic_gala_choice_3', 'None', 'کوئی نہیں'),
            ('nx_tailoring_management.style_coat_classic_damn', 'Damn', 'دامن'),
            ('nx_tailoring_management.style_coat_classic_damn_choice_1', 'Gol Damn', 'گول دامن'),
            ('nx_tailoring_management.style_coat_classic_damn_choice_2', 'Sedha Damn', 'سیدھا دامن'),
            ('nx_tailoring_management.style_coat_button_style_choice_3', 'None', 'کوئی نہیں'),
        ])

    @api.model
    def _ensure_waistcoat_classic(self):
        self.env['tailoring.style.option']._ensure_starter_options([('waistcoat_collar', 'Collar Style', 'nx_tailoring_management.garment_waistcoat', 'gents', ['Ban Collar', 'V-Neck (Collarless)', 'Mandarin Collar', 'U Gala'])])
        self._seed_measurement_templates([], [('moora', 'Moora', 'موڑا', ())], [])
        template = self.env.ref('nx_tailoring_management.measurement_template_waistcoat')
        definition = self.env.ref('nx_tailoring_management.measurement_definition_moora')
        if not template.line_ids.filtered(lambda row: row.measurement_type_id == definition):
            self.env['tailoring.measurement.template.line'].create({
                'template_id': template.id, 'group_id': self.env.ref('nx_tailoring_management.measurement_group_waistcoat').id,
                'measurement_type_id': definition.id, 'english_label': 'Moora', 'urdu_label': 'موڑا',
                'required': False, 'default_checked': False, 'sequence': 180, 'unit': 'inch',
            })

    @api.model
    def _ensure_shalwar_kameez_default_profiles(self):
        """Copy garment configuration once; never rewrite a user's profile or orders.

        Definitions and component identities are reused. Separate profiles avoid
        changing another garment that shares the original Kameez/Shalwar templates.
        """
        prefix = 'nx_tailoring_management.'
        core_by_gender = {
            'gents': [
                ('kameez', 'length_kameez', 'Kameez Length', 'قمیض کی لمبائی'),
                ('kameez', 'sleeve', 'Sleeve Length', 'بازو کی لمبائی'),
                ('kameez', 'shoulder', 'Shoulder / Teera', 'تیرا'),
                ('kameez', 'neck', 'Neck', 'گلا'),
                ('kameez', 'chest', 'Chest', 'چھاتی'),
                ('kameez', 'waist', 'Waist', 'کمر'),
                ('kameez', 'hem', 'Ghera / Hem', 'گھیرا'),
                ('shalwar', 'length_shalwar', 'Shalwar Length', 'شلوار کی لمبائی'),
                ('shalwar', 'bottom_ankle', 'Bottom / Paancha', 'پائنچہ'),
            ],
            'ladies': [
                ('kameez', 'neck', 'Neck', 'گلا'),
                ('kameez', 'shoulder', 'Shoulder', 'کندھا'),
                ('kameez', 'armhole', 'Armhole', 'آرم ہول'),
                ('kameez', 'sleeve', 'Sleeve Length', 'بازو کی لمبائی'),
                ('kameez', 'bicep', 'Bicep / Arm Circumference', 'بازو کا گھیر'),
                ('kameez', 'chest', 'Chest / Bust', 'چھاتی'),
                ('kameez', 'waist', 'Waist', 'کمر'),
                ('kameez', 'hip', 'Hip', 'کولہے'),
                ('shalwar', 'length_shalwar', 'Shalwar Length', 'شلوار کی لمبائی'),
                ('shalwar', 'bottom_ankle', 'Bottom / Paancha', 'پائنچہ'),
            ],
        }
        for gender in ('gents', 'ladies'):
            xmlid = prefix + 'measurement_profile_shalwar_kameez_' + gender
            if self.env.ref(xmlid, raise_if_not_found=False):
                continue
            garment = self.env.ref(prefix + 'garment_shalwar_kameez_' + gender, raise_if_not_found=False)
            if not garment:
                continue
            sources = garment.with_context(active_test=False).measurement_template_ids
            # Respect an intentional removal of all template assignments.
            if not sources:
                continue
            profile = self.create({
                'name': 'Shalwar Kameez (' + ('Gents' if gender == 'gents' else 'Ladies') + ') — Measurement Profile',
                'gender': gender, 'selection_profile': True,
                'default_unit': sources[0].default_unit,
                'alias_names': garment.name,
            })
            self.env['ir.model.data']._update_xmlids([{
                'xml_id': xmlid, 'record': profile, 'noupdate': True,
            }])
            common = {}
            for group_key, definition_key, english, urdu in core_by_gender[gender]:
                group = self.env.ref(prefix + 'measurement_group_' + group_key)
                definition = self.env.ref(prefix + 'measurement_definition_' + definition_key)
                common[(definition.id, group.id)] = (english, urdu)
            seen = set()
            source_entries = sources.with_context(active_test=False).line_ids
            source_xmlids = source_entries.get_external_id()
            for source in source_entries:
                key = (source.measurement_type_id.id, source.group_id.id)
                if key in seen:
                    continue
                seen.add(key)
                values = {
                    'template_id': profile.id, 'default_checked': key in common,
                    # Preserve archived source components and every Required flag.
                    'active': source.active and source.template_id.active,
                }
                if key in common:
                    values.update(english_label=common[key][0], urdu_label=common[key][1])
                entry = source.copy(values)
                source_key = source_xmlids.get(source.id, '').replace('.', '_') or 'custom_' + str(source.id)
                self.env['ir.model.data']._update_xmlids([{
                    'xml_id': xmlid + '_entry_' + source_key, 'record': entry, 'noupdate': True,
                }])
            garment.measurement_template_ids = [Command.set(profile.ids)]

    @api.model
    def _correct_ladies_ten_defaults(self, revision=1):
        """Configure exact 8 Kameez + 2 Shalwar default checked measurements for Ladies Shalwar Kameez."""
        prefix = 'nx_tailoring_management.'
        marker = prefix + 'ladies_ten_defaults_revision_' + str(revision)
        if self.env.ref(marker, raise_if_not_found=False):
            return
        profile = self.env.ref(prefix + 'measurement_profile_shalwar_kameez_ladies', raise_if_not_found=False)
        if not profile:
            return
        entries = profile.with_context(active_test=False).line_ids
        snapshot = entries.read(['measurement_type_id', 'group_id', 'english_label', 'urdu_label',
                                 'sequence', 'default_checked', 'required', 'active', 'unit'])
        self.env['ir.attachment'].create({
            'name': ('Ladies measurement defaults before ten-field correction.json' if revision == 1
                     else 'Ladies measurement defaults before ten-field correction (revision %s).json' % revision),
            'res_model': profile._name, 'res_id': profile.id, 'mimetype': 'application/json',
            'datas': base64.b64encode(json.dumps(snapshot, ensure_ascii=False).encode()),
        })
        definitions = [
            ('kameez', 'neck', 'Neck', 'گلا'),
            ('kameez', 'shoulder', 'Shoulder', 'کندھا'),
            ('kameez', 'armhole', 'Armhole', 'آرم ہول'),
            ('kameez', 'sleeve', 'Sleeve Length', 'بازو کی لمبائی'),
            ('kameez', 'bicep', 'Bicep / Arm Circumference', 'بازو کا گھیر'),
            ('kameez', 'chest', 'Chest / Bust', 'چھاتی'),
            ('kameez', 'waist', 'Waist', 'کمر'),
            ('kameez', 'hip', 'Hip', 'کولہے'),
            ('shalwar', 'length_shalwar', 'Shalwar Length', 'شلوار کی لمبائی'),
            ('shalwar', 'bottom_ankle', 'Bottom / Paancha', 'پائنچہ'),
        ]
        checked = self.env['tailoring.measurement.template.line']
        for index, (component, key, english, urdu) in enumerate(definitions):
            group = self.env.ref(prefix + 'measurement_group_' + component)
            definition = self.env.ref(prefix + 'measurement_definition_' + key)
            entry = entries.filtered(lambda row: row.group_id == group and row.measurement_type_id == definition)
            seq = (index + 1) * 10 if component == 'kameez' else (index - 7) * 10
            vals = {
                'english_label': english,
                'urdu_label': urdu,
                'default_checked': True,
                'required': True,
                'sequence': seq,
                'active': True,
            }
            if entry:
                entry.write(vals)
            else:
                entry = self.env['tailoring.measurement.template.line'].create({
                    **vals,
                    'template_id': profile.id,
                    'group_id': group.id,
                    'measurement_type_id': definition.id,
                    'unit': profile.default_unit,
                })
            checked |= entry
        (entries - checked).write({'default_checked': False})
        self.env['ir.model.data']._update_xmlids([{'xml_id': marker, 'record': profile, 'noupdate': True}])

    @api.model
    def _correct_gents_nine_defaults(self, revision=1):
        """One-time correction with a restorable configuration snapshot, never order writes."""
        prefix = 'nx_tailoring_management.'
        marker = prefix + 'gents_nine_defaults_revision_' + str(revision)
        if self.env.ref(marker, raise_if_not_found=False):
            return
        profile = self.env.ref(prefix + 'measurement_profile_shalwar_kameez_gents', raise_if_not_found=False)
        if not profile:
            return
        entries = profile.with_context(active_test=False).line_ids
        snapshot = entries.read(['measurement_type_id', 'group_id', 'english_label', 'urdu_label',
                                 'sequence', 'default_checked', 'required', 'active', 'unit'])
        self.env['ir.attachment'].create({
            'name': ('Gents measurement defaults before nine-field correction.json' if revision == 1
                     else 'Gents measurement defaults before nine-field correction (revision %s).json' % revision),
            'res_model': profile._name, 'res_id': profile.id, 'mimetype': 'application/json',
            'datas': base64.b64encode(json.dumps(snapshot, ensure_ascii=False).encode()),
        })
        definitions = [
            ('kameez', 'length_kameez', 'Kameez Length', 'قمیض کی لمبائی', True),
            ('kameez', 'sleeve', 'Sleeve Length', 'بازو کی لمبائی', True),
            ('kameez', 'shoulder', 'Shoulder / Teera', 'تیرا', True),
            ('kameez', 'neck', 'Neck', 'گلا', False),
            ('kameez', 'chest', 'Chest', 'چھاتی', True),
            ('kameez', 'waist', 'Waist', 'کمر', True),
            ('kameez', 'hem', 'Ghera / Hem', 'گھیرا', False),
            ('shalwar', 'length_shalwar', 'Shalwar Length', 'شلوار کی لمبائی', True),
            ('shalwar', 'bottom_ankle', 'Bottom / Paancha', 'پائنچہ', True),
        ]
        if revision == 3:
            # Reuse component/definition identities; only this isolated Gents
            # profile changes. Never rewrite order measurements or selections.
            definitions = [
                ('kameez', 'length_kameez', 'Kameez Length', 'لمبائی', True),
                ('kameez', 'chest', 'Chest', 'چھاتی', True),
                ('kameez', 'sleeve', 'Sleeve Length', 'بازو', True),
                ('kameez', 'shoulder', 'Shoulder / Teera', 'تیرا', True),
                ('kameez', 'collar', 'Collar', 'کالر', True),
                ('kameez', 'waist', 'Waist', 'کمر', True),
                ('kameez', 'hem', 'Daman / Hem', 'دامن', True),
                ('shalwar', 'length_shalwar', 'Shalwar Length', 'شلوار لمبائی', True),
                ('shalwar', 'bottom_ankle', 'Bottom / Paancha', 'پائنچہ', True),
            ]
            profile.selection_profile = True
        checked = self.env['tailoring.measurement.template.line']
        for index, (component, key, english, urdu, is_req) in enumerate(definitions):
            group = self.env.ref(prefix + 'measurement_group_' + component)
            definition = self.env.ref(prefix + 'measurement_definition_' + key)
            entry = entries.filtered(lambda row: row.group_id == group and row.measurement_type_id == definition)
            vals = {'english_label': english, 'urdu_label': urdu, 'default_checked': True,
                    'required': is_req,
                    'sequence': (index + 1 if component == 'kameez' else index - 6) * 10}
            if revision in (2, 3):
                vals['active'] = True
            if entry:
                entry.write(vals)
            else:
                entry = self.env['tailoring.measurement.template.line'].create({
                    **vals, 'template_id': profile.id, 'group_id': group.id,
                    'measurement_type_id': definition.id, 'unit': profile.default_unit,
                })
            checked |= entry
        (entries - checked).write({'default_checked': False, 'required': False})
        self.env['ir.model.data']._update_xmlids([{'xml_id': marker, 'record': profile, 'noupdate': True}])

    @api.model
    def _sync_required_measurement_defaults(self):
        prefix = 'nx_tailoring_management.'
        required_map = {
            ('kameez', 'length_kameez'): True,
            ('kameez', 'sleeve'): True,
            ('kameez', 'shoulder'): True,
            ('kameez', 'neck'): False,
            ('kameez', 'chest'): True,
            ('kameez', 'waist'): True,
            ('kameez', 'hem'): False,
            ('shalwar', 'length_shalwar'): True,
            ('shalwar', 'bottom_ankle'): True,
            ('shalwar', 'waist'): False,
        }
        TemplateLine = self.env['tailoring.measurement.template.line'].sudo().with_context(active_test=False)
        gents = self.env.ref(prefix + 'measurement_profile_shalwar_kameez_gents', raise_if_not_found=False)
        # Its isolated defaults are managed by _correct_gents_nine_defaults.
        domain = [('template_id', '!=', gents.id)] if gents else []
        for (comp, def_key), is_req in required_map.items():
            group = self.env.ref(prefix + 'measurement_group_' + comp, raise_if_not_found=False)
            definition = self.env.ref(prefix + 'measurement_definition_' + def_key, raise_if_not_found=False)
            if group and definition:
                lines = TemplateLine.search(domain + [
                    ('group_id', '=', group.id),
                    ('measurement_type_id', '=', definition.id),
                ])
                lines.filtered(lambda l: l.required != is_req).write({'required': is_req})
        kameez_group = self.env.ref(prefix + 'measurement_group_kameez', raise_if_not_found=False)
        shalwar_group = self.env.ref(prefix + 'measurement_group_shalwar', raise_if_not_found=False)
        kameez_req_keys = {'length_kameez', 'sleeve', 'shoulder', 'chest', 'waist'}
        shalwar_req_keys = {'length_shalwar', 'bottom_ankle'}
        if kameez_group:
            for line in TemplateLine.search(domain + [('group_id', '=', kameez_group.id), ('required', '=', True)]):
                xml_id = line.measurement_type_id.get_external_id().get(line.measurement_type_id.id, '')
                key = xml_id.replace(prefix + 'measurement_definition_', '')
                if key not in kameez_req_keys:
                    line.required = False
        if shalwar_group:
            for line in TemplateLine.search(domain + [('group_id', '=', shalwar_group.id), ('required', '=', True)]):
                xml_id = line.measurement_type_id.get_external_id().get(line.measurement_type_id.id, '')
                key = xml_id.replace(prefix + 'measurement_definition_', '')
                if key not in shalwar_req_keys:
                    line.required = False

    @api.model
    def _ensure_coat_default_profile(self):
        """Initialize only the canonical Coat garment; retain edited profiles."""
        prefix = 'nx_tailoring_management.'
        xmlid = prefix + 'measurement_profile_coat'
        if self.env.ref(xmlid, raise_if_not_found=False):
            return
        garment = self.env.ref(prefix + 'garment_coat', raise_if_not_found=False)
        if not garment or not garment.measurement_template_ids:
            return
        group = self.env.ref(prefix + 'measurement_group_coat')
        defaults = [
            ('chest', 'Chest', 'چھاتی', ()), ('waist', 'Waist', 'کمر', ('Coat Waist',)),
            ('hip', 'Hip', 'کولہے', ('Hip / Seat', 'Seat')),
            ('shoulder', 'Shoulder', 'کندھا', ('Shoulder / Teera', 'Shoulder Width')),
            ('sleeve_opening', 'Sleeve Opening', 'آستین کا کھلاؤ', ()),
            ('sleeve', 'Sleeve Length', 'بازو کی لمبائی', ()),
            ('back_length', 'Back Length', 'پچھلی لمبائی', ()),
            ('front_length', 'Front Length', 'اگلی لمبائی', ()),
        ]
        sources = garment.with_context(active_test=False).measurement_template_ids
        entries = sources.with_context(active_test=False).line_ids.sorted('id')
        profile = self.create({
            'name': 'Coat Measurements', 'gender': garment.gender,
            'selection_profile': True, 'default_unit': sources[0].default_unit,
            'alias_names': garment.name,
        })
        self.env['ir.model.data']._update_xmlids([{'xml_id': xmlid, 'record': profile, 'noupdate': True}])
        used = self.env['tailoring.measurement.template.line']
        represented = set()
        for sequence, (key, english, urdu, aliases) in enumerate(defaults, 1):
            definition = self.env.ref(prefix + 'measurement_definition_' + key)
            names = {label.casefold() for label in (english, definition.name, *aliases)}
            candidates = entries.filtered(lambda row: row.group_id == group and (
                row.measurement_type_id == definition or row.english_label.strip().casefold() in names
                or row.measurement_type_id.name.strip().casefold() in names
            ))
            source = candidates.filtered(lambda row: row.measurement_type_id == definition)[:1] or candidates[:1]
            vals = {'template_id': profile.id, 'group_id': group.id, 'english_label': english,
                    'urdu_label': urdu, 'sequence': sequence * 10, 'default_checked': True}
            if source:
                vals['active'] = source.active and source.template_id.active
                entry = source.copy(vals)
                used |= candidates
            else:
                entry = self.env['tailoring.measurement.template.line'].create({
                    **vals, 'measurement_type_id': definition.id, 'unit': profile.default_unit, 'required': False,
                })
            represented.add((entry.group_id.id, entry.measurement_type_id.id))
            self.env['ir.model.data']._update_xmlids([{
                'xml_id': xmlid + '_' + key, 'record': entry, 'noupdate': True,
            }])
        source_xmlids = entries.get_external_id()
        for source in entries - used:
            identity = (source.group_id.id, source.measurement_type_id.id)
            if identity in represented:
                continue
            represented.add(identity)
            entry = source.copy({
                'template_id': profile.id, 'default_checked': False, 'sequence': 1000 + source.sequence,
                'active': source.active and source.template_id.active,
            })
            source_key = source_xmlids.get(source.id, '').replace('.', '_') or 'custom_' + str(source.id)
            self.env['ir.model.data']._update_xmlids([{
                'xml_id': xmlid + '_extra_' + source_key, 'record': entry, 'noupdate': True,
            }])
        garment.measurement_template_ids = [Command.set(profile.ids)]


    @api.model
    def _update_coat_reference_labels(self):
        """Update previous factory wording once; preserve customized labels."""
        prefix = 'nx_tailoring_management.'
        marker = prefix + 'coat_reference_labels_revision_1'
        if self.env.ref(marker, raise_if_not_found=False):
            return
        profile = self.env.ref(prefix + 'measurement_profile_coat', raise_if_not_found=False)
        if not profile:
            return
        for key, previous, current in [('shoulder', 'کندھے', 'کندھا'),
                                       ('sleeve_opening', 'بازو کا کھلاؤ', 'آستین کا کھلاؤ')]:
            entry = self.env.ref(prefix + 'measurement_profile_coat_' + key, raise_if_not_found=False)
            if entry and entry.template_id == profile and entry.urdu_label == previous:
                entry.urdu_label = current
        self.env['ir.model.data']._update_xmlids([{'xml_id': marker, 'record': profile, 'noupdate': True}])

    @api.model
    def _ensure_pant_default_profile(self):
        """Initialize the canonical Pant profile with 11 configurable measurement defaults."""
        prefix = 'nx_tailoring_management.'
        xmlid = prefix + 'measurement_profile_pant'
        if self.env.ref(xmlid, raise_if_not_found=False):
            return
        garment = self.env.ref(prefix + 'garment_pant', raise_if_not_found=False)
        if not garment:
            garment = self.env['tailoring.garment.type'].search([
                ('name', '=ilike', 'Pant'),
                ('gender', 'in', ('gents', 'both')),
            ], limit=1)
        if not garment:
            return

        group = self.env.ref(prefix + 'measurement_group_pant', raise_if_not_found=False)
        if not group:
            group = self.env['tailoring.measurement.group'].create({
                'name': 'Pant / Trouser',
                'urdu_label': 'پتلون',
                'sequence': 70,
            })
            self.env['ir.model.data']._update_xmlids([{'xml_id': prefix + 'measurement_group_pant', 'record': group, 'noupdate': True}])

        Type = self.env['tailoring.measurement.type'].with_context(active_test=False)
        pleat_def = self.env.ref(prefix + 'measurement_definition_pleat', raise_if_not_found=False)
        if not pleat_def:
            pleat_def = Type.search([('name', '=ilike', 'Pleat / Front Style')], limit=1)
            if not pleat_def:
                pleat_def = Type.create({
                    'name': 'Pleat / Front Style',
                    'urdu_label': 'سامنے کا انداز',
                    'unit': 'inch',
                })
            self.env['ir.model.data']._update_xmlids([{'xml_id': prefix + 'measurement_definition_pleat', 'record': pleat_def, 'noupdate': True}])

        if not garment.measurement_diagram:
            from odoo.tools.misc import file_open
            try:
                with file_open('nx_tailoring_management/static/src/img/pant_measurement_guide.png', 'rb') as f:
                    garment.measurement_diagram = base64.b64encode(f.read())
            except Exception:
                pass

        defaults = [
            ('waist', 'Waist', 'کمر', ('Pant Waist',), True),
            ('hip', 'Hip / Seat', 'کولہا / ہپ', ('Hip', 'Seat', 'کولہے'), True),
            ('outseam', 'Outseam / Full Length', 'بیرونی لمبائی', ('Outseam', 'Full Length', 'پینٹ کی لمبائی'), True),
            ('inseam', 'Inseam', 'اندرونی لمبائی', (), True),
            ('thigh', 'Thigh', 'ران', (), True),
            ('knee', 'Knee', 'گھٹنا', (), True),
            ('bottom_opening', 'Bottom Opening', 'پائنچہ / موری', ('Bottom / Ankle', 'Bottom Opening', 'پائنچہ'), True),
            ('front_rise', 'Front Rise', 'سامنے کا ابھار', ('اگلا کروچ', 'اگلی کروچ'), False),
            ('back_rise', 'Back Rise', 'پچھلا ابھار', ('پچھلا کروچ', 'پچھلی کروچ'), False),
            ('waistband', 'Belt / Waistband', 'کمر بند', ('Waistband', 'ازاربند / کمر بند'), False),
            ('pleat', 'Pleat / Front Style', 'سامنے کا انداز', ('پلین / سیدھی',), False),
        ]

        sources = garment.with_context(active_test=False).measurement_template_ids
        entries = sources.with_context(active_test=False).line_ids.sorted('id')
        profile = self.create({
            'name': 'Pant Measurements — پتلون',
            'gender': garment.gender or 'gents',
            'selection_profile': True,
            'default_unit': (sources and sources[0].default_unit) or 'inch',
            'alias_names': 'Pant\nPants\nTrouser\nTrousers\nپتلون',
        })
        self.env['ir.model.data']._update_xmlids([{'xml_id': xmlid, 'record': profile, 'noupdate': True}])

        used = self.env['tailoring.measurement.template.line']
        represented = set()

        for sequence, (key, english, urdu, aliases, is_required) in enumerate(defaults, 1):
            definition = self.env.ref(prefix + 'measurement_definition_' + key, raise_if_not_found=False)
            if not definition:
                continue
            names = {label.casefold() for label in (english, definition.name, *aliases)}
            candidates = entries.filtered(lambda row: row.group_id == group and (
                row.measurement_type_id == definition or row.english_label.strip().casefold() in names
                or row.measurement_type_id.name.strip().casefold() in names
            ))
            source = candidates.filtered(lambda row: row.measurement_type_id == definition)[:1] or candidates[:1]
            vals = {
                'template_id': profile.id,
                'group_id': group.id,
                'english_label': english,
                'urdu_label': urdu,
                'sequence': sequence * 10,
                'default_checked': True,
                'required': is_required,
                'unit': profile.default_unit,
                'active': True,
            }
            if source:
                entry = source.copy(vals)
                used |= candidates
            else:
                entry = self.env['tailoring.measurement.template.line'].create({
                    **vals,
                    'measurement_type_id': definition.id,
                })
            represented.add((entry.group_id.id, entry.measurement_type_id.id))
            self.env['ir.model.data']._update_xmlids([{
                'xml_id': xmlid + '_' + key, 'record': entry, 'noupdate': True,
            }])

        source_xmlids = entries.get_external_id()
        for source in entries - used:
            identity = (source.group_id.id, source.measurement_type_id.id)
            if identity in represented:
                continue
            represented.add(identity)
            entry = source.copy({
                'template_id': profile.id,
                'default_checked': False,
                'sequence': 1000 + source.sequence,
                'active': source.active and source.template_id.active,
            })
            source_key = source_xmlids.get(source.id, '').replace('.', '_') or 'custom_' + str(source.id)
            self.env['ir.model.data']._update_xmlids([{
                'xml_id': xmlid + '_extra_' + source_key, 'record': entry, 'noupdate': True,
            }])

        garment.measurement_template_ids = [Command.set(profile.ids)]
        garment._sync_template_measurement_types()

    @api.model
    def _ensure_shirt_default_profile(self):
        """Initialize the canonical Shirt profile with 12 configurable measurement defaults."""
        prefix = 'nx_tailoring_management.'
        xmlid = prefix + 'measurement_profile_shirt'
        if self.env.ref(xmlid, raise_if_not_found=False):
            return
        garment = self.env.ref(prefix + 'garment_shirt', raise_if_not_found=False)
        if not garment:
            garment = self.env['tailoring.garment.type'].search([
                ('name', '=ilike', 'Shirt'),
                ('gender', 'in', ('gents', 'both')),
            ], limit=1)
        if not garment:
            return

        group = self.env.ref(prefix + 'measurement_group_shirt', raise_if_not_found=False)
        if not group:
            group = self.env['tailoring.measurement.group'].create({
                'name': 'Shirt',
                'urdu_label': 'شرٹ',
                'sequence': 80,
            })
            self.env['ir.model.data']._update_xmlids([{'xml_id': prefix + 'measurement_group_shirt', 'record': group, 'noupdate': True}])

        Type = self.env['tailoring.measurement.type'].with_context(active_test=False)
        definitions_to_ensure = [
            ('collar_height', 'Collar Height', 'کالر کی اونچائی'),
            ('pocket_height', 'Pocket Height / Position', 'پاکٹ کی اونچائی'),
        ]
        for def_key, eng_name, urdu_name in definitions_to_ensure:
            def_record = self.env.ref(prefix + 'measurement_definition_' + def_key, raise_if_not_found=False)
            if not def_record:
                def_record = Type.search([('name', '=ilike', eng_name)], limit=1)
                if not def_record:
                    def_record = Type.create({
                        'name': eng_name,
                        'urdu_label': urdu_name,
                        'unit': 'inch',
                    })
                self.env['ir.model.data']._update_xmlids([{'xml_id': prefix + 'measurement_definition_' + def_key, 'record': def_record, 'noupdate': True}])

        if not garment.measurement_diagram:
            from odoo.tools.misc import file_open
            try:
                with file_open('nx_tailoring_management/static/src/img/shirt_measurement_guide.png', 'rb') as f:
                    garment.measurement_diagram = base64.b64encode(f.read())
            except Exception:
                pass

        defaults = [
            # 7 Mandatory measurements:
            ('length_shirt', 'Shirt Length', 'شرٹ کی لمبائی', ('Length', 'Shirt Length'), True),
            ('chest', 'Chest', 'سینہ (چھاتی)', ('Chest / Bust', 'چھاتی'), True),
            ('waist', 'Waist', 'کمر', ('Shirt Waist',), True),
            ('shoulder', 'Shoulder', 'کندھا', ('Shoulder Width', 'کندھے'), True),
            ('sleeve', 'Sleeve Length', 'بازو کی لمبائی', ('Sleeve',), True),
            ('neck', 'Collar / Neck Size', 'گلے کا سائز (نیک)', ('Neck', 'Collar', 'گلا'), True),
            ('cuff', 'Cuff', 'کف (کاف)', ('Cuff Size', 'کف'), True),
            # 5 Optional measurements:
            ('armhole', 'Armhole', 'آرم ہول (بازو کا گھیرا)', ('بغل کا گھیر',), False),
            ('front_length', 'Front (Placket)', 'فرنٹ (سامنے کا پلہ)', ('Front Length', 'سامنے کی لمبائی'), False),
            ('collar_height', 'Collar Height', 'کالر کی اونچائی', (), False),
            ('hem', 'Hem / Hip', 'ہیم (دامن)', ('Daman / Hem', 'دامن'), False),
            ('pocket_height', 'Pocket Height / Position', 'پاکٹ کی اونچائی', ('Button Position',), False),
        ]

        sources = garment.with_context(active_test=False).measurement_template_ids
        entries = sources.with_context(active_test=False).line_ids.sorted('id')
        profile = self.create({
            'name': 'Shirt Measurements — شرٹ',
            'gender': garment.gender or 'gents',
            'selection_profile': True,
            'default_unit': (sources and sources[0].default_unit) or 'inch',
            'alias_names': 'Shirt\nGents Shirt\nشرٹ',
        })
        self.env['ir.model.data']._update_xmlids([{'xml_id': xmlid, 'record': profile, 'noupdate': True}])

        used = self.env['tailoring.measurement.template.line']
        represented = set()

        for sequence, (key, english, urdu, aliases, is_required) in enumerate(defaults, 1):
            definition = self.env.ref(prefix + 'measurement_definition_' + key, raise_if_not_found=False)
            if not definition:
                continue
            names = {label.casefold() for label in (english, definition.name, *aliases)}
            candidates = entries.filtered(lambda row: row.group_id == group and (
                row.measurement_type_id == definition or row.english_label.strip().casefold() in names
                or row.measurement_type_id.name.strip().casefold() in names
            ))
            source = candidates.filtered(lambda row: row.measurement_type_id == definition)[:1] or candidates[:1]
            vals = {
                'template_id': profile.id,
                'group_id': group.id,
                'english_label': english,
                'urdu_label': urdu,
                'sequence': sequence * 10,
                'default_checked': True,
                'required': is_required,
                'unit': profile.default_unit,
                'active': True,
            }
            if source:
                entry = source.copy(vals)
                used |= candidates
            else:
                entry = self.env['tailoring.measurement.template.line'].create({
                    **vals,
                    'measurement_type_id': definition.id,
                })
            represented.add((entry.group_id.id, entry.measurement_type_id.id))
            self.env['ir.model.data']._update_xmlids([{
                'xml_id': xmlid + '_' + key, 'record': entry, 'noupdate': True,
            }])

        source_xmlids = entries.get_external_id()
        for source in entries - used:
            identity = (source.group_id.id, source.measurement_type_id.id)
            if identity in represented:
                continue
            represented.add(identity)
            entry = source.copy({
                'template_id': profile.id,
                'default_checked': False,
                'sequence': 1000 + source.sequence,
                'active': source.active and source.template_id.active,
            })
            source_key = source_xmlids.get(source.id, '').replace('.', '_') or 'custom_' + str(source.id)
            self.env['ir.model.data']._update_xmlids([{
                'xml_id': xmlid + '_extra_' + source_key, 'record': entry, 'noupdate': True,
            }])

        garment.measurement_template_ids = [Command.set(profile.ids)]
        garment._sync_template_measurement_types()



class MeasurementTemplateLine(models.Model):
    _name = 'tailoring.measurement.template.line'
    _description = 'Grouped Measurement Definition'
    _order = 'sequence, id'

    template_id = fields.Many2one('tailoring.measurement.template', required=True, ondelete='cascade', index=True)
    group_id = fields.Many2one('tailoring.measurement.group', required=True, ondelete='restrict')
    measurement_type_id = fields.Many2one('tailoring.measurement.type', required=True, ondelete='restrict')
    english_label = fields.Char(required=True)
    urdu_label = fields.Char()
    help_text = fields.Text()
    sequence = fields.Integer(default=10)
    required = fields.Boolean(default=False)
    default_checked = fields.Boolean(
        string='Default Checked', default=True,
        help='Initially show this measurement on new garment lines. Independent of Required. Existing selections are preserved.',
    )
    active = fields.Boolean(default=True)
    unit = fields.Selection([('inch', 'Inches'), ('cm', 'Centimeters')], required=True, default='inch')
    legacy_names = fields.Text(help='Exact historical labels that unambiguously belong to this component.')

    _component_definition_unique = models.Constraint(
        'UNIQUE(template_id, group_id, measurement_type_id)', 'This measurement already exists in this template component.',
    )

    @api.onchange('measurement_type_id')
    def _onchange_definition(self):
        if self.measurement_type_id:
            self.english_label = self.measurement_type_id.name
            self.urdu_label = self.measurement_type_id.urdu_label
            self.unit = self.template_id.default_unit or self.measurement_type_id.unit

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            definition = self.env['tailoring.measurement.type'].browse(vals.get('measurement_type_id'))
            template = self.env['tailoring.measurement.template'].browse(vals.get('template_id'))
            vals.setdefault('default_checked', not template.selection_profile)
            vals.setdefault('english_label', definition.name)
            vals.setdefault('urdu_label', definition.urdu_label)
            if 'unit' not in vals:
                vals['unit'] = template.default_unit or 'inch'
        entries = super().create(vals_list)
        entries.template_id._sync_garments()
        return entries

    def write(self, vals):
        if {'group_id', 'measurement_type_id', 'template_id'} & vals.keys():
            for entry in self:
                changed = any(entry[field].id != vals[field] for field in ('group_id', 'measurement_type_id', 'template_id') if field in vals)
                if changed and self.env['tailoring.measurement.line'].search_count([('template_line_id', '=', entry.id)], limit=1):
                    raise ValidationError('A used measurement definition cannot change component or identity. Archive it and add a new entry.')
        templates = self.template_id
        result = super().write(vals)
        (templates | self.template_id)._sync_garments()
        return result

    def unlink(self):
        templates = self.template_id
        result = super().unlink()
        templates._sync_garments()
        return result


class MeasurementType(models.Model):
    _inherit = 'tailoring.measurement.type'

    urdu_label = fields.Char(string='Urdu Label')
    help_text = fields.Text(string='Measurement Help')

    def write(self, vals):
        if 'unit' in vals:
            for definition in self:
                if vals['unit'] != definition.unit and self.env['tailoring.measurement.line'].search_count([
                    ('measurement_type_id', '=', definition.id), ('unit', '=', False),
                ], limit=1):
                    raise ValidationError('Snapshot legacy measurement units before changing the definition unit.')
        return super().write(vals)


class GarmentType(models.Model):
    _inherit = 'tailoring.garment.type'

    measurement_template_ids = fields.Many2many(
        'tailoring.measurement.template', 'tailoring_garment_template_rel', 'garment_type_id', 'template_id',
        string='Measurement Templates',
    )
    template_measurement_type_ids = fields.Many2many('tailoring.measurement.type', 'tailoring_garment_managed_measurement_rel',
                                                   'garment_type_id', 'measurement_type_id', copy=False)
    measurement_templates_initialized = fields.Boolean(default=False, copy=False)

    def _matching_measurement_templates(self):
        self.ensure_one()
        name = ' '.join((self.name or '').casefold().split())
        matches = self.env['tailoring.measurement.template'].search([
            ('gender', 'in', [self.gender, 'both'] if self.gender != 'both' else ['gents', 'ladies', 'both']),
        ]).filtered(lambda template: name in {
            ' '.join(alias.casefold().split()) for alias in (template.alias_names or '').splitlines()
        })
        return matches.filtered('selection_profile') or matches

    def _ensure_measurement_templates(self, enrich_existing=False):
        self.env['tailoring.measurement.template'].sudo()._sync_required_measurement_defaults()
        for garment in self.sudo():
            if garment.measurement_template_ids:
                garment._sync_template_measurement_types()
                continue
            if garment.measurement_templates_initialized or (garment.measurement_type_ids and not enrich_existing):
                continue
            templates = garment._matching_measurement_templates()
            if templates:
                garment.write({'measurement_template_ids': [Command.set(templates.ids)], 'measurement_templates_initialized': True})

    def _active_measurement_entries(self):
        self.ensure_one()
        return self.measurement_template_ids.filtered('active').line_ids.filtered(
            lambda entry: entry.active and entry.group_id.active and entry.measurement_type_id.active
        ).sorted(lambda entry: (entry.template_id.sequence, entry.group_id.sequence, entry.sequence, entry.id))

    def _sync_template_measurement_types(self):
        for garment in self.sudo():
            managed = garment._active_measurement_entries().measurement_type_id
            manual = garment.measurement_type_ids - garment.template_measurement_type_ids
            combined = manual | managed
            vals = {}
            if set(combined.ids) != set(garment.measurement_type_ids.ids) or set(managed.ids) != set(garment.template_measurement_type_ids.ids):
                vals.update({
                    'measurement_type_ids': [Command.set(combined.ids)],
                    'template_measurement_type_ids': [Command.set(managed.ids)],
                })
            if garment.measurement_template_ids and not garment.measurement_templates_initialized:
                vals['measurement_templates_initialized'] = True
            if vals:
                garment.with_context(skip_measurement_template_sync=True).write(vals)

    def write(self, vals):
        if 'measurement_template_ids' in vals and not self.env.context.get('skip_measurement_template_sync'):
            vals = dict(vals, measurement_templates_initialized=True)
        result = super().write(vals)
        if 'measurement_template_ids' in vals and not self.env.context.get('skip_measurement_template_sync'):
            self._sync_template_measurement_types()
        return result

    def _get_default_measurement_names(self):
        self.ensure_one()
        return (self.measurement_template_ids or self._matching_measurement_templates()).filtered('active').line_ids.filtered(
            lambda entry: entry.active and entry.group_id.active and entry.measurement_type_id.active
        ).mapped('measurement_type_id.name')

    def _load_default_measurements(self, fail_if_unknown=False):
        self._ensure_measurement_templates()
        if fail_if_unknown and not self.measurement_type_ids and not self.measurement_template_ids:
            raise ValidationError('No predefined measurement template found for this garment. Assign a template or configure measurements manually.')
