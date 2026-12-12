import re

from odoo import api, models


class TailoringHeaderSearch(models.Model):
    _inherit = 'tailoring.order'

    @api.model
    def search_header_records(self, query, limit=8):
        """Search tailoring orders and customers for the header search bar.

        Uses the caller's environment so standard ACLs, record rules, and
        company boundaries apply automatically.
        """
        term = (query or '').strip()
        if not term:
            return {'orders': [], 'customers': []}

        per_group_limit = max(1, min(int(limit or 8), 15))
        digits = re.sub(r'\D', '', term)

        order_domain = [
            '|', '|', '|',
            ('name', 'ilike', term),
            ('customer_name', 'ilike', term),
            ('customer_phone', 'ilike', term),
            ('customer_id_code', 'ilike', term),
        ]
        if digits and digits != term:
            order_domain = ['|'] + order_domain + [('customer_phone', 'ilike', digits)]

        orders = self.search(order_domain, order='id desc', limit=per_group_limit)
        order_results = [
            {
                'id': order.id,
                'res_model': 'tailoring.order',
                'title': order.name,
                'subtitle': ' · '.join(
                    part for part in [order.customer_name, order.customer_phone] if part
                ),
                'badge': dict(order._fields['state'].selection).get(order.state, '')
                if 'state' in order._fields else '',
            }
            for order in orders
        ]

        Partner = self.env['res.partner']
        partner_domain = [
            ('is_tailoring_customer', '=', True),
            '|', '|',
            ('name', 'ilike', term),
            ('tailoring_customer_id', 'ilike', term),
            ('phone', 'ilike', term),
        ]
        if digits:
            partner_domain = [
                ('is_tailoring_customer', '=', True),
                '|', '|', '|',
                ('name', 'ilike', term),
                ('tailoring_customer_id', 'ilike', term),
                ('phone', 'ilike', term),
                ('tailoring_phone_key', 'ilike', digits),
            ]

        customers = Partner.search(partner_domain, order='name asc', limit=per_group_limit)
        customer_results = [
            {
                'id': partner.id,
                'res_model': 'res.partner',
                'title': partner.name,
                'subtitle': ' · '.join(
                    part for part in [
                        f'ID: {partner.tailoring_customer_id}' if partner.tailoring_customer_id else '',
                        partner.formatted_tailoring_phone() if hasattr(partner, 'formatted_tailoring_phone') else (partner.phone or ''),
                    ] if part
                ),
                'badge': 'Customer',
            }
            for partner in customers
        ]

        return {
            'orders': order_results,
            'customers': customer_results,
        }
