from datetime import datetime, time, timedelta
import math
from zoneinfo import ZoneInfo

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .common import create_profile_document, list_profile_documents, require_owner
from .owner_reporting import require_reporting


class SalesmanWorkspace(models.Model):
    _inherit = 'nx.commission.company.policy'

    def _salesman_company(self, company_id):
        require_reporting(self)
        company = self.env.companies.filtered(lambda record: record.id == company_id)
        if not company:
            raise AccessError(_('Select an authorized company.'))
        return company

    def _salesman_worker(self, company, worker_id):
        worker = self.env['nx.commission.worker'].with_context(active_test=False).search([
            ('id', '=', worker_id), ('company_id', '=', company.id), ('is_salesperson', '=', True),
        ], limit=1)
        if not worker:
            raise AccessError(_('Select an accessible salesman from this company.'))
        return worker

    def _salesman_can_manage(self):
        return self.env.user.has_group('nx_sales_commission_management.group_owner')

    @staticmethod
    def _salesman_amount(currency, value):
        return {'currency': currency.name, 'decimals': currency.decimal_places, 'value': value}

    @api.model
    def get_salesmen_workspace(self, company_id, period='month', query='', offset=0):
        company = self._salesman_company(company_id)
        start, end = self._reporting_dates(period, None, None)
        result = self.get_owner_dashboard_rows(company.id, start.isoformat(), end.isoformat(), 'salesmen', query, offset)
        return dict(result, can_manage=self._salesman_can_manage(), currency=company.currency_id.name)

    @api.model
    def get_salesman_workspace_profile(self, company_id, worker_id, period='month'):
        company = self._salesman_company(company_id)
        worker = self._salesman_worker(company, worker_id)
        contact = worker.partner_id
        contact.check_access('read')
        start, end = self._reporting_dates(period, None, None)
        as_of = fields.Date.context_today(self)
        month = as_of.replace(day=1)
        amount = self._salesman_amount
        can_manage = self._salesman_can_manage()
        salaries = self.env['nx.commission.worker.salary']
        if can_manage:
            salaries = salaries.search([
                ('company_id', '=', company.id), ('worker_id', '=', worker.id), ('first_month', '<=', month),
                '|', ('last_month', '=', False), ('last_month', '>=', month),
            ])
        settlements = self.env['nx.commission.settlement'].search([
            ('company_id', '=', company.id), ('worker_id', '=', worker.id), ('month', '=', month),
            ('state', 'in', ['approved', 'partial', 'paid']),
        ], order='currency_id, id')
        settlements = settlements.filtered(
            lambda settlement: all(line.operation == 'pos_sale'
                                   for line in settlement.line_ids if line.revision == settlement.revision))
        Payment = self.env['nx.commission.worker.payment']
        payments = Payment.search([
            ('company_id', '=', company.id), ('worker_id', '=', worker.id), ('state', '=', 'confirmed'),
        ], order='payment_date desc, id desc', limit=50) if Payment.has_access('read') else Payment.browse()
        active_rules = self._salesman_current_pos_rules(company, worker, as_of)
        rules = active_rules.filtered(lambda rule: rule.worker_id == worker and rule.nx_pos_counts_suits)
        unit_rates = {(rule.currency_id, rule.value) for rule in rules if rule.method == 'fixed' and rule.basis == 'unit'}
        rate_varies = bool(rules) and (len(unit_rates) != 1 or any(
            rule.method != 'fixed' or rule.basis != 'unit' for rule in rules))
        totals = self._reporting_totals(company, start, end, worker=worker)
        order_domain = self._salesman_order_domain(company, worker, start, end)
        sales = self._salesman_sales_totals(order_domain)
        commission = [amount(self.env['res.currency'].browse(currency_id), bucket['pos'])
                      for (_, currency_id, _), bucket in sorted(totals.items())]
        commission = commission or [amount(company.currency_id, 0)]
        return {
            'id': worker.id, 'reference': worker.reference, 'name': worker.name, 'active': worker.active,
            'phone': contact.phone or '', 'street': contact.street or '', 'street2': contact.street2 or '',
            'city': contact.city or '', 'zip': contact.zip or '',
            'address': ', '.join(filter(None, (contact.street, contact.street2, contact.city, contact.zip,
                                               contact.state_id.name, contact.country_id.name))),
            'avatar': '/web/image/res.partner/%d/image_128' % contact.id if contact.with_context(bin_size=True).image_128 else False,
            'user_id': worker.user_id.id or False, 'user_name': worker.user_id.display_name or '',
            'join_date': False, 'can_manage': can_manage, 'currency': company.currency_id.name,
            'salary': [amount(item.currency_id, item.amount) for item in salaries],
            'rate': [amount(currency, value) for currency, value in unit_rates]
            if len(unit_rates) == 1 and not rate_varies else [],
            'rate_varies': rate_varies,
            'default_pos_commission': self._salesman_pos_commission(company, worker, as_of, active_rules),
            'suits': sum(bucket['sold_suits'] for bucket in totals.values()),
            'commission': commission,
            'sales_summary': sales,
            'settled': [amount(item.currency_id, item.total_earned) for item in settlements],
            'paid': [amount(item.currency_id, item.total_paid) for item in settlements],
            'remaining': [amount(item.currency_id, item.remaining_payable) for item in settlements],
            'history': self._salesman_history(company, worker, start, end),
            'payment_history': [{
                'id': item.id, 'date': str(item.payment_date), 'reference': item.reference,
                'settlement': item.settlement_id.reference, 'method': item.method_id.display_name,
                'external_reference': item.external_reference or '',
                'amount': amount(item.currency_id, item.amount),
            } for item in payments],
            'documents': list_profile_documents(self, worker),
        }

    def _salesman_current_pos_rules(self, company, workers, as_of):
        return self.env['nx.commission.rate.rule'].search([
            ('company_id', '=', company.id), ('worker_id', 'in', [False, *workers.ids]),
            ('operation', '=', 'pos_sale'), ('state', '=', 'approved'), ('date_start', '<=', as_of),
            ('approved_at', '<=', fields.Datetime.now()),
        ]).filtered(lambda rule: not rule.effective_date_end or rule.effective_date_end >= as_of)

    def _salesman_performance(self, company, worker, start, end, as_of, rules):
        sales = self._salesman_sales_totals(self._salesman_order_domain(company, worker, start, end), include_net_sales=True)
        rate = self._salesman_pos_commission(
            company, worker, as_of, rules.filtered(lambda rule: not rule.worker_id or rule.worker_id == worker),
        )
        net_sales = []
        if sales is not None:
            net_sales = sales['net_sales'] or [self._salesman_amount(company.currency_id, 0)]
        return {
            'quantity': sales['quantity'] if sales is not None else None,
            'net_sales': net_sales,
            'configured_commission': rate,
        }

    def _salesman_pos_commission(self, company, worker, as_of, active_rules):
        try:
            snapshot = active_rules.sudo()._resolve_rate(
                company.id, 'pos_sale', worker_id=worker.id, date=as_of, approved_by_time=fields.Datetime.now(),
            )
        except UserError:
            # An archived worker or a policy/rate needing review must not
            # prevent the user reading the profile and its historical earnings.
            return {'rate': False, 'scopes': [], 'scoped_count': 0}
        default = active_rules.browse(snapshot['rule_id'])
        scoped = active_rules.filtered(lambda rule: rule.product_id or rule.category_id)
        return {
            'rate': dict(self._salesman_amount(default.currency_id, default.value), method=default.method) if default else False,
            'scoped_count': len(scoped),
            'scopes': [scope for scope, field in (('product', 'product_id'), ('category', 'category_id'))
                       if scoped.filtered(field)],
        }

    @api.model
    def upload_salesman_profile_document(self, company_id, worker_id, values):
        company = self._salesman_company(company_id)
        worker = self._salesman_worker(company, worker_id)
        return create_profile_document(self, worker, values)

    def _salesman_order_domain(self, company, worker, start, end):
        tz = self._reporting_tz()
        return [
            ('company_id', '=', company.id), ('nx_salesperson_id', '=', worker.id),
            ('state', 'in', ['paid', 'done', 'invoiced']),
            ('date_order', '>=', datetime.combine(start, time.min, tz).astimezone(ZoneInfo('UTC')).replace(tzinfo=None)),
            ('date_order', '<', datetime.combine(end + timedelta(days=1), time.min, tz).astimezone(ZoneInfo('UTC')).replace(tzinfo=None)),
        ]

    def _salesman_sales_totals(self, order_domain, include_net_sales=False):
        orders = self.env['pos.order']
        lines = self.env['pos.order.line']
        if not orders.has_access('read'):
            return None
        quantity = None
        if lines.has_access('read'):
            sold_lines = lines.search([('order_id', 'in', orders._search(order_domain)), ('qty', '!=', 0)])
            quantity = sum(line.qty for line in sold_lines
                           if not line.order_id._nx_is_special_commission_line(line))
        if include_net_sales:
            totals = orders._read_group(order_domain, ['currency_id'], ['__count', 'amount_total:sum', 'amount_tax:sum'])
            return {
                'count': sum(count for _, count, _, _ in totals), 'quantity': quantity,
                'net_sales': [self._salesman_amount(currency, currency.round(total - tax))
                              for currency, _, total, tax in sorted(totals, key=lambda group: group[0].name)],
            }
        return {'count': orders.search_count(order_domain), 'quantity': quantity}

    def _salesman_history(self, company, worker, start, end, limit=30):
        amount = self._salesman_amount
        ledger = self.env['nx.commission.earning']
        ledger_domain = [
            ('company_id', '=', company.id), ('worker_id', '=', worker.id),
            ('operation', '=', 'pos_sale'), ('state', '=', 'posted'),
        ]
        period_domain = [('earning_date', '>=', start), ('earning_date', '<=', end)]
        orders = self.env['pos.order']
        lines = self.env['pos.order.line']
        if orders.has_access('read') and lines.has_access('read'):
            orders = orders.search(self._salesman_order_domain(company, worker, start, end),
                                   order='date_order desc, id desc', limit=limit)
            lines = lines.search([('order_id', 'in', orders.ids)], order='id')
        entries = ledger.search(ledger_domain + [('kind', '=', 'work'), ('pos_line_key', 'in', lines.ids)])
        entry_by_line = {entry.pos_line_key: entry for entry in entries}
        reviews = self.env['nx.pos.commission.review'].search([
            ('company_id', '=', company.id), ('order_key', 'in', orders.ids),
        ])
        review_by_line = {(review.order_key, review.line_uuid): review for review in reviews}
        rows = []
        reporting_tz = self._reporting_tz()
        for line in lines:
            order = line.order_id
            entry = entry_by_line.get(line.id)
            review = review_by_line.get((order.id, line.uuid))
            if entry:
                status = [_('Commission posted')]
            elif review and review.state == 'approved':
                status = [_('Refund commission correction approved')]
            elif review:
                status = [review.reason]
                if review.state == 'acknowledged':
                    status.append(_('Review acknowledged'))
            elif order._nx_is_special_commission_line(line):
                status = [_('Excluded product')]
            else:
                status = [_('No commission posted')]
            day = order.date_order.replace(tzinfo=ZoneInfo('UTC')).astimezone(reporting_tz).date()
            rows.append((order.date_order, line.id, {
                'key': 'line-%s' % line.id, 'date': str(day), 'order': order.name,
                'reference': order.pos_reference, 'products': [line.product_id.display_name], 'quantity': line.qty,
                'suits': entry.pos_suit_quantity if entry else -review.suit_refund_quantity if review else 0,
                'net_sales': [amount(order.currency_id, entry.pos_basis_amount if entry else line.price_subtotal)],
                'applied_rate': self._salesman_history_rate(entry) if entry else False,
                'commission': [amount(entry.currency_id, entry.amount)] if entry else [amount(order.currency_id, 0)],
                'commission_status': status,
            }))

        # Keep ledger-only history for reporting users without POS access and
        # adjustments or imported earnings without a visible POS line.
        other_entries = ledger.search(ledger_domain + period_domain + [('id', 'not in', entries.ids)],
                                      order='earning_date desc, id desc', limit=limit)
        for entry in other_entries:
            adjustment = entry.kind != 'work'
            rows.append((datetime.combine(entry.earning_date, time.min), entry.id, {
                'key': 'earning-%d' % entry.id, 'date': str(entry.earning_date),
                'order': _('%s (adjustment)', entry.source_order) if adjustment else entry.source_order,
                'reference': False, 'products': [], 'quantity': entry.quantity if not adjustment else None,
                'suits': entry.pos_suit_quantity, 'net_sales': [],
                'applied_rate': self._salesman_history_rate(entry) if not adjustment else False,
                'commission': [amount(entry.currency_id, entry.amount)],
                'commission_status': [_('Commission adjustment posted') if adjustment else _('Commission posted')],
            }))
        rows.sort(key=lambda row: (row[0], row[1]), reverse=True)
        return [row[2] for row in (rows[:limit] if limit else rows)]

    def _salesman_history_rate(self, entry):
        snapshot = entry.pos_rate_snapshot or {}
        if snapshot.get('method') not in ('fixed', 'percentage') or 'rate' not in snapshot:
            return False
        return dict(self._salesman_amount(entry.currency_id, snapshot['rate']), method=snapshot['method'])

    @api.model
    def get_salesman_workspace_history_export(self, company_id, worker_id, period='month'):
        company = self._salesman_company(company_id)
        worker = self._salesman_worker(company, worker_id)
        start, end = self._reporting_dates(period, None, None)
        return self._salesman_history(company, worker, start, end, limit=None)

    @api.model
    def search_salesman_workspace_options(self, company_id, kind, query):
        company = self._salesman_company(company_id)
        require_owner(self)
        if not isinstance(query, str) or not query.strip():
            return []
        if kind == 'contact':
            records = self.env['res.partner'].search([
                ('company_id', 'in', [False, company.id]), '|', ('name', 'ilike', query), ('phone', 'ilike', query),
            ], limit=8)
        elif kind == 'user':
            records = self.env['res.users'].search([
                ('company_ids', 'in', [company.id]), ('share', '=', False), ('name', 'ilike', query),
            ], limit=8)
        elif kind == 'product':
            records = self.env['product.product'].search([
                ('company_id', 'in', [False, company.id]), ('available_in_pos', '=', True), ('name', 'ilike', query),
            ], limit=8)
        elif kind == 'category':
            records = self.env['product.category'].search([('complete_name', 'ilike', query)], limit=8)
        else:
            raise ValidationError(_('Select a valid lookup.'))
        return records.read(['display_name'])

    @api.model
    def save_salesman_workspace_profile(self, company_id, worker_id, values):
        company = self._salesman_company(company_id)
        require_owner(self)
        self._ensure_sales_commission_policy(company)
        contact_fields = ('name', 'phone', 'street', 'street2', 'city', 'zip')
        contact_values = {key: values[key] for key in contact_fields if key in values}
        identity = {'user_id': values.get('user_id') or False}
        if worker_id:
            worker = self._salesman_worker(company, worker_id)
            worker.write(identity)
            worker.partner_id.write(contact_values)
            return worker.id

        Partner = self.env['res.partner']
        if values.get('partner_id'):
            contact = Partner.search([('id', '=', values['partner_id']), ('company_id', 'in', [False, company.id])], limit=1)
            if not contact:
                raise AccessError(_('Select an accessible existing contact.'))
        else:
            name = (contact_values.get('name') or '').strip()
            if not name:
                raise ValidationError(_('Enter a name or select an existing contact.'))
            phone = (contact_values.get('phone') or '').strip()
            contact_created = False
            Contact = Partner.with_context(active_test=False)
            company_domain = [('company_id', 'in', [False, company.id])]
            if phone:
                matches = Contact.search(company_domain + [('name', '=ilike', name), ('phone', '=', phone)], limit=2)
                if len(matches) > 1:
                    raise ValidationError(_('More than one matching contact exists. Select the correct contact explicitly.'))
                if matches:
                    contact = matches
                else:
                    possible_duplicates = Contact.search(company_domain + [
                        '|', ('name', '=ilike', name), ('phone', '=', phone),
                    ], limit=1)
                    if possible_duplicates:
                        raise ValidationError(_('A contact with that name or phone already exists. Select the existing contact.'))
                    contact = Partner.create(dict(contact_values, name=name, company_id=company.id))
                    contact_created = True
            else:
                matches = Contact.search(company_domain + [('name', '=ilike', name)], limit=2)
                if len(matches) > 1:
                    raise ValidationError(_('More than one contact has that name. Select the correct contact explicitly.'))
                if matches:
                    contact = matches
                else:
                    contact = Partner.create(dict(contact_values, name=name, company_id=company.id))
                    contact_created = True
            if not contact.active:
                raise ValidationError(_('The matching contact is archived. Restore it or select another contact.'))
            if not contact_created:
                contact.write({key: value for key, value in contact_values.items() if value not in (None, '')})
        Worker = self.env['nx.commission.worker'].with_context(active_test=False)
        worker = Worker.search([('partner_id', '=', contact.id), ('company_id', '=', company.id)], limit=1)
        if worker:
            if not worker.active:
                raise ValidationError(_('This contact already has an archived worker profile in the company. Restore that profile before assigning another role.'))
            if worker.is_salesperson:
                # A retried create request must not duplicate salary schedules,
                # draft rules, or worker identities.
                return worker.id
            worker.write(dict(identity, is_salesperson=True))
        else:
            worker = self.env['nx.commission.worker'].create(
                dict(identity, partner_id=contact.id, company_id=company.id, is_salesperson=True))
        if values.get('salary') not in (None, ''):
            self.env['nx.commission.worker.salary'].create({
                'worker_id': worker.id, 'company_id': company.id, 'currency_id': company.currency_id.id,
                'amount': float(values['salary']),
            })
        return worker.id

    def _salesman_commission_rules(self, company, worker, shared=False):
        return self.env['nx.commission.rate.rule'].search([
            ('company_id', '=', company.id), ('operation', '=', 'pos_sale'),
            ('worker_id', 'in', [worker.id, False] if shared else [worker.id]),
        ])

    @api.model
    def get_salesman_commission_rules(self, company_id, worker_id):
        company = self._salesman_company(company_id)
        worker = self._salesman_worker(company, worker_id)
        today = fields.Date.context_today(self)
        rules = self._salesman_commission_rules(company, worker, shared=True)
        return [{
            'id': rule.id, 'own': bool(rule.worker_id),
            'scope': 'product' if rule.product_id else 'category' if rule.category_id else 'all',
            'scope_name': rule.product_id.display_name or rule.category_id.display_name or _('All eligible POS products'),
            'method': rule.method, 'value': rule.value, 'currency': rule.currency_id.name,
            'start': str(rule.date_start), 'end': str(rule.effective_date_end) if rule.effective_date_end else False,
            'revision_start': str(max(today, rule.date_start + timedelta(days=1))),
            'date_end': str(rule.date_end) if rule.date_end else '',
            'state': rule.state, 'version': rule.version, 'previous_id': rule.previous_version_id.id or False,
            'has_successor': bool(rule.next_version_ids), 'can_approve': rule.can_approve,
            'counts_suits': rule.nx_pos_counts_suits,
            'status': (_('Draft · needs approval') if rule.state == 'draft' else
                       _('Scheduled') if rule.date_start > today else
                       _('Historical') if rule.effective_date_end and rule.effective_date_end < today else _('Active')),
        } for rule in rules]

    @api.model
    def save_salesman_commission_request(self, company_id, worker_id, values, rule_id=False):
        company = self._salesman_company(company_id)
        require_owner(self)
        worker = self._salesman_worker(company, worker_id)
        if not worker.active:
            raise ValidationError(_('Restore this Salesman before requesting a commission change.'))
        policy = self._ensure_sales_commission_policy(company)
        if not policy.enable_salesperson:
            raise ValidationError(_('Enable Salesperson in Settings → Sales & Commission → Company Policies first.'))
        Rule = self.env['nx.commission.rate.rule']
        if rule_id:
            rule = self._salesman_commission_rules(company, worker).filtered(lambda item: item.id == rule_id)
            if not rule:
                raise AccessError(_('Select a commission rule owned by this Salesman.'))
        else:
            rule = Rule.browse()
        method = values.get('method')
        if method not in ('fixed', 'percentage'):
            raise ValidationError(_('Select fixed per unit or percentage of net sales.'))
        try:
            value = float(values.get('value'))
            start = fields.Date.to_date(values.get('date_start')) or fields.Date.context_today(self)
            end = fields.Date.to_date(values.get('date_end')) or False
        except (TypeError, ValueError, OverflowError):
            raise ValidationError(_('Enter a valid commission amount and effective dates.')) from None
        if not math.isfinite(value) or value < 0 or (method == 'percentage' and value > 100):
            raise ValidationError(_('Enter a non-negative amount or a percentage from 0 to 100.'))
        terms = {'method': method, 'basis': 'unit' if method == 'fixed' else 'net_sale',
                 'value': value, 'date_start': start, 'date_end': end}
        if rule:
            if rule.state == 'approved':
                rule = Rule.browse(rule.action_new_version()['res_id'])
            if not rule.product_id and values.get('counts_suits'):
                raise ValidationError(_('Only a specific product variant can count as suits.'))
            rule.write(dict(terms, nx_pos_counts_suits=bool(values.get('counts_suits'))))
            return rule.id
        scope = values.get('scope')
        if scope not in ('all', 'category', 'product'):
            raise ValidationError(_('Choose the products this commission applies to.'))
        product = self.env['product.product'].search([
            ('id', '=', values.get('product_id') or False), ('available_in_pos', '=', True),
            ('company_id', 'in', [False, company.id]),
        ], limit=1) if scope == 'product' else self.env['product.product']
        category = self.env['product.category'].search([
            ('id', '=', values.get('category_id') or False),
        ], limit=1) if scope == 'category' else self.env['product.category']
        if (scope == 'product' and not product) or (scope == 'category' and not category):
            raise ValidationError(_('Select an available POS variant or product category.'))
        criteria = dict(company_id=company.id, operation='pos_sale', worker_id=worker.id,
                        product_id=product.id or False, category_id=category.id or False)
        # Serialize same-company requests before checking for an existing scope.
        self.env.cr.execute('UPDATE nx_commission_company_policy SET rate_lock_version = rate_lock_version + 1 WHERE id = %s',
                            [policy.id])
        policy.invalidate_recordset(['rate_lock_version'])
        drafts = Rule.search([(key, '=', val) for key, val in criteria.items()] + [('state', '=', 'draft')])
        if drafts:
            raise ValidationError(_('A draft already exists for this scope. Edit it from the Salesman profile.'))
        return Rule.create(dict(criteria, **terms, name=_('%s — POS commission', worker.name),
                                currency_id=company.currency_id.id,
                                nx_pos_counts_suits=bool(values.get('counts_suits')) and bool(product))).id

    @api.model
    def approve_salesman_commission_request(self, company_id, worker_id, rule_id):
        company = self._salesman_company(company_id)
        require_owner(self)
        worker = self._salesman_worker(company, worker_id)
        rule = self._salesman_commission_rules(company, worker).filtered(lambda item: item.id == rule_id)
        if not rule:
            raise AccessError(_('Select a commission draft owned by this Salesman.'))
        return rule.action_approve()

    @api.model
    def create_salesman_workspace_commission_draft(self, company_id, worker_id, rate, product_id=False):
        """Create an optional POS rate draft separately from the worker transaction.

        A missing/invalid product can therefore reject only the commission draft;
        it can never roll back a successfully saved contact, worker, or salary.
        Approval and policy checks remain in the central rate-rule model.
        """
        company = self._salesman_company(company_id)
        require_owner(self)
        worker = self._salesman_worker(company, worker_id)
        try:
            value = float(rate)
        except (TypeError, ValueError):
            raise ValidationError(_('Enter a valid commission amount.')) from None
        if not math.isfinite(value) or value < 0:
            raise ValidationError(_('Commission amounts must be finite and non-negative.'))

        Product = self.env['product.product']
        product = Product.browse(product_id).exists() if product_id else Product.browse()
        if not product:
            eligible = Product.search([
                ('company_id', 'in', [False, company.id]), ('available_in_pos', '=', True),
            ], limit=2)
            if len(eligible) == 1:
                product = eligible
            elif not eligible:
                raise ValidationError(_('Salesman saved, but no POS-available product exists for the commission draft. Add or select an eligible product and retry the draft.'))
            else:
                raise ValidationError(_('Salesman saved. Select the eligible POS suit product to create the commission draft.'))
        product.check_access('read')
        if not product.available_in_pos or product.company_id and product.company_id != company:
            raise ValidationError(_('Select a POS-available product belonging to this company or shared across companies.'))

        Rule = self.env['nx.commission.rate.rule']
        existing = Rule.search([
            ('company_id', '=', company.id), ('worker_id', '=', worker.id), ('operation', '=', 'pos_sale'),
            ('product_id', '=', product.id), ('category_id', '=', False), ('state', '=', 'draft'),
            ('nx_pos_counts_suits', '=', True),
        ], limit=1)
        if existing:
            if existing.value == value and existing.method == 'fixed' and existing.basis in ('unit', 'undecided'):
                return existing.id
            raise ValidationError(_('A commission draft already exists for this salesman and product. Review it in the rate administration screen before creating another.'))
        return Rule.create({
            'name': _('%s — POS commission', worker.name), 'worker_id': worker.id,
            'company_id': company.id, 'currency_id': company.currency_id.id, 'operation': 'pos_sale',
            'method': 'fixed', 'basis': 'unit', 'value': value,
            'product_id': product.id, 'nx_pos_counts_suits': True,
        }).id
