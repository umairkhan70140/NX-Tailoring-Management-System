from markupsafe import Markup

from odoo import api, fields, models

from .common import check_company_access


class Worker(models.Model):
    _inherit = 'nx.commission.worker'

    performance_summary = fields.Html(compute='_compute_performance_summary', sanitize=True)
    monthly_salary_ids = fields.One2many('nx.commission.worker.salary', 'worker_id',
                                        groups='nx_sales_commission_management.group_owner')

    @api.depends('earning_ids.amount', 'earning_ids.earning_date', 'earning_ids.quantity',
                 'earning_ids.pos_suit_quantity', 'settlement_ids.salary_total', 'settlement_ids.state',
                 'settlement_ids.remaining_payable', 'worker_payment_ids.state', 'worker_payment_ids.amount',
                 'worker_payment_ids.payment_date')
    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_performance_summary(self):
        for worker in self:
            worker.check_access('read')
            check_company_access(worker)
            reporting = self.env['nx.commission.company.policy']
            columns = (
                self.env._('Period'), self.env._('Currency'), self.env._('Cut Units'), self.env._('Stitched Units'),
                self.env._('Net POS Suit Units'), self.env._('Approved Salary'), self.env._('Total Earned'),
                self.env._('Confirmed Payments'), self.env._('Open Settlement Balance'),
            )
            rows = [Markup('<thead><tr>%s</tr></thead>') % Markup('').join(Markup('<th scope="col">%s</th>') % text for text in columns)]
            currency_model = self.env['res.currency']
            metric_keys = ('cut_units', 'stitched_units', 'sold_suits', 'salary', 'earned', 'paid', 'outstanding')
            for period, label in (
                ('today', self.env._('Today')), ('week', self.env._('This Week')),
                ('month', self.env._('This Month')), ('year', self.env._('This Year')),
            ):
                start, end = reporting._reporting_dates(period, None, None)
                data = reporting._reporting_totals(worker.company_id, start, end, worker=worker)
                if not data:
                    data = {(worker.company_id.id, worker.company_id.currency_id.id, None): {}}
                for (_, currency_id, _), amounts in sorted(data.items()):
                    currency = currency_model.browse(currency_id)
                    values = [label, currency.name]
                    for index, key in enumerate(metric_keys):
                        precision = 2 if index < 3 else currency.decimal_places
                        values.append(f'{amounts.get(key, 0):,.{precision}f}')
                    rows.append(Markup('<tr>%s</tr>') % Markup('').join(Markup('<td>%s</td>') % value for value in values))
            worker.performance_summary = Markup('<table class="table table-sm mb-0">%s</table>') % Markup('').join(rows)
