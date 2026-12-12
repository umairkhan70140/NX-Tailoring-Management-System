import re

from markupsafe import Markup, escape

from odoo import _, api, fields, models, Command
from odoo.exceptions import AccessError, ValidationError, UserError
from .tailoring_order import _ORDER_DELETION_TOKEN, _ORDER_RESET_TOKEN
from odoo.tools.float_utils import float_compare, float_round
from .fabric_summary import summarize_fabric


_CUTTING_HISTORY_TOKEN = object()


class TailoringFabricType(models.Model):
    _name = 'tailoring.fabric.type'
    _description = 'Tailoring Fabric Type'
    _order = 'sequence, name'

    name = fields.Char(string='Fabric Type', required=True, translate=True)
    common_usage = fields.Char(string='Common Usage')
    description = fields.Text(string='Description')
    sequence = fields.Integer(string='Sequence', default=10)
    active = fields.Boolean(string='Active', default=True)

    _name_uniq = models.Constraint('UNIQUE(name)', 'Fabric Type name must be unique.')

    @api.model
    def _seed_default_fabric_types(self):
        defaults = [
            ('Cotton', 'Everyday clothing'),
            ('Latha', 'Traditional Shalwar Kameez'),
            ('Wash & Wear', 'Gents suits'),
            ('Boski', 'Premium traditional clothing'),
            ('Silk', 'Formal clothing'),
            ('Lawn', 'Ladies summer clothing'),
            ('Cambric', 'Ladies shirts and suits'),
            ('Khaddar', 'Winter clothing'),
            ('Karandi', 'Winter suits'),
            ('Linen', 'Casual and seasonal clothing'),
            ('Wool', 'Coats and winter garments'),
            ('Suiting', 'Coats, Pants, Waistcoats'),
            ('Velvet', 'Formal dresses'),
            ('Jamawar', 'Traditional formal wear'),
            ('Chiffon', 'Dupattas and formal clothing'),
            ('Organza', 'Ladies formal dresses'),
            ('Net', 'Dupattas and decorative fabrics'),
            ('Georgette', 'Ladies garments'),
            ('Denim', 'Pants and casual wear'),
            ('Lining Fabric', 'Inner garment lining'),
        ]
        seq = 10
        for name, usage in defaults:
            existing = self._equivalent({'name': name})
            if not existing:
                self.create({
                    'name': name,
                    'common_usage': usage,
                    'sequence': seq,
                    'active': True,
                })
            seq += 10


class TailoringFabricColor(models.Model):
    _name = 'tailoring.fabric.color'
    _description = 'Tailoring Fabric Color'
    _order = 'sequence, name'

    name = fields.Char(string='Color Name', required=True, translate=True)
    color_code = fields.Char(string='HEX Color Code', help='e.g. #FFFFFF for White')
    sequence = fields.Integer(string='Sequence', default=10)
    active = fields.Boolean(string='Active', default=True)

    _name_uniq = models.Constraint('UNIQUE(name)', 'Color Name must be unique.')

    @api.model
    def get_or_create_palette_color(self, name, color_code):
        """Reuse configured shades; never overwrite a name with a different shade."""
        self.check_access('create')
        name = (name or '').strip()
        color_code = (color_code or '').strip().upper()
        if not name or not re.fullmatch(r'#[0-9A-F]{6}', color_code):
            raise ValidationError('Enter a color name and a valid six-digit HEX code.')
        # Serialize palette submissions for this shade, including double submits
        # from separate tabs. The existing unique-name constraint remains intact.
        for key in sorted(['nx.fabric.color.hex:' + color_code,
                           'nx.fabric.color.name:' + name.casefold()]):
            self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', [key])
        escaped_name = name.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        color = self.with_context(active_test=False).search([('name', '=ilike', escaped_name)], limit=1)
        if color and (color.color_code or '').upper() != color_code:
            raise ValidationError('This color name already has a different shade. Use a distinct name.')
        if not color:
            color = self.with_context(active_test=False).search([('color_code', '=ilike', color_code)], limit=1)
        if color and not color.active:
            raise ValidationError('This color is archived. Ask an administrator to reactivate it.')
        if not color:
            color = self.create({'name': name, 'color_code': color_code})
        return color.read(['display_name', 'color_code', 'active'])[0]

    @api.model
    def _seed_default_fabric_colors(self):
        defaults = [
            ('White', '#FFFFFF'),
            ('Cream', '#FFF5DB'),
            ('Beige', '#E8D3B5'),
            ('Grey', '#9C9C9C'),
            ('Black', '#1A1A1A'),
            ('Navy Blue', '#192742'),
            ('Royal Blue', '#2C7BF6'),
            ('Teal', '#198782'),
            ('Green', '#287A3E'),
            ('Maroon', '#7A1827'),
            ('Pink', '#EA6C9C'),
            ('Brown', '#784E2D'),
            ('Off White', '#FAF9F6'),
            ('Sky Blue', '#87CEEB'),
            ('Charcoal', '#36454F'),
            ('Red', '#FF0000'),
            ('Bottle Green', '#006A4E'),
            ('Olive Green', '#808000'),
            ('Mustard', '#FFDB58'),
            ('Peach', '#FFDAB9'),
            ('Purple', '#800080'),
            ('Gold', '#FFD700'),
            ('Silver', '#C0C0C0'),
        ]
        seq = 10
        for name, hex_code in defaults:
            existing = self.search([('name', '=', name)], limit=1)
            if not existing:
                self.create({
                    'name': name,
                    'color_code': hex_code,
                    'sequence': seq,
                    'active': True,
                })
            else:
                existing.write({'sequence': seq, 'color_code': hex_code})
            seq += 10


class TailoringFabricPattern(models.Model):
    _name = 'tailoring.fabric.pattern'
    _description = 'Tailoring Fabric Pattern'
    _order = 'sequence, name'

    name = fields.Char(string='Pattern Name', required=True, translate=True)
    description = fields.Text(string='Description')
    sequence = fields.Integer(string='Sequence', default=10)
    active = fields.Boolean(string='Active', default=True)

    _name_uniq = models.Constraint('UNIQUE(name)', 'Pattern Name must be unique.')

    @api.model
    def _seed_default_fabric_patterns(self):
        defaults = [
            'Plain', 'Printed', 'Striped', 'Checked', 'Embroidered',
            'Jacquard', 'Textured', 'Floral', 'Self-Design', 'Other'
        ]
        seq = 10
        for name in defaults:
            existing = self.search([('name', '=', name)], limit=1)
            if not existing:
                self.create({
                    'name': name,
                    'sequence': seq,
                    'active': True,
                })
            seq += 10


class TailoringFabricLengthPreset(models.Model):
    _name = 'tailoring.fabric.length.preset'
    _description = 'Tailoring Fabric Length Preset'
    _order = 'length asc'

    length = fields.Float(string='Length', digits=(16, 2), required=True)
    unit = fields.Selection([
        ('meter', 'Meter'),
        ('yard', 'Yard'),
    ], string='Unit', default='meter', required=True)
    name = fields.Char(string='Preset Name', compute='_compute_name', store=True)
    sequence = fields.Integer(string='Sequence', default=10)
    active = fields.Boolean(string='Active', default=True)

    @api.depends('length', 'unit')
    def _compute_name(self):
        unit_labels = {'meter': 'Meters', 'yard': 'Yards'}
        for preset in self:
            u_str = unit_labels.get(preset.unit, preset.unit or '')
            preset.name = f"{preset.length:g} {u_str}"

    @api.constrains('length')
    def _check_length(self):
        for preset in self:
            if preset.length <= 0:
                raise ValidationError('Preset length must be greater than zero.')

    @api.model
    def _seed_default_length_presets(self):
        defaults = [1.0, 1.25, 1.5, 2.0, 2.25, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0, 7.0]
        seq = 10
        for l_val in defaults:
            existing = self.search([('length', '=', l_val), ('unit', '=', 'meter')], limit=1)
            if not existing:
                self.create({
                    'length': l_val,
                    'unit': 'meter',
                    'sequence': seq,
                    'active': True,
                })
            seq += 10


class TailoringFabricWidthPreset(models.Model):
    _name = 'tailoring.fabric.width.preset'
    _description = 'Tailoring Fabric Width Preset'
    _order = 'width asc'

    width = fields.Float(string='Width', digits=(16, 2), required=True)
    unit = fields.Selection([
        ('inch', 'Inches'),
        ('cm', 'Centimeters'),
    ], string='Unit', default='inch', required=True)
    name = fields.Char(string='Preset Name', compute='_compute_name', store=True)
    sequence = fields.Integer(string='Sequence', default=10)
    active = fields.Boolean(string='Active', default=True)

    @api.depends('width', 'unit')
    def _compute_name(self):
        unit_labels = {'inch': 'inches', 'cm': 'cm'}
        for preset in self:
            u_str = unit_labels.get(preset.unit, preset.unit or '')
            preset.name = f"{preset.width:g} {u_str}"

    @api.constrains('width')
    def _check_width(self):
        for preset in self:
            if preset.width <= 0:
                raise ValidationError('Preset width must be greater than zero.')

    @api.model
    def _seed_default_width_presets(self):
        defaults = [36.0, 40.0, 44.0, 54.0, 56.0, 58.0, 60.0]
        seq = 10
        for w_val in defaults:
            existing = self.search([('width', '=', w_val), ('unit', '=', 'inch')], limit=1)
            if not existing:
                self.create({
                    'width': w_val,
                    'unit': 'inch',
                    'sequence': seq,
                    'active': True,
                })
            seq += 10


class TailoringGarmentFabricRequirement(models.Model):
    _name = 'tailoring.garment.fabric.requirement'
    _description = 'Garment Fabric Requirement Profile'
    _rec_name = 'component_name'
    _order = 'garment_type_id, sequence, id'

    garment_type_id = fields.Many2one(
        'tailoring.garment.type',
        string='Garment Type',
        required=True,
        ondelete='cascade',
    )
    gender = fields.Selection(
        related='garment_type_id.gender',
        string='Department / Gender',
        readonly=True,
    )
    component_name = fields.Char(
        string='Fabric Reference',
        required=True,
        help='e.g. Main Fabric, Shirt Fabric, Trouser / Shalwar Fabric, Dupatta Fabric, Outer Fabric, Lining Fabric',
    )
    suggested_length = fields.Float(
        string='Suggested Length',
        digits=(16, 2),
        required=True,
        default=4.0,
    )
    length_unit = fields.Selection([
        ('meter', 'Meter'),
        ('yard', 'Yard'),
    ], string='Length Unit', default='meter', required=True)
    calculation_basis = fields.Selection([
        ('per_garment', 'Per Garment'),
        ('per_line', 'Total for Garment Order Line'),
    ], string='Calculation Basis', default='per_garment', required=True,
       help='Whether suggested fabric length multiplies with garment line quantity.')
    width_preset_id = fields.Many2one(
        'tailoring.fabric.width.preset',
        string='Width Preset',
        help='Nominal or typical width preset for this requirement.',
    )
    min_width = fields.Float(
        string='Minimum Width',
        digits=(16, 2),
        default=36.0,
        help='Acceptable width or minimum fabric width in inches.',
    )
    max_width = fields.Float(
        string='Maximum Width',
        digits=(16, 2),
        default=60.0,
        help='Maximum acceptable fabric width in inches.',
    )
    width_unit = fields.Selection([
        ('inch', 'Inches'),
        ('cm', 'Centimeters'),
    ], string='Width Unit', default='inch', required=True)
    compatible_fabric_type_ids = fields.Many2many(
        'tailoring.fabric.type',
        string='Compatible Fabric Types',
        help='Fabric types commonly used for this component (e.g. Cotton, Wash & Wear, Silk, Suiting).',
    )
    size_category = fields.Selection([
        ('all', 'All Sizes / Regular'),
        ('small', 'Small / Medium'),
        ('large', 'Large / Plus Size'),
    ], string='Size Category', default='all')
    notes = fields.Text(
        string='Tailoring Notes',
        help='Notes on shrinkage, pattern matching, sleeve types, or extra fabric needed.',
    )
    sequence = fields.Integer(string='Sequence', default=10)
    active = fields.Boolean(string='Active', default=True)

    def _suggested_length_for_line(self, line):
        self.ensure_one()
        quantity = line.quantity if line.quantity > 0 else 1.0
        return self.suggested_length * quantity if self.calculation_basis == 'per_garment' else self.suggested_length

    @api.constrains('suggested_length', 'min_width', 'max_width')
    def _check_quantities(self):
        for req in self:
            if req.suggested_length <= 0:
                raise ValidationError('Suggested fabric length must be greater than zero.')
            if req.min_width < 0 or req.max_width < 0:
                raise ValidationError('Fabric width limits cannot be negative.')
            if req.min_width and req.max_width and req.min_width > req.max_width:
                raise ValidationError('Minimum fabric width cannot exceed maximum fabric width.')

    @api.model
    def _seed_default_requirements(self):
        """Seed one garment-level quantity; retain legacy profiles unchanged.

        Profile fields remain for historical quantity references, not selectable
        components. Upgrading must not delete or rewrite existing configuration.
        """
        defaults = [
            ('Shalwar Kameez (Gents)', 'gents', 4.0, 54.0, 58.0),
            ('Shalwar Kameez (Ladies)', 'ladies', 7.5, 40.0, 56.0),
            ('Waistcoat', 'gents', 3.0, 54.0, 60.0),
            ('Coat', 'gents', 4.5, 56.0, 60.0),
            ('Pant', 'gents', 1.5, 56.0, 60.0),
            ('Shirt', 'gents', 2.0, 36.0, 56.0),
            ('Ladies Trouser', 'ladies', 2.0, 44.0, 58.0),
            ('Plain Ladies Shirt', 'ladies', 2.5, 40.0, 56.0),
            ('Ghagra', 'ladies', 8.0, 44.0, 56.0),
        ]
        width = self.env['tailoring.fabric.width.preset'].search([
            ('width', '=', 56.0), ('unit', '=', 'inch')], limit=1)
        for name, gender, length, minimum, maximum in defaults:
            names = [name, 'Shalwar Kameez'] if name == 'Shalwar Kameez (Gents)' else [name]
            garments = self.env['tailoring.garment.type'].search([
                ('name', 'in', names), ('gender', 'in', (gender, 'both'))])
            for garment in garments:
                if self.with_context(active_test=False).search_count([
                        ('garment_type_id', '=', garment.id)]):
                    continue
                self.create({
                    'garment_type_id': garment.id, 'component_name': 'Fabric',
                    'suggested_length': length, 'length_unit': 'meter',
                    'width_preset_id': width.id, 'width_unit': 'inch',
                    'min_width': minimum, 'max_width': maximum,
                })


class TailoringFabricCuttingHistory(models.Model):
    _name = 'tailoring.fabric.cutting.history'
    _description = 'Fabric Cutting History Log'
    _order = 'id desc'

    fabric_line_id = fields.Many2one(
        'tailoring.order.line.fabric',
        string='Fabric Record',
        required=True,
        ondelete='cascade',
        index=True,
    )
    order_line_id = fields.Many2one(
        'tailoring.order.line',
        related='fabric_line_id.order_line_id',
        string='Garment Order Line',
        store=True,
        readonly=True,
    )
    order_id = fields.Many2one(
        'tailoring.order',
        related='fabric_line_id.order_id',
        string='Tailoring Order',
        store=True,
        readonly=True,
    )
    cutter_id = fields.Many2one(
        'tailoring.cutter',
        string='Responsible Cutter',
        required=True,
        ondelete='restrict',
    )
    cutting_date = fields.Datetime(
        string='Cutting Date',
        default=fields.Datetime.now,
        required=True,
    )
    cutting_status = fields.Selection([
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
    ], string='Cutting Status', default='completed', required=True)

    confirmed_by_id = fields.Many2one(
        'res.users',
        string='Confirmed By',
        default=lambda self: self.env.user,
        readonly=True,
    )
    notes = fields.Text(
        string='Cutting Notes / Instructions',
        required=False,
        help='Optional cutting notes and instructions recorded during cutting confirmation.',
    )


    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('_cutting_history_token') is not _CUTTING_HISTORY_TOKEN:
            raise AccessError(_('Cutting history can only be recorded by Confirm or Reopen Cutting.'))
        self.check_access('create')
        prepared = []
        for values in vals_list:
            fabric = self.env['tailoring.order.line.fabric'].browse(values.get('fabric_line_id')).exists()
            fabric.check_access('write')
            if not fabric or fabric.order_id.company_id not in self.env.companies:
                raise AccessError(_('Cutting history must belong to an accessible garment in an active company.'))
            prepared.append(dict(values, cutter_id=fabric.cutter_id.id,
                                 cutting_status=fabric.cutting_status,
                                 confirmed_by_id=self.env.uid, cutting_date=fields.Datetime.now()))
        return super().create(prepared)

    def write(self, vals):
        raise AccessError(_('Cutting history is append-only. Confirm or reopen cutting to record a new entry.'))

    def unlink(self):
        if self.env.context.get('_order_deletion_token') is not _ORDER_DELETION_TOKEN:
            raise AccessError(_('Cutting history is append-only and cannot be deleted directly.'))
        self.order_id._check_order_deletion_access()
        return super().unlink()


class TailoringOrderLineFabric(models.Model):
    _name = 'tailoring.order.line.fabric'
    _description = 'Garment Fabric Component'
    _order = 'order_line_id, sequence, id'

    sequence = fields.Integer(string='Sequence', default=10)
    row_number = fields.Integer(string='#', compute='_compute_row_number')

    @api.depends('order_id.registered_fabric_ids')
    def _compute_row_number(self):
        for order in self.mapped('order_id'):
            for idx, fabric in enumerate(order.registered_fabric_ids, start=1):
                fabric.row_number = idx
        for rec in self.filtered(lambda r: not r.row_number):
            rec.row_number = 1

    # Relationship to order line and order
    order_line_id = fields.Many2one(
        'tailoring.order.line',
        string='Garment Order Line',
        required=True,
        ondelete='cascade',
        index=True,
    )
    order_id = fields.Many2one(
        'tailoring.order',
        string='Tailoring Order',
        related='order_line_id.order_id',
        store=True,
        readonly=True,
        index=True,
        ondelete='cascade',
    )
    garment_type_id = fields.Many2one(
        'tailoring.garment.type',
        string='Garment Type',
        related='order_line_id.garment_type_id',
        store=True,
        readonly=True,
    )

    name = fields.Char(
        string='Fabric Reference',
        required=True,
        default='Fabric',
        help='Internal fabric reference retained for historical records.',
    )
    @api.depends('name', 'suggested_length', 'length_unit')
    def _compute_display_name(self):
        for rec in self:
            if rec.suggested_length:
                rec.display_name = f"{rec.name} ({rec.suggested_length:g} {rec.length_unit or 'm'})"
            else:
                rec.display_name = rec.name or 'Fabric'

    fabric_source = fields.Selection([
        ('customer', 'Customer Provided'),
        ('store', 'Store Stock'),
        ('purchased', 'Purchased'),
        ('shop', 'Store Stock'),
        ('custom', 'Custom'),
    ], string='Fabric Source', default='customer', required=True)
    custom_source_name = fields.Char(string='Custom Source Name')

    @api.constrains('fabric_source', 'custom_source_name')
    def _check_custom_source_name(self):
        for rec in self:
            if rec.fabric_source == 'custom' and not (rec.custom_source_name or '').strip():
                raise ValidationError('Enter a Custom Source Name for custom fabric sources.')

    product_id = fields.Many2one(
        'product.product',
        string='Catalog Fabric Product',
    )
    fabric_name = fields.Char(
        string='Fabric Name',
    )

    @api.onchange('product_id')
    def _onchange_product_id(self):
        for rec in self:
            if rec.product_id:
                rec.fabric_name = rec.product_id.name
                if not rec._origin.id and not rec.photo and rec.product_id.image_1920:
                    rec.photo = rec.product_id.image_1920
                if not rec.fabric_type_id:
                    p_name = rec.product_id.name.lower()
                    matched = self.env['tailoring.fabric.type'].search([
                        ('active', '=', True)
                    ]).filtered(lambda t: t.name.lower() in p_name)
                    if matched:
                        rec.fabric_type_id = matched[0]

    pos_reference = fields.Char(
        string='POS Receipt / Sale Reference',
        help='Reference identifier for matching POS sale, ensuring physical receipt is tracked without double stock deductions.',
    )

    fabric_type_id = fields.Many2one(
        'tailoring.fabric.type',
        string='Fabric Type',
    )
    color_id = fields.Many2one(
        'tailoring.fabric.color',
        string='Fabric Color',
    )
    color_hex = fields.Char(
        string='Color Preview',
        related='color_id.color_code',
        readonly=True,
    )
    color_display = fields.Html(string='Color', compute='_compute_color_display', sanitize=True)

    @api.depends('color_id.name', 'color_hex', 'custom_color')
    def _compute_color_display(self):
        for rec in self:
            label = rec.color_id.name or rec.custom_color or '—'
            color = rec.color_hex or ''
            swatch = Markup('')
            if re.fullmatch(r'#[0-9a-fA-F]{6}', color):
                swatch = Markup(
                    '<span class="nx-fabric-swatch" style="background-color: %s" aria-hidden="true"></span>'
                ) % color
            rec.color_display = Markup('<span class="nx-fabric-color">%s%s</span>') % (swatch, escape(label))
    custom_color = fields.Char(
        string='Custom Color Description',
    )
    pattern_id = fields.Many2one(
        'tailoring.fabric.pattern',
        string='Fabric Pattern',
    )
    custom_pattern = fields.Char(
        string='Custom Pattern / Details',
    )

    # Lengths and presets
    length_preset_id = fields.Many2one(
        'tailoring.fabric.length.preset',
        string='Length Preset',
        help='Select a standard length preset or enter custom received length below.',
    )
    suggested_length = fields.Float(
        string='Recommended Length',
        digits=(16, 2),
        default=0.0,
        help='Configured or suggested fabric requirement.',
    )
    length_received = fields.Float(
        string='Actual Received Length',
        digits=(16, 2),
        default=0.0,
    )
    length_unit = fields.Selection([
        ('meter', 'm'),
        ('yard', 'yd'),
    ], string='Length Unit', default='meter', required=True)

    # Widths and presets
    width_preset_id = fields.Many2one(
        'tailoring.fabric.width.preset',
        string='Width Preset',
    )
    width = fields.Float(
        string='Fabric Width',
        digits=(16, 2),
        default=56.0,
    )
    width_unit = fields.Selection([
        ('inch', 'inches'),
        ('cm', 'cm'),
    ], string='Width Unit', default='inch', required=True)

    # Physical status and quality condition
    status = fields.Selection([
        ('pending', 'Pending Receipt'),
        ('received', 'Received'),
        ('inspecting', 'Under Inspection'),
        ('ready', 'Ready for Cutting'),
        ('cutting', 'Cutting Started'),
        ('used', 'Used'),
        ('returned', 'Returned to Customer'),
    ], string='Fabric Status', default='pending', required=True)

    condition = fields.Selection([
        ('good', 'Good / Flawless'),
        ('minor_defects', 'Minor Defects / Needs Care'),
        ('stained', 'Stained / Pre-Washed'),
        ('damaged', 'Damaged / Customer Informed'),
        ('shrinkage_needed', 'Needs Pre-Shrinking / Tarap'),
    ], string='Fabric Condition', default='good', required=True)

    # Cutting readiness and tailor confirmation
    cutting_suitability = fields.Selection([
        ('not_reviewed', 'Tailor Confirmation Required'),
        ('sufficient', 'Sufficient'),
        ('short', 'Short Fabric'),
        ('needs_review', 'Needs Review'),
    ], string='Cutting Suitability', compute='_compute_suitability', store=True, readonly=False)

    shortage_warning = fields.Char(
        string='Shortage Warning',
        compute='_compute_suitability',
        store=True,
    )
    length_difference = fields.Float(
        string='Length Difference',
        digits=(16, 2),
        compute='_compute_suitability',
        store=True,
        help='Difference between received and suggested length (Received - Suggested).',
    )

    cutting_confirmed = fields.Boolean(
        string='Cutting Confirmed',
        default=False,
        help='Cutter has physically reviewed fabric, pattern, and approved cutting.',
    )
    cutting_confirmed_by = fields.Many2one(
        'res.users',
        string='Confirmed By',
        readonly=True,
    )
    cutting_confirmed_date = fields.Datetime(
        string='Confirmation Date',
        readonly=True,
    )

    # Workshop Cutter Assignment & Cutting Workflow
    cutter_id = fields.Many2one(
        'tailoring.cutter',
        string='Assigned Cutter',
        ondelete='restrict',
        index=True,
    )
    cutter_phone = fields.Char(
        related='cutter_id.phone',
        string='Cutter Phone',
        readonly=True,
    )
    tailor_id = fields.Many2one(
        'tailoring.tailor',
        string='Assigned Tailor',
        ondelete='restrict',
        index=True,
    )
    cutting_status = fields.Selection([
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
    ], string='Cutting Status', default='pending', required=True, copy=False)
    cutting_date = fields.Datetime(
        string='Cutting Date',
        copy=False,
    )
    cutting_notes = fields.Text(
        string='Cutting Notes',
        required=False,
        help='Optional pattern notes, adjustments, or cutter instructions.',
    )
    cutting_history_ids = fields.One2many(
        'tailoring.fabric.cutting.history',
        'fabric_line_id',
        string='Cutting History',
        readonly=True,
    )

    # Leftover fabric management
    length_used = fields.Float(
        string='Fabric Used',
        digits=(16, 2),
        default=0.0,
        help='Length of fabric actually cut and consumed for the garment.',
    )
    length_remaining = fields.Float(
        string='Remaining / Leftover Fabric',
        digits=(16, 2),
        compute='_compute_leftover',
        store=True,
        help='Leftover unstitched fabric (Received - Used).',
    )
    leftover_returned = fields.Boolean(
        string='Leftover Returned to Customer',
        default=False,
    )
    returned_length = fields.Float(
        string='Returned Length',
        digits=(16, 2),
        default=0.0,
        help='Length of leftover fabric actually handed back to customer.',
    )
    return_date = fields.Date(
        string='Leftover Return Date',
    )
    return_notes = fields.Text(
        string='Leftover Return Notes',
    )

    # Fabric Photograph
    photo = fields.Image(
        string='Fabric Photograph',
        max_width=1920,
        max_height=1920,
    )

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        is_registration = bool(self.env.context.get('fabric_registration') or self.env.context.get('default_order_line_id'))
        if 'cutter_id' in fields_list and not res.get('cutter_id') and is_registration:
            cutter = self.env['tailoring.cutter'].search([('active', '=', True)], limit=1)
            if cutter:
                res['cutter_id'] = cutter.id
        order_line_id = res.get('order_line_id') or self.env.context.get('default_order_line_id')
        if 'tailor_id' in fields_list and not res.get('tailor_id'):
            if order_line_id:
                line = self.env['tailoring.order.line'].browse(order_line_id)
                if line.exists() and line.tailor_id and line.tailor_id.active:
                    res['tailor_id'] = line.tailor_id.id
            if not res.get('tailor_id') and is_registration:
                tailor = self.env['tailoring.tailor'].search([('active', '=', True)], limit=1)
                if tailor:
                    res['tailor_id'] = tailor.id
        if order_line_id:
            defaults = self._garment_fabric_defaults(self.env['tailoring.order.line'].browse(order_line_id))
            for field, value in defaults.items():
                if field in fields_list and not res.get(field):
                    res[field] = value
        return res

    @api.model_create_multi
    def create(self, vals_list):
        self.check_access('create')
        for vals in vals_list:
            if 'tailor_id' not in vals:
                if vals.get('order_line_id'):
                    line = self.env['tailoring.order.line'].browse(vals['order_line_id'])
                    if line.exists() and line.tailor_id and line.tailor_id.active:
                        vals['tailor_id'] = line.tailor_id.id
                if not vals.get('tailor_id') and (self.env.context.get('fabric_registration') or vals.get('registration_origin') == 'popup'):
                    tailor = self.env['tailoring.tailor'].search([('active', '=', True)], limit=1)
                    if tailor:
                        vals['tailor_id'] = tailor.id
            if 'cutter_id' not in vals and (self.env.context.get('fabric_registration') or vals.get('registration_origin') == 'popup'):
                cutter = self.env['tailoring.cutter'].search([('active', '=', True)], limit=1)
                if cutter:
                    vals['cutter_id'] = cutter.id
            vals.setdefault('registration_origin', 'popup' if self.env.context.get('fabric_registration') else 'generated')
            if (vals.get('registration_origin') == 'popup'
                    and vals.get('status', 'pending') == 'pending'):
                vals['status'] = 'received' if vals.get('length_received', 0) > 0 else 'pending'
            expected_order = self.env.context.get('fabric_order_id')
            if expected_order and vals.get('order_line_id'):
                line = self.env['tailoring.order.line'].browse(vals['order_line_id'])
                line.check_access('read')
                if line.order_id.id != expected_order:
                    raise ValidationError('Choose a garment line from the current tailoring order.')
            if not vals.get('order_id') and vals.get('order_line_id'):
                line = self.env['tailoring.order.line'].browse(vals['order_line_id'])
                if line.exists() and line.order_id:
                    vals['order_id'] = line.order_id.id
            elif not vals.get('order_line_id') and vals.get('order_id'):
                order = self.env['tailoring.order'].browse(vals['order_id'])
                if order.exists() and len(order.order_line_ids) == 1:
                    vals['order_line_id'] = order.order_line_ids[0].id
                else:
                    raise ValidationError('Select a garment order line for this fabric.')
            if vals.get('order_line_id'):
                line = self.env['tailoring.order.line'].browse(vals['order_line_id'])
                for field, value in self._garment_fabric_defaults(line, vals.get('name')).items():
                    vals.setdefault(field, value)
            vals.setdefault('name', 'Fabric')
        # A generated requirement is a blank component slot, not another receipt.
        # Register the actual material in that slot without deleting any records.
        results, pending = [], []
        for vals in vals_list:
            placeholder = self.browse()
            if vals.get('registration_origin') == 'popup' and vals.get('order_line_id'):
                line = self.env['tailoring.order.line'].browse(vals['order_line_id'])
                line.order_id._check_delivered_edit()
                placeholder = self.search([
                    ('order_line_id', '=', line.id), ('name', '=', vals['name']),
                    ('registration_origin', '=', 'generated'), ('status', '=', 'pending'),
                ]).filtered(lambda fabric: fabric._is_unused_requirement_placeholder())[:1]
            if placeholder:
                placeholder.write(vals)
                results.append(placeholder)
            else:
                results.append(len(pending))
                pending.append(vals)
        created = super().create(pending) if pending else self.browse()
        records = self.browse([item.id if isinstance(item, models.BaseModel) else created[item].id for item in results])
        for rec in records:
            if rec.tailor_id and rec.order_line_id and not rec.order_line_id.tailor_id:
                rec.order_line_id.tailor_id = rec.tailor_id
        return records

    def write(self, vals):
        # Use the same parent-first locks as Start Stitching so a concurrent
        # reopening cannot race the production transition.
        cutting_fields = {'cutting_status', 'cutting_confirmed', 'cutter_id', 'order_line_id'}
        if cutting_fields.intersection(vals):
            self.check_access('write')
            self.order_id._lock_management_records()
            resetting = self.env.context.get('_cutting_reset_token') is _ORDER_RESET_TOKEN
            if resetting:
                self.order_id._check_admin_reset_access()
                if any(order.state != 'pending' for order in self.order_id):
                    raise UserError(_('Cutting can be reopened by reset only after the audited transition to Pending.'))
            for rec in self:
                if vals.get('order_line_id', rec.order_line_id.id) != rec.order_line_id.id and rec.cutting_history_ids:
                    raise UserError(_('Cutting history belongs to the original garment. Create a new cutting record instead of reassigning it.'))
                if not resetting and (rec.order_id.stitching_started or rec.order_id.state in ('stitching', 'done', 'delivered')) and (
                    vals.get('cutting_status', rec.cutting_status) != 'completed'
                    or not vals.get('cutting_confirmed', rec.cutting_confirmed)
                    or not vals.get('cutter_id', rec.cutter_id.id)
                    or vals.get('order_line_id', rec.order_line_id.id) != rec.order_line_id.id
                ):
                    raise UserError(_('Cutting cannot be reopened or revoked after stitching has started. '
                                      'Please review the production history with your manager.'))
        if (self.env.context.get('fabric_order_id')
                and 'status' not in vals and self and all(fabric.status == 'pending' for fabric in self)):
            if vals.get('length_received', 0) > 0:
                vals = dict(vals, status='received')
        res = super().write(vals)
        if 'tailor_id' in vals and vals.get('tailor_id'):
            for rec in self:
                if rec.order_line_id and rec.order_line_id.tailor_id != rec.tailor_id:
                    rec.order_line_id.tailor_id = rec.tailor_id
        return res

    def _is_unused_requirement_placeholder(self):
        self.ensure_one()
        return (self.registration_origin == 'generated'
                and not self._has_protected_history()
                and not (self.brand_id or self.fabric_name or self.product_id or self.color_id
                         or self.custom_color or self.pattern_id or self.custom_pattern or self.photo
                         or self.pos_reference or self.custom_source_name))

    def _applicable_summary_components(self):
        """Only suppress empty generated slots represented by a real saved row.

        Never merge receipts, widths, garment lines, requirements or historical
        records. This also handles pre-existing duplicates without a migration.
        """
        represented = {(fabric.order_line_id.id, fabric.name)
                       for fabric in self if not fabric._is_unused_requirement_placeholder()}
        return self.filtered(lambda fabric: not (
            fabric._is_unused_requirement_placeholder()
            and (fabric.order_line_id.id, fabric.name) in represented))

    def action_edit_fabric(self):
        self.ensure_one()
        self.check_access('read')
        vals_to_update = {}
        if not self.cutter_id:
            cutter = self.env['tailoring.cutter'].search([('active', '=', True)], limit=1)
            if cutter:
                vals_to_update['cutter_id'] = cutter.id
        if not self.tailor_id:
            tailor = (self.order_line_id.tailor_id if (self.order_line_id and self.order_line_id.tailor_id and self.order_line_id.tailor_id.active)
                      else self.env['tailoring.tailor'].search([('active', '=', True)], limit=1))
            if tailor:
                vals_to_update['tailor_id'] = tailor.id
        if vals_to_update and self.env.user.has_group('base.group_user'):
            try:
                self.check_access('write')
                self.write(vals_to_update)
            except Exception:
                pass
        return {
            'type': 'ir.actions.act_window', 'name': 'Fabric & Cutting Details',
            'res_model': self._name, 'res_id': self.id,
            'views': [(self.env.ref('nx_tailoring_management.view_tailoring_order_line_fabric_form').id, 'form')],
            'target': 'new', 'context': dict(self.env.context, fabric_order_id=self.order_id.id,
                                           dialog_size='extra-large'),
        }

    def action_delete_fabric(self):
        """UI entry point; reuse the existing ACL and history-protected unlink."""
        self.ensure_one()
        self.check_access('unlink')
        self.unlink()
        # The native object-button callback refreshes the relational data without
        # replacing the form action (which would reset the active notebook tab).
        return False

    registration_origin = fields.Selection([
        ('popup', 'Add Fabric Registration'), ('generated', 'Generated / Operational Component'),
    ], copy=False, help='Historical records without origin metadata are preserved in the listing.')
    fabric_shortage_m = fields.Float(compute='_compute_fabric_presentation', digits=(16, 2))
    suggested_length_m = fields.Float(compute='_compute_fabric_presentation', digits=(16, 2))
    received_length_m = fields.Float(compute='_compute_fabric_presentation', digits=(16, 2))
    width_inch = fields.Float(compute='_compute_fabric_presentation', digits=(16, 2))
    readiness = fields.Selection([
        ('pending', 'Pending'), ('review', 'Needs Review'),
        ('partial', 'Partially Received'), ('short', 'Shortage'), ('ready', 'Ready'),
    ], compute='_compute_fabric_presentation', string='Readiness')

    def _fabric_summary_input(self):
        self.ensure_one()
        width_valid = True
        return {
            'suggested_length': self.suggested_length, 'length_received': self.length_received,
            'length_unit': self.length_unit, 'width': self.width, 'width_unit': self.width_unit,
            'status': self.status, 'width_valid': width_valid,
            'requirement_quantity_valid': True,
            'cutter_id': self.cutter_id.id if self.cutter_id else False,
            'cutting_status': self.cutting_status,
            'cutting_confirmed': self.cutting_confirmed and self.cutting_status == 'completed' and bool(self.cutter_id),
            'cutting_suitability': self.cutting_suitability,
            'details_complete': bool((self.color_id or (self.custom_color or '').strip())
                                     and self.fabric_source
                                     and (self.fabric_source != 'custom' or (self.custom_source_name or '').strip())
                                     ),
        }

    def _stitching_readiness_issues(self):
        return []

    @api.depends('suggested_length', 'length_received', 'length_unit', 'width', 'width_unit',
                 'status', 'cutting_confirmed', 'cutting_suitability', 'fabric_type_id',
                 'cutter_id', 'cutting_status', 'cutting_date',
                 'brand_id', 'fabric_name', 'product_id', 'color_id', 'custom_color',
                 'fabric_source', 'custom_source_name', 'order_line_id.quantity', 'garment_type_id')
    def _compute_fabric_presentation(self):
        for rec in self:
            summary = summarize_fabric([rec._fabric_summary_input()])
            rec.suggested_length_m = summary['required_m']
            rec.received_length_m = summary['received_m']
            rec.fabric_shortage_m = max(rec.suggested_length_m - rec.received_length_m, 0)
            rec.width_inch = rec.width if rec.width_unit == 'inch' else rec.width / 2.54
            rec.readiness = summary['state']

    def _has_protected_history(self):
        return any(rec.length_received or rec.length_used or rec.returned_length
                   or rec.cutting_confirmed or rec.cutting_confirmed_date
                   or rec.leftover_returned or rec.return_date
                   or rec.status != 'pending' for rec in self)

    def unlink(self):
        if not self.env.context.get('skip_fabric_history_check') and self._has_protected_history():
            raise UserError('Fabric with receipt, cutting or return history cannot be deleted.')
        return super().unlink()

    # -------------------------------------------------------------------------
    # ONCHANGES & PRESETS
    # -------------------------------------------------------------------------

    @api.onchange('order_line_id')
    def _onchange_popup_garment(self):
        for rec in self:
            if not rec.cutter_id:
                cutter = self.env['tailoring.cutter'].search([('active', '=', True)], limit=1)
                if cutter:
                    rec.cutter_id = cutter
            if not rec.tailor_id:
                tailor = (rec.order_line_id.tailor_id if (rec.order_line_id and rec.order_line_id.tailor_id and rec.order_line_id.tailor_id.active)
                          else self.env['tailoring.tailor'].search([('active', '=', True)], limit=1))
                if tailor:
                    rec.tailor_id = tailor
            if not rec._origin.id:
                defaults = rec._garment_fabric_defaults(rec.order_line_id, rec.name if rec.length_received else None)
                if not rec.length_received:
                    rec.name = defaults.get('name', 'Fabric')
                    rec.suggested_length = defaults.get('suggested_length', 0)
                if defaults:
                    if rec.length_received:
                        required = defaults['suggested_length']
                        if defaults['length_unit'] != rec.length_unit:
                            required *= 0.9144 if defaults['length_unit'] == 'yard' else 1 / 0.9144
                        defaults['suggested_length'] = required
                        defaults.pop('length_unit', None)
                    if rec.width_preset_id or rec.width not in (0, 56):
                        for field in ('width_preset_id', 'width', 'width_unit'):
                            defaults.pop(field, None)
                    if rec.fabric_type_id:
                        defaults.pop('fabric_type_id', None)
                    rec.update(defaults)

    @api.onchange('tailor_id')
    def _onchange_tailor_id(self):
        for rec in self:
            if rec.tailor_id and rec.order_line_id and not rec.order_line_id.tailor_id:
                rec.order_line_id.tailor_id = rec.tailor_id

    @api.model
    def _garment_fabric_defaults(self, line, reference=None):
        """One garment-level quantity, with exact references for legacy records."""
        if not line or not line.exists():
            return {}
        line.check_access('read')
        profiles = line.garment_type_id.fabric_requirement_ids.filtered('active')
        if reference and reference not in ('Fabric', 'Main Fabric'):
            profiles = profiles.filtered(lambda profile: profile.component_name == reference)
            if len(profiles) != 1:
                return {}
        units = set(profiles.mapped('length_unit'))
        unit = units.pop() if len(units) == 1 else 'meter'
        factor = 0.9144 if unit == 'yard' else 1.0
        values = {
            'name': reference or 'Fabric',
            'suggested_length': sum(
                profile._suggested_length_for_line(line)
                * (0.9144 if profile.length_unit == 'yard' else 1.0)
                for profile in profiles) / factor,
            'length_unit': unit,
        }
        if len(profiles) == 1:
            profile = profiles
            values.update({
                'width_preset_id': profile.width_preset_id.id or False,
                'width': profile.width_preset_id.width if profile.width_preset_id else (profile.min_width or 56.0),
                'width_unit': profile.width_preset_id.unit if profile.width_preset_id else profile.width_unit,
            })
            if len(profile.compatible_fabric_type_ids) == 1:
                values['fabric_type_id'] = profile.compatible_fabric_type_ids.id
        return values

    def _configured_fabric_requirement(self):
        """Only exact, unique saved fabric references may receive quantity defaults."""
        self.ensure_one()
        profiles = self.garment_type_id.with_context(active_test=False).fabric_requirement_ids.filtered(
            lambda profile: profile.component_name == self.name)
        return profiles if len(profiles) == 1 else profiles.browse()

    @api.constrains('order_line_id', 'order_id')
    def _check_fabric_order_relationship(self):
        for rec in self:
            if rec.order_id != rec.order_line_id.order_id:
                raise ValidationError('Fabric must remain linked to its garment line’s tailoring order.')
            expected_order = self.env.context.get('fabric_order_id')
            if expected_order and rec.order_id.id != expected_order:
                raise ValidationError('The fabric must belong to the current tailoring order.')

    @api.onchange('length_preset_id')
    def _onchange_length_preset_id(self):
        for rec in self:
            if rec.length_preset_id:
                # Update actual received length if not already entered or user selected preset
                rec.length_received = rec.length_preset_id.length
                rec.length_unit = rec.length_preset_id.unit

    @api.onchange('width_preset_id')
    def _onchange_width_preset_id(self):
        for rec in self:
            if rec.width_preset_id:
                rec.width = rec.width_preset_id.width
                rec.width_unit = rec.width_preset_id.unit

    # -------------------------------------------------------------------------
    # COMPUTED FIELDS
    # -------------------------------------------------------------------------

    @api.depends('suggested_length', 'length_received', 'length_unit', 'cutting_confirmed')
    def _compute_suitability(self):
        for rec in self:
            diff = 0.0
            warning = False
            suitability = 'not_reviewed'

            if rec.suggested_length and rec.suggested_length > 0:
                diff = float_round(rec.length_received - rec.suggested_length, precision_digits=2)
                # Shortage check: received is less than suggested by more than 0.01
                if rec.length_received > 0 and float_compare(rec.length_received, rec.suggested_length, precision_digits=2) < 0:
                    warning = f"Fabric shortage: {rec.length_received:g} {rec.length_unit} received; configured requirement is {rec.suggested_length:g} {rec.length_unit}."
                    suitability = 'short'
                elif rec.cutting_confirmed:
                    suitability = 'sufficient'
                elif rec.length_received > 0:
                    suitability = 'sufficient' if not warning else 'short'
                else:
                    suitability = 'not_reviewed'
            else:
                diff = rec.length_received
                suitability = 'sufficient' if rec.cutting_confirmed else 'not_reviewed'

            rec.length_difference = diff
            rec.shortage_warning = warning
            if warning:
                rec.cutting_suitability = 'short'
            elif rec.cutting_confirmed:
                rec.cutting_suitability = 'sufficient'
            elif rec.cutting_suitability != 'needs_review':
                rec.cutting_suitability = 'not_reviewed'

    @api.depends('length_received', 'length_used')
    def _compute_leftover(self):
        for rec in self:
            if rec.length_received > 0 and rec.length_used > 0:
                rec.length_remaining = max(0.0, float_round(rec.length_received - rec.length_used, precision_digits=2))
            elif rec.length_received > 0 and (not rec.length_used or rec.length_used == 0.0):
                rec.length_remaining = rec.length_received
            else:
                rec.length_remaining = 0.0

    # -------------------------------------------------------------------------
    # CONSTRAINTS & VALIDATIONS
    # -------------------------------------------------------------------------

    @api.constrains('color_id', 'custom_color', 'registration_origin')
    def _check_color_mandatory(self):
        for rec in self:
            if rec.registration_origin == 'popup':
                if not rec.color_id and not (rec.custom_color or '').strip():
                    raise ValidationError(_('Fabric Color is required. Please select a color from the palette or enter a custom shade description.'))

    @api.constrains('suggested_length', 'registration_origin')
    def _check_suggested_length_mandatory(self):
        for rec in self:
            if rec.registration_origin == 'popup':
                if rec.suggested_length < 0:
                    raise ValidationError(_('Suggested fabric requirement cannot be negative.'))

    @api.constrains('length_received', 'suggested_length', 'length_used', 'width', 'returned_length')
    def _check_fabric_quantities(self):
        for rec in self:
            if rec.length_received < 0:
                raise ValidationError('Actual received fabric length cannot be negative.')
            if rec.suggested_length < 0:
                raise ValidationError(_('Suggested fabric requirement cannot be negative.'))
            if rec.length_used < 0:
                raise ValidationError('Fabric used length cannot be negative.')
            if rec.width < 0:
                raise ValidationError('Fabric width cannot be negative.')
            if rec.returned_length < 0:
                raise ValidationError('Returned fabric length cannot be negative.')
            if rec.returned_length > 0:
                if float_compare(rec.returned_length, rec.length_remaining, precision_digits=2) > 0:
                    raise ValidationError('Returned fabric length cannot exceed remaining leftover fabric.')
            if rec.length_used > 0:
                if float_compare(rec.length_used, rec.length_received, precision_digits=2) > 0:
                    raise ValidationError(
                        f"Fabric used ({rec.length_used:g} {rec.length_unit}) cannot exceed "
                        f"actual fabric received ({rec.length_received:g} {rec.length_unit})."
                    )

    # -------------------------------------------------------------------------
    # CUTTING CONFIRMATION ACTIONS
    # -------------------------------------------------------------------------

    def action_confirm_cutting_completed(self):
        for rec in self:
            if not rec.cutter_id:
                raise UserError(_('Please select the responsible Workshop Cutter before completing the cutting operation.'))

            now = fields.Datetime.now()
            rec.write({
                'cutting_status': 'completed',
                'cutting_date': now,
                'cutting_confirmed': True,
                'cutting_confirmed_by': self.env.user.id,
                'cutting_confirmed_date': now,
                'cutting_suitability': 'sufficient',
                'status': 'ready' if rec.status in ('pending', 'received', 'inspecting') else rec.status,
            })
            self.env['tailoring.fabric.cutting.history'].with_context(
                _cutting_history_token=_CUTTING_HISTORY_TOKEN).create({
                'fabric_line_id': rec.id,
                'cutter_id': rec.cutter_id.id,
                'cutting_date': now,
                'cutting_status': 'completed',
                'confirmed_by_id': self.env.user.id,
                'notes': rec.cutting_notes or _('Cutting confirmed completed.'),
            })

    def action_confirm_cutting(self):
        for rec in self:
            if not rec.cutter_id:
                default_cutter = self.env['tailoring.cutter'].search([('active', '=', True)], limit=1)
                if default_cutter:
                    rec.cutter_id = default_cutter.id
                else:
                    raise UserError(_('Please register and select a Workshop Cutter before confirming cutting.'))
            rec.action_confirm_cutting_completed()

    def action_revoke_cutting(self):
        for rec in self:
            cutter = rec.cutter_id
            rec.write({
                'cutting_confirmed': False,
                'cutting_status': 'pending',
                'cutting_confirmed_by': False,
                'cutting_confirmed_date': False,
                'cutting_suitability': 'short' if rec.shortage_warning else 'not_reviewed',
            })
            if cutter:
                self.env['tailoring.fabric.cutting.history'].with_context(
                _cutting_history_token=_CUTTING_HISTORY_TOKEN).create({
                    'fabric_line_id': rec.id,
                    'cutter_id': cutter.id,
                    'cutting_date': fields.Datetime.now(),
                    'cutting_status': 'pending',
                    'confirmed_by_id': self.env.user.id,
                    'notes': _('Cutting confirmation revoked / reopened for revision.'),
                })


# =============================================================================
# MODEL EXTENSIONS
# =============================================================================

class TailoringOrderLine(models.Model):
    _inherit = 'tailoring.order.line'

    fabric_line_ids = fields.One2many(
        'tailoring.order.line.fabric',
        'order_line_id',
        string='Fabric Records',
        copy=True,
    )
    fabric_component_count = fields.Integer(
        string='Fabric Records Count',
        compute='_compute_fabric_component_count',
        store=True,
    )

    @api.depends('garment_type_id.name', 'sequence')
    def _compute_display_name(self):
        for line in self:
            garment = line.garment_type_id.name or 'Garment'
            idx = 1
            if line.order_id and line.order_id.order_line_ids:
                for pos, l in enumerate(line.order_id.order_line_ids, start=1):
                    if l.id == line.id or l == line:
                        idx = pos
                        break
            line.display_name = f"{garment} — Line {idx}"

    @api.depends('fabric_line_ids')
    def _compute_fabric_component_count(self):
        for line in self:
            line.fabric_component_count = len(line.fabric_line_ids)

    has_fabric_requirement = fields.Boolean(
        string='Has Fabric Requirement Profile',
        compute='_compute_has_fabric_requirement',
    )

    @api.depends('garment_type_id')
    def _compute_has_fabric_requirement(self):
        Requirement = self.env['tailoring.garment.fabric.requirement']
        for line in self:
            if line.garment_type_id:
                count = Requirement.search_count([
                    ('garment_type_id', '=', line.garment_type_id.id),
                    ('active', '=', True),
                ])
                line.has_fabric_requirement = bool(count > 0)
            else:
                line.has_fabric_requirement = False

    def action_initialize_fabric(self):
        for line in self:
            if line.garment_type_id and not line.fabric_line_ids:
                commands = line._prepare_default_fabric_components()
                if commands:
                    line.write({'fabric_line_ids': commands})
        return True

    def _fabric_blocking_issues(self):
        self.ensure_one()
        # Non-placeholder saved fabrics: either registration_origin != 'generated' or not unused placeholder
        saved_fabrics = self.fabric_line_ids.filtered(lambda f: not f._is_unused_requirement_placeholder())
        line_label = self.display_name or (self.garment_type_id.display_name if self.garment_type_id else _('Garment'))
        if not saved_fabrics:
            return [_('Add fabric details for %s.') % line_label]

        issues = []
        for fabric in saved_fabrics:
            fab_name = fabric.name or _('Fabric')
            if not fabric.color_id and not (fabric.custom_color or '').strip():
                issues.append(_('%s (%s): fabric color/shade is missing.') % (line_label, fab_name))
            if not fabric.fabric_source or (fabric.fabric_source == 'custom' and not (fabric.custom_source_name or '').strip()):
                issues.append(_('%s (%s): fabric source is missing.') % (line_label, fab_name))
        return issues

    def _cutting_blocking_issues(self):
        self.ensure_one()
        saved_fabrics = self.fabric_line_ids._applicable_summary_components()
        line_label = self.display_name or (self.garment_type_id.display_name if self.garment_type_id else _('Garment'))
        if not saved_fabrics:
            return [_('%s: cutting has not been recorded. Complete and confirm cutting before stitching.') % line_label]

        issues = []
        for fabric in saved_fabrics:
            fab_name = fabric.name or _('Fabric')
            is_completed = (
                fabric.cutting_status == 'completed'
                and fabric.cutting_confirmed
                and bool(fabric.cutter_id)
            )
            if not is_completed:
                if not fabric.cutter_id:
                    issues.append(_('%s (%s): cutter is not assigned and cutting is pending.') % (line_label, fab_name))
                else:
                    issues.append(_('%s (%s): cutting is still pending. Complete and confirm cutting before stitching.') % (line_label, fab_name))
        return issues

    def action_configure_fabric_requirements(self):
        self.ensure_one()
        return False

    def _prepare_default_fabric_components(self):
        self.ensure_one()
        if not self.garment_type_id:
            return []
        values = self.env['tailoring.order.line.fabric']._garment_fabric_defaults(self)
        values.update({
            'name': 'Fabric', 'fabric_source': 'customer',
            'status': 'pending', 'condition': 'good',
            'order_id': self.order_id.id if self.order_id else False,
            'cutter_id': False, 'tailor_id': False,
            'registration_origin': 'generated',
        })
        return [Command.create(values)]

    @api.onchange('quantity')
    def _onchange_quantity_fabric(self):
        for line in self:
            if line.quantity > 0:
                for comp in line.fabric_line_ids:
                    if comp.name == 'Fabric':
                        defaults = comp._garment_fabric_defaults(line)
                        required = defaults['suggested_length'] * (0.9144 if defaults['length_unit'] == 'yard' else 1.0)
                        comp.suggested_length = required / (0.9144 if comp.length_unit == 'yard' else 1.0)
                    else:
                        # Legacy rows keep their separate, original quantities.
                        profile = comp._configured_fabric_requirement()
                        if profile and profile.calculation_basis == 'per_garment':
                            comp.suggested_length = profile.suggested_length * line.quantity

    @api.onchange('garment_type_id')
    def _onchange_garment_type_fabric(self):
        warning = None
        for line in self:
            if line.garment_type_id and not line.fabric_line_ids:
                commands = line._prepare_default_fabric_components()
                if commands:
                    line.fabric_line_ids = commands
            elif line.garment_type_id and line.fabric_line_ids:
                warning = {
                    'title': 'Existing Fabric Preserved',
                    'message': 'This garment line already has fabric records. Existing fabric details were preserved. Please check Fabric Details to adjust fabric if required.',
                }
        if warning:
            return {'warning': warning}

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        for line in lines:
            if line.order_id and line.fabric_line_ids:
                fabrics_to_sync = line.fabric_line_ids.filtered(lambda f: f.order_id != line.order_id)
                if fabrics_to_sync:
                    fabrics_to_sync.write({'order_id': line.order_id.id})
            if line.garment_type_id and not line.fabric_line_ids:
                commands = line._prepare_default_fabric_components()
                if commands:
                    line.write({'fabric_line_ids': commands})
        return lines

    def write(self, vals):
        if {'order_id', 'garment_type_id'} & vals.keys():
            for line in self:
                if line.fabric_line_ids.cutting_history_ids and any(
                    key in vals and vals[key] != line[key].id for key in ('order_id', 'garment_type_id')):
                    raise UserError(_('A garment with cutting history cannot be reassigned. Add a new garment line instead.'))
        res = super().write(vals)
        if 'order_id' in vals:
            for line in self:
                if line.order_id and line.fabric_line_ids:
                    fabrics_to_sync = line.fabric_line_ids.filtered(lambda f: f.order_id != line.order_id)
                    if fabrics_to_sync:
                        fabrics_to_sync.write({'order_id': line.order_id.id})
        if 'garment_type_id' in vals:
            for line in self:
                if line.garment_type_id and not line.fabric_line_ids:
                    commands = line._prepare_default_fabric_components()
                    if commands:
                        line.write({'fabric_line_ids': commands})
        return res


class TailoringOrder(models.Model):
    _inherit = 'tailoring.order'

    selected_order_line_id = fields.Many2one(
        'tailoring.order.line',
        string='Garment Line',
        domain="[('order_id', '=', id)]",
        compute='_compute_selected_order_line_id',
        store=True,
        readonly=False,
        copy=False,
        help='Select a garment order line to view and edit its fabric details.',
    )
    selected_fabric_line_id = fields.Many2one(
        'tailoring.order.line.fabric',
        string='Fabric Record',
        domain="[('order_line_id', '=', selected_order_line_id)]",
        compute='_compute_selected_fabric_line_id',
        store=True,
        readonly=False,
        help='Select the fabric record to view and edit in the details panel.',
    )
    selected_line_has_requirement = fields.Boolean(
        related='selected_order_line_id.has_fabric_requirement',
        readonly=True,
    )
    selected_line_fabric_count = fields.Integer(
        related='selected_order_line_id.fabric_component_count',
        readonly=True,
    )

    # -------------------------------------------------------------------------
    # LEFT PANEL ACTIVE FIELDS (Directly mapped to selected_fabric_line_id)
    # -------------------------------------------------------------------------
    active_fabric_name = fields.Char(related='selected_fabric_line_id.name', readonly=False)
    active_fabric_source = fields.Selection(related='selected_fabric_line_id.fabric_source', readonly=False)
    active_fabric_type_id = fields.Many2one(string='Selected Fabric Type', related='selected_fabric_line_id.fabric_type_id', readonly=False)
    active_color_id = fields.Many2one(related='selected_fabric_line_id.color_id', readonly=False)
    active_custom_color = fields.Char(related='selected_fabric_line_id.custom_color', readonly=False)
    active_pattern_id = fields.Many2one(related='selected_fabric_line_id.pattern_id', readonly=False)
    active_custom_pattern = fields.Char(related='selected_fabric_line_id.custom_pattern', readonly=False)
    active_length_preset_id = fields.Many2one(related='selected_fabric_line_id.length_preset_id', readonly=False)
    active_length_received = fields.Float(related='selected_fabric_line_id.length_received', readonly=False)
    active_length_unit = fields.Selection(related='selected_fabric_line_id.length_unit', readonly=False)
    active_width_preset_id = fields.Many2one(related='selected_fabric_line_id.width_preset_id', readonly=False)
    active_width = fields.Float(related='selected_fabric_line_id.width', readonly=False)
    active_width_unit = fields.Selection(related='selected_fabric_line_id.width_unit', readonly=False)
    active_condition = fields.Selection(related='selected_fabric_line_id.condition', readonly=False)
    active_photo = fields.Image(related='selected_fabric_line_id.photo', readonly=False)
    active_product_id = fields.Many2one(related='selected_fabric_line_id.product_id', readonly=False)
    active_pos_reference = fields.Char(related='selected_fabric_line_id.pos_reference', readonly=False)
    active_fabric_status = fields.Selection(related='selected_fabric_line_id.status', readonly=False)

    # -------------------------------------------------------------------------
    # RIGHT PANEL ACTIVE FIELDS (Directly mapped to selected_fabric_line_id)
    # -------------------------------------------------------------------------
    active_suggested_length = fields.Float(related='selected_fabric_line_id.suggested_length', readonly=True)
    active_length_difference = fields.Float(related='selected_fabric_line_id.length_difference', readonly=True)
    active_shortage_warning = fields.Char(related='selected_fabric_line_id.shortage_warning', readonly=True)
    active_cutting_suitability = fields.Selection(related='selected_fabric_line_id.cutting_suitability', readonly=False)
    active_cutting_confirmed = fields.Boolean(related='selected_fabric_line_id.cutting_confirmed', readonly=True)
    active_cutting_confirmed_by = fields.Many2one(related='selected_fabric_line_id.cutting_confirmed_by', readonly=True)
    active_cutting_confirmed_date = fields.Datetime(related='selected_fabric_line_id.cutting_confirmed_date', readonly=True)
    active_cutter_id = fields.Many2one(related='selected_fabric_line_id.cutter_id', readonly=False)
    active_cutting_status = fields.Selection(related='selected_fabric_line_id.cutting_status', readonly=False)
    active_cutting_date = fields.Datetime(related='selected_fabric_line_id.cutting_date', readonly=True)
    active_cutting_notes = fields.Text(related='selected_fabric_line_id.cutting_notes', readonly=False, required=False)
    active_length_used = fields.Float(related='selected_fabric_line_id.length_used', readonly=False)
    active_length_remaining = fields.Float(related='selected_fabric_line_id.length_remaining', readonly=True)
    active_leftover_returned = fields.Boolean(related='selected_fabric_line_id.leftover_returned', readonly=False)
    active_returned_length = fields.Float(related='selected_fabric_line_id.returned_length', readonly=False)
    active_return_date = fields.Date(related='selected_fabric_line_id.return_date', readonly=False)
    active_return_notes = fields.Text(related='selected_fabric_line_id.return_notes', readonly=False)

    fabric_line_ids = fields.One2many(
        'tailoring.order.line.fabric',
        'order_id',
        string='Fabric Records',
        copy=False,
    )
    registered_fabric_ids = fields.One2many(
        'tailoring.order.line.fabric', 'order_id', string='Registered Fabrics',
        copy=False,
    )
    fabric_shortage_alert = fields.Char(
        string='Fabric Shortage Alert',
        compute='_compute_fabric_alerts',
    )
    has_fabric_shortage = fields.Boolean(
        string='Has Fabric Shortage',
        compute='_compute_fabric_alerts',
    )
    fabric_cutting_ready = fields.Boolean(
        string='All Fabric Ready for Cutting',
        compute='_compute_fabric_alerts',
    )

    @api.depends('order_line_ids')
    def _compute_selected_order_line_id(self):
        for order in self:
            selected = order.selected_order_line_id
            order.selected_order_line_id = selected if selected and selected in order.order_line_ids else False

    @api.constrains('selected_order_line_id', 'selected_fabric_line_id')
    def _check_fabric_selection(self):
        for order in self:
            if order.selected_order_line_id and order.selected_order_line_id.order_id != order:
                raise ValidationError('The garment selector must belong to this tailoring order.')
            if order.selected_fabric_line_id and order.selected_fabric_line_id.order_id != order:
                raise ValidationError('The fabric record must belong to this tailoring order.')

    fabric_type_filter_id = fields.Many2one('tailoring.fabric.type', string='Fabric Type', copy=False)
    fabric_color_filter_id = fields.Many2one('tailoring.fabric.color', string='Color', copy=False)
    visible_fabric_line_ids = fields.Many2many(
        'tailoring.order.line.fabric', compute='_compute_visible_fabrics', string='Filtered Fabric Records')

    @api.depends('fabric_line_ids', 'fabric_line_ids.order_line_id', 'fabric_line_ids.fabric_type_id',
                 'fabric_line_ids.color_id', 'selected_order_line_id',
                 'fabric_type_filter_id', 'fabric_color_filter_id')
    def _compute_visible_fabrics(self):
        for order in self:
            order.visible_fabric_line_ids = order.fabric_line_ids.filtered(lambda fabric:
                (not order.selected_order_line_id or fabric.order_line_id == order.selected_order_line_id)
                and (not order.fabric_type_filter_id or fabric.fabric_type_id == order.fabric_type_filter_id)
                and (not order.fabric_color_filter_id or fabric.color_id == order.fabric_color_filter_id))

    def action_clear_fabric_filters(self):
        self.ensure_one()
        self.write({'selected_order_line_id': False, 'fabric_type_filter_id': False,
                    'fabric_color_filter_id': False})
        return False

    fabric_required_m = fields.Float(compute='_compute_fabric_summary', digits=(16, 2))
    fabric_received_m = fields.Float(compute='_compute_fabric_summary', digits=(16, 2))
    fabric_shortage_m = fields.Float(compute='_compute_fabric_summary', digits=(16, 2))
    fabric_summary_details = fields.Text(compute='_compute_fabric_summary')
    fabric_readiness = fields.Selection([
        ('pending', 'Pending'), ('review', 'Needs Review'),
        ('partial', 'Partially Received'), ('short', 'Shortage'), ('ready', 'Ready'),
        ('unconfigured', 'Requirements Not Configured — Review Required'),
    ], compute='_compute_fabric_summary', string='Fabric Readiness')

    @api.depends('fabric_line_ids.readiness', 'fabric_line_ids.suggested_length_m',
                 'fabric_line_ids.received_length_m', 'fabric_line_ids.width_inch',
                 'fabric_line_ids.name', 'fabric_line_ids.order_line_id',
                 'order_line_ids.garment_type_id.fabric_requirement_ids.active',
                 'order_line_ids.garment_type_id.fabric_requirement_ids.suggested_length',
                 'order_line_ids.garment_type_id.fabric_requirement_ids.length_unit',
                 'order_line_ids.garment_type_id.fabric_requirement_ids.calculation_basis', 'order_line_ids.quantity',
                 'fabric_line_ids.pattern_id', 'fabric_line_ids.custom_pattern', 'fabric_line_ids.photo',
                 'fabric_line_ids.pos_reference',
                 'fabric_line_ids.registration_origin',
                 'fabric_line_ids.color_id', 'fabric_line_ids.custom_color',
                 'fabric_line_ids.fabric_source', 'fabric_line_ids.custom_source_name',
                 'order_line_ids.fabric_line_ids')
    def _compute_fabric_summary(self):
        for order in self:
            fabrics = order.fabric_line_ids._applicable_summary_components()
            components = [fabric._fabric_summary_input() for fabric in fabrics]
            # Readiness follows actual fabric rows, never virtual lining/main
            # components. Historical rows still contribute their saved quantities.
            missing_fabric = any(not line.fabric_line_ids for line in order.order_line_ids)
            summary = summarize_fabric(components, missing_components=missing_fabric)
            order.fabric_required_m = summary['required_m']
            order.fabric_received_m = summary['received_m']
            order.fabric_shortage_m = summary['shortage_m']

            issues = order._fabric_blocking_reasons()
            if issues:
                order.fabric_readiness = summary['state'] if summary['state'] in ('unconfigured', 'short', 'partial', 'review') else 'pending'
            else:
                order.fabric_readiness = summary['state']
            order.fabric_summary_details = '\n'.join(issues) if issues else ''

    def _fabric_blocking_reasons(self):
        self.ensure_one()
        issues = []
        if not self.order_line_ids:
            issues.append(_('Add at least one garment order line.'))
            return issues

        for line in self.order_line_ids:
            issues.extend(line._fabric_blocking_issues())
        return issues

    cutting_readiness = fields.Selection([
        ('ready', 'Ready'),
        ('pending', 'Pending'),
    ], compute='_compute_cutting_summary', string='Cutting Readiness')
    cutting_summary_details = fields.Text(
        compute='_compute_cutting_summary',
        string='Cutting Summary Details',
    )

    @api.depends(
        'order_line_ids',
        'order_line_ids.fabric_line_ids',
        'order_line_ids.fabric_line_ids.cutting_status',
        'order_line_ids.fabric_line_ids.cutting_confirmed',
        'order_line_ids.fabric_line_ids.cutter_id',
        'order_line_ids.fabric_line_ids.registration_origin',
        'order_line_ids.fabric_line_ids.name',
        'fabric_line_ids.cutting_status',
        'fabric_line_ids.cutting_confirmed',
        'fabric_line_ids.cutter_id',
        'fabric_line_ids.registration_origin',
        'fabric_line_ids.name',
    )
    def _compute_cutting_summary(self):
        for order in self:
            issues = order._cutting_blocking_reasons()
            order.cutting_readiness = 'pending' if issues else 'ready'
            order.cutting_summary_details = '\n'.join(issues) if issues else ''

    def _cutting_blocking_reasons(self):
        self.ensure_one()
        issues = []
        if not self.order_line_ids:
            issues.append(_('Add at least one garment order line.'))
            return issues

        for line in self.order_line_ids:
            issues.extend(line._cutting_blocking_issues())
        return issues

    def _stitching_blocking_reasons(self):
        return self._cutting_blocking_reasons()

    def action_add_fabric(self):
        self.ensure_one()
        self.check_access('write')
        if not self.id or not isinstance(self.id, int):
            raise UserError('Save the tailoring order before adding fabric.')
        if not self.order_line_ids:
            raise UserError('Add a garment order line and save the order before adding fabric.')
        self.env['tailoring.order.line.fabric'].check_access('create')
        line = self.selected_order_line_id
        if not line and len(self.order_line_ids) == 1:
            line = self.order_line_ids

        cutter = self.env['tailoring.cutter'].search([('active', '=', True)], limit=1)
        tailor = (line.tailor_id if (line and line.tailor_id and line.tailor_id.active)
                  else self.env['tailoring.tailor'].search([('active', '=', True)], limit=1))

        return {
            'type': 'ir.actions.act_window', 'name': 'Add Fabric',
            'res_model': 'tailoring.order.line.fabric',
            'views': [(self.env.ref('nx_tailoring_management.view_tailoring_order_line_fabric_form').id, 'form')],
            'target': 'new',
            'context': dict(self.env.context, fabric_order_id=self.id,
                            fabric_registration=True,
                            dialog_size='extra-large',
                            default_order_line_id=line.id if line else False,
                            default_cutter_id=cutter.id if cutter else False,
                            default_tailor_id=tailor.id if tailor else False),
        }

    def action_save_fabric_order(self):
        # Native object buttons save the form before invoking the method.
        self.ensure_one()
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    @api.depends('selected_order_line_id', 'selected_order_line_id.fabric_line_ids')
    def _compute_selected_fabric_line_id(self):
        for order in self:
            line = order.selected_order_line_id
            if line and line.fabric_line_ids:
                if not order.selected_fabric_line_id or order.selected_fabric_line_id not in line.fabric_line_ids:
                    order.selected_fabric_line_id = line.fabric_line_ids[0]
            else:
                order.selected_fabric_line_id = False

    @api.onchange('selected_order_line_id')
    def _onchange_selected_order_line_id(self):
        for order in self:
            line = order.selected_order_line_id
            if line:
                if line.fabric_line_ids:
                    order.selected_fabric_line_id = line.fabric_line_ids[0]
                else:
                    order.selected_fabric_line_id = False
            else:
                order.selected_fabric_line_id = False

    @api.onchange('active_length_preset_id')
    def _onchange_active_length_preset_id(self):
        if self.active_length_preset_id:
            self.active_length_received = self.active_length_preset_id.length
            self.active_length_unit = self.active_length_preset_id.unit

    @api.onchange('active_width_preset_id')
    def _onchange_active_width_preset_id(self):
        if self.active_width_preset_id:
            self.active_width = self.active_width_preset_id.width
            self.active_width_unit = self.active_width_preset_id.unit

    def action_confirm_active_cutting(self):
        self.ensure_one()
        if self.selected_fabric_line_id:
            self.selected_fabric_line_id.action_confirm_cutting()
        return True

    def action_revoke_active_cutting(self):
        self.ensure_one()
        if self.selected_fabric_line_id:
            self.selected_fabric_line_id.action_revoke_cutting()
        return True

    def action_initialize_selected_line_fabric(self):
        self.ensure_one()
        if self.selected_order_line_id:
            self.selected_order_line_id.action_initialize_fabric()
            if self.selected_order_line_id.fabric_line_ids:
                self.selected_fabric_line_id = self.selected_order_line_id.fabric_line_ids[0]
        return True

    def action_configure_garment_requirements(self):
        self.ensure_one()
        return False

    @api.model
    def _backfill_existing_order_line_fabrics(self):
        """Safe one-time initialization for existing order lines that lack fabric components."""
        lines = self.env['tailoring.order.line'].search([
            ('fabric_line_ids', '=', False),
            ('garment_type_id', '!=', False),
        ])
        for line in lines:
            line.action_initialize_fabric()
        orders = self.search([('selected_order_line_id', '=', False), ('order_line_ids', '!=', False)])
        for order in orders:
            if order.order_line_ids:
                order.selected_order_line_id = order.order_line_ids[0]
                if order.selected_order_line_id.fabric_line_ids:
                    order.selected_fabric_line_id = order.selected_order_line_id.fabric_line_ids[0]

    @api.depends('fabric_line_ids.shortage_warning', 'fabric_readiness')
    def _compute_fabric_alerts(self):
        for order in self:
            shortages = [f.shortage_warning for f in order.fabric_line_ids if f.shortage_warning]
            if shortages:
                order.fabric_shortage_alert = ' | '.join(shortages)
                order.has_fabric_shortage = True
            else:
                order.fabric_shortage_alert = False
                order.has_fabric_shortage = False

            order.fabric_cutting_ready = order.fabric_readiness == 'ready'
