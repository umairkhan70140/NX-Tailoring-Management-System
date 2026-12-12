"""Customer masters reuse contacts; order details remain independent snapshots."""
import logging
import unicodedata
from collections import Counter

from lxml import etree
from odoo import _, api, fields, models, Command
from odoo.exceptions import UserError, ValidationError
from odoo.tools import SQL

from .phone_utils import phone_identity

_logger = logging.getLogger(__name__)
HISTORY_CONTEXT = {'active_test': False, 'include_cancelled': True, 'hide_cancelled': False}


def phone_key(phone):
    return phone_identity(phone)


def name_key(name):
    return ' '.join((name or '').casefold().split())


class Customer(models.Model):
    _inherit = 'res.partner'

    is_tailoring_customer = fields.Boolean(string='Tailoring Customer', index=True, copy=False)
    tailoring_customer_id = fields.Char(string='Customer ID', compute='_compute_tailoring_phone', store=True, index=True)
    tailoring_phone_key = fields.Char(compute='_compute_tailoring_phone', store=True, index=True)
    tailoring_department = fields.Selection([('gents', 'Gents'), ('ladies', 'Ladies'), ('both', 'Both')], string='Department Preference')
    tailoring_order_ids = fields.One2many('tailoring.order', 'partner_id', string='Order History', context=HISTORY_CONTEXT)
    tailoring_profile_ids = fields.One2many('tailoring.customer.measurement.profile', 'partner_id', string='Measurement Revisions')
    tailoring_order_count = fields.Integer(string='Total Orders', compute='_compute_tailoring_history')
    tailoring_suit_count = fields.Integer(string='Total Suit Sets', compute='_compute_tailoring_history')
    tailoring_garment_count = fields.Integer(string='Total Individual Garments', compute='_compute_tailoring_history')
    tailoring_active_count = fields.Integer(string='Active Orders', compute='_compute_tailoring_history')
    tailoring_pending_count = fields.Integer(string='Pending Orders', compute='_compute_tailoring_history')
    tailoring_stitching_count = fields.Integer(string='Currently Stitching', compute='_compute_tailoring_history')
    tailoring_done_count = fields.Integer(string='Completed Orders', compute='_compute_tailoring_history')
    tailoring_delivered_count = fields.Integer(string='Delivered Orders', compute='_compute_tailoring_history')
    tailoring_cancelled_count = fields.Integer(string='Cancelled Orders', compute='_compute_tailoring_history')
    tailoring_profile_count = fields.Integer(string='Measurement Profiles', compute='_compute_tailoring_history')
    tailoring_latest_order_id = fields.Many2one(
        'tailoring.order',
        string='Latest Order',
        compute='_compute_tailoring_history',
        search='_search_tailoring_latest_order_id',
    )
    tailoring_latest_order_state = fields.Selection(
        selection=lambda self: self.env['tailoring.order']._fields['state'].selection,
        string='Latest Order Status',
        compute='_compute_tailoring_history',
        search='_search_tailoring_latest_order_state',
        readonly=True,
    )
    tailoring_latest_profile_ids = fields.Many2many(
        'tailoring.customer.measurement.profile', string='Latest Measurements', compute='_compute_tailoring_history')
    tailoring_currency_id = fields.Many2one('res.currency', compute='_compute_tailoring_history')
    tailoring_total_ordered = fields.Monetary(string='Total Amount Ordered', currency_field='tailoring_currency_id', compute='_compute_tailoring_history')
    tailoring_total_paid = fields.Monetary(string='Total Settled (Accounting)', currency_field='tailoring_currency_id', compute='_compute_tailoring_history')
    tailoring_cash_paid = fields.Monetary(string='Total Amount Paid', currency_field='tailoring_currency_id', compute='_compute_tailoring_history')
    tailoring_outstanding = fields.Monetary(string='Outstanding Posted Invoices', currency_field='tailoring_currency_id', compute='_compute_tailoring_history')
    tailoring_remaining_balance = fields.Monetary(string='Remaining Balance', currency_field='tailoring_currency_id', compute='_compute_tailoring_history')
    tailoring_invoice_count = fields.Integer(string='Tailoring Invoices', compute='_compute_tailoring_history')
    tailoring_payment_count = fields.Integer(string='Tailoring Payments', compute='_compute_tailoring_history')

    @api.depends('phone')
    def _compute_tailoring_phone(self):
        for customer in self:
            key = phone_key(customer.phone)
            customer.tailoring_phone_key = key
            digits = ''.join(str(unicodedata.decimal(c)) for c in (customer.phone or '') if c.isdecimal())
            customer.tailoring_customer_id = digits[-4:] if len(digits) >= 4 else False

    @api.constrains('phone', 'is_tailoring_customer')
    def _check_tailoring_phone(self):
        for customer in self:
            if customer.is_tailoring_customer and not phone_key(customer.phone):
                raise ValidationError(_('A tailoring customer needs a phone number.'))

    def _tailoring_orders(self):
        return self.env['tailoring.order'].with_context(**HISTORY_CONTEXT).search([('partner_id', 'in', self.ids)])

    @api.model
    def _get_tailoring_currency(self):
        return self.env['tailoring.order']._get_tailoring_currency(strict=False)

    def _tailoring_invoices(self, orders=None):
        orders = self._tailoring_orders() if orders is None else orders
        Move = self.env['account.move']
        moves = Move.search(['|', ('tailoring_order_id', 'in', orders.ids), ('id', 'in', orders.invoice_id.ids)])
        # Credit notes inherit the original invoice history even without a direct order link.
        return moves | Move.search([('reversed_entry_id', 'in', moves.ids), ('move_type', '=', 'out_refund')])

    def _tailoring_payments(self, invoices=None):
        invoices = self._tailoring_invoices() if invoices is None else invoices
        return invoices.matched_payment_ids | invoices.reconciled_payment_ids | invoices.origin_payment_id

    def _search_tailoring_latest_order_id(self, operator, value):
        if operator not in ('=', '!=', 'in', 'not in'):
            return [('id', '=', False)]
        visible_orders = self.env['tailoring.order'].with_context(**HISTORY_CONTEXT)
        visible_orders.check_access('read')
        visible_sql = visible_orders._search([]).select()
        self.env['res.partner'].flush_model()
        self.env['tailoring.order'].flush_model(['partner_id', 'order_date'])
        target_ids = []
        has_false = False
        if isinstance(value, (list, tuple, set)) or (hasattr(value, '__iter__') and not isinstance(value, (str, bytes))):
            for v in value:
                if not v:
                    has_false = True
                elif hasattr(v, 'id'):
                    target_ids.append(v.id)
                elif isinstance(v, int):
                    target_ids.append(v)
        elif hasattr(value, 'id'):
            if value.id:
                target_ids = [value.id]
            else:
                has_false = True
        elif isinstance(value, int) and not isinstance(value, bool):
            target_ids = [value]
        elif not value:
            has_false = True

        positive = operator in ('=', 'in')
        if not target_ids and has_false:
            query = """
                SELECT res_partner.id FROM res_partner
                WHERE NOT EXISTS (
                    SELECT 1 FROM tailoring_order WHERE tailoring_order.partner_id = res_partner.id AND tailoring_order.id IN (%s)
                )
            """
            self.env.cr.execute(SQL(query, visible_sql))
            partner_ids = [row[0] for row in self.env.cr.fetchall()]
            return [('id', 'in' if positive else 'not in', partner_ids)]

        query = """
            WITH latest AS (
                SELECT DISTINCT ON (partner_id) id AS order_id, partner_id
                FROM tailoring_order
                WHERE partner_id IS NOT NULL AND id IN (%s)
                ORDER BY partner_id, order_date DESC NULLS LAST, id DESC
            )
            SELECT partner_id FROM latest WHERE order_id IN %s
        """
        self.env.cr.execute(SQL(query, visible_sql, tuple(target_ids) if target_ids else (0,)))
        partner_ids = [row[0] for row in self.env.cr.fetchall()]
        if has_false:
            query_no_order = """
                SELECT res_partner.id FROM res_partner
                WHERE NOT EXISTS (
                    SELECT 1 FROM tailoring_order WHERE tailoring_order.partner_id = res_partner.id AND tailoring_order.id IN (%s)
                )
            """
            self.env.cr.execute(SQL(query_no_order, visible_sql))
            partner_ids.extend(row[0] for row in self.env.cr.fetchall())
        return [('id', 'in' if positive else 'not in', partner_ids)]

    def _search_tailoring_latest_order_state(self, operator, value):
        if operator in ('=', '!=', 'in', 'not in', 'like', 'ilike'):
            visible_orders = self.env['tailoring.order'].with_context(**HISTORY_CONTEXT)
            visible_orders.check_access('read')
            visible_sql = visible_orders._search([]).select()
            self.env['res.partner'].flush_model()
            self.env['tailoring.order'].flush_model(['partner_id', 'order_date', 'state'])
            states = []
            has_false = False
            if isinstance(value, (list, tuple, set)) or (hasattr(value, '__iter__') and not isinstance(value, (str, bytes))):
                for v in value:
                    if not v:
                        has_false = True
                    else:
                        states.append(str(v))
            elif value:
                states = [str(value)]
            else:
                has_false = True

            positive = operator in ('=', 'in', 'like', 'ilike')
            if not states and has_false:
                query = """
                    SELECT res_partner.id FROM res_partner
                    WHERE NOT EXISTS (
                        SELECT 1 FROM tailoring_order WHERE tailoring_order.partner_id = res_partner.id AND tailoring_order.id IN (%s)
                    )
                """
                self.env.cr.execute(SQL(query, visible_sql))
                partner_ids = [row[0] for row in self.env.cr.fetchall()]
                return [('id', 'in' if positive else 'not in', partner_ids)]

            query = """
                WITH latest AS (
                    SELECT DISTINCT ON (partner_id) id AS order_id, partner_id, state
                    FROM tailoring_order
                    WHERE partner_id IS NOT NULL AND id IN (%s)
                    ORDER BY partner_id, order_date DESC NULLS LAST, id DESC
                )
                SELECT partner_id FROM latest WHERE state IN %s
            """
            self.env.cr.execute(SQL(query, visible_sql, tuple(states) if states else ('',)))
            partner_ids = [row[0] for row in self.env.cr.fetchall()]
            if has_false:
                query_no_order = """
                    SELECT res_partner.id FROM res_partner
                    WHERE NOT EXISTS (
                        SELECT 1 FROM tailoring_order WHERE tailoring_order.partner_id = res_partner.id AND tailoring_order.id IN (%s)
                    )
                """
                self.env.cr.execute(SQL(query_no_order, visible_sql))
                partner_ids.extend(row[0] for row in self.env.cr.fetchall())
            return [('id', 'in' if positive else 'not in', partner_ids)]

        return [('id', '=', False)]

    @api.depends_context('company', 'uid')
    def _compute_tailoring_history(self):
        orders = self._tailoring_orders()
        for customer in self:
            history = orders.filtered(lambda o: o.partner_id == customer)
            valid = history.filtered(lambda o: o.state != 'cancelled')
            counts = Counter(history.mapped('state'))
            customer.tailoring_order_count = len(history)
            customer.tailoring_suit_count = sum(valid.mapped('customer_suit_count'))
            customer.tailoring_garment_count = sum(valid.mapped('customer_garment_count'))
            customer.tailoring_active_count = sum(counts[s] for s in ('pending', 'stitching', 'done'))
            for state in ('pending', 'stitching', 'done', 'delivered', 'cancelled'):
                customer['tailoring_' + state + '_count'] = counts[state]
            if not self.env.context.get('skip_measurement_profile_sync'):
                customer._sync_customer_measurement_profiles()
            customer.tailoring_profile_count = len(customer.tailoring_profile_ids)
            latest_order = history.sorted(lambda o: (o.order_date, o.id), reverse=True)[:1]
            customer.tailoring_latest_order_id = latest_order
            customer.tailoring_latest_order_state = latest_order.state if latest_order else False
            latest_profiles, seen = [], set()
            for profile in customer.tailoring_profile_ids.sorted('id', reverse=True):
                key = (profile.garment_type_id.id, profile.gender, profile.measurement_profile_id.id)
                if key not in seen:
                    latest_profiles.append(profile.id)
                    seen.add(key)
            customer.tailoring_latest_profile_ids = self.env['tailoring.customer.measurement.profile'].browse(latest_profiles)
            tailoring_curr = self._get_tailoring_currency()
            customer.tailoring_currency_id = tailoring_curr
            currency = tailoring_curr
            customer.tailoring_total_ordered = sum(
                (o.currency_id or o.company_id.currency_id)._convert(
                    o.amount_total, currency, o.company_id, o.order_date or fields.Date.context_today(self))
                for o in valid)
            customer.tailoring_total_paid = customer.tailoring_cash_paid = customer.tailoring_outstanding = 0
            customer.tailoring_remaining_balance = 0
            customer.tailoring_invoice_count = customer.tailoring_payment_count = 0
            if self.env['account.move'].has_access('read'):
                invoices = customer._tailoring_invoices(history)
                customer.tailoring_invoice_count = len(invoices)
                payments = customer._tailoring_payments(invoices) if self.env['account.payment'].has_access('read') else self.env['account.payment']
                customer.tailoring_payment_count = len(payments)
                # Signed company-currency totals net refunds; drafts/cancelled moves
                # and manually entered advances never masquerade as posted payments.
                posted = invoices.filtered(lambda m: m.state == 'posted' and m.move_type in ('out_invoice', 'out_refund'))
                customer.tailoring_total_paid = sum(m.company_currency_id._convert(
                    m.amount_total_signed - m.amount_residual_signed, currency, m.company_id, m.date) for m in posted)
                customer.tailoring_outstanding = sum(m.company_currency_id._convert(
                    m.amount_residual_signed, currency, m.company_id, m.date) for m in posted)
                payment_moves = set(payments.move_id.ids)
                paid = 0
                for line in posted.line_ids.filtered(lambda l: l.account_id.account_type == 'asset_receivable'):
                    for partial in line.matched_credit_ids | line.matched_debit_ids:
                        debit = partial.debit_move_id == line
                        counterpart = partial.credit_move_id if debit else partial.debit_move_id
                        if counterpart.move_id.id in payment_moves:
                            line_curr = line.company_currency_id
                            paid += line_curr._convert(
                                partial.amount if debit else -partial.amount, currency,
                                line.company_id, partial.max_date)

                valid_invoices = customer._tailoring_invoices(valid)
                posted_valid = valid_invoices.filtered(lambda m: m.state == 'posted' and m.move_type in ('out_invoice', 'out_refund'))
                invoiced_order_ids = set(posted_valid.filtered(lambda m: m.move_type == 'out_invoice').tailoring_order_id.ids) | set(valid.filtered(lambda o: o.invoice_id and o.invoice_id.state == 'posted').ids)
                unposted_advances = sum(
                    (o.currency_id or o.company_id.currency_id)._convert(
                        o.advance_payment, currency, o.company_id, o.order_date or fields.Date.context_today(self))
                    for o in valid if o.id not in invoiced_order_ids
                )
                customer.tailoring_cash_paid = paid + unposted_advances if unposted_advances else paid
                customer.tailoring_remaining_balance = sum(
                    (order.currency_id or order.company_id.currency_id)._convert(order.remaining_balance, currency, order.company_id,
                                               order.order_date or fields.Date.context_today(self))
                    for order in valid)
            else:
                total_paid = sum(
                    (o.currency_id or o.company_id.currency_id)._convert(
                        o.sudo()._paid_amount_in_order_currency(), currency, o.company_id, o.order_date or fields.Date.context_today(self))
                    for o in valid
                )
                customer.tailoring_cash_paid = total_paid
                customer.tailoring_remaining_balance = sum(
                    (order.currency_id or order.company_id.currency_id)._convert(order.remaining_balance, currency, order.company_id,
                                               order.order_date or fields.Date.context_today(self))
                    for order in valid)

    def _history_action(self, model, domain, title, context=None):
        return {'type': 'ir.actions.act_window', 'name': title, 'res_model': model,
                'view_mode': 'list,form', 'domain': domain,
                'context': {**HISTORY_CONTEXT, **(context or {})}}

    def action_tailoring_orders(self):
        self.ensure_one()
        return self._history_action('tailoring.order', [('partner_id', '=', self.id)], _('Customer Orders'))

    def action_open_customer_list(self):
        return {'type': 'ir.actions.act_window', 'name': _('Customers'), 'res_model': 'res.partner',
                'views': [(self.env.ref('nx_tailoring_management.view_tailoring_customer_list').id, 'list'),
                          (self.env.ref('nx_tailoring_management.view_tailoring_customer_form').id, 'form')],
                'domain': [('is_tailoring_customer', '=', True)],
                'context': {'default_is_tailoring_customer': True,
                            'search_view_ref': 'nx_tailoring_management.view_tailoring_customer_search'}}

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type == 'form' and arch.get('js_class') == 'tailoring_customer_profile_form':
            # partner_autocomplete also rewrites nested fields named "name".
            # These are order references, not contact autocomplete inputs.
            for node in arch.xpath(".//field[@name='tailoring_order_ids']/list/field[@name='name']"):
                node.set('widget', 'tailoring_customer_order_link')
        return arch, view

    def action_print_customer_measurements(self):
        self.ensure_one()
        self.check_access('read')
        if not self.tailoring_latest_profile_ids:
            raise UserError(_('No reusable measurements have been saved for this customer.'))
        return self.env.ref('nx_tailoring_management.action_customer_measurement_sheet').report_action(self)

    def action_tailoring_measurements(self):
        self.ensure_one()
        return self._history_action('tailoring.customer.measurement.profile', [('partner_id', '=', self.id)], _('Customer Measurements'))

    def action_tailoring_invoices(self):
        self.ensure_one()
        return self._history_action('account.move', [('id', 'in', self._tailoring_invoices().ids)], _('Customer Tailoring Invoices'))

    def action_tailoring_payments(self):
        self.ensure_one()
        return self._history_action('account.payment', [('id', 'in', self._tailoring_payments().ids)], _('Customer Tailoring Payments'))

    def action_latest_tailoring_order(self):
        self.ensure_one()
        order = self._tailoring_orders().sorted(lambda o: (o.order_date, o.id), reverse=True)[:1]
        if not order:
            raise UserError(_('This customer has no tailoring orders yet.'))
        return {'type': 'ir.actions.act_window', 'res_model': 'tailoring.order', 'res_id': order.id, 'view_mode': 'form', 'context': HISTORY_CONTEXT}

    def action_create_tailoring_order(self):
        self.ensure_one()
        if not self.active:
            raise UserError(_('Unarchive the customer before creating a new order.'))
        return {'type': 'ir.actions.act_window', 'name': _('New Tailoring Order'),
                'res_model': 'tailoring.order', 'view_mode': 'form',
                'context': {'default_partner_id': self.id, 'default_customer_name': self.name,
                            'default_customer_phone': self.phone, 'default_gender': self.tailoring_department or False,
                            'default_order_date': fields.Date.to_string(fields.Date.context_today(self)),
                            'default_delivery_date': False, 'default_state': 'pending'}}

    def action_add_customer_measurement(self):
        self.ensure_one()
        return self.action_create_tailoring_order()

    def _sync_customer_measurement_profiles(self):
        """Synchronize saved order measurements into customer measurement profiles."""
        for customer in self:
            if not customer.id:
                continue
            lines = self.env['tailoring.order.line'].search([
                ('order_id.partner_id', '=', customer.id),
                ('order_id.state', '!=', 'cancelled'),
                ('measurement_line_ids.value', '>', 0),
            ], order='id asc')
            for line in lines:
                if hasattr(line, '_sync_to_customer_measurement_profile'):
                    line._sync_to_customer_measurement_profile()

    def action_repeat_order(self):
        self.ensure_one()
        if not self.active:
            raise UserError(_('Unarchive the customer before creating a new order.'))
        source_order = self.tailoring_order_ids.filtered(lambda o: o.state == 'delivered').sorted('id', reverse=True)[:1]
        if not source_order:
            source_order = self.tailoring_order_ids.filtered(lambda o: o.state != 'cancelled').sorted('id', reverse=True)[:1]
        if not source_order:
            raise UserError(_('This customer has no previous tailoring orders to repeat. Use "New Tailoring Order" to create their first order.'))
        return source_order._create_repeat_order()


class GarmentType(models.Model):
    _inherit = 'tailoring.garment.type'
    counts_as_suit = fields.Boolean(string='Counts as a Suit Set', help='Count each ordered quantity as one complete suit set. Independent of individual garment quantity.')

    @api.model
    def _initialize_suit_classification(self):
        for xml_name in ('garment_shalwar_kameez_gents', 'garment_shalwar_kameez_ladies'):
            garment = self.env.ref('nx_tailoring_management.' + xml_name, raise_if_not_found=False)
            if garment:
                garment.counts_as_suit = True


class TailoringOrder(models.Model):
    _inherit = 'tailoring.order'

    partner_id = fields.Many2one(readonly=False)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company, required=True, readonly=True, index=True)
    customer_garment_count = fields.Integer(string='Garment Quantity', compute='_compute_customer_quantities', store=True)
    customer_suit_count = fields.Integer(string='Suit Sets', compute='_compute_customer_quantities', store=True)

    @api.depends('order_line_ids.quantity', 'order_line_ids.garment_type_id.counts_as_suit')
    def _compute_customer_quantities(self):
        for order in self:
            order.customer_garment_count = sum(order.order_line_ids.mapped('quantity'))
            order.customer_suit_count = sum(line.quantity for line in order.order_line_ids if line.garment_type_id.counts_as_suit)

    @api.model
    def _find_customer_partner(self, customer_name, customer_phone, existing_partner=False):
        name, key = name_key(customer_name), phone_key(customer_phone)
        if not name:
            raise UserError(_('Please enter the customer name.'))
        if not key:
            raise UserError(_('Please enter the customer phone.'))
        Partner = self.env['res.partner'].with_context(active_test=False)
        # Serialize creation of the same full phone/name without making phone or
        # last-four IDs unique (families may share a phone).
        self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', ['nx.customer:' + key + ':' + name])
        if existing_partner:
            partner = existing_partner
            if name_key(partner.name) != name or phone_key(partner.phone) != key:
                partner.write({'name': customer_name.strip(), 'phone': customer_phone.strip()})
        else:
            candidates = Partner.search([('tailoring_phone_key', '=', key)]).filtered(lambda p: name_key(p.name) == name)
            if len(candidates) > 1:
                raise UserError(_('Several contacts match this full phone and name. Select the correct Customer Profile; no contacts were merged.'))
            partner = candidates or Partner.create({'name': customer_name.strip(), 'phone': customer_phone.strip(), 'customer_rank': 1})
        if not partner.active:
            raise UserError(_('This customer is archived. Unarchive the correct Customer Profile first.'))
        if not partner.is_tailoring_customer:
            partner.is_tailoring_customer = True
        return partner

    def _get_customer_partner(self):
        self.ensure_one()
        return self.partner_id or super()._get_customer_partner()

    @api.onchange('partner_id')
    def _onchange_tailoring_customer(self):
        for order in self:
            if order.partner_id and not order._origin.id:
                order.customer_name = order.partner_id.name
                order.customer_phone = order.partner_id.phone
                order.gender = order.partner_id.tailoring_department or order.gender

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            partner = self.env['res.partner'].browse(vals.get('partner_id') or self.env.context.get('default_partner_id')).exists()
            if partner:
                vals.setdefault('customer_name', partner.name)
                vals.setdefault('customer_phone', partner.phone)
                if name_key(vals['customer_name']) != name_key(partner.name) or phone_key(vals['customer_phone']) != phone_key(partner.phone):
                    raise ValidationError(_('Customer details must match the selected profile. Clear the profile to register a different customer.'))
                vals['partner_id'] = partner.id
        return super().create(vals_list)

    def write(self, vals):
        self._check_delivered_edit(vals)
        if 'partner_id' in vals and not self.env.context.get('skip_tailoring_partner_sync'):
            for order in self:
                if order.partner_id.id != vals['partner_id']:
                    raise UserError(_('Customer identity on a saved order is preserved. Create a new order for another customer.'))
        return super().write(vals)

    def _check_delivered_edit(self, vals=None):
        if self.ids:
            # Serialize child edits with delivery; re-read state after waiting.
            self.flush_recordset(['state'])
            self.env.cr.execute('SELECT id FROM tailoring_order WHERE id = ANY(%s) ORDER BY id FOR UPDATE', [self.ids])
            self.invalidate_recordset(['state'])
        if self.filtered(lambda o: o.state == 'delivered'):
            if vals is None or set(vals) - {'active'}:
                raise UserError(_('Delivered orders are historical records and cannot be edited. Use Create Repeat Order instead.'))

    def action_customer_profile(self):
        self.ensure_one()
        if not self.partner_id:
            raise UserError(_('This historical order needs a verified customer link.'))
        return {'type': 'ir.actions.act_window', 'res_model': 'res.partner', 'res_id': self.partner_id.id,
                'views': [(self.env.ref('nx_tailoring_management.view_tailoring_customer_form').id, 'form')]}

    def action_open_history_order(self):
        self.ensure_one()
        self.check_access('read')
        return {'type': 'ir.actions.act_window', 'name': self.name, 'res_model': self._name,
                'res_id': self.id, 'views': [(False, 'form')], 'context': HISTORY_CONTEXT}

    def action_repeat_order(self):
        self.ensure_one()
        if self.state != 'delivered':
            raise UserError(_('Create Repeat Order is available on Delivered orders.'))
        return self._create_repeat_order()

    def _create_repeat_order(self):
        self.ensure_one()
        self.check_access('read')
        partner = self.partner_id
        if not partner and self.customer_name and self.customer_phone:
            partner = self._find_customer_partner(self.customer_name, self.customer_phone)

        today = fields.Date.context_today(self)
        # Repeat orders require a newly selected delivery date; start with empty delivery date
        delivery_date = False

        target_currency = self._get_tailoring_currency(self.company_id)
        order_vals = {
            'company_id': self.company_id.id,
            'partner_id': partner.id if partner else False,
            'customer_name': self.customer_name or (partner.name if partner else False),
            'customer_phone': self.customer_phone or (partner.phone if partner else False),
            'gender': self.gender or (partner.tailoring_department if partner else 'both'),
            'currency_id': target_currency.id,
            'order_date': today,
            'delivery_date': delivery_date,
            'state': 'pending',
            'suit_details': self.suit_details or False,
            'advance_payment': 0.0,
        }

        new_lines_vals = []
        for source_line in self.order_line_ids:
            # 1. Measurements
            measurement_commands = []
            for m in source_line.measurement_line_ids:
                measurement_commands.append(Command.create({
                    'measurement_type_id': m.measurement_type_id.id,
                    'value': m.value,
                    'input_text': m.input_text, 'input_unit': m.input_unit,
                    **({'measurement_2': m.measurement_2, 'measurement_3': m.measurement_3} if m.classic_row or m.measurement_2 else {}),
                    'unit': m.unit or m.measurement_type_id.unit or 'inch',
                    'template_line_id': m.template_line_id.id if m.template_line_id else False,
                    'group_id': m.group_id.id if m.group_id else False,
                    'label_snapshot': m.label_snapshot,
                    'urdu_snapshot': m.urdu_snapshot,
                    'group_name_snapshot': m.group_name_snapshot,
                    'group_urdu_snapshot': m.group_urdu_snapshot,
                    'selected': m.selected,
                }))

            # 2. Style Answers
            style_commands = []
            for ans in source_line.style_answer_ids:
                style_commands.append(Command.create({
                    'option_id': ans.option_id.id,
                    'choice_id': ans.choice_id.id if ans.choice_id else False,
                    'question_label': ans.question_label,
                    'choice_label': ans.choice_label,
                }))

            # 3. Fabric Components: Copy historical fabric details
            fabric_commands = []
            for fabric in source_line.fabric_line_ids.filtered(lambda row: not row._is_unused_requirement_placeholder()):
                fabric_commands.append(Command.create({
                    'name': fabric.name,
                    'brand_id': fabric.brand_id.id if fabric.brand_id else False,
                    'fabric_name': fabric.fabric_name or False,
                    'product_id': fabric.product_id.id if fabric.product_id else False,
                    'fabric_type_id': fabric.fabric_type_id.id if fabric.fabric_type_id else False,
                    'color_id': fabric.color_id.id if fabric.color_id else False,
                    'custom_color': fabric.custom_color or False,
                    'pattern_id': fabric.pattern_id.id if fabric.pattern_id else False,
                    'custom_pattern': fabric.custom_pattern or False,
                    'fabric_source': fabric.fabric_source or 'customer',
                    'custom_source_name': fabric.custom_source_name or False,
                    'suggested_length': fabric.suggested_length,
                    'length_unit': fabric.length_unit or 'meter',
                    'width_preset_id': fabric.width_preset_id.id if fabric.width_preset_id else False,
                    'width': fabric.width,
                    'width_unit': fabric.width_unit or 'inch',
                    'condition': fabric.condition or 'good',
                    'status': 'pending',
                    'length_received': 0.0,
                    'cutting_status': 'pending',
                    'cutting_suitability': 'not_reviewed',
                    'cutting_confirmed': False,
                    'cutter_id': False,
                    'tailor_id': False,
                    # Keep cutting-only rows operational: they need no fabric color.
                    'registration_origin': fabric.registration_origin or 'generated',
                }))

            line_vals = {
                'sequence': source_line.sequence,
                'garment_type_id': source_line.garment_type_id.id,
                'product_id': source_line.product_id.id if source_line.product_id else False,
                'quantity': source_line.quantity or 1,
                'price_unit': (self.currency_id or self.company_id.currency_id)._convert(
                    source_line.price_unit, target_currency, self.company_id, today),
                'is_custom_price': source_line.is_custom_price,
                # Fresh assignment required: do not automatically reuse previous tailor
                'tailor_id': False,
                'notes': source_line.notes or False,
                'measurement_lang': source_line.measurement_lang or 'en',
                'measurement_profile_id': source_line.measurement_profile_id.id if source_line.measurement_profile_id else False,
                'measurement_source_line_id': source_line.id,
                'customer_measurement_revision_id': source_line.customer_measurement_revision_id.id if source_line.customer_measurement_revision_id else False,
                'measurement_line_ids': measurement_commands,
                'style_answer_ids': style_commands,
                'fabric_line_ids': fabric_commands,
            }
            line_vals.update(source_line._classic_copy_values())
            new_lines_vals.append(Command.create(line_vals))

        if new_lines_vals:
            order_vals['order_line_ids'] = new_lines_vals

        new_order = self.env['tailoring.order'].create(order_vals)

        return {
            'type': 'ir.actions.act_window',
            'name': _('Repeat Order: %s') % new_order.name,
            'res_model': 'tailoring.order',
            'res_id': new_order.id,
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'current',
        }

    @api.model
    def get_view(self, view_id=None, view_type='form', **options):
        result = super().get_view(view_id, view_type, **options)
        if view_type == 'form':
            result = dict(result)
            arch = etree.fromstring(result['arch'])
            for node in arch.xpath('//field[not(ancestor::field)]'):
                if node.get('name') != 'active':
                    node.set('readonly', "state == 'delivered' or (%s)" % node.get('readonly', 'False'))
            for node in arch.xpath("//button[@name='action_create_invoice' or @name='action_add_fabric' or @name='action_save_fabric_order']"):
                node.set('invisible', "state == 'delivered' or (%s)" % node.get('invisible', 'False'))
            result['arch'] = etree.tostring(arch, encoding='unicode')
        return result

    @api.model
    def _initialize_customer_history(self):
        """Upgrade-only backfill: never reassign existing customers or merge contacts."""
        ambiguous = []
        for order in self.with_context(**HISTORY_CONTEXT).search([]):
            if order.invoice_id and order.company_id != order.invoice_id.company_id:
                super(TailoringOrder, order).write({'company_id': order.invoice_id.company_id.id})
            partner = order.partner_id
            if partner and not phone_key(partner.phone) or not partner and (not order.customer_name or not phone_key(order.customer_phone)):
                ambiguous.append(order.name)
                continue
            if not partner and order.customer_name and phone_key(order.customer_phone):
                candidates = self.env['res.partner'].with_context(active_test=False).search([
                    ('tailoring_phone_key', '=', phone_key(order.customer_phone))]).filtered(
                        lambda p: name_key(p.name) == name_key(order.customer_name))
                if len(candidates) > 1 or candidates and not candidates.active:
                    ambiguous.append(order.name)
                    continue
                partner = candidates or self.env['res.partner'].create({
                    'name': order.customer_name, 'phone': order.customer_phone, 'customer_rank': 1})
                # Missing link only. Snapshot name/phone and all business records remain unchanged.
                super(TailoringOrder, order).write({'partner_id': partner.id})
            if partner and phone_key(partner.phone) and not partner.is_tailoring_customer:
                partner.is_tailoring_customer = True
        if ambiguous:
            _logger.warning('Customer history: manual review required for orders %s; no ambiguous links changed.', ', '.join(ambiguous))
        return ambiguous
