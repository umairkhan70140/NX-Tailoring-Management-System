from odoo import api, fields, models, _


class TailoringCutter(models.Model):
    _name = 'tailoring.cutter'
    _description = 'Workshop Cutter Profile'
    _rec_name = 'name'
    _order = 'name'

    name = fields.Char(
        string='Cutter Name',
        required=True,
        index=True,
    )

    code = fields.Char(
        string='Cutter Reference / ID',
        readonly=True,
        copy=False,
        default='New',
    )

    phone = fields.Char(
        string='Phone Number',
    )

    street = fields.Char(
        string='Street Address',
    )

    street2 = fields.Char(
        string='Street Address 2',
    )

    city = fields.Char(
        string='City',
    )

    specialization = fields.Selection([
        ('gents', 'Gents Cutter'),
        ('ladies', 'Ladies Cutter'),
        ('both', 'Both (Gents & Ladies)'),
    ], string='Specialization', default='both', required=True)

    active = fields.Boolean(
        string='Active',
        default=True,
    )

    notes = fields.Text(
        string='Notes',
        help='Workshop details, cutting table, knife/scissor preferences, availability...',
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('code', 'New') == 'New':
                vals['code'] = self.env['ir.sequence'].next_by_code('tailoring.cutter') or _('New')
        return super().create(vals_list)

