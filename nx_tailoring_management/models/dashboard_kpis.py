from calendar import monthrange
from datetime import datetime, time, timedelta

import pytz

from odoo import api, fields, models
from odoo.exceptions import AccessError


class TailoringDashboardKPIs(models.Model):
    _inherit = 'tailoring.order'

    @api.model
    def _dashboard_period_bounds(self, period, today):
        """Return (start_date, end_date, prev_start, prev_end, comparison_label)."""
        if period == 'today':
            prev_day = today - timedelta(days=1)
            return today, today, prev_day, prev_day, 'vs yesterday'

        if period == 'this_week':
            start = today - timedelta(days=today.weekday())
            prev_start = start - timedelta(days=7)
            prev_end = prev_start + timedelta(days=(today - start).days)
            return start, today, prev_start, prev_end, 'vs last week'

        if period == 'this_year':
            start = today.replace(month=1, day=1)
            try:
                prev_start = start.replace(year=start.year - 1)
                prev_end = today.replace(year=today.year - 1)
            except ValueError:
                prev_start = start.replace(year=start.year - 1)
                prev_end = today.replace(year=today.year - 1, day=28)
            return start, today, prev_start, prev_end, 'vs last year'

        if period == 'all_time':
            return None, None, None, None, ''

        # Default: this_month
        start = today.replace(day=1)
        prev_month_end = start - timedelta(days=1)
        prev_start = prev_month_end.replace(day=1)
        prev_day = min(today.day, prev_month_end.day)
        prev_end = prev_month_end.replace(day=prev_day)
        return start, today, prev_start, prev_end, 'vs last month'

    @api.model
    def _compute_trend(self, current_val, previous_val, invert_color=False):
        """Return trend percentage, direction, and semantic tone.

        When the prior period has no baseline (None or 0), return a neutral N/A
        indicator instead of fabricating +100%.
        """
        if previous_val is None or previous_val == 0:
            return {
                'pct': None,
                'display': 'N/A',
                'direction': 'neutral',
                'tone': 'neutral',
            }
        pct = round(((current_val - previous_val) / abs(previous_val)) * 100)
        if pct == 0:
            return {
                'pct': 0,
                'display': '0%',
                'direction': 'neutral',
                'tone': 'neutral',
            }
        direction = 'down' if pct < 0 else 'up'
        sign = '+' if pct > 0 else ''
        if invert_color:
            tone = 'negative' if pct > 0 else 'positive'
        else:
            tone = 'negative' if pct < 0 else 'positive'
        return {
            'pct': pct,
            'display': f'{sign}{pct}%',
            'direction': direction,
            'tone': tone,
        }

    @api.model
    def _sum_in_currency(self, orders, field_name, target_currency, today):
        """Sum a monetary field across orders, converting to target_currency when needed."""
        total = 0.0
        for order in orders:
            val = getattr(order, field_name, 0.0) or 0.0
            order_curr = order.currency_id or order.company_id.currency_id
            if order_curr and target_currency and order_curr != target_currency:
                val = order_curr._convert(
                    val, target_currency, order.company_id or self.env.company,
                    order.order_date or today,
                )
            total += val
        return total

    @api.model
    def _compute_workflow_and_distribution(self, scoped_orders, start_date, end_date):
        """Group non-cancelled scoped orders by real tailoring.order.state values."""
        stage_defs = [
            ('pending', 'Pending', '#f6dcb0', 'pending'),
            ('stitching', 'Stitching', '#a8711c', 'stitching'),
            ('done', 'Done', '#c7df9b', 'ready'),
            ('delivered', 'Delivered', '#78b847', 'delivered'),
        ]

        grouped = {
            key: scoped_orders.filtered(lambda o, k=key: o.state == k)
            for key, _, _, _ in stage_defs
        }
        total = sum(len(recs) for recs in grouped.values())

        workflow_stages = []
        distribution_items = []

        for key, label, color, icon in stage_defs:
            recs = grouped[key]
            count = len(recs)
            pct = round((count / total) * 100, 1) if total > 0 else 0.0
            domain = [('state', '=', key)]
            if start_date:
                domain.append(('order_date', '>=', fields.Date.to_string(start_date)))
            if end_date:
                domain.append(('order_date', '<=', fields.Date.to_string(end_date)))

            workflow_stages.append({
                'key': key,
                'label': label,
                'count': count,
                'order_ids': recs.ids,
                'domain': domain,
                'icon': icon,
            })
            distribution_items.append({
                'key': key,
                'label': label,
                'count': count,
                'percentage': pct,
                'percentage_display': f'{pct:.1f}%',
                'color': color,
                'order_ids': recs.ids,
                'domain': domain,
            })

        return workflow_stages, {
            'total': total,
            'items': distribution_items,
        }

    @api.model
    def _compute_monthly_revenue_trend(self, today, target_currency):
        """Return 6 rolling calendar months of posted invoice revenue and order counts."""
        months = []
        year = today.year
        month = today.month
        for _ in range(6):
            first_day = today.replace(year=year, month=month, day=1)
            last_day = today.replace(year=year, month=month, day=monthrange(year, month)[1])
            months.append({
                'key': f'{year:04d}-{month:02d}',
                'label': first_day.strftime('%b'),
                'start': first_day,
                'end': last_day,
                'revenue': 0.0,
                'orders': 0,
            })
            month -= 1
            if month == 0:
                month = 12
                year -= 1
        months.reverse()

        window_start = months[0]['start']
        window_end = months[-1]['end']
        bucket_map = {m['key']: m for m in months}

        Order = self.with_context(active_test=True, include_cancelled=True)
        order_groups = Order._read_group(
            [
                ('state', '!=', 'cancelled'),
                ('order_date', '>=', window_start),
                ('order_date', '<=', window_end),
            ],
            groupby=['order_date:month'],
            aggregates=['__count'],
        )
        for month_dt, count in order_groups:
            if month_dt:
                ym = month_dt.strftime('%Y-%m')
                if ym in bucket_map:
                    bucket_map[ym]['orders'] = count

        revenue_accessible = True
        try:
            Move = self.env['account.move']
            if Move.has_access('read'):
                posted_invoices = Move.search([
                    ('move_type', '=', 'out_invoice'),
                    ('state', '=', 'posted'),
                    ('tailoring_order_id', '!=', False),
                    ('invoice_date', '>=', window_start),
                    ('invoice_date', '<=', window_end),
                ])
                for inv in posted_invoices:
                    inv_date = inv.invoice_date or inv.date
                    if not inv_date:
                        continue
                    ym = inv_date.strftime('%Y-%m')
                    if ym not in bucket_map:
                        continue
                    amount = inv.amount_total or 0.0
                    inv_curr = inv.currency_id or inv.company_id.currency_id
                    if inv_curr and target_currency and inv_curr != target_currency:
                        amount = inv_curr._convert(
                            amount, target_currency, inv.company_id or self.env.company,
                            inv_date,
                        )
                    bucket_map[ym]['revenue'] += amount
            else:
                revenue_accessible = False
        except AccessError:
            revenue_accessible = False

        return {
            'labels': [m['label'] for m in months],
            'month_ranges': [
                {
                    'start': fields.Date.to_string(m['start']),
                    'end': fields.Date.to_string(m['end']),
                    'label': m['label'],
                }
                for m in months
            ],
            'revenue': [round(m['revenue'], 2) for m in months],
            'orders': [m['orders'] for m in months],
            'currency_code': target_currency.name or 'USD',
            'revenue_accessible': revenue_accessible,
        }

    @api.model
    def get_dashboard_kpis(self, period='this_month'):
        """Return welcome metadata, 8 KPI cards, workflow, revenue trend, and status distribution."""
        valid_periods = {'today', 'this_week', 'this_month', 'this_year', 'all_time'}
        if period not in valid_periods:
            period = 'this_month'

        user = self.env.user
        tz_name = user.tz or 'UTC'
        try:
            user_tz = pytz.timezone(tz_name)
        except Exception:
            user_tz = pytz.UTC

        now_utc = fields.Datetime.now()
        now_local = pytz.UTC.localize(now_utc).astimezone(user_tz)
        today = now_local.date()
        formatted_date = now_local.strftime('%a, %b ') + str(now_local.day) + now_local.strftime(', %Y')

        start_date, end_date, prev_start, prev_end, comp_label = self._dashboard_period_bounds(period, today)
        currency = self._get_tailoring_currency()
        currency_code = currency.name or 'USD'

        Order = self.with_context(active_test=True, include_cancelled=True)
        Partner = self.env['res.partner']

        def _date_domain(s_date, e_date):
            dom = [('state', '!=', 'cancelled')]
            if s_date:
                dom.append(('order_date', '>=', s_date))
            if e_date:
                dom.append(('order_date', '<=', e_date))
            return dom

        current_orders = Order.search(_date_domain(start_date, end_date))
        prev_orders = Order.search(_date_domain(prev_start, prev_end)) if prev_start else Order.browse()

        # 1. Total Orders
        total_orders = len(current_orders)
        prev_total_orders = len(prev_orders) if prev_start else None

        # 2. Orders in Stitching
        stitching_orders = Order.search_count([('state', '=', 'stitching')])
        prev_stitching = len(prev_orders.filtered(lambda o: o.state == 'stitching')) if prev_start else None

        # 3. Delivered Today (user timezone day bounds) vs Yesterday
        today_start_utc = user_tz.localize(datetime.combine(today, time.min)).astimezone(pytz.UTC).replace(tzinfo=None)
        today_end_utc = user_tz.localize(datetime.combine(today, time.max)).astimezone(pytz.UTC).replace(tzinfo=None)
        yesterday = today - timedelta(days=1)
        yest_start_utc = user_tz.localize(datetime.combine(yesterday, time.min)).astimezone(pytz.UTC).replace(tzinfo=None)
        yest_end_utc = user_tz.localize(datetime.combine(yesterday, time.max)).astimezone(pytz.UTC).replace(tzinfo=None)

        delivered_today = Order.search_count([
            ('state', '=', 'delivered'),
            '|',
            '&', ('delivered_at', '>=', today_start_utc), ('delivered_at', '<=', today_end_utc),
            '&', ('delivered_at', '=', False), ('delivery_date', '=', today),
        ])
        delivered_yesterday = Order.search_count([
            ('state', '=', 'delivered'),
            '|',
            '&', ('delivered_at', '>=', yest_start_utc), ('delivered_at', '<=', yest_end_utc),
            '&', ('delivered_at', '=', False), ('delivery_date', '=', yesterday),
        ])

        # 4. Pending Deliveries
        pending_deliveries = Order.search_count([('state', 'in', ('pending', 'stitching', 'done'))])
        prev_pending = len(prev_orders.filtered(lambda o: o.state in ('pending', 'stitching', 'done'))) if prev_start else None

        # 5. Active Customers
        active_customers = Partner.search_count([('is_tailoring_customer', '=', True)])
        if prev_end:
            prev_end_utc = user_tz.localize(datetime.combine(prev_end, time.max)).astimezone(pytz.UTC).replace(tzinfo=None)
            prev_customers = Partner.search_count([
                ('is_tailoring_customer', '=', True),
                ('create_date', '<=', prev_end_utc),
            ])
        else:
            prev_customers = None

        # 6. Revenue This Month (amount_total)
        revenue_val = self._sum_in_currency(current_orders, 'amount_total', currency, today)
        prev_revenue = self._sum_in_currency(prev_orders, 'amount_total', currency, today) if prev_start else None

        # 7. Advance Received (amount_paid)
        advance_val = self._sum_in_currency(current_orders, 'amount_paid', currency, today)
        prev_advance = self._sum_in_currency(prev_orders, 'amount_paid', currency, today) if prev_start else None

        # 8. Outstanding Balance (remaining_balance)
        outstanding_val = self._sum_in_currency(current_orders, 'remaining_balance', currency, today)
        prev_outstanding = self._sum_in_currency(prev_orders, 'remaining_balance', currency, today) if prev_start else None

        def _fmt_money(amount):
            return f"{currency_code} {round(amount):,}"

        cards = [
            {
                'key': 'total_orders',
                'title': 'Total Orders',
                'value': f"{total_orders:,}",
                'trend': self._compute_trend(total_orders, prev_total_orders),
                'comparison_label': comp_label,
                'is_primary': True,
                'icon': 'scissors',
            },
            {
                'key': 'orders_in_stitching',
                'title': 'Orders in Stitching',
                'value': f"{stitching_orders:,}",
                'trend': self._compute_trend(stitching_orders, prev_stitching),
                'comparison_label': '',
                'is_primary': False,
                'icon': 'sewing',
            },
            {
                'key': 'delivered_today',
                'title': 'Delivered Today',
                'value': f"{delivered_today:,}",
                'trend': self._compute_trend(delivered_today, delivered_yesterday),
                'comparison_label': '',
                'is_primary': False,
                'icon': 'box',
            },
            {
                'key': 'pending_deliveries',
                'title': 'Pending Deliveries',
                'value': f"{pending_deliveries:,}",
                'trend': self._compute_trend(pending_deliveries, prev_pending, invert_color=True),
                'comparison_label': '',
                'is_primary': False,
                'icon': 'clock',
            },
            {
                'key': 'active_customers',
                'title': 'Active Customers',
                'value': f"{active_customers:,}",
                'trend': self._compute_trend(active_customers, prev_customers),
                'comparison_label': '',
                'is_primary': False,
                'icon': 'customers',
            },
            {
                'key': 'revenue_this_month',
                'title': 'Revenue This Month',
                'value': _fmt_money(revenue_val),
                'trend': self._compute_trend(revenue_val, prev_revenue),
                'comparison_label': '',
                'is_primary': False,
                'icon': 'coins',
            },
            {
                'key': 'advance_received',
                'title': 'Advance Received',
                'value': _fmt_money(advance_val),
                'trend': self._compute_trend(advance_val, prev_advance),
                'comparison_label': '',
                'is_primary': False,
                'icon': 'advance',
            },
            {
                'key': 'outstanding_balance',
                'title': 'Outstanding Balance',
                'value': _fmt_money(outstanding_val),
                'trend': self._compute_trend(outstanding_val, prev_outstanding, invert_color=True),
                'comparison_label': '',
                'is_primary': False,
                'icon': 'wallet',
            },
        ]

        workflow_stages, status_distribution = self._compute_workflow_and_distribution(
            current_orders, start_date, end_date
        )
        revenue_trend = self._compute_monthly_revenue_trend(today, currency)

        return {
            'user_name': user.name or 'User',
            'current_date': formatted_date,
            'period': period,
            'currency_code': currency_code,
            'cards': cards,
            'workflow_stages': workflow_stages,
            'revenue_trend': revenue_trend,
            'status_distribution': status_distribution,
            'quick_actions': self._compute_quick_actions_access(),
            'todays_deliveries': self._compute_todays_deliveries(today),
            'tailor_workload': self._compute_tailor_workload(),
            'recent_orders': self._compute_recent_orders(current_orders, currency),
            'insights': self._compute_measurements_design_insights(start_date, end_date),
        }

    @api.model
    def _compute_quick_actions_access(self):
        """Return permission flags for the 5 Quick Action buttons."""
        user = self.env.user
        return {
            'can_create_order': self.env['tailoring.order'].has_access('create'),
            'can_create_customer': self.env['res.partner'].has_access('create'),
            'can_record_measurements': self.env['tailoring.order.line'].has_access('read'),
            'can_create_invoice': (
                self.env['tailoring.order'].has_access('write')
                and (
                    user.has_group('account.group_account_invoice')
                    or user.has_group('nx_tailoring_management.group_tailoring_manager')
                )
            ),
            'can_open_pos': (
                user.has_group('point_of_sale.group_pos_user')
                and self.env['pos.config'].has_access('read')
            ),
        }

    @api.model
    def _format_order_garment_summary(self, order):
        """Return concise comma-separated garment names without duplicating multi-line orders."""
        garments = order.order_line_ids.mapped('garment_type_id.name')
        unique = list(dict.fromkeys(g for g in garments if g))
        if not unique and order.garment_type_id:
            unique = [order.garment_type_id.name]
        if not unique:
            return '—'
        if len(unique) <= 2:
            return ', '.join(unique)
        return f'{unique[0]}, {unique[1]} +{len(unique) - 2}'

    @api.model
    def _compute_todays_deliveries(self, today):
        """Return up to 5 tailoring orders scheduled for delivery today (user timezone)."""
        today_str = fields.Date.to_string(today)
        Order = self.with_context(active_test=True, include_cancelled=True)
        domain = [('delivery_date', '=', today_str), ('state', '!=', 'cancelled')]
        orders = Order.search(domain, order='id desc')

        # Prioritize orders needing action: done (ready) -> stitching -> pending -> delivered
        priority = {'done': 0, 'stitching': 1, 'pending': 2, 'delivered': 3}
        state_labels = {
            'pending': 'Pending',
            'stitching': 'Stitching',
            'done': 'Ready',
            'delivered': 'Delivered',
        }
        sorted_orders = sorted(orders, key=lambda o: (priority.get(o.state, 9), -o.id))

        items = [
            {
                'id': order.id,
                'name': order.name,
                'customer_name': order.customer_name or (order.partner_id.name if order.partner_id else '—'),
                'garment_summary': self._format_order_garment_summary(order),
                'state': order.state,
                'state_label': state_labels.get(order.state, order.state.title()),
                'is_delivered': order.state == 'delivered',
            }
            for order in sorted_orders[:5]
        ]
        return {
            'items': items,
            'total_count': len(orders),
            'domain': [['delivery_date', '=', today_str], ['state', '!=', 'cancelled']],
        }

    @api.model
    def _compute_tailor_workload(self):
        """Return top 5 tailors by active assigned garment order lines (excluding delivered/cancelled)."""
        Line = self.env['tailoring.order.line']
        if not Line.has_access('read'):
            return {'items': [], 'total_active_jobs': 0}

        active_domain = [
            ('tailor_id', '!=', False),
            ('order_id.state', 'not in', ('delivered', 'cancelled')),
        ]
        groups = Line._read_group(
            active_domain,
            groupby=['tailor_id'],
            aggregates=['__count'],
        )
        counts_by_tailor = {tailor.id: (tailor, count) for tailor, count in groups if tailor}

        # Include active tailors with 0 jobs if fewer than 5 have active jobs
        Tailor = self.env['tailoring.tailor']
        if Tailor.has_access('read') and len(counts_by_tailor) < 5:
            for t in Tailor.search([('active', '=', True)], limit=5):
                if t.id not in counts_by_tailor:
                    counts_by_tailor[t.id] = (t, 0)

        sorted_tailors = sorted(
            counts_by_tailor.values(),
            key=lambda pair: (-pair[1], pair[0].name or ''),
        )[:5]

        total_jobs = sum(c for _, c in counts_by_tailor.values())
        max_jobs = max((c for _, c in sorted_tailors), default=0)

        items = []
        for tailor, count in sorted_tailors:
            bar_pct = round((count / max_jobs) * 100) if max_jobs > 0 else 0
            share_pct = round((count / total_jobs) * 100) if total_jobs > 0 else 0
            items.append({
                'tailor_id': tailor.id,
                'name': tailor.name,
                'job_count': count,
                'bar_pct': bar_pct,
                'share_pct': share_pct,
                'jobs_domain': [
                    ['tailor_id', '=', tailor.id],
                    ['order_id.state', 'not in', ['delivered', 'cancelled']],
                ],
            })

        return {
            'items': items,
            'total_active_jobs': total_jobs,
        }

    @api.model
    def _compute_recent_orders(self, scoped_orders, default_currency):
        """Return the latest 5 qualifying orders in the active reporting scope."""
        sorted_orders = scoped_orders.sorted(
            key=lambda o: (o.order_date or fields.Date.today(), o.id),
            reverse=True,
        )[:5]

        state_labels = {
            'pending': 'Pending',
            'stitching': 'Stitching',
            'done': 'Done',
            'delivered': 'Delivered',
            'cancelled': 'Cancelled',
        }

        def _fmt_dt(d):
            if not d:
                return '—'
            return d.strftime('%b ') + str(d.day) + d.strftime(', %Y')

        items = []
        for order in sorted_orders:
            curr = order.currency_id or order.company_id.currency_id or default_currency
            curr_code = curr.name or 'USD'
            bal = order.remaining_balance or 0.0
            bal_str = f'{curr_code} {bal:,.2f}' if bal == 0 else f'{curr_code} {round(bal):,}'
            items.append({
                'id': order.id,
                'name': order.name,
                'partner_id': order.partner_id.id if order.partner_id else False,
                'customer_name': order.customer_name or (order.partner_id.name if order.partner_id else '—'),
                'garment_summary': self._format_order_garment_summary(order),
                'order_date': _fmt_dt(order.order_date),
                'delivery_date': _fmt_dt(order.delivery_date),
                'state': order.state,
                'state_label': state_labels.get(order.state, order.state.title()),
                'balance_display': bal_str,
            })
        return items

    @api.model
    def _compute_measurements_design_insights(self, start_date, end_date):
        """Return Top Garments (by quantity) and Popular Styles (by answer frequency)."""
        Line = self.env['tailoring.order.line']
        if not Line.has_access('read'):
            return {'garments': [], 'styles': [], 'default_image_url': False}

        line_domain = [('order_id.state', '!=', 'cancelled'), ('garment_type_id', '!=', False)]
        if start_date:
            line_domain.append(('order_id.order_date', '>=', start_date))
        if end_date:
            line_domain.append(('order_id.order_date', '<=', end_date))

        garment_groups = Line._read_group(
            line_domain,
            groupby=['garment_type_id'],
            aggregates=['quantity:sum'],
        )
        garment_rows = sorted(
            [(g, int(qty or 0)) for g, qty in garment_groups if g and (qty or 0) > 0],
            key=lambda x: (-x[1], x[0].name or ''),
        )
        total_units = sum(q for _, q in garment_rows)

        palette = ['#8f6224', '#f5cf3d', '#b8862b', '#c7df9b', '#dfd9ce']
        garments = []
        top_ids = []
        for idx, (g, qty) in enumerate(garment_rows[:4]):
            pct = round((qty / total_units) * 100, 1) if total_units > 0 else 0.0
            top_ids.append(g.id)
            dom = [['garment_type_id', '=', g.id], ['order_id.state', '!=', 'cancelled']]
            if start_date:
                dom.append(['order_id.order_date', '>=', fields.Date.to_string(start_date)])
            if end_date:
                dom.append(['order_id.order_date', '<=', fields.Date.to_string(end_date)])
            garments.append({
                'key': f'g-{g.id}',
                'garment_id': g.id,
                'name': g.name,
                'count': qty,
                'percentage_display': f'{pct:.1f}%',
                'color': palette[idx],
                'image_url': g.kanban_image_url or '/nx_tailoring_management/static/src/img/waistcoat_measurement_guide.png',
                'domain': dom,
            })

        if len(garment_rows) > 4:
            others_qty = sum(q for _, q in garment_rows[4:])
            pct = round((others_qty / total_units) * 100, 1) if total_units > 0 else 0.0
            dom = [['garment_type_id', 'not in', top_ids], ['order_id.state', '!=', 'cancelled']]
            if start_date:
                dom.append(['order_id.order_date', '>=', fields.Date.to_string(start_date)])
            if end_date:
                dom.append(['order_id.order_date', '<=', fields.Date.to_string(end_date)])
            garments.append({
                'key': 'g-others',
                'garment_id': False,
                'name': 'Others',
                'count': others_qty,
                'percentage_display': f'{pct:.1f}%',
                'color': palette[4],
                'image_url': garments[0]['image_url'] if garments else False,
                'domain': dom,
            })

        # Popular Styles from tailoring.style.answer
        styles = []
        StyleAnswer = self.env['tailoring.style.answer']
        if StyleAnswer.has_access('read'):
            ans_domain = [
                ('order_line_id.order_id.state', '!=', 'cancelled'),
                ('choice_id', '!=', False),
                ('option_id', '!=', False),
            ]
            if start_date:
                ans_domain.append(('order_line_id.order_id.order_date', '>=', start_date))
            if end_date:
                ans_domain.append(('order_line_id.order_id.order_date', '<=', end_date))

            answers = StyleAnswer.search(ans_domain)
            counts = {}
            line_ids_map = {}
            for ans in answers:
                key = (ans.option_id.id, ans.choice_id.id)
                if key not in counts:
                    counts[key] = {
                        'option_name': ans.option_id.name,
                        'choice_name': ans.choice_id.name,
                        'count': 0,
                    }
                    line_ids_map[key] = set()
                counts[key]['count'] += 1
                line_ids_map[key].add(ans.order_line_id.id)

            total_style_answers = sum(v['count'] for v in counts.values())
            sorted_styles = sorted(
                counts.items(),
                key=lambda item: (-item[1]['count'], item[1]['option_name'] or '', item[1]['choice_name'] or ''),
            )[:5]

            for idx, (key, info) in enumerate(sorted_styles):
                pct = round((info['count'] / total_style_answers) * 100, 1) if total_style_answers > 0 else 0.0
                styles.append({
                    'key': f'st-{key[0]}-{key[1]}',
                    'name': f"{info['option_name']}: {info['choice_name']}",
                    'count': info['count'],
                    'percentage_display': f'{pct:.1f}%',
                    'color': palette[idx % len(palette)],
                    'domain': [['id', 'in', list(line_ids_map[key])]],
                })

        return {
            'garments': garments,
            'styles': styles,
            'default_image_url': garments[0]['image_url'] if garments else False,
        }
