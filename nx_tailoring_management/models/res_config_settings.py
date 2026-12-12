from odoo import _, api, fields, models
from odoo.exceptions import UserError


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    default_tailor_id = fields.Many2one(
        'tailoring.tailor',
        string='Default Assigned Tailor',
        default_model='tailoring.order.line',
        domain="[('active', '=', True)]",
        help="Default tailor automatically selected when creating garment order lines.",
    )

    tailoring_currency_id = fields.Many2one(
        'res.currency',
        string='Tailoring Currency',
        domain="[('active', '=', True)]",
        help="Default currency for new orders in this company. Existing orders and accounting currencies are preserved.",
    )

    @api.model
    def get_values(self):
        res = super().get_values()
        if not res.get('default_tailor_id'):
            tailor = self.env['tailoring.tailor']._get_default_tailor()
            if tailor:
                res['default_tailor_id'] = tailor.id

        currency = self.env['tailoring.order']._get_tailoring_currency(self.company_id or self.env.company, strict=False)
        res['tailoring_currency_id'] = currency.id if currency else False
        return res

    def set_values(self):
        for record in self:
            if record.tailoring_currency_id and not record.tailoring_currency_id.active:
                raise UserError(_('Activate the currency in Accounting before selecting it for new tailoring orders.'))
        super().set_values()
        for record in self:
            if record.default_tailor_id:
                record.default_tailor_id.write({'is_default': True})
                self.env['tailoring.tailor'].search([
                    ('id', '!=', record.default_tailor_id.id),
                    ('is_default', '=', True)
                ]).write({'is_default': False})
                self.env['ir.config_parameter'].sudo().set_param(
                    'nx_tailoring_management.default_tailor_id',
                    str(record.default_tailor_id.id),
                )
                self.env['ir.default'].sudo().set(
                    'tailoring.order.line', 'tailor_id', record.default_tailor_id.id
                )
            else:
                self.env['tailoring.tailor'].search([('is_default', '=', True)]).write({'is_default': False})
                self.env['ir.config_parameter'].sudo().set_param(
                    'nx_tailoring_management.default_tailor_id',
                    '',
                )
                field = self.env['ir.model.fields']._get('tailoring.order.line', 'tailor_id')
                if field:
                    self.env['ir.default'].sudo().search([('field_id', '=', field.id)]).unlink()

            if record.tailoring_currency_id:
                company = record.company_id or self.env.company
                company.check_access('write')
                self.env['ir.config_parameter'].sudo().set_param(
                    'nx_tailoring_management.tailoring_currency_id.%s' % company.id,
                    str(record.tailoring_currency_id.id),
                )
