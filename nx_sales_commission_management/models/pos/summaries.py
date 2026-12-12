from collections import defaultdict
from markupsafe import Markup, escape
from odoo import api, fields, models


class Worker(models.Model):
    _inherit='nx.commission.worker'
    nx_pos_sales=fields.Monetary(compute='_compute_pos',currency_field='earning_currency_id',aggregator=False)
    nx_pos_earned=fields.Monetary(compute='_compute_pos',currency_field='earning_currency_id',aggregator=False)
    nx_pos_month=fields.Monetary(compute='_compute_pos',currency_field='earning_currency_id',aggregator=False)
    nx_pos_count=fields.Integer(compute='_compute_pos')
    nx_approved_adjustments=fields.Monetary(compute='_compute_pos',currency_field='earning_currency_id',aggregator=False)

    @api.depends('earning_ids.amount','earning_ids.pos_basis_amount','earning_ids.kind','earning_ids.operation','earning_ids.earning_date')
    @api.depends_context('uid','allowed_company_ids','tz')
    def _compute_pos(self):
        first=fields.Date.context_today(self).replace(day=1)
        for worker in self:
            entries=worker.earning_ids.filtered(lambda e:e.operation=='pos_sale')
            work=entries.filtered(lambda e:e.kind=='work')
            worker.nx_pos_sales=sum(work.mapped('pos_basis_amount')) if not worker.earnings_mixed_currency else 0
            worker.nx_pos_earned=sum(entries.mapped('amount')) if not worker.earnings_mixed_currency else 0
            worker.nx_pos_month=sum(entries.filtered(lambda e:first<=e.earning_date<=fields.Date.context_today(self)).mapped('amount')) if not worker.earnings_mixed_currency else 0
            worker.nx_pos_count=len(set(work.mapped('source_order_key')))
            worker.nx_approved_adjustments=sum(worker.earning_ids.filtered(lambda e:e.kind!='work').mapped('amount')) if not worker.earnings_mixed_currency else 0


class Policy(models.Model):
    _inherit='nx.commission.company.policy'
    nx_pos_dashboard=fields.Html(compute='_compute_pos_dashboard',sanitize=True,groups='nx_sales_commission_management.group_manager')

    def _reporting_pos_refunds(self, grouped):
        # The common reporter supplies authorized company and optional worker domains.
        return grouped(self.env['nx.pos.commission.review'].sudo(),
                       [('suit_refund_date', '!=', False)], 'suit_refund_date',
                       ['currency_id'], 'suit_refund_quantity')

    def _compute_pos_dashboard(self):
        for policy in self:
            entries=self.env['nx.commission.earning'].search([('company_id','=',policy.company_id.id)])
            buckets=defaultdict(lambda:{'sales':0,'pos':0,'combined':0,'workers':defaultdict(float),'salespeople_sales':defaultdict(float),'months':defaultdict(float)})
            for entry in entries:
                bucket=buckets[entry.currency_id.name];bucket['combined']+=entry.amount
                if entry.operation=='pos_sale':
                    bucket['pos']+=entry.amount;bucket['workers'][entry.worker_id.name]+=entry.amount
                    bucket['months'][entry.earning_date.strftime('%Y-%m')]+=entry.amount
                    if entry.kind=='work':
                        bucket['sales']+=entry.pos_basis_amount
                        bucket['salespeople_sales'][entry.worker_id.name]+=entry.pos_basis_amount
            reviews=self.env['nx.pos.commission.review'].search_count([('company_id','=',policy.company_id.id),('state','=','open')])
            chunks=[Markup('<div class="nx-pos-summary"><strong>POS commission exceptions: %s</strong>') % reviews]
            for currency,bucket in sorted(buckets.items()):
                chunks.append(Markup('<h4>%s</h4><p>Eligible POS sales: %.2f · POS commissions: %.2f · Combined earnings: %.2f</p>') % (escape(currency),bucket['sales'],bucket['pos'],bucket['combined']))
                chunks.append(Markup('<p>Sales by salesperson: %s</p>') % escape(', '.join('%s: %.2f'%item for item in sorted(bucket['salespeople_sales'].items(),key=lambda item:item[1],reverse=True))))
                chunks.append(Markup('<p>Salespeople by commission: %s</p>') % escape(', '.join('%s: %.2f'%item for item in sorted(bucket['workers'].items(),key=lambda item:item[1],reverse=True)[:5])))
                chunks.append(Markup('<p>Commission by month: %s</p>') % escape(', '.join('%s: %.2f'%item for item in sorted(bucket['months'].items()))))
            chunks.append(Markup('</div>'));policy.nx_pos_dashboard=Markup('').join(chunks)
