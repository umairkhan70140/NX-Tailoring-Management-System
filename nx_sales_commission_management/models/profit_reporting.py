from collections import defaultdict
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from io import BytesIO
from base64 import b64encode

from markupsafe import escape
import xlsxwriter

from dateutil.relativedelta import relativedelta

from odoo import _, api, models
from odoo.exceptions import AccessError, ValidationError
from odoo.fields import Domain

from .owner_reporting import POSTED_EARNINGS, require_reporting
from .policy import PROFIT_CATEGORIES, PROFIT_CATEGORY_TYPES


PAGE_SIZE = 10
SOURCES = ('pos', 'tailoring')
POS_SOURCE = 'nx_pos_commission'
TAILORING_SOURCE = 'nx_tailoring_commission'
INCOME_TYPES = ('income', 'income_other')
EXPENSE_TYPES = ('expense', 'expense_depreciation', 'expense_direct_cost')
ACCOUNT_TYPES = INCOME_TYPES + EXPENSE_TYPES
COMPONENT_KEYS = {'pos': ('product_cost', 'commission'), 'tailoring': ('cutting', 'stitching', 'material')}
ACCOUNT_SOURCES = {'expenses': EXPENSE_TYPES, 'income': INCOME_TYPES, 'other_income': ('income_other',),
                   'operating': ('expense',), 'depreciation': ('expense_depreciation',),
                   'cost_of_revenue': ('expense_direct_cost',)}
COMBINED_SOURCES = ('all', *SOURCES, 'fabric_pos', 'retail_pos', 'gain', 'loss_history', *ACCOUNT_SOURCES,
                    *('mapped_' + key for key, _label in PROFIT_CATEGORIES))


class OwnerProfitReporting(models.Model):
    _inherit = 'nx.commission.company.policy'

    def _profit_company(self, company_id):
        require_reporting(self)
        company = self.env.companies.filtered(lambda record: record.id == company_id)
        if not company:
            raise AccessError(_('Select an authorized company.'))
        return company

    def _profit_net_summary(self, mode="profit"):
        # Both the dashboard and details use this same definition. This addon
        # has no reconciled, non-overlapping operating expense allocation.
        # Net loss would be max(0, -overall net result), never the sum of
        # negative lines. Until the overall result is known, both are unknown.
        return {
            'values': [],
            'note': (_('Net loss is unavailable because operating expenses, salaries and other direct costs cannot be fully reconciled here.')
                     if mode == 'loss' else
                     _('Net profit is unavailable because operating expenses, salaries and other direct costs cannot be fully reconciled here.')),
        }

    def _profit_check_mode(self, mode):
        if mode not in ('profit', 'loss'):
            raise ValidationError(_('Select a valid financial report.'))

    def _profit_matches_mode(self, row, mode):
        return mode == 'profit' or (row['profit'] is not None and row['profit'] < 0)

    def _profit_available_sources(self):
        models_by_source = {
            'pos': ('pos.order', 'pos.order.line'),
            'tailoring': ('account.move', 'account.move.line', 'tailoring.order',
                          'tailoring.order.line', 'tailoring.order.line.fabric'),
        }
        return {
            source: all(self.env[model].has_access('read') for model in models_by_source[source])
            for source in SOURCES
        }

    def _profit_row(self, record, source, day, currency, reference, item, workers, quantity,
                    revenue, components, flags, customer=''):
        parts = [{'label': label, 'value': currency.round(value) if value is not None else None}
                 for label, value in components]
        cost = None if flags or any(part['value'] is None for part in parts) else sum(part['value'] for part in parts)
        revenue = currency.round(revenue)
        return {
            'id': record.id, 'source': source, 'date': day.isoformat(),
            'reference': reference, 'item': item, 'workers': workers, 'customer': customer,
            'qty': quantity, 'currency': currency.name, 'decimals': currency.decimal_places,
            'revenue': revenue, 'cost': currency.round(cost) if cost is not None else None,
            'profit': currency.round(revenue - cost) if cost is not None else None,
            'components': parts,
            'notes': flags,
        }

    def _profit_work_entries(self, company, source, keys, end):
        grouped = defaultdict(lambda: self.env['nx.commission.earning'])
        if keys:
            for entry in self.env['nx.commission.earning'].search([
                ('company_id', '=', company.id), ('source_module', '=', source),
                ('source_line_key', 'in', keys), ('earning_date', '<=', end),
                *POSTED_EARNINGS,
            ]):
                grouped[entry.source_line_key] |= entry
        return grouped

    def _profit_search_domain(self, company, source, query):
        if not query:
            return Domain.TRUE
        module = POS_SOURCE if source == 'pos' else TAILORING_SOURCE
        entries = self.env['nx.commission.earning'].search([
            ('company_id', '=', company.id), ('source_module', '=', module),
            ('worker_id.name', 'ilike', query), ('kind', '=', 'work'),
        ])
        keys = entries.mapped('source_line_key')
        if source == 'pos':
            terms = [
                ('order_id.name', 'ilike', query), ('order_id.pos_reference', 'ilike', query),
                ('product_id.name', 'ilike', query), ('full_product_name', 'ilike', query),
                ('order_id.nx_salesperson_id.name', 'ilike', query), ('uuid', 'in', keys),
                ('refunded_orderline_id.order_id.nx_salesperson_id.name', 'ilike', query),
                ('refunded_orderline_id.uuid', 'in', keys),
            ]
        else:
            terms = [
                ('move_id.tailoring_order_id.name', 'ilike', query), ('move_id.name', 'ilike', query),
                ('name', 'ilike', query), ('tailoring_line_id.order_id.name', 'ilike', query),
                ('move_id.reversed_entry_id.tailoring_order_id.name', 'ilike', query),
                ('tailoring_line_id.garment_type_id.name', 'ilike', query),
                ('tailoring_line_id', 'in', [int(key) for key in keys if key.isascii() and key.isdecimal()]),
            ]
        return Domain.OR(Domain(*term) for term in terms)

    def _profit_pos_rows(self, company, start, end, query='', record_id=None, combined=False):
        Line = self.env['pos.order.line']
        tz = self._profit_timezone(company) if combined else self._reporting_tz()
        first = datetime.combine(start, time.min, tz).astimezone(timezone.utc).replace(tzinfo=None)
        last = datetime.combine(end + timedelta(days=1), time.min, tz).astimezone(timezone.utc).replace(tzinfo=None)
        domain = Domain([
            ('order_id.company_id', '=', company.id), ('order_id.state', 'in', ['paid', 'done', 'invoiced']),
            ('order_id.date_order', '>=', first), ('order_id.date_order', '<', last),
            ('qty', '!=', 0),
        ]) & self._profit_search_domain(company, 'pos', query)
        if record_id is not None:
            domain &= Domain('id', '=', record_id)
        lines = Line.search(domain)
        # Both source models apply their own record rules, including on detail and export.
        orders = self.env['pos.order'].search([('id', 'in', lines.order_id.ids), ('company_id', '=', company.id)])
        paid = {order.id for order in orders if not order._nx_payment_issue()}
        lines = lines.filtered(lambda line: line.order_id.id in paid)
        origins = Line.search([('id', 'in', lines.refunded_orderline_id.ids), ('order_id.company_id', '=', company.id)])
        origin_orders = self.env['pos.order'].search([('id', 'in', origins.order_id.ids), ('company_id', '=', company.id)])
        origins = origins.filtered(lambda line: line.order_id in origin_orders)
        earnings = self._profit_work_entries(company, POS_SOURCE, (lines | origins).mapped('uuid'), end)
        reviews = self.env['nx.pos.commission.review'].search([
            ('company_id', '=', company.id), ('kind', '=', 'refund'), ('state', '=', 'approved'),
            '|', ('line_uuid', 'in', lines.mapped('uuid')),
            ('original_id', 'in', [entry.id for group in earnings.values() for entry in group if entry.kind == 'work']),
        ]) if self.env['nx.pos.commission.review'].has_access('read') else self.env['nx.pos.commission.review']
        posted_refunds = {
            review.line_uuid: review.request_id.posted_entry_id
            for review in reviews if review.request_id.posted_entry_id
        }
        refund_entries = {entry.id for entry in posted_refunds.values()}
        rows = []
        if combined:
            lines = lines.filtered(lambda line: not line.order_id._nx_is_special_commission_line(line))
            valuation = self._profit_pos_valuation(company, orders | origin_orders)
            policy = self.search([('company_id', '=', company.id)], limit=1)
            fabric_categories = set(policy.profit_fabric_category_ids.ids)
        for line in lines:
            order = line.order_id
            currency = order.currency_id
            origin = line.refunded_orderline_id & origins
            is_return = line.qty < 0 or bool(line.refunded_orderline_id)
            flags = []
            cost = commission = None
            revenue = line.price_subtotal
            worker = order.nx_salesperson_id
            if is_return:
                if (origin and line.qty < 0 < origin.qty and origin.is_total_cost_computed
                        and origin.total_cost > 0 and origin.order_id.currency_id == currency):
                    cost = origin.total_cost * line.qty / origin.qty
                correction = posted_refunds.get(line.uuid)
                if (origin and correction and correction.earning_date <= end
                        and correction.currency_id == currency and correction.origin_id.source_line_key == origin.uuid):
                    commission = correction.amount
            else:
                if line.is_total_cost_computed and line.total_cost > 0:
                    cost = line.total_cost
                entries = earnings[line.uuid].filtered(lambda entry: entry.id not in refund_entries)
                original = entries.filtered(lambda entry: entry.kind == 'work' and entry.source_order_key == order.uuid)
                if len(original) == 1 and all(entry.currency_id == currency for entry in entries):
                    commission = sum(entries.mapped('amount'))
                    # The paid-event ledger validated this tax-exclusive
                    # revenue on the server before posting the commission.
                    revenue = original.pos_basis_amount
                    worker = original.worker_id
            cost_source = _('Stored POS cost at checkout') if cost is not None else ''
            move_ids = []
            if combined:
                cost, cost_source, move_ids = self._profit_pos_historical_cost(line, origin, valuation)
            if cost is None:
                flags.append(_('Verified historical product cost is unavailable.'))
            if commission is None:
                flags.append(_('Posted commission or approved refund deduction is unavailable.'))
            day = order.date_order.replace(tzinfo=timezone.utc).astimezone(tz).date()
            row = self._profit_row(
                line, 'pos', day, currency, order.pos_reference or order.name,
                line.full_product_name or line.product_id.display_name, worker.name or '', line.qty,
                revenue, [(_('Historical product cost'), cost), (_('Commission'), commission)], flags,
            )
            row.update(unit_price=line.price_unit, discount=line.discount,
                       unit_cost=currency.round(cost / line.qty) if cost is not None else None,
                       cost_source=cost_source, valuation_move_ids=move_ids, model='pos.order', record_id=order.id)
            if combined:
                category_path = (line.product_id.categ_id.parent_path or '').split('/')
                fabric = any(int(key) in fabric_categories for key in category_path if key)
                row['category'] = ('fabric_revenue' if fabric else 'retail_revenue') if fabric_categories else None
            rows.append(row)
        return rows

    def _profit_tailoring_rows(self, company, start, end, query='', record_id=None):
        InvoiceLine = self.env['account.move.line']
        domain = Domain([
            ('company_id', '=', company.id), ('move_id.state', '=', 'posted'),
            ('move_id.move_type', 'in', ['out_invoice', 'out_refund']), ('display_type', '=', 'product'),
            ('date', '>=', start), ('date', '<=', end),
        ]) & (
            Domain('tailoring_line_id', '!=', False)
            | (Domain('move_id.move_type', '=', 'out_refund') & (
                Domain('move_id.tailoring_order_id', '!=', False)
                | Domain('move_id.reversed_entry_id.tailoring_order_id', '!=', False)
            ))
        ) & self._profit_search_domain(company, 'tailoring', query)
        if record_id is not None:
            domain &= Domain('id', '=', record_id)
        lines = InvoiceLine.search(domain)
        moves = self.env['account.move'].search([('id', 'in', lines.move_id.ids), ('company_id', '=', company.id)])
        # A POS-linked invoice belongs to POS revenue. Use the linkage only to
        # suppress double reporting, even if this user cannot access the POS order.
        duplicated = moves.sudo().filtered(lambda move: move.pos_order_ids or move.reversed_entry_id.pos_order_ids)
        lines = lines.filtered(lambda line: line.move_id in moves and line.move_id.id not in duplicated.ids)
        job_lines = self.env['tailoring.order.line'].with_context(active_test=False).search([
            ('id', 'in', lines.tailoring_line_id.ids), ('order_id.company_id', '=', company.id),
        ])
        order_ids = (job_lines.order_id | lines.move_id.tailoring_order_id | lines.move_id.reversed_entry_id.tailoring_order_id).ids
        orders = self.env['tailoring.order'].with_context(active_test=False).search([
            ('id', 'in', order_ids), ('company_id', '=', company.id),
        ])
        earnings = self._profit_work_entries(company, TAILORING_SOURCE, [str(line.id) for line in job_lines], end)
        # Repeated/partial invoicing has no recorded allocation for piecework.
        # Never charge the same job's ledger against multiple billed lines.
        bill_counts = dict(InvoiceLine._read_group([
            ('company_id', '=', company.id), ('tailoring_line_id', 'in', job_lines.ids),
            ('move_id.state', '=', 'posted'), ('move_id.move_type', '=', 'out_invoice'),
            ('display_type', '=', 'product'), ('date', '<=', end),
        ], ['tailoring_line_id'], ['__count']))
        rows = []
        for line in lines:
            move = line.move_id
            credit = move.move_type == 'out_refund'
            job = line.tailoring_line_id & job_lines
            order = (job.order_id or move.tailoring_order_id or move.reversed_entry_id.tailoring_order_id) & orders
            if not order:
                continue
            currency = move.currency_id
            flags = []
            costs = dict.fromkeys(('cutting', 'stitching'))
            names = []
            workers_by_role = {}
            if credit:
                flags.append(_('Credit note has no verified allocation of reversed production costs.'))
            elif not job or bill_counts.get(job, 0) != 1:
                flags.append(_('A unique billed garment line is required to allocate production costs.'))
            else:
                entries = earnings[str(job.id)].filtered(lambda entry: entry.source_order_key == str(order.id))
                for operation, label in (('cutting', _('Cutter')), ('stitching', _('Tailor'))):
                    operation_entries = entries.filtered(lambda entry: entry.operation == operation)
                    work = operation_entries.filtered(lambda entry: entry.kind == 'work')
                    if work:
                        workers_by_role[operation] = ', '.join(dict.fromkeys(work.worker_id.mapped('name')))
                        names.extend(self.env._('%(worker)s (%(role)s)', worker=name, role=label)
                                     for name in work.worker_id.mapped('name'))
                    # Completion proof comes from the posted work snapshot.
                    # Rework cycles contribute cost, but do not multiply units sold.
                    if (any(abs(entry.quantity - line.quantity) < 0.000001 for entry in work)
                            and all(entry.currency_id == currency for entry in operation_entries)):
                        costs[operation] = sum(operation_entries.mapped('amount'))
            material = None
            if not credit and job and job.fabric_line_ids and all(fabric.fabric_source == 'customer' for fabric in job.fabric_line_ids):
                material = 0.0
            if material is None and not credit:
                flags.append(_('Historical material cost is unavailable.'))
            if not credit and any(value is None for value in costs.values()):
                flags.append(_('Posted cutting and stitching costs for the billed quantity are incomplete.'))
            row = self._profit_row(
                line, 'tailoring', line.date, currency, order.name, job.garment_type_id.name or line.name,
                ', '.join(dict.fromkeys(names)), -line.quantity if credit else line.quantity,
                -line.price_subtotal if credit else line.price_subtotal,
                [(_('Cutting cost'), costs['cutting']), (_('Stitching cost'), costs['stitching']),
                 (_('Material cost'), material)], flags, customer=order.partner_id.name or '',
            )
            row.update(model='account.move', record_id=move.id, invoice=move.name, workers_by_role=workers_by_role, category='stitching_revenue')
            rows.append(row)
        return rows

    def _profit_rows(self, company, start, end, source, query='', record_id=None):
        return (self._profit_pos_rows if source == 'pos' else self._profit_tailoring_rows)(
            company, start, end, query, record_id,
        )

    def _profit_summary(self, rows, available, mode='profit'):
        totals = defaultdict(float)
        decimals = {}
        missing = 0
        missing_currencies = set()
        for row in rows:
            if row['profit'] is None:
                missing += 1
                missing_currencies.add(row['currency'])
                continue
            value = max(0, -row['profit']) if mode == 'loss' else row['profit']
            totals[row['currency']] += value
            decimals[row['currency']] = row['decimals']
        if not available:
            note = _('Source records are not accessible with your current permissions.')
        elif not rows:
            note = _('No eligible transactions in this period.')
        elif mode == 'loss' and missing:
            note = _('%s transactions lack verified costs and are excluded from measured losses.', missing)
        elif mode == 'loss':
            note = _('Loss magnitude of transactions with negative recorded contribution.')
        elif missing:
            note = _('%s transactions lack verified costs. Showing recorded contribution only.', missing)
        else:
            note = _('Recorded contribution before unallocated costs.')
        return {
            'values': [{'currency': name, 'decimals': decimals[name], 'value': round(total, decimals[name])}
                       for name, total in sorted(totals.items())
                       if mode != 'loss' or total or name not in missing_currencies],
            'missing': missing,
            'note': note,
        }

    def _profit_previous_period(self, period, start, end):
        span = end - start
        try:
            if period in ('month', 'last_month', 'year'):
                previous = start - (relativedelta(years=1) if period == 'year' else relativedelta(months=1))
                return (previous, previous + span) if previous + span < start else None
            shift = timedelta(days=7) if period == 'week' else span + timedelta(days=1)
            return start - shift, end - shift
        except (ValueError, OverflowError):
            return None

    def _profit_filters(self, source, query, sort, descending, mode):
        self._profit_check_mode(mode)
        if (source not in ('all', *SOURCES) or not isinstance(query, str) or len(query) > 160
                or sort not in ('date', mode) or type(descending) is not bool):
            raise ValidationError(_('Select valid profit history filters.'))
        # Escape wildcard characters so a literal search is predictable.
        return query.strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')

    def _profit_sorted_rows(self, by_source, source, sort, descending):
        rows = [row for key in SOURCES for row in by_source[key] if source in ('all', key)]
        if sort == 'date':
            return sorted(rows, key=lambda row: (row['date'], row['source'], row['id']), reverse=descending)
        # Keep currencies separate and unknown amounts at the end.
        direction = -1 if descending else 1
        if sort == 'loss':
            direction *= -1  # The UI sorts loss magnitudes, while rows stay signed.
        return sorted(rows, key=lambda row: (row['profit'] is None, row['currency'],
                                              direction * (row['profit'] or 0), row['id']))

    @api.model
    def get_owner_profit_report(self, company_id, period='month', date_from=None, date_to=None,
                                source='all', query='', sort='date', descending=True, page=1, include_summary=True, mode='profit'):
        company = self._profit_company(company_id)
        if mode == 'combined':
            return self._profit_combined_report(company, period, date_from, date_to, source, query, sort, descending, page)
        start, end = self._reporting_dates(period, date_from, date_to)
        query = self._profit_filters(source, query, sort, descending, mode)
        if type(page) is not int or page < 1 or type(include_summary) is not bool:
            raise ValidationError(_('Select a valid page.'))
        available = self._profit_available_sources()
        by_source = {key: self._profit_rows(company, start, end, key, query) if available[key] else [] for key in SOURCES}
        matching = {key: [row for row in value if self._profit_matches_mode(row, mode)]
                    for key, value in by_source.items()}
        rows = self._profit_sorted_rows(matching, source, sort, descending)
        pages = max(1, (len(rows) + PAGE_SIZE - 1) // PAGE_SIZE)
        page = min(page, pages)
        first = (page - 1) * PAGE_SIZE
        result = {
            'rows': rows[first:first + PAGE_SIZE], 'page': page, 'pages': pages, 'total': len(rows),
            'page_size': PAGE_SIZE, 'date_from': start.isoformat(), 'date_to': end.isoformat(),
            'counts': {'all': sum(map(len, matching.values())), **{key: len(value) for key, value in matching.items()}},
        }
        if include_summary:
            summary = {'net': self._profit_net_summary(mode)}
            previous = self._profit_previous_period(period, start, end)
            for key in SOURCES:
                current = self._profit_rows(company, start, end, key) if available[key] and query else by_source[key]
                summary[key] = self._profit_summary(current, available[key], mode)
                if previous and summary[key]['values'] and not summary[key]['missing']:
                    prior_rows = self._profit_rows(company, *previous, key)
                    prior = self._profit_summary(prior_rows, True, mode)
                    if not prior['missing']:
                        totals = {value['currency']: value['value'] for value in prior['values']}
                        for value in summary[key]['values']:
                            baseline = totals.get(value['currency'], 0)
                            if baseline > 0:
                                value['comparison'] = round(100 * (value['value'] - baseline) / baseline, 1)
            result['summary'] = summary
        return result

    @api.model
    def get_owner_profit_detail(self, company_id, source, record_id, period='month', date_from=None, date_to=None,
                                mode='profit'):
        company = self._profit_company(company_id)
        start, end = self._reporting_dates(period, date_from, date_to)
        if mode == 'combined':
            if type(record_id) is not int or source not in (*SOURCES, 'expenses', 'income'):
                raise AccessError(_('This financial transaction is unavailable.'))
            start, end = self._profit_period(company, period, date_from, date_to)
            rows = self._profit_combined_source(company, start, end, source, record_id=record_id)
            if not rows:
                raise AccessError(_('This financial transaction is unavailable.'))
            return rows[0]
        self._profit_check_mode(mode)
        if type(record_id) is not int or source not in SOURCES or not self._profit_available_sources()[source]:
            raise AccessError(_('This profit transaction is unavailable.'))
        rows = self._profit_rows(company, start, end, source, record_id=record_id)
        if not rows or not self._profit_matches_mode(rows[0], mode):
            raise AccessError(_('This financial transaction is unavailable.'))
        return rows[0]

    @api.model
    def get_owner_profit_export(self, company_id, period='month', date_from=None, date_to=None,
                                source='all', query='', sort='date', descending=True, mode='profit'):
        company = self._profit_company(company_id)
        if mode == 'combined':
            return self._profit_combined_export_rows(company, period, date_from, date_to, source, query, sort, descending)
        start, end = self._reporting_dates(period, date_from, date_to)
        query = self._profit_filters(source, query, sort, descending, mode)
        available = self._profit_available_sources()
        by_source = {key: self._profit_rows(company, start, end, key, query)
                     if available[key] and source in ('all', key) else [] for key in SOURCES}
        rows = self._profit_sorted_rows(by_source, source, sort, descending)
        headers = [_('Date'), _('Source'), _('Reference'), _('Item / Service'), _('Salesman / Worker'), _('Qty'),
                   _('Currency'), _('Revenue'), _('Cost')]
        if mode == 'loss':
            headers += [_('Historical product cost'), _('Commission'), _('Cutting cost'), _('Stitching cost'),
                        _('Material cost'), _('Other direct costs'), _('Loss')]
        else:
            headers.append(_('Profit'))
        export = [headers + [_('Notes')]]
        for row in rows:
            if not self._profit_matches_mode(row, mode):
                continue
            values = [row['date'], _('POS Sale') if row['source'] == 'pos' else _('Stitching'), row['reference'],
                      row['item'], row['workers'], row['qty'], row['currency'], row['revenue'], row['cost']]
            if mode == 'loss':
                parts = [component['value'] for component in row['components']]
                values += [*parts, None, None, None] if row['source'] == 'pos' else [None, None, *parts]
                # No verified transaction allocation for additional direct costs.
                values.append(None)
            export.append(values + [row['profit'], ' '.join(row['notes'])])
        return export

    def _profit_timezone(self, company):
        return ZoneInfo(company.partner_id.tz or self._reporting_tz().key)

    def _profit_period(self, company, period, date_from, date_to):
        today = datetime.now(self._profit_timezone(company)).date()
        starts = {
            'today': today, 'week': today - timedelta(days=today.weekday()),
            'month': today.replace(day=1), 'year': today.replace(month=1, day=1),
        }
        if period in starts:
            return starts[period], today
        if period == 'last_month':
            end = today.replace(day=1) - timedelta(days=1)
            return end.replace(day=1), end
        return self._reporting_dates(period, date_from, date_to)

    def _profit_pos_valuation(self, company, orders):
        Move = self.env['stock.move']
        Picking = self.env['stock.picking']
        if not ({'value', 'is_in', 'is_out'} <= set(Move._fields)
                and Move.has_access('read') and Picking.has_access('read')):
            return {}
        pickings = Picking.search([('pos_order_id', 'in', orders.ids), ('company_id', '=', company.id)])
        moves = Move.search([('picking_id', 'in', pickings.ids), ('company_id', '=', company.id),
                             ('state', '=', 'done')])
        by_product = defaultdict(list)
        for move in moves:
            if move.is_out != move.is_in:
                by_product[move.picking_id.pos_order_id.id, move.product_id.id, move.is_in].append(move)
        return by_product

    def _profit_pos_historical_cost(self, line, original, valuation):
        order = line.order_id
        product = line.product_id
        if product.is_storable:
            moves = valuation.get((order.id, product.id, line.qty < 0), [])
            # A consolidated picking cannot supply an unambiguous per-line
            # valuation when the same product was sold on several lines.
            same_product = order.lines.filtered(lambda other: other.product_id == product
                                                and (other.qty < 0) == (line.qty < 0))
            if not moves or len(same_product) != 1:
                return None, '', []
            if line.qty < 0:
                original_moves = valuation.get((original.order_id.id, product.id, False), [])
                if not original or not all(move.origin_returned_move_id in original_moves for move in moves):
                    return None, '', []
            valued_qty = sum(move._get_valued_qty() for move in moves)
            sold_qty = line.product_uom_id._compute_quantity(abs(line.qty), product.uom_id, round=False)
            if not product.uom_id.is_zero(valued_qty - sold_qty):
                return None, '', []
            value = sum(move.value for move in moves)
            if value <= 0:
                return None, '', []
            if order.currency_id != order.company_id.currency_id:
                Rate = self.env['res.currency.rate']
                if not Rate.has_access('read') or not Rate.search_count([
                    ('currency_id', '=', order.currency_id.id), ('name', '<=', order.date_order.date()),
                    ('company_id', 'in', [False, order.company_id.root_id.id]),
                ], limit=1):
                    return None, '', []
            cost = order.company_id.currency_id._convert(value, order.currency_id, order.company_id,
                                                         order.date_order.date(), round=False)
            return (-cost if line.qty < 0 else cost), _('Completed stock move valuation'), [move.id for move in moves]
        if line.qty < 0:
            if (original and original.qty > 0 and original.order_id.currency_id == order.currency_id
                    and original.is_total_cost_computed and original.total_cost > 0):
                return original.total_cost * line.qty / original.qty, _('Original POS cost snapshot'), []
            return None, '', []
        if line.is_total_cost_computed and line.total_cost > 0:
            return line.total_cost, _('Stored POS cost at checkout'), []
        return None, '', []

    def _profit_account_domain(self, company, start, end, types=ACCOUNT_TYPES, state='posted', include_stock=False):
        domain = Domain([
            ('company_id', '=', company.id), ('move_id.state', '=', state),
            ('date', '>=', start), ('date', '<=', end), ('account_id.account_type', 'in', types),
        ])
        return domain if include_stock else domain & ~self._profit_stock_purchase_domain()

    def _profit_stock_purchase_domain(self):
        return Domain([
            ('move_id.move_type', 'in', ['in_invoice', 'in_refund']), ('display_type', '=', 'product'),
            ('product_id.is_storable', '=', True), ('account_id.account_type', 'in', EXPENSE_TYPES),
        ])

    def _profit_account_access(self):
        return all(self.env[model].has_access('read') for model in ('account.move', 'account.move.line', 'account.account'))

    def _profit_accounting_totals(self, company, start, end):
        currency = company.currency_id
        result = {'currency': currency.name, 'decimals': currency.decimal_places, 'revenue': None,
                  'cost': None, 'net': None, 'margin': None, 'income_other': None, 'operating': None,
                  'depreciation': None, 'cost_of_revenue': None, 'direct': None, 'operating_total': None, 'gross': None,
                  'statement': [], 'count': 0, 'notes': []}
        if not self._profit_account_access():
            result['notes'].append(_('Posted accounting records are unavailable with your access rights.'))
            return result
        Line = self.env['account.move.line']
        groups = Line._read_group(
            self._profit_account_domain(company, start, end), ['account_id'], ['balance:sum', '__count'],
        )
        result['count'] = sum(count for _, _, count in groups)
        policy = self.search([('company_id', '=', company.id)], limit=1)
        mappings = {mapping.account_id.id: mapping.category for mapping in policy.profit_account_mapping_ids}
        configured = set(mappings.values())
        category_values = defaultdict(float)
        unmapped = []
        balances = defaultdict(float)
        for account, balance, _count in groups:
            kind = account.account_type
            balances[kind] += balance
            category = mappings.get(account.id)
            if category and kind in PROFIT_CATEGORY_TYPES[category]:
                category_values[category] += -balance if kind in INCOME_TYPES else balance
            else:
                unmapped.append(account.display_name)
        if groups:
            result.update(revenue=currency.round(-sum(balances[kind] for kind in INCOME_TYPES)),
                          cost=currency.round(sum(balances[kind] for kind in EXPENSE_TYPES)),
                          income_other=currency.round(-balances['income_other']),
                          operating=currency.round(balances['expense']),
                          depreciation=currency.round(balances['expense_depreciation']),
                          cost_of_revenue=currency.round(balances['expense_direct_cost']))
        covered = (policy.profit_reconciled_from and policy.profit_reconciled_through
                   and policy.profit_reconciled_from <= start <= end <= policy.profit_reconciled_through)
        if not covered:
            result['notes'].append(_('The period is outside the owner-confirmed accounting coverage for POS, tailoring, '
                                     'inventory, salaries, and operating expenses.'))
        if not policy.profit_fabric_category_ids:
            result['notes'].append(_('Set Fabric Product Categories on the company policy to classify POS fabric sales and COGS.'))
        optional = {'other_income', 'materials', 'other_direct'}
        missing = [_(label) for key, label in PROFIT_CATEGORIES if key not in configured and key not in optional]
        if missing:
            result['notes'].append(_('Set company P&L account mappings for %s.', ', '.join(missing)))
        if unmapped:
            result['notes'].append(_('Posted accounts lack a valid P&L mapping: %s.', ', '.join(sorted(unmapped))))
        if not (self.env.su or self.env.user.has_group('account.group_account_manager')):
            result['notes'].append(_('Accounting manager access is required to show a full reconciled net result.'))
        if not groups:
            result['notes'].append(_('No posted income or expense account lines were found in the company and period.'))
        if Line.search_count(self._profit_account_domain(company, start, end, state='draft'), limit=1):
            result['notes'].append(_('Draft income or expense entries remain in the selected period.'))
        purchase_expense = (self._profit_account_domain(company, start, end, include_stock=True)
                            & self._profit_stock_purchase_domain())
        if Line.search_count(purchase_expense, limit=1):
            result['notes'].append(_('A stocked-product Vendor Bill is posted directly to a P&L account. '
                                     'Reconcile purchase and inventory valuation before reporting net profit.'))
        result['statement'] = [
            {'key': key, 'label': _(label), 'group': 'income' if index < 4 else 'direct' if index < 10 else 'operating',
             'amount': currency.round(category_values[key]) if key in category_values or (covered and key in configured) else None,
             'configured': key in configured}
            for index, (key, label) in enumerate(PROFIT_CATEGORIES)
            if key not in optional or key in configured
        ]
        if not result['notes']:
            result['direct'] = currency.round(sum(row['amount'] or 0 for row in result['statement'] if row['group'] == 'direct'))
            result['operating_total'] = currency.round(sum(row['amount'] or 0 for row in result['statement'] if row['group'] == 'operating'))
            result['gross'] = currency.round(result['revenue'] - result['direct'])
            result['net'] = currency.round(result['gross'] - result['operating_total'])
            if result['revenue']:
                result['margin'] = result['net'] / result['revenue'] * 100
        return result

    def _profit_account_rows(self, company, start, end, source, query='', record_id=None):
        if not self._profit_account_access():
            return []
        category = source.removeprefix('mapped_') if source.startswith('mapped_') else None
        if category:
            mappings = self.search([('company_id', '=', company.id)], limit=1).profit_account_mapping_ids
            accounts = mappings.filtered(lambda mapping: mapping.category == category).account_id
            types = PROFIT_CATEGORY_TYPES[category]
            domain = self._profit_account_domain(company, start, end, types) & Domain('account_id', 'in', accounts.ids)
        else:
            types = ACCOUNT_SOURCES[source]
            domain = self._profit_account_domain(company, start, end, types)
        income = all(kind in INCOME_TYPES for kind in types)
        if query:
            domain &= Domain.OR([Domain(field, 'ilike', query) for field in
                                 ('name', 'move_id.name', 'account_id.name', 'partner_id.name')])
        if record_id is not None:
            domain &= Domain('id', '=', record_id)
        lines = self.env['account.move.line'].search(domain)
        moves = self.env['account.move'].search([('id', 'in', lines.move_id.ids), ('company_id', '=', company.id)])
        currency = company.currency_id
        rows = []
        for line in lines.filtered(lambda item: item.move_id in moves):
            row = self._profit_row(
                line, 'income' if income else 'expenses', line.date, currency, line.move_id.name,
                line.name or line.account_id.display_name, line.partner_id.name or '', None,
                -line.balance if income else 0, [] if income else [(line.account_id.display_name, line.balance)], [],
            )
            row.update(profit=None, model='account.move', record_id=line.move_id.id, account=line.account_id.display_name,
                       source_type=line.move_id.move_type, original_currency=line.currency_id.name,
                       original_amount=-line.amount_currency if income else line.amount_currency)
            rows.append(row)
        return rows

    def _profit_combined_source(self, company, start, end, source, query='', record_id=None):
        if source in ACCOUNT_SOURCES or source.startswith('mapped_'):
            return self._profit_account_rows(company, start, end, source, query, record_id)
        if not self._profit_available_sources()[source]:
            return []
        if source == 'pos':
            return self._profit_pos_rows(company, start, end, query, record_id, combined=True)
        return self._profit_tailoring_rows(company, start, end, query, record_id)

    def _profit_combined_breakdown(self, company, start, end, rows, accounting):
        totals = defaultdict(lambda: defaultdict(float))
        precision = {company.currency_id.name: company.currency_id.decimal_places}
        partial = set()
        available = self._profit_available_sources()
        notes = list(accounting['notes'])
        for source, source_rows in rows.items():
            if not available[source]:
                notes.append(_('Operational source unavailable with your access rights — %s', source))
                continue
            for row in source_rows:
                currency = row['currency']
                precision[currency] = row['decimals']
                totals[source][currency] += row['revenue']
                category = row.get('category')
                if category in ('fabric_revenue', 'retail_revenue'):
                    totals[category][currency] += row['revenue']
                    if row['components'][0]['value'] is not None:
                        totals[category.replace('_revenue', '_cogs')][currency] += row['components'][0]['value']
                    else:
                        partial.add(category.replace('_revenue', '_cogs'))
                for key, part in zip(COMPONENT_KEYS[source], row['components']):
                    if part['value'] is None:
                        partial.add(key)
                    else:
                        totals[key][currency] += part['value']
        # Period ledger costs include work on jobs outside the invoice window.
        # These are reconciliation figures and never added to accounting totals.
        earnings = self.env['nx.commission.earning']._read_group([
            ('company_id', '=', company.id), ('earning_date', '>=', start), ('earning_date', '<=', end),
            *POSTED_EARNINGS,
        ], ['operation', 'currency_id'], ['amount:sum'])
        for operation, currency, amount in earnings:
            key = 'ledger_' + operation
            totals[key][currency.name] += amount
            precision[currency.name] = currency.decimal_places
        salaries = self.env['nx.commission.settlement']._read_group([
            ('company_id', '=', company.id), ('state', 'in', ['approved', 'partial', 'paid']),
            ('month', '>=', start), ('month', '<=', end),
        ], ['month:month', 'currency_id'], ['salary_total:sum'])
        for month, currency, amount in salaries:
            if month + relativedelta(months=1) - timedelta(days=1) <= end:
                totals['salary'][currency.name] += amount
                precision[currency.name] = currency.decimal_places

        definitions = [
            ('pos', _('POS sales revenue'), 'pos'), ('tailoring', _('Tailoring / stitching revenue'), 'tailoring'),
            ('fabric_revenue', _('Fabric sales from POS'), 'fabric_pos'), ('retail_revenue', _('Other retail sales from POS'), 'retail_pos'),
            ('fabric_cogs', _('Historical fabric COGS'), 'fabric_pos'), ('retail_cogs', _('Historical retail COGS'), 'retail_pos'),
            ('cutting', _('Attributed cutting cost'), 'tailoring'), ('stitching', _('Attributed stitching cost'), 'tailoring'),
            ('product_cost', _('Verified POS product cost'), 'pos'),
            ('ledger_pos_sale', _('Salesman commissions (posted)'), 'pos'),
            ('ledger_cutting', _('Cutter earnings (posted)'), 'tailoring'),
            ('ledger_stitching', _('Tailor earnings (posted)'), 'tailoring'),
            ('material', _('Verified material costs'), 'tailoring'),
            ('salary', _('Approved salary snapshots (whole months)'), None),
        ]
        breakdown = []
        for key, label, source in definitions:
            amounts = [{'currency': name, 'decimals': precision[name], 'value': round(value, precision[name])}
                       for name, value in sorted(totals[key].items())]
            breakdown.append({'key': key, 'label': label, 'values': amounts, 'source': source,
                              'status': 'partial' if key in partial else 'recorded' if amounts else 'unavailable'})
        for key, label, source in (
            ('income_other', _('Other income (posted accounts)'), 'other_income'),
            ('operating', _('Operating and payroll expenses (posted accounts)'), 'operating'),
            ('cost_of_revenue', _('Cost of revenue (posted accounts)'), 'cost_of_revenue'),
            ('depreciation', _('Depreciation (posted accounts)'), 'depreciation'),
        ):
            value = accounting[key]
            breakdown.append({'key': key, 'label': label, 'source': source,
                              'values': [{'currency': accounting['currency'], 'decimals': accounting['decimals'],
                                          'value': value}] if value is not None else [],
                              'status': 'recorded' if value is not None else 'unavailable'})
        if partial:
            notes.append(_('Some transactions lack verified product, labor, material, or commission costs. '
                           'Their contribution remains unavailable.'))
        if not totals['salary']:
            notes.append(_('No approved salary snapshot for a whole month in this period. '
                           'Short periods use posted wage accruals in the accounts where recorded.'))
        recorded = {}
        for currency, decimals in sorted(precision.items()):
            recognized = any(currency in totals[source] for source in SOURCES)
            if recognized:
                recorded[currency] = {
                    'currency': currency, 'decimals': decimals,
                    'revenue': round(sum(totals[source].get(currency, 0) for source in SOURCES), decimals),
                    'cost': (round(sum(totals[key].get(currency, 0) for key in
                                       ('product_cost', 'commission', 'cutting', 'stitching', 'material')), decimals)
                             if any(currency in totals[key] for key in
                                    ('product_cost', 'commission', 'cutting', 'stitching', 'material')) else None),
                }
        return breakdown, notes, list(recorded.values())

    def _profit_combined_filters(self, source, query, sort, descending):
        if source not in COMBINED_SOURCES or sort not in ('date', 'profit') or type(descending) is not bool:
            raise ValidationError(_('Select valid Profit & Loss filters.'))
        return self._profit_filters('all', query, sort, descending, 'profit')

    def _profit_combined_matching(self, company, start, end, source, query, sort, descending, operational):
        if source in ACCOUNT_SOURCES or source.startswith('mapped_'):
            rows = self._profit_combined_source(company, start, end, source, query)
            return sorted(rows, key=lambda row: (row['date'], row['id']), reverse=descending)
        row_source = 'pos' if source in ('fabric_pos', 'retail_pos') else source if source in SOURCES else 'all'
        rows = self._profit_sorted_rows(operational, row_source, sort, descending)
        if source in ('fabric_pos', 'retail_pos'):
            return [row for row in rows if row['category'] == source.replace('_pos', '_revenue')]
        if source == 'all':
            rows += self._profit_account_rows(company, start, end, 'expenses', query)
            rows += self._profit_account_rows(company, start, end, 'other_income', query)
            if sort == 'date':
                rows.sort(key=lambda row: (row['date'], row['source'], row['id']), reverse=descending)
        if source == 'gain':
            return [row for row in rows if row['profit'] is not None and row['profit'] > 0]
        if source == 'loss_history':
            return [row for row in rows if row['profit'] is not None and row['profit'] < 0]
        return rows

    def _profit_monthly_chart(self, company, start, end, accounting):
        if accounting['net'] is None:
            return []
        policy = self.search([('company_id', '=', company.id)], limit=1)
        groups = self.env['account.move.line']._read_group(
            self._profit_account_domain(company, start, end),
            ['date:month', 'account_id'], ['balance:sum'],
        )
        months = defaultdict(lambda: {'revenue': 0, 'cost': 0})
        mapped = {mapping.account_id.id: mapping.category for mapping in policy.profit_account_mapping_ids}
        invalid = set()
        for month, account, balance in groups:
            category = mapped.get(account.id)
            if not category or account.account_type not in PROFIT_CATEGORY_TYPES[category]:
                invalid.add(month)
                continue
            if account.account_type in INCOME_TYPES:
                months[month]['revenue'] -= balance
            else:
                months[month]['cost'] += balance
        drafts = self.env['account.move.line']._read_group(
            self._profit_account_domain(company, start, end, state='draft'), ['date:month'], ['__count'],
        )
        invalid.update(month for month, _count in drafts)
        stock_purchases = self.env['account.move.line']._read_group(
            self._profit_account_domain(company, start, end, include_stock=True) & self._profit_stock_purchase_domain(),
            ['date:month'], ['__count'],
        )
        invalid.update(month for month, _count in stock_purchases)
        return [{'month': str(month), **{key: company.currency_id.round(amount) for key, amount in values.items()}}
                for month, values in sorted(months.items()) if month not in invalid and min(values.values()) >= 0]

    def _profit_combined_report(self, company, period, date_from, date_to, source, query, sort, descending, page,
                                export=False):
        if type(page) is not int or page < 1:
            raise ValidationError(_('Select a valid page.'))
        query = self._profit_combined_filters(source, query, sort, descending)
        start, end = self._profit_period(company, period, date_from, date_to)
        accounting = self._profit_accounting_totals(company, start, end)
        operational = {key: self._profit_combined_source(company, start, end, key) for key in SOURCES}
        breakdown, notes, operational_totals = self._profit_combined_breakdown(company, start, end, operational, accounting)
        evidence_keys = {'stitching_revenue': 'tailoring', 'cutter': 'cutting', 'tailor': 'stitching',
                         'materials': 'material', 'sales_commission': 'ledger_pos_sale', 'salaries': 'salary'}
        evidence = {line['key']: line for line in breakdown}
        for line in accounting['statement']:
            line['evidence'] = evidence.get(evidence_keys.get(line['key'], line['key']))
        history = {key: self._profit_combined_source(company, start, end, key, query) for key in SOURCES} if query else operational
        rows = self._profit_combined_matching(company, start, end, source, query, sort, descending, history)
        pages = max(1, (len(rows) + PAGE_SIZE - 1) // PAGE_SIZE)
        page = min(page, pages)
        offset = (page - 1) * PAGE_SIZE
        return {'rows': rows if export else rows[offset:offset + PAGE_SIZE], 'page': page,
                'pages': pages, 'page_size': PAGE_SIZE, 'total': len(rows),
                'date_from': str(start), 'date_to': str(end), 'company': company.name,
                'accounting': accounting, 'breakdown': breakdown, 'notes': notes,
                'operational_totals': operational_totals,
                'chart': self._profit_monthly_chart(company, start, end, accounting) if not export else [],
                'accounting_available': self._profit_account_access()}

    def _profit_combined_export_rows(self, company, period, date_from, date_to, source, query, sort, descending):
        result = self._profit_combined_report(company, period, date_from, date_to, source, query, sort, descending,
                                              1, export=True)
        accounting = result['accounting']
        output = [[_('Profit & Loss'), result['company'], result['date_from'], result['date_to'], accounting['currency']],
                  [_('Basis'), _('Posted company accounts; operational breakdown is not additive to accounts.')],
                  [_('Recorded account revenue'), accounting['revenue']],
                  [_('Recorded account costs'), accounting['cost']], [_('Total Direct Costs'), accounting['direct']],
                  [_('Gross Profit'), accounting['gross']], [_('Total Operating Expenses'), accounting['operating_total']],
                  [_('Net result'), accounting['net']],
                  [_('Profit margin (%)'), accounting['margin']]]
        output.extend([line['label'], accounting['currency'], line['amount'], line['group']]
                      for line in accounting['statement'])
        output.extend([_('Recorded operational subtotal'), value['currency'], value['revenue'], value['cost']]
                      for value in result['operational_totals'])
        output.extend([_('Warning'), note] for note in result['notes'])
        for line in result['breakdown']:
            output.extend([line['label'], value['currency'], value['value'], line['status']]
                          for value in line['values'] or [{'currency': None, 'value': None}])
        output.append([])
        output.append([_('Date'), _('Source'), _('Reference'), _('Item / Service'), _('Salesman / Worker'), _('Qty'),
                       _('Currency'), _('Unit sale price'), _('Discount (%)'), _('Unit cost'), _('Net revenue'),
                       _('Total cost'), _('Product cost'), _('Commission'), _('Cutting'), _('Stitching'),
                       _('Materials'), _('Contribution'), _('Cost evidence'), _('Original Currency'),
                       _('Original Amount'), _('Notes')])
        for row in result['rows']:
            parts = dict(zip(COMPONENT_KEYS.get(row['source'], ()), (part['value'] for part in row['components'])))
            output.append([row['date'], row['source'], row['reference'], row['item'], row['workers'], row['qty'],
                           row['currency'], row.get('unit_price'), row.get('discount'), row.get('unit_cost'),
                           row['revenue'], row['cost'], *[parts.get(key) for key in
                           ('product_cost', 'commission', 'cutting', 'stitching', 'material')],
                           row['profit'], row.get('cost_source'), row.get('original_currency'), row.get('original_amount'),
                           ' '.join(row['notes'])])
        return output

    @api.model
    def get_owner_profit_file(self, company_id, period, date_from, date_to, source, query, sort, descending, format):
        company = self._profit_company(company_id)
        if format not in ('xlsx', 'pdf'):
            raise ValidationError(_('Select a supported export format.'))
        rows = self._profit_combined_export_rows(company, period, date_from, date_to, source, query, sort, descending)
        if format == 'xlsx':
            stream = BytesIO()
            with xlsxwriter.Workbook(stream, {'in_memory': True, 'strings_to_formulas': False,
                                             'strings_to_urls': False}) as workbook:
                sheet = workbook.add_worksheet('Profit and Loss')
                sheet.set_column(0, 19, 18)
                for index, row in enumerate(rows):
                    sheet.write_row(index, 0, row)
            content = stream.getvalue()
        else:
            body = ''.join('<tr>' + ''.join('<td>%s</td>' % escape(value if value is not None else '')
                                           for value in row) + '</tr>' for row in rows)
            html = ('<html><meta charset="UTF-8"><style>table{border-collapse:collapse;width:100%%}'
                    'td{border:1px solid #ddd;padding:4px;font-size:8px}tr{page-break-inside:avoid}'
                    '</style><body><table>%s</table></body></html>') % body
            content = self.env['ir.actions.report']._run_wkhtmltopdf([html], landscape=True)
        return {'data': b64encode(content).decode(), 'format': format}
