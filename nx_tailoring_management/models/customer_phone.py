"""Validate existing tailoring phone fields without affecting ordinary contacts."""
from odoo import api, models
from odoo.exceptions import ValidationError
from .phone_utils import normalize_customer_phone, legacy_local_phone, phone_identity, display_phone


class TailoringPhoneOrder(models.Model):
    _inherit = 'tailoring.order'

    @api.model_create_multi
    def create(self, vals_list):
        prepared = []
        for vals in vals_list:
            values = dict(vals)
            partner = self.env['res.partner'].browse(values.get('partner_id') or self.env.context.get('default_partner_id')).exists()
            if partner:
                partner.check_access('read')
                values.setdefault('customer_phone', legacy_local_phone(partner.phone))
            if values.get('customer_phone'):
                values['customer_phone'] = normalize_customer_phone(values['customer_phone'])
            prepared.append(values)
        return super().create(prepared)

    def formatted_customer_phone(self):
        self.ensure_one()
        return display_phone(self.customer_phone)


class TailoringPhoneContact(models.Model):
    _inherit = 'res.partner'

    @api.model
    @api.readonly
    def name_search(self, name='', domain=None, operator='ilike', limit=100):
        if name and self.env.context.get('default_is_tailoring_customer') and operator in ('ilike', 'like', '=ilike', '=like', '='):
            try:
                number = normalize_customer_phone(name)
            except ValidationError:
                pass
            else:
                domain = list(domain or []) + ['|', ('display_name', operator, name), ('tailoring_phone_key', '=', phone_identity(number))]
                return super().name_search('', domain, operator='ilike', limit=limit)
        return super().name_search(name, domain, operator, limit)

    @api.model_create_multi
    def create(self, vals_list):
        prepared = []
        for vals in vals_list:
            values = dict(vals)
            if (values.get('is_tailoring_customer') or self.env.context.get('default_is_tailoring_customer')) and values.get('phone'):
                values['phone'] = normalize_customer_phone(values['phone'])
            prepared.append(values)
        return super().create(prepared)

    def write(self, vals):
        with self.env.cr.savepoint():
            for partner in self:
                values = dict(vals)
                if vals.get('is_tailoring_customer', partner.is_tailoring_customer) and ('phone' in vals or not partner.is_tailoring_customer):
                    phone = vals.get('phone', legacy_local_phone(partner.phone))
                    values['phone'] = normalize_customer_phone(phone)
                super(TailoringPhoneContact, partner).write(values)
        return True

    def formatted_tailoring_phone(self):
        self.ensure_one()
        return display_phone(self.phone)
