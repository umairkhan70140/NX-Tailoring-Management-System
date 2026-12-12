from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


class TailoringTailor(models.Model):
    _name = 'tailoring.tailor'
    _description = 'Tailoring Tailor'
    _rec_name = 'name'
    _order = 'is_default desc, name'

    name = fields.Char(
        string='Tailor Name',
        required=True,
    )

    phone = fields.Char(
        string='Phone Number',
    )

    specialization = fields.Selection([
        ('gents', 'Gents Tailor'),
        ('ladies', 'Ladies Tailor'),
        ('both', 'Both'),
    ], string='Specialization', default='both', required=True)

    active = fields.Boolean(
        string='Active',
        default=True,
    )

    is_default = fields.Boolean(
        string='Default Tailor',
        default=False,
        help='Automatically assign this tailor when creating garment order lines.',
    )

    notes = fields.Text(
        string='Notes',
    )

    @api.constrains('is_default', 'active')
    def _check_default_active(self):
        for record in self:
            if record.is_default and not record.active:
                raise ValidationError("An inactive or archived tailor cannot be set as the default tailor.")

    def _check_default_tailor_permission(self):
        if not (self.env.su or self.env.user.has_group('base.group_system') or self.env.user.has_group('nx_tailoring_management.group_tailoring_manager')):
            raise AccessError(_('Only administrators can configure the default tailor.'))

    @api.model_create_multi
    def create(self, vals_list):
        has_default = any(v.get('is_default') for v in vals_list)
        if has_default:
            self._check_default_tailor_permission()
            self.search([('is_default', '=', True)]).write({'is_default': False})
        records = super().create(vals_list)
        for record in records:
            if record.is_default and record.active:
                self.env['ir.config_parameter'].sudo().set_param(
                    'nx_tailoring_management.default_tailor_id', str(record.id)
                )
                self.env['ir.default'].sudo().set('tailoring.order.line', 'tailor_id', record.id)
        return records

    def write(self, vals):
        if 'is_default' in vals:
            self._check_default_tailor_permission()
        if vals.get('is_default'):
            self.search([('id', 'not in', self.ids), ('is_default', '=', True)]).write({'is_default': False})
        if vals.get('active') is False:
            for record in self:
                if record.is_default:
                    vals['is_default'] = False
        res = super().write(vals)
        if vals.get('is_default'):
            for record in self:
                if record.is_default and record.active:
                    self.env['ir.config_parameter'].sudo().set_param(
                        'nx_tailoring_management.default_tailor_id', str(record.id)
                    )
                    self.env['ir.default'].sudo().set('tailoring.order.line', 'tailor_id', record.id)
        elif 'is_default' in vals and not vals.get('is_default'):
            if not self.search_count([('is_default', '=', True)]):
                self.env['ir.config_parameter'].sudo().set_param(
                    'nx_tailoring_management.default_tailor_id', ''
                )
                field = self.env['ir.model.fields']._get('tailoring.order.line', 'tailor_id')
                if field:
                    self.env['ir.default'].sudo().search([('field_id', '=', field.id)]).unlink()
        return res

    @api.model
    def _get_default_tailor(self):
        """Return the active configured default tailor, or empty recordset."""
        default_val = self.env['ir.default'].sudo()._get('tailoring.order.line', 'tailor_id')
        if default_val:
            try:
                tailor = self.browse(default_val)
                if tailor.exists() and tailor.active:
                    return tailor
            except Exception:
                pass
        tailor = self.search([('is_default', '=', True), ('active', '=', True)], limit=1)
        if tailor:
            return tailor
        param = self.env['ir.config_parameter'].sudo().get_param('nx_tailoring_management.default_tailor_id')
        if param:
            try:
                tailor = self.browse(int(param))
                if tailor.exists() and tailor.active:
                    return tailor
            except (ValueError, TypeError):
                pass
        return self.browse()

