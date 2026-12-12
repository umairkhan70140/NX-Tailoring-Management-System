from collections import defaultdict
from datetime import date, datetime, time, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError

REPORTING_GROUP = 'nx_sales_commission_management.group_owner_reporting'
POSTED_EARNINGS = [('state', '=', 'posted'), '|', ('kind', '=', 'work'), ('request_id.state', '=', 'approved')]
OPEN_SETTLEMENT = [('state', 'in', ['approved', 'partial'])]
CATEGORIES = {'pos_sale': 'pos', 'cutting': 'cutting', 'stitching': 'stitching'}


def require_reporting(records):
    if not (records.env.su or records.env.user.has_group(REPORTING_GROUP)):
        raise AccessError(records.env._('Owner or explicitly delegated financial reporting access is required.'))


class CompanyPolicy(models.Model):
    _inherit = 'nx.commission.company.policy'

    def _reporting_tz(self):
        try:
            return ZoneInfo(self.env.user.tz or 'UTC')
        except ZoneInfoNotFoundError:
            return ZoneInfo('UTC')

    def _reporting_dates(self, period, start, end):
        today = datetime.now(self._reporting_tz()).date()
        current = today.replace(day=1)
        if period == 'today':
            return today, today
        if period == 'week':
            return today - timedelta(days=today.weekday()), today
        if period == 'year':
            return today.replace(month=1, day=1), today
        if period == 'month':
            return current, today
        if period == 'last_month':
            last_day = current - timedelta(days=1)
            return last_day.replace(day=1), last_day
        if period != 'custom':
            raise ValidationError(_('Select a valid reporting period.'))
        try:
            start, end = date.fromisoformat(start or ''), date.fromisoformat(end or '')
            if end == date.max:
                raise ValueError
        except (ValueError, TypeError):
            raise ValidationError(_('Enter a valid start and end date.'))
        if start > end:
            raise ValidationError(_('The start date must be on or before the end date.'))
        return start, end

    def _reporting_pos_refunds(self, grouped):
        return []

    def _reporting_totals(self, companies, start=None, end=None, monthly=False, worker=None):
        totals = defaultdict(lambda: dict.fromkeys(
            ('sales', 'pos', 'cutting', 'stitching', 'adjustments', 'pos_adjustments', 'earned', 'paid', 'outstanding',
             'salary', 'cut_units', 'stitched_units', 'sold_suits'), 0.0
        ))
        company_domain = [('company_id', 'in', companies.ids)]

        if worker:
            company_domain.append(('worker_id', '=', worker.id))
        # Posted ledger corrections already require approval on creation. A
        # worker need not read the privileged request record to see own totals.
        earnings_domain = [('state', '=', 'posted')] if worker else POSTED_EARNINGS

        def grouped(model, domain, date_field, fields_to_group, amount, sales=False, month_overlap=True):
            date_domain = []
            if start is not None:
                first, last = start, end
                if sales:
                    tz = self._reporting_tz()
                    utc = ZoneInfo('UTC')
                    first = datetime.combine(start, time.min, tz).astimezone(utc).replace(tzinfo=None)
                    last = datetime.combine(end + timedelta(days=1), time.min, tz).astimezone(utc).replace(tzinfo=None)
                elif date_field == 'month' and month_overlap:
                    first, last = start.replace(day=1), end.replace(day=1)
                date_domain = [(date_field, '>=', first), (date_field, '<' if sales else '<=', last)]
            dimensions = ['company_id', *fields_to_group]
            if monthly:
                dimensions.append(f'{date_field}:month')
            return model._read_group(company_domain + domain + date_domain, dimensions, [f'{amount}:sum'])

        if not worker and 'pos.order' in self.env:
            # Only expose grouped sales totals, after the explicit reporting and
            # company checks in the caller. Owners need no native POS role.
            orders = self.env['pos.order'].sudo().with_context(tz=self._reporting_tz().key)
            for company, config, *values in grouped(orders, [('state', 'in', ['paid', 'done', 'invoiced'])],
                                                    'date_order', ['config_id'], 'amount_total', sales=True):
                month, total = (fields.Date.to_date(values[0]), values[1]) if monthly else (None, values[0])
                totals[company.id, config.currency_id.id, month]['sales'] += total or 0.0
        for company, currency, operation, kind, *values in grouped(
            self.env['nx.commission.earning'], earnings_domain, 'earning_date',
            ['currency_id', 'operation', 'kind'], 'amount'
        ):
            month, total = (values[0], values[1]) if monthly else (None, values[0])
            bucket = totals[company.id, currency.id, month]
            bucket[CATEGORIES[operation] if kind == 'work' else 'adjustments'] += total or 0.0
            if kind != 'work' and operation == 'pos_sale':
                bucket['pos_adjustments'] += total or 0.0
        for operation, field, key in (
            ('cutting', 'quantity', 'cut_units'), ('stitching', 'quantity', 'stitched_units'),
            ('pos_sale', 'pos_suit_quantity', 'sold_suits'),
        ):
            for company, currency, *values in grouped(
                self.env['nx.commission.earning'], [('kind', '=', 'work'), ('operation', '=', operation)],
                'earning_date', ['currency_id'], field
            ):
                month, total = values if monthly else (None, values[0])
                totals[company.id, currency.id, month][key] += total or 0.0
        for company, currency, *values in self._reporting_pos_refunds(grouped):
            month, total = values if monthly else (None, values[0])
            totals[company.id, currency.id, month]['sold_suits'] -= total or 0.0
        for company, currency, *values in grouped(
            self.env['nx.commission.settlement'], [('state', 'in', ['approved', 'partial', 'paid'])],
            'month', ['currency_id'], 'salary_total', month_overlap=False
        ):
            month, total = values if monthly else (None, values[0])
            totals[company.id, currency.id, month]['salary'] += total or 0.0
        for model, domain, date_field, amount, key in (
            ('nx.commission.worker.payment', [('state', '=', 'confirmed')], 'payment_date', 'amount', 'paid'),
            ('nx.commission.settlement', OPEN_SETTLEMENT, 'month', 'remaining_payable', 'outstanding'),
        ):
            for company, currency, *values in grouped(self.env[model], domain, date_field, ['currency_id'], amount):
                month, total = (values[0], values[1]) if monthly else (None, values[0])
                totals[company.id, currency.id, month][key] += total or 0.0
        for bucket in totals.values():
            bucket['earned'] = bucket['pos'] + bucket['cutting'] + bucket['stitching'] + bucket['adjustments'] + bucket['salary']
            bucket['pos'] += bucket.pop('pos_adjustments')
        return totals

    @api.model
    def get_owner_dashboard(self, period='month', company_id=None, date_from=None, date_to=None):
        require_reporting(self)
        companies = self.env.companies
        selected = self.env.company if company_id is None else companies.filtered(lambda company: company.id == company_id)
        if not selected:
            raise AccessError(_('Select an authorized company.'))
        start, end = self._reporting_dates(period, date_from, date_to)
        metrics = self._reporting_totals(selected, start, end)
        if not metrics:
            metrics[selected.id, selected.currency_id.id, None].pop('pos_adjustments')
        currencies = self.env['res.currency'].browse([currency_id for _, currency_id, _ in metrics])
        currency_data = {currency.id: currency for currency in currencies}
        return {
            'companies': companies.read(['name']),
            'company_id': selected.id,
            'date_from': start.isoformat(),
            'date_to': end.isoformat(),
            'pos_available': 'pos.order' in self.env,
            'worker_count': self.env['nx.commission.worker'].search_count([('company_id', '=', selected.id)]),
            'profit': self._profit_net_summary(),
            'loss': self._profit_net_summary('loss'),
            'profit_loss': self._profit_accounting_totals(
                selected, *self._profit_period(selected, period, date_from, date_to),
            ),
            'can_open_settings': self.env.user.has_group('nx_sales_commission_management.group_manager'),
            'currencies': [
                {'id': currency_id, 'name': currency_data[currency_id].name,
                 'decimals': currency_data[currency_id].decimal_places, **values}
                for (_, currency_id, _), values in sorted(metrics.items())
            ],
        }

    @api.model
    def get_owner_dashboard_rows(self, company_id, date_from, date_to, table, query='', offset=0):
        require_reporting(self)
        company = self.env.companies.filtered(lambda record: record.id == company_id)
        if not company:
            raise AccessError(_('Select an authorized company.'))
        if table not in ('salesmen', 'workers') or not isinstance(offset, int) or offset < 0:
            raise ValidationError(_('Select a valid dashboard table and page.'))
        start, end = self._reporting_dates('custom', date_from, date_to)
        if table == 'workers':
            return self._workshop_worker_rows(company, start, end, 'all', query, offset)
        # Directory membership is not period-based: the selected dates affect
        # only each worker's financial totals below, never profile visibility.
        domain = [('company_id', '=', company.id), ('active', '=', True)]
        domain.append(('is_salesperson', '=', True))
        if query:
            domain += ['|', '|', ('name', 'ilike', query), ('reference', 'ilike', query), ('partner_id.phone', 'ilike', query)]
        workers = self.env['nx.commission.worker'].search(
            domain, offset=offset, limit=6, order='id desc')
        rows = []
        as_of = fields.Date.context_today(self)
        active_rules = self._salesman_current_pos_rules(company, workers[:5], as_of)

        def amount(currency, value):
            return {'currency': currency.name, 'decimals': currency.decimal_places, 'value': value}

        for worker in workers[:5]:
            totals = self._reporting_totals(company, start, end, worker=worker)
            row = {
                'id': worker.id, 'reference': worker.reference, 'name': worker.name, 'phone': worker.phone,
                'cutter': worker.is_cutter, 'tailor': worker.is_tailor,
                'earnings': [], 'commission': [],
            }
            for (_, currency_id, _), values in sorted(totals.items()):
                currency = self.env['res.currency'].browse(currency_id)
                row['commission'].append(amount(currency, values['pos']))
            row.update(self._salesman_performance(company, worker, start, end, as_of, active_rules))
            if not row['commission']:
                row['commission'] = [dict(item, value=0.0) for item in row['net_sales']]
                if not row['commission']:
                    row['commission'] = [amount(company.currency_id, 0.0)]
            rows.append(row)
        return {'rows': rows, 'has_more': len(workers) > 5}

    @api.model
    def action_owner_report(self, report, worker_id=None):
        require_reporting(self)
        addon = 'nx_sales_commission_management.'
        companies = self.env.companies
        company_domain = [('company_id', 'in', companies.ids)]
        if worker_id:
            worker = self.env['nx.commission.worker'].browse(worker_id)
            worker.check_access('read')
            company_domain.append(('worker_id', '=', worker.id))
        if report == 'monthly':
            batch = uuid4().hex
            rows = [
                {'batch': batch, 'company_id': company_id, 'currency_id': currency_id, 'month': month,
                 'pos_available': 'pos.order' in self.env, **values}
                for (company_id, currency_id, month), values in self._reporting_totals(companies, monthly=True).items()
            ]
            self.env['nx.commission.monthly.report'].sudo().create(rows)
            return {
                'type': 'ir.actions.act_window', 'name': _('Monthly Sales & Commission Summary'),
                'res_model': 'nx.commission.monthly.report', 'view_mode': 'list',
                'views': [(self.env.ref(addon + 'monthly_reporting_list').id, 'list')],
                'search_view_id': [self.env.ref(addon + 'monthly_reporting_search').id, 'search'],
                'domain': [('batch', '=', batch)] + company_domain,
            }
        earnings = {
            'workers': (_('Worker Earnings Report'), []),
            'workshop': (_('Cutter and Tailor Earnings Report'), [('operation', 'in', ['cutting', 'stitching'])]),
            'pos': (_('POS Salesperson Commission Report'), [('operation', '=', 'pos_sale')]),
        }
        if report in earnings:
            title, domain = earnings[report]
            action = self.env.ref(addon + 'action_earnings').sudo().read()[0]
            domain = domain + POSTED_EARNINGS
        elif report == 'payments':
            title, domain = _('Worker Payment History'), [('state', '=', 'confirmed')]
            action = self.env.ref(addon + 'action_worker_payments').sudo().read()[0]
        elif report == 'outstanding':
            title, domain = _('Outstanding Settlement Report'), OPEN_SETTLEMENT
            action = self.env.ref(addon + 'action_outstanding_settlements').sudo().read()[0]
        else:
            raise ValidationError(_('Select a valid financial report.'))
        return dict(action, name=title, domain=company_domain + domain, context={'create': False})


class MonthlyReport(models.TransientModel):
    _name = 'nx.commission.monthly.report'
    _description = 'Monthly Sales and Commission Summary'
    _order = 'month desc, company_id, currency_id'

    batch = fields.Char(required=True, index=True)
    company_id = fields.Many2one('res.company', required=True)
    currency_id = fields.Many2one('res.currency', required=True)
    month = fields.Date(required=True, index=True)
    pos_available = fields.Boolean(string='POS Data Available')
    sales = fields.Monetary(string='Net POS Sales', aggregator=False)
    pos = fields.Monetary(string='Net POS Commissions', aggregator=False)
    cutting = fields.Monetary(string='Cutting Earnings', aggregator=False)
    stitching = fields.Monetary(string='Stitching Earnings', aggregator=False)
    adjustments = fields.Monetary(string='Approved Adjustments', aggregator=False)
    earned = fields.Monetary(string='Total Worker Earnings', aggregator=False)
    paid = fields.Monetary(string='Confirmed Worker Payments', aggregator=False)
    salary = fields.Monetary(string='Approved Monthly Salary', aggregator=False)
    cut_units = fields.Float(string='Cut Units', aggregator=False)
    stitched_units = fields.Float(string='Stitched Units', aggregator=False)
    sold_suits = fields.Float(string='Net POS Suit Units', aggregator=False)
    outstanding = fields.Monetary(string='Outstanding Worker Balance', aggregator=False)


class Worker(models.Model):
    _inherit = 'nx.commission.worker'

    owner_pos_gross = fields.Monetary(string='POS Commissions Before Adjustments', compute='_compute_owner_breakdown',
                                      currency_field='earning_currency_id', groups=REPORTING_GROUP)
    owner_adjustments = fields.Monetary(string='Approved Adjustments', compute='_compute_owner_breakdown',
                                        currency_field='earning_currency_id', groups=REPORTING_GROUP)

    @api.depends('earning_ids.operation', 'earning_ids.kind', 'earning_ids.amount', 'earning_ids.state',
                 'earning_ids.request_id.state')
    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_owner_breakdown(self):
        for worker in self:
            entries = worker.earning_ids.filtered(lambda entry: entry.state == 'posted')
            worker.owner_pos_gross = 0 if worker.earnings_mixed_currency else sum(
                entries.filtered(lambda entry: entry.operation == 'pos_sale' and entry.kind == 'work').mapped('amount'))
            worker.owner_adjustments = 0 if worker.earnings_mixed_currency else sum(
                entries.filtered(lambda entry: entry.kind != 'work' and entry.request_id.state == 'approved').mapped('amount'))

    def action_owner_worker_report(self):
        self.ensure_one()
        self.check_access('read')
        return self.env['nx.commission.company.policy'].action_owner_report(
            self.env.context.get('nx_worker_report'), worker_id=self.id)
