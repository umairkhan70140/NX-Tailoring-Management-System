from odoo import api, fields, models, Command
from odoo.exceptions import ValidationError, UserError


class TailoringOrderLine(models.Model):
    _name = 'tailoring.order.line'
    _description = 'Tailoring Order Line'
    _order = 'sequence, id'

    sequence = fields.Integer(
        string='#',
        default=10,
    )

    # ------------------------------------
    # RELATIONSHIP FIELDS
    # ------------------------------------

    order_id = fields.Many2one(
        'tailoring.order',
        string='Tailoring Order',
        required=True,
        ondelete='cascade',
        index=True,
    )

    partner_id = fields.Many2one(
        'res.partner',
        string='Customer',
        related='order_id.partner_id',
        readonly=True,
    )

    order_gender = fields.Selection(
        related='order_id.gender',
        string='Order Department',
        readonly=True,
    )

    auto_garment_filter = fields.Boolean(
        related='order_id.auto_garment_filter',
        string='Auto Garment Filter',
        readonly=True,
    )

    product_id = fields.Many2one(
        'product.product',
        string='Stitching Service Product',
        related='garment_type_id.product_id',
        readonly=True,
        store=True,
    )

    delivery_date = fields.Date(
        string='Delivery Date',
        related='order_id.delivery_date',
        readonly=True,
    )

    garment_type_id = fields.Many2one(
        'tailoring.garment.type',
        string='Garment Type',
        required=True,
        domain="([('active', '=', True)] + ([('gender', 'in', [order_gender, 'both'])] if order_gender in ('gents', 'ladies') else [])) if order_gender else [('id', '=', False)]",
        help='Active garment types for the selected department and Both are available. '
             'Type to search, or use Search More to browse the configured garments.',
    )

    measurement_diagram = fields.Image(
        related='garment_type_id.measurement_diagram',
        string='Garment Diagram',
        readonly=True,
    )

    def _default_tailor_id(self):
        return self.env['tailoring.tailor']._get_default_tailor()

    tailor_id = fields.Many2one(
        'tailoring.tailor',
        string='Assigned Tailor',
        domain="[('active', '=', True)]",
        default=_default_tailor_id,
        ondelete='restrict',
    )

    # ------------------------------------
    # GARMENT DETAILS
    # ------------------------------------

    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        related='order_id.currency_id',
        readonly=True,
        store=True,
    )

    quantity = fields.Integer(
        string='Quantity',
        default=1,
        required=True,
    )

    price_unit = fields.Monetary(
        string='Stitching Price',
        currency_field='currency_id',
        default=2200.0,
        required=True,
    )

    is_custom_price = fields.Boolean(
        string='Is Custom Price',
        default=False,
        help='Flag indicating whether a custom stitching price was chosen.',
    )

    price_subtotal = fields.Monetary(
        string='Subtotal',
        currency_field='currency_id',
        compute='_compute_subtotal',
        store=True,
    )

    notes = fields.Text(
        string='Legacy Garment Notes',
        readonly=True,
        help='Historical instruction text retained for compatibility; no longer used by order screens or receipts.',
    )

    measurement_lang = fields.Selection([
        ('ur', 'Urdu'),
        ('en', 'English'),
    ], string='Measurement & Style Language', default='ur')

    measurement_line_ids = fields.One2many(
        'tailoring.measurement.line',
        'order_line_id',
        string='Measurements',
    )

    @api.depends('garment_type_id.name', 'sequence')
    def _compute_display_name(self):
        for rec in self:
            line_idx = 1
            if rec.order_id:
                lines = rec.order_id.order_line_ids
                if rec in lines:
                    line_idx = list(lines).index(rec) + 1
            garment_name = rec.garment_type_id.name or 'Garment'
            rec.display_name = f"{garment_name} — Line {line_idx}"

    # ------------------------------------
    # DEFAULT AND INITIALIZATION
    # ------------------------------------

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)

        # 1. Garment Type
        garment_type_id = res.get('garment_type_id') or self.env.context.get('default_garment_type_id')
        if not garment_type_id and self.env.context.get('default_order_id'):
            order = self.env['tailoring.order'].browse(self.env.context['default_order_id'])
            if order.exists() and order.garment_type_id:
                garment_type_id = order.garment_type_id.id

        if garment_type_id and 'garment_type_id' in fields_list:
            res['garment_type_id'] = garment_type_id

        # New lines have their own default; never inherit an old order's price.
        price_unit = res.get('price_unit', 2200.0)

        if price_unit is not None and 'price_unit' in fields_list:
            res['price_unit'] = price_unit

        # 3. Default Tailor
        if 'tailor_id' in fields_list and not res.get('tailor_id'):
            default_tailor = self.env['tailoring.tailor']._get_default_tailor()
            if default_tailor:
                res['tailor_id'] = default_tailor.id

        # 4. Measurements pre-population
        if garment_type_id and 'measurement_line_ids' in fields_list and not res.get('measurement_line_ids'):
            garment_type = self.env['tailoring.garment.type'].browse(garment_type_id)
            if garment_type.exists() and garment_type.measurement_type_ids:
                res['measurement_line_ids'] = [
                    Command.create({
                        'measurement_type_id': m_type.id,
                        'value': 0.0,
                    })
                    for m_type in garment_type.measurement_type_ids
                ]

        return res

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # Fallback for garment_type_id from order if missing
            if not vals.get('garment_type_id') and vals.get('order_id'):
                order = self.env['tailoring.order'].browse(vals['order_id'])
                if order.exists() and order.garment_type_id:
                    vals['garment_type_id'] = order.garment_type_id.id

            # Fallback for tailor_id if missing
            if 'tailor_id' not in vals:
                default_tailor = self.env['tailoring.tailor']._get_default_tailor()
                if default_tailor:
                    vals['tailor_id'] = default_tailor.id

            vals.setdefault('price_unit', 2200.0)

            if vals.get('price_unit') and vals.get('price_unit') not in (2200.0, 2400.0, 2600.0, 2800.0, 3000.0):
                vals.setdefault('is_custom_price', True)

            # Initialize measurement lines if not supplied
            if vals.get('garment_type_id') and 'measurement_line_ids' not in vals:
                garment_type = self.env['tailoring.garment.type'].browse(vals['garment_type_id'])
                if garment_type.exists() and garment_type.measurement_type_ids:
                    vals['measurement_line_ids'] = [
                        Command.create({
                            'measurement_type_id': m_type.id,
                            'value': 0.0,
                        })
                        for m_type in garment_type.measurement_type_ids
                    ]
        lines = super().create(vals_list)
        if not self.env.context.get('skip_sync_draft_invoice'):
            orders_to_sync = lines.mapped('order_id').filtered(
                lambda o: o.invoice_id and o.invoice_id.state == 'draft'
            )
            for order in orders_to_sync:
                order.with_context(skip_sync_draft_invoice=True)._sync_draft_invoice()
        return lines

    def write(self, vals):
        res = super().write(vals)
        if not self.env.context.get('skip_sync_draft_invoice') and {'price_unit', 'quantity', 'garment_type_id'} & set(vals):
            orders_to_sync = self.mapped('order_id').filtered(
                lambda o: o.invoice_id and o.invoice_id.state == 'draft'
            )
            for order in orders_to_sync:
                order.with_context(skip_sync_draft_invoice=True)._sync_draft_invoice()
        return res

    def unlink(self):
        orders_to_sync = self.mapped('order_id').filtered(
            lambda o: o.invoice_id and o.invoice_id.state == 'draft'
        )
        res = super().unlink()
        if not self.env.context.get('skip_sync_draft_invoice'):
            for order in orders_to_sync:
                order.with_context(skip_sync_draft_invoice=True)._sync_draft_invoice()
        return res

    # ------------------------------------
    # AUTOMATIC MEASUREMENT LOADING
    # ------------------------------------

    @api.onchange('garment_type_id')
    def _onchange_garment_type_id(self):
        for line in self:
            if not line.garment_type_id:
                continue

            if not line.price_unit and not line.is_custom_price:
                line.price_unit = self.env.context.get('default_price_unit', 2200.0)

            # Auto-assign default tailor if unset
            if not line.tailor_id:
                default_tailor = self.env['tailoring.tailor']._get_default_tailor()
                if default_tailor:
                    line.tailor_id = default_tailor

            measurement_types = line.garment_type_id.measurement_type_ids
            existing_values = {
                measurement.measurement_type_id.id: measurement.value
                for measurement in line.measurement_line_ids
                if measurement.measurement_type_id
            }

            commands = [Command.clear()]
            for measurement_type in measurement_types:
                commands.append(
                    Command.create({
                        'measurement_type_id': measurement_type.id,
                        'value': existing_values.get(measurement_type.id, 0.0),
                    })
                )

            line.measurement_line_ids = commands

    # ------------------------------------
    # LOAD PREVIOUS CUSTOMER MEASUREMENTS
    # ------------------------------------

    def action_load_measurements(self):
        self.ensure_one()

        if not self.order_id or not self.garment_type_id:
            raise UserError('Please select the order and garment type.')

        measurement_types = self.garment_type_id.measurement_type_ids
        if not measurement_types:
            raise UserError('No measurements are configured for this garment type.')

        previous_line = self.search([
            ('order_id.partner_id', '=', self.order_id.partner_id.id),
            ('garment_type_id', '=', self.garment_type_id.id),
            ('id', '!=', self.id),
            ('measurement_line_ids', '!=', False),
        ], order='id desc', limit=1)

        previous_values = {}
        if previous_line:
            previous_values = {
                measurement.measurement_type_id.id: measurement.value
                for measurement in previous_line.measurement_line_ids
            }

        existing_measurements = {
            m.measurement_type_id.id: m
            for m in self.measurement_line_ids
            if m.measurement_type_id
        }
        commands = []

        for measurement_type in measurement_types:
            prev_val = previous_values.get(measurement_type.id, 0.0)
            if measurement_type.id in existing_measurements:
                existing_m = existing_measurements[measurement_type.id]
                if prev_val and (not existing_m.value or existing_m.value == 0.0):
                    commands.append(Command.update(existing_m.id, {'value': prev_val}))
            else:
                commands.append(
                    Command.create({
                        'measurement_type_id': measurement_type.id,
                        'value': prev_val,
                    })
                )

        if commands:
            self.write({'measurement_line_ids': commands})

        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }

    # ------------------------------------
    # CALCULATE SUBTOTAL & PRICE CHANGE
    # ------------------------------------

    @api.onchange('price_unit')
    def _onchange_price_unit(self):
        for line in self:
            if line.price_unit and line.price_unit not in (2200.0, 2400.0, 2600.0, 2800.0, 3000.0):
                line.is_custom_price = True
            elif line.price_unit in (2200.0, 2400.0, 2600.0, 2800.0, 3000.0) and not line.is_custom_price:
                line.is_custom_price = False

    @api.depends('quantity', 'price_unit')
    def _compute_subtotal(self):
        for line in self:
            line.price_subtotal = line.quantity * line.price_unit

    # ------------------------------------
    # VALIDATION
    # ------------------------------------

    @api.constrains('quantity', 'price_unit')
    def _check_values(self):
        for line in self:
            if line.quantity <= 0:
                raise ValidationError('Quantity must be greater than zero.')
            if line.price_unit < 0:
                raise ValidationError('Stitching price cannot be negative.')
