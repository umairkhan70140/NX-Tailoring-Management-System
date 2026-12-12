import base64
from odoo import api, fields, models, Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.mimetypes import guess_mimetype
from odoo.tools.sql import escape_psql


class GarmentType(models.Model):
    _name = 'tailoring.garment.type'
    _description = 'Tailoring Garment Type'
    _order = 'name'

    name = fields.Char(
        string='Garment Name',
        required=True,
    )

    gender = fields.Selection([
        ('gents', 'Gents'),
        ('ladies', 'Ladies'),
        ('both', 'Both'),
    ], string='Gender / Department', required=True)

    # Odoo service product used for invoicing this garment type
    product_id = fields.Many2one(
        'product.product',
        string='Stitching Service Product',
        domain="[('type', '=', 'service')]",
        help='Service product used for invoicing this garment.',
    )

    description = fields.Text(
        string='Description',
    )

    active = fields.Boolean(
        string='Active',
        default=True,
    )

    measurement_diagram = fields.Image(
        string='Measurement Diagram',
        max_width=1920,
        max_height=1920,
        help='Technical measurement diagram for this garment.',
    )

    measurement_guide_image = fields.Image(
        string='Measurement Guide Image',
        max_width=1920,
        max_height=1920,
        attachment=True,
        help='Upload an image that will be displayed in the Tailoring Order Measurement Guide. If empty, the system will use the default garment image.',
    )

    measurement_guide_image_filename = fields.Char(
        string='Measurement Guide Image Filename',
    )

    @api.constrains('measurement_guide_image')
    def _check_measurement_guide_image(self):
        for garment in self:
            if not garment.measurement_guide_image:
                continue
            try:
                raw_data = base64.b64decode(garment.measurement_guide_image)
            except Exception as e:
                raise ValidationError('Measurement guide image must be valid base64-encoded binary data.') from e

            mimetype = guess_mimetype(raw_data)
            if mimetype not in ('image/png', 'image/jpeg', 'image/webp', 'image/gif'):
                raise ValidationError('Invalid measurement guide image format. Only PNG, JPEG, and WebP images are allowed.')

    has_configured_guide_image = fields.Boolean(
        string='Custom Guide',
        default=False,
        store=True,
        help='Toggle to enable or disable custom measurement guide diagram for this garment.',
    )

    guide_image_filename = fields.Char(
        string='Default Guide',
        compute='_compute_guide_image_filename',
        store=True,
        readonly=False,
        help='Standard static measurement guide image filename inside static/src/img/.',
    )

    kanban_image_url = fields.Char(
        string='Kanban Image URL',
        compute='_compute_kanban_image_url',
        help='Resolved image URL for kanban cards.',
    )

    has_custom_diagram = fields.Boolean(
        string='Has Custom Diagram',
        default=False,
        help='True when an administrator explicitly uploaded a custom measurement diagram for this garment.',
    )

    style_option_ids = fields.Many2many(
        'tailoring.style.option',
        'tailoring_garment_type_tailoring_style_option_rel',
        'tailoring_garment_type_id',
        'tailoring_style_option_id',
        string='Style Options',
    )
    style_option_count = fields.Integer(
        string='Style Options Count',
        compute='_compute_style_option_count',
    )

    def _compute_style_option_count(self):
        for garment in self:
            garment.style_option_count = len(garment.style_option_ids)

    def action_view_style_options(self):
        self.ensure_one()
        return {
            'name': f'{self.name} Style Options',
            'type': 'ir.actions.act_window',
            'res_model': 'tailoring.style.option',
            'view_mode': 'list,form',
            'domain': [('garment_type_ids', 'in', self.id)],
            'context': {
                'default_garment_type_ids': [self.id],
                'default_gender': self.gender,
            },
        }

    duplicate_canonical_id = fields.Many2one('tailoring.garment.type', compute='_compute_duplicate_review', groups='base.group_system,nx_tailoring_management.group_tailoring_manager')
    duplicate_review = fields.Text(compute='_compute_duplicate_review', groups='base.group_system,nx_tailoring_management.group_tailoring_manager')
    duplicate_archive_allowed = fields.Boolean(compute='_compute_duplicate_review', groups='base.group_system,nx_tailoring_management.group_tailoring_manager')

    @api.model
    def _duplicate_name_key(self, name):
        return ' '.join((name or '').casefold().split())

    @api.model
    def _duplicate_pairs(self):
        return {
            'gaggra': ('Ghagra', 'ladies'),
            'plan ladies shirt': ('Plain Ladies Shirt', 'ladies'),
            'wiscoat': ('Waistcoat', 'gents'),
            'shalwar kameez': ('Shalwar Kameez (Gents)', 'gents'),
        }

    def _duplicate_product_conflicts(self, canonical):
        self.ensure_one()
        if self.product_id == canonical.product_id:
            return []
        if not self.product_id or not canonical.product_id:
            return ['Service products differ and one link is missing; manual product review is required.']
        fields_to_compare = [
            'type', 'company_id', 'categ_id', 'uom_id', 'uom_po_id', 'list_price', 'standard_price',
            'taxes_id', 'supplier_taxes_id', 'property_account_income_id', 'property_account_expense_id',
            'sale_ok', 'purchase_ok', 'default_code', 'barcode', 'active', 'currency_id',
            'invoice_policy', 'service_tracking', 'service_type', 'product_template_attribute_value_ids',
        ]
        conflicts = set()
        # Compare company-dependent account/cost settings in every company the
        # reviewing administrator can access. No product is modified or merged.
        for company in self.env.user.company_ids:
            source = self.product_id.with_company(company)
            target = canonical.product_id.with_company(company)
            for name in fields_to_compare:
                if name not in source._fields:
                    continue
                field = source._fields[name]
                if field.type in ('many2one', 'many2many'):
                    equal = set(source[name].ids) == set(target[name].ids)
                else:
                    equal = source[name] == target[name]
                if not equal:
                    conflicts.add('Service product configuration differs: %s (company %s).' % (field.string, company.name))
        return sorted(conflicts)

    def _duplicate_assessment(self):
        """Read-only, conservative audit. No merge, product creation or sudo."""
        self.ensure_one()
        if not (self.env.user.has_group('base.group_system') or self.env.user.has_group('nx_tailoring_management.group_tailoring_manager') or self.env.su):
            raise AccessError('Only Settings administrators can review garment duplicates.')
        blocked, notes = [], []
        pair = self._duplicate_pairs().get(self._duplicate_name_key(self.name))
        canonical = self.browse()
        if not self.product_id:
            notes.append('Missing service product on this garment; no product will be created.')
        if not pair:
            blocked.append('This garment is outside the four suspected duplicate pairs.')
        else:
            preferred, gender = pair
            candidates = self.with_context(active_test=False).search([('gender', '=', gender)]).filtered(
                lambda row: self._duplicate_name_key(row.name) == self._duplicate_name_key(preferred) and row.id != self.id
            )
            if len(candidates) != 1:
                blocked.append('Exactly one preferred-name record is required, including archived records.')
            else:
                canonical = candidates
                if not canonical.active:
                    blocked.append('The preferred garment is archived; it will not be reactivated automatically.')
                if self.gender != gender:
                    blocked.append('Department differs or uses Both; business-purpose review is required.')
                if not canonical.product_id:
                    notes.append('Missing service product on the preferred garment.')
                if self.product_id != canonical.product_id:
                    try:
                        blocked.extend(self._duplicate_product_conflicts(canonical))
                    except AccessError:
                        blocked.append('Service product settings cannot be fully inspected with current permissions.')
                    notes.append('Separate service products retained: duplicate %s; preferred %s. No product or invoice links will change.'
                                 % (self.product_id.id or 'missing', canonical.product_id.id or 'missing'))
                ignored = {'id', 'name', 'gender', 'active', 'product_id', 'create_uid', 'create_date',
                           'write_uid', 'write_date', 'display_name', '__last_update',
                           'measurement_templates_initialized', 'template_measurement_type_ids'}
                for name, field in self._fields.items():
                    if name in ignored or not field.store or field.compute or field.related:
                        continue
                    if name == 'fabric_requirement_ids':
                        if not self.fabric_requirement_ids:
                            continue
                    if name == 'measurement_diagram' and not self.has_custom_diagram and not canonical.has_custom_diagram:
                        continue
                    left, right = self[name], canonical[name]
                    if field.type in ('many2one', 'many2many', 'one2many'):
                        equal = set(left.ids) == set(right.ids)
                    elif field.type in ('char', 'text', 'html'):
                        equal = self._duplicate_name_key(left) == self._duplicate_name_key(right)
                    else:
                        equal = left == right
                    if not equal:
                        blocked.append('Configuration differs: %s. Preserve both records pending review.' % field.string)
        if not self.active:
            blocked.append('This garment is already archived.')
        default_ids = self.env['ir.model.data'].search([
            ('module', '=', 'nx_tailoring_management'), ('model', '=', self._name),
            ('res_id', '=', self.id), ('name', '=like', 'garment_%'),
        ])
        if default_ids:
            blocked.append('This record owns a module default XML ID; canonical mapping needs separate review.')
        # Inspect every stored direct relation, including styles, templates,
        # orders and optional fabric configuration. Inaccessible audits block.
        relations = self.env['ir.model.fields'].search([
            ('relation', '=', self._name), ('ttype', 'in', ['many2one', 'many2many']),
        ])
        for relation in relations:
            try:
                Model = self.env[relation.model].with_context(active_test=False)
                field = Model._fields.get(relation.name)
                if not field or not field.store or field.related:
                    continue
                count = Model.search_count([(relation.name, 'in', self.ids)])
                if count:
                    notes.append('%s.%s: %s accessible reference(s), retained unchanged.' % (relation.model, relation.name, count))
                if canonical and relation.model == 'tailoring.style.option':
                    source_options = Model.search([(relation.name, 'in', self.ids)])
                    target_options = Model.search([(relation.name, 'in', canonical.ids)])
                    if set(source_options.ids) != set(target_options.ids):
                        blocked.append('Style configurations differ; no automatic reassignment is allowed.')
                if count and relation.model not in ('tailoring.order', 'tailoring.order.line',
                                                    'tailoring.measurement.template', 'tailoring.style.option'):
                    blocked.append('Other relational configuration is present: %s.%s; review required.' % (relation.model, relation.name))
            except (AccessError, KeyError):
                blocked.append('Cannot fully inspect %s.%s with current permissions.' % (relation.model, relation.name))
        measurements = self.env['tailoring.measurement.line'].search_count([('order_line_id.garment_type_id', '=', self.id)])
        if measurements:
            notes.append('Historical measurement values: %s; preserved on their existing order lines.' % measurements)
        report = '\n'.join([
            'Preferred record: %s' % (canonical.display_name or 'Not resolved'),
            'Archiving changes only Active. No references, products, prices or values are transferred.',
            *notes, *['BLOCKED: ' + reason for reason in dict.fromkeys(blocked)],
            'Eligible only after administrator confirms the same business purpose.' if not blocked else 'Retain this record pending review.',
        ])
        return {'canonical': canonical, 'blocked': blocked, 'report': report}

    def _compute_duplicate_review(self):
        for garment in self:
            if self._duplicate_name_key(garment.name) not in self._duplicate_pairs():
                garment.duplicate_canonical_id = False
                garment.duplicate_review = 'Outside the suspected duplicate pairs; no cleanup action is available.'
                garment.duplicate_archive_allowed = False
                continue
            result = garment._duplicate_assessment()
            garment.duplicate_canonical_id = result['canonical']
            garment.duplicate_review = result['report']
            garment.duplicate_archive_allowed = not result['blocked']

    def action_review_duplicate_garments(self):
        if not (self.env.user.has_group('base.group_system') or self.env.user.has_group('nx_tailoring_management.group_tailoring_manager') or self.env.su):
            raise AccessError('Only Settings administrators can review garment duplicates.')
        candidates = self.search([]).filtered(lambda row: self._duplicate_name_key(row.name) in self._duplicate_pairs())
        return {'type': 'ir.actions.act_window', 'name': 'Suspected Duplicate Garments — Review Before Archiving',
                'res_model': self._name, 'view_mode': 'list,form', 'domain': [('id', 'in', candidates.ids)],
                'context': {**self.env.context, 'duplicate_review_mode': True, 'active_test': True}, 'target': 'current'}

    def action_archive_selected_safe_duplicates(self):
        """Explicitly confirmed selection only; conflicting and archived rows are skipped."""
        if not (self.env.user.has_group('base.group_system') or self.env.user.has_group('nx_tailoring_management.group_tailoring_manager') or self.env.su):
            raise AccessError('Only Settings administrators can archive garment duplicates.')
        archived, skipped = [], []
        for garment in self.exists():
            label = '%s [ID %s]' % (garment.name, garment.id)
            if not garment.active:
                skipped.append(label + ': already archived; unchanged.')
                continue
            result = garment._duplicate_assessment()
            if result['blocked']:
                skipped.append(label + ': ' + '; '.join(dict.fromkeys(result['blocked'])))
                continue
            garment.write({'active': False})
            archived.append(label)
        message = '\n'.join([
            'Archived %s: %s' % (len(archived), ', '.join(archived) or 'none'),
            'Skipped %s:\n%s' % (len(skipped), '\n'.join(skipped) or 'none'),
            'No order references, measurements, configurations, products or accounting entries were moved or deleted.',
        ])
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'title': 'Garment Duplicate Cleanup Results', 'message': message,
            'type': 'warning' if skipped else 'success', 'sticky': True,
            'next': {'type': 'ir.actions.client', 'tag': 'reload'},
        }}

    def action_archive_confirmed_duplicate(self):
        self.ensure_one()
        result = self._duplicate_assessment()  # Recheck at execution, not just when opening the form.
        if result['blocked']:
            raise UserError(result['report'])
        self.write({'active': False})
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'title': 'Duplicate Archived', 'message': 'Historical references and configuration were retained.',
            'type': 'success', 'next': {'type': 'ir.actions.client', 'tag': 'reload'},
        }}

    # Measurements related to each garment
    measurement_type_ids = fields.Many2many(
        'tailoring.measurement.type',
        'tailoring_garment_measurement_rel',
        'garment_type_id',
        'measurement_type_id',
        string='Required Measurements',
    )

    fabric_requirement_ids = fields.One2many(
        'tailoring.garment.fabric.requirement',
        'garment_type_id',
        string='Fabric Requirements',
    )

    @api.depends('has_configured_guide_image', 'measurement_guide_image', 'guide_image_filename', 'measurement_diagram')
    def _compute_kanban_image_url(self):
        for garment in self:
            if garment.has_configured_guide_image and garment.measurement_guide_image:
                garment.kanban_image_url = f'/web/image?model=tailoring.garment.type&id={garment.id}&field=measurement_guide_image'
            elif garment.has_configured_guide_image and garment.measurement_diagram:
                garment.kanban_image_url = f'/web/image?model=tailoring.garment.type&id={garment.id}&field=measurement_diagram'
            elif garment.guide_image_filename:
                garment.kanban_image_url = f'/nx_tailoring_management/static/src/img/{garment.guide_image_filename}'
            else:
                garment.kanban_image_url = '/web/static/img/placeholder.png'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('gender'):
                vals['gender'] = 'both'
            if vals.get('measurement_guide_image') and not (self.env.su or self.env.user.has_group('nx_tailoring_management.group_tailoring_manager') or self.env.user.has_group('base.group_system')):
                raise AccessError('Only managers and administrators can configure measurement guide images.')
            if vals.get('measurement_guide_image') and 'has_configured_guide_image' not in vals:
                vals['has_configured_guide_image'] = True
            if vals.get('measurement_diagram') and not self.env.context.get('default_diagram_init'):
                vals['has_custom_diagram'] = True
                if 'has_configured_guide_image' not in vals:
                    vals['has_configured_guide_image'] = True
            if 'has_configured_guide_image' in vals and 'has_custom_diagram' not in vals:
                vals['has_custom_diagram'] = vals['has_configured_guide_image']
        garments = super().create(vals_list)
        for garment in garments:
            garment._get_or_create_service_product()
            garment._load_default_measurements()
        return garments

    def write(self, vals):
        if 'measurement_guide_image' in vals and not (self.env.su or self.env.user.has_group('nx_tailoring_management.group_tailoring_manager') or self.env.user.has_group('base.group_system')):
            raise AccessError('Only managers and administrators can configure measurement guide images.')
        if 'measurement_guide_image' in vals:
            if not vals.get('measurement_guide_image') and not any(self.mapped('measurement_diagram')):
                if 'has_configured_guide_image' not in vals:
                    vals['has_configured_guide_image'] = False
            elif vals.get('measurement_guide_image') and 'has_configured_guide_image' not in vals:
                vals['has_configured_guide_image'] = True
        if 'measurement_diagram' in vals:
            if not vals.get('measurement_diagram'):
                vals['has_custom_diagram'] = False
            elif not self.env.context.get('default_diagram_init'):
                vals['has_custom_diagram'] = True
                if 'has_configured_guide_image' not in vals:
                    vals['has_configured_guide_image'] = True
        if 'has_configured_guide_image' in vals and 'has_custom_diagram' not in vals:
            vals['has_custom_diagram'] = vals['has_configured_guide_image']
        elif 'has_custom_diagram' in vals and 'has_configured_guide_image' not in vals:
            vals['has_configured_guide_image'] = vals['has_custom_diagram']
        return super().write(vals)

    @api.constrains('product_id')
    def _check_service_product(self):
        for garment in self:
            if garment.product_id and garment.product_id.type != 'service':
                raise ValidationError('The stitching product must be a Service product.')

    @api.model
    def _ensure_default_garment_types(self, definitions):
        """Load XML defaults, adopting only unambiguous existing master data.

        Include archived records so an intentional archive is never undone.
        Names, products and measurements of adopted records are never written.
        A unique Both record is compatible and retains its existing department.
        Each default adopts a separate record so department-specific defaults do
        not accidentally share style configuration through overlapping aliases.
        """
        garments = self.with_context(active_test=False).search([])
        assigned = {
            record.id: xml_name
            for xml_name, *_rest in definitions
            if (record := self.env.ref(f'nx_tailoring_management.{xml_name}', raise_if_not_found=False))
            and record._name == self._name
        }
        data = []
        for xml_name, name, gender, aliases in definitions:
            xml_id = f'nx_tailoring_management.{xml_name}'
            record = self.env.ref(xml_id, raise_if_not_found=False)
            if record and record._name != self._name:
                raise UserError(f'External ID {xml_id} belongs to another model.')
            if not record:
                names = {' '.join(value.casefold().split()) for value in (name, *aliases)}
                candidates = garments.filtered(
                    lambda garment: ' '.join(garment.name.casefold().split()) in names
                    and garment.gender in (gender, 'both')
                    and garment.id not in assigned
                )
                # Prefer the requested department, then the canonical name.
                # Never merge or rewrite legacy records to resolve a tie.
                if candidates:
                    canonical = ' '.join(name.casefold().split())
                    def rank(garment):
                        return (garment.gender == gender, ' '.join(garment.name.casefold().split()) == canonical)
                    best_rank = max(rank(garment) for garment in candidates)
                    candidates = candidates.filtered(lambda garment: rank(garment) == best_rank)
                if len(candidates) > 1:
                    raise UserError(
                        f'Cannot safely initialize {name}: matching garment records '
                        f'({", ".join(str(record_id) for record_id in candidates.ids)}) '
                        'are ambiguous. Review their names and departments '
                        'in Configuration > Garment Types before upgrading. '
                        'No existing garment will be changed automatically.'
                    )
                record = candidates
                if record:
                    assigned[record.id] = xml_name
                    self.env['ir.model.data']._update_xmlids([{
                        'xml_id': xml_id, 'record': record, 'noupdate': True,
                    }])
            values = {}
            if not record:
                values = {'name': name, 'gender': gender}
                fname = self._default_diagram_filename_for_garment(xml_name, name, gender)
                img = self._read_static_image_base64(fname)
                if img:
                    values['measurement_diagram'] = img
            data.append({
                'xml_id': xml_id,
                'values': values,
                'noupdate': True,
            })
        # update=True also protects adopted records during a fresh installation.
        result = self._load_records(data, update=True)
        self._initialize_default_diagrams()
        return result

    GARMENT_GUIDE_IMAGE_MAP = {
        'garment_shalwar_kameez_gents': 'shalwar_kameez_measurement_guide.png',
        'garment_shalwar_kameez_ladies': 'ladies_shalwar_kameez_measurement_guide.png',
        'garment_coat': 'coat_measurement_guide.png',
        'garment_waistcoat': 'waistcoat_measurement_guide.png',
        'garment_pant': 'pant_measurement_guide.png',
        'garment_shirt': 'shirt_measurement_guide.png',
        'garment_ladies_trouser': 'ladies_trouser_guide.png',
        'garment_plain_ladies_shirt': 'ladies_plain_shirt_measurement_guide.png',
        'garment_ghagra': 'ladies_ghagra_guide.png',
    }

    @api.depends('name', 'gender')
    def _compute_guide_image_filename(self):
        xml_map = {}
        if self.ids:
            model_data = self.env['ir.model.data'].sudo().search([
                ('model', '=', self._name),
                ('res_id', 'in', self.ids),
                ('module', '=', 'nx_tailoring_management'),
            ])
            for md in model_data:
                xml_map[md.res_id] = md.name

        for garment in self:
            if garment.guide_image_filename:
                continue
            xml_name = xml_map.get(garment.id)
            garment.guide_image_filename = self._default_diagram_filename_for_garment(
                xml_name=xml_name, name=garment.name, gender=garment.gender
            )

    @api.model
    def _default_diagram_filename_for_garment(self, xml_name=None, name=None, gender=None):
        if xml_name and xml_name in self.GARMENT_GUIDE_IMAGE_MAP:
            return self.GARMENT_GUIDE_IMAGE_MAP[xml_name]
        clean = (name or '').strip().lower()
        g = (gender or '').strip().lower()
        if not clean and not g:
            return False

        # 1. Ghagra
        if any(k in clean for k in ('ghagra', 'gaggra', 'gaagra', 'lehenga', 'گھاگھرا')):
            return 'ladies_ghagra_guide.png'

        # 2. Plain Ladies Shirt
        if ('plain' in clean and 'shirt' in clean) or (
            ('ladies' in clean or g == 'ladies' or 'لیڈیز' in clean or 'plan' in clean)
            and any(k in clean for k in ('shirt', 'شرٹ'))
            and not any(k in clean for k in ('kameez', 'shalwar', 'قمیض', 'شلوار'))
        ):
            return 'ladies_plain_shirt_measurement_guide.png'

        # 3. Ladies Trouser
        if (
            'ladies trouser' in clean or 'ladies trousers' in clean or 'ladies pant' in clean
            or (('ladies' in clean or g == 'ladies' or 'لیڈیز' in clean)
                and any(k in clean for k in ('trouser', 'pant', 'ٹراؤزر')))
        ):
            return 'ladies_trouser_guide.png'

        # 4. Pant / Gents Trouser
        if any(k in clean for k in ('trouser', 'pant', 'پتلون')) and not any(k in clean for k in ('waistcoat', 'wiscoat')):
            return 'pant_measurement_guide.png'

        # 5. Waistcoat (evaluated before Coat)
        if any(k in clean for k in ('waistcoat', 'wiscoat', 'waist coat', 'ویسٹ کوٹ')) and not any(k in clean for k in ('pant', 'trouser')):
            return 'waistcoat_measurement_guide.png'

        # 6. Coat / Blazer (exclude waistcoat)
        if any(k in clean for k in ('coat', 'blazer', 'sherwani', 'کوٹ')) and not any(k in clean for k in ('waistcoat', 'wiscoat', 'pant', 'trouser')):
            return 'coat_measurement_guide.png'

        # 7. Shirt (exclude kameez and plain ladies shirt)
        if any(k in clean for k in ('shirt', 'شرٹ')) and not any(k in clean for k in ('kameez', 'shalwar', 'قمیض', 'شلوار')):
            return 'shirt_measurement_guide.png'

        # 8. Shalwar Kameez (Ladies)
        if (g == 'ladies' or 'ladies' in clean or 'لیڈیز' in clean) and any(k in clean for k in ('shalwar', 'kameez', 'qameez', 'kurta', 'شلوار', 'قمیض')):
            return 'ladies_shalwar_kameez_measurement_guide.png'

        # 9. Shalwar Kameez (Gents)
        if any(k in clean for k in ('shalwar', 'kameez', 'qameez', 'kurta', 'شلوار', 'قمیض')):
            return 'shalwar_kameez_measurement_guide.png'

        return False

    @api.model
    def _read_static_image_base64(self, filename):
        if not filename:
            return False
        import base64
        from odoo.tools.misc import file_open
        try:
            with file_open(f'nx_tailoring_management/static/src/img/{filename}', 'rb') as f:
                return base64.b64encode(f.read())
        except Exception:
            return False

    @api.model
    def _initialize_default_diagrams(self):
        """Populate measurement_diagram for standard/configured garments missing an image."""
        garments = self.with_context(active_test=False).search([])
        for garment in garments:
            fname = garment.guide_image_filename or self._default_diagram_filename_for_garment(name=garment.name, gender=garment.gender)
            if fname and not garment.measurement_diagram:
                img = self._read_static_image_base64(fname)
                if img:
                    garment.with_context(default_diagram_init=True).write({
                        'measurement_diagram': img,
                        'has_custom_diagram': False,
                    })

    @api.model
    def _sync_diagram_custom_flags(self):
        """Distinguish user-uploaded custom diagrams from standard built-in diagrams."""
        for garment in self.with_context(active_test=False).search([]):
            vals = {}
            if not garment.guide_image_filename:
                fname = self._default_diagram_filename_for_garment(name=garment.name, gender=garment.gender)
                if fname:
                    vals['guide_image_filename'] = fname

            if not garment.measurement_diagram:
                if garment.has_custom_diagram:
                    vals['has_custom_diagram'] = False
            else:
                fname = garment.guide_image_filename or vals.get('guide_image_filename') or self._default_diagram_filename_for_garment(name=garment.name, gender=garment.gender)
                if not fname:
                    if not garment.has_custom_diagram:
                        vals['has_custom_diagram'] = True
                else:
                    default_b64 = self._read_static_image_base64(fname)
                    is_custom = bool(default_b64 and garment.measurement_diagram != default_b64)
                    if garment.has_custom_diagram != is_custom:
                        vals['has_custom_diagram'] = is_custom

            if not garment.measurement_guide_image and garment.has_configured_guide_image:
                vals['has_configured_guide_image'] = False
            elif not garment.measurement_guide_image and not garment.has_configured_guide_image:
                # Ensure stored False in database rather than NULL
                if garment.has_configured_guide_image is not False:
                    vals['has_configured_guide_image'] = False

            if vals:
                garment.with_context(default_diagram_init=True).write(vals)

    def _get_or_create_service_product(self):
        self.ensure_one()
        if self.product_id:
            return self.product_id

        Product = self.env['product.product'].with_context(active_test=False)
        clean_name = (self.name or '').strip()
        product = Product.search([
            ('name', '=ilike', escape_psql(f'{clean_name} Stitching')),
            ('type', '=', 'service'),
            ('company_id', 'in', [False, self.env.company.id]),
        ], limit=1)
        if not product:
            product = Product.search([
                ('name', '=ilike', escape_psql(clean_name)),
                ('type', '=', 'service'),
                ('company_id', 'in', [False, self.env.company.id]),
            ], limit=1)
        if not product:
            # Garment users may lack product-create rights. Elevate only this
            # generated service creation, never a write to an existing product.
            creator = Product if Product.has_access('create') else Product.sudo()
            product = creator.create({
                'name': f'{clean_name} Stitching',
                'type': 'service',
                'list_price': 0.0,
            })
        writer = self if self.has_access('write') else self.sudo()
        writer.write({'product_id': product.id})
        return product

    # The manual button can fill missing configuration, but never replaces it.
    def action_load_default_measurements(self):
        for garment in self:
            garment._load_default_measurements(fail_if_unknown=True)
            if not garment.measurement_diagram:
                fname = self._default_diagram_filename_for_garment(name=garment.name, gender=garment.gender)
                img = self._read_static_image_base64(fname)
                if img:
                    garment.write({'measurement_diagram': img})

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Measurements Loaded',
                'message': f'Default measurements and diagram successfully assigned to {", ".join(self.mapped("name"))}.',
                'type': 'success',
                'sticky': False,
            }
        }
