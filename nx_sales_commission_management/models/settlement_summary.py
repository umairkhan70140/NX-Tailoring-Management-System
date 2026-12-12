from collections import defaultdict
from markupsafe import Markup, escape
from odoo import api, fields, models


class Worker(models.Model):
    _inherit='nx.commission.worker'
    settlement_ids=fields.One2many('nx.commission.settlement','worker_id',readonly=True)
    worker_payment_ids=fields.One2many('nx.commission.worker.payment','worker_id',readonly=True)
    payments_received=fields.Monetary(compute='_compute_payout_summary',currency_field='earning_currency_id',aggregator=False)
    earned_remaining=fields.Monetary(string='Earned Less Confirmed Payouts',compute='_compute_payout_summary',currency_field='earning_currency_id',aggregator=False)
    approved_remaining=fields.Monetary(string='Approved Settlement Outstanding',compute='_compute_payout_summary',currency_field='earning_currency_id',aggregator=False)
    last_payment_date=fields.Date(compute='_compute_payout_summary')

    @api.depends('worker_payment_ids.state','worker_payment_ids.amount','worker_payment_ids.payment_date',
                 'settlement_ids.state','settlement_ids.remaining_payable','earning_ids.amount')
    @api.depends_context('uid','allowed_company_ids')
    def _compute_payout_summary(self):
        for worker in self:
            confirmed=worker.worker_payment_ids.filtered(lambda p:p.state=='confirmed')
            worker.last_payment_date=max(confirmed.mapped('payment_date'),default=False)
            worker.payments_received=sum(confirmed.mapped('amount')) if not worker.earnings_mixed_currency else 0
            worker.earned_remaining=worker.total_earned-worker.payments_received if not worker.earnings_mixed_currency else 0
            worker.approved_remaining=sum(worker.settlement_ids.filtered(lambda s:s.state in ('approved','partial')).mapped('remaining_payable')) if not worker.earnings_mixed_currency else 0

    def action_my_settlements(self):
        self.ensure_one();self.check_access('read')
        return {'type':'ir.actions.act_window','name':'Worker Settlements','res_model':'nx.commission.settlement',
            'view_mode':'list,form','domain':[('worker_id','=',self.id)],'context':{'default_worker_id':self.id,'default_company_id':self.company_id.id,'default_currency_id':self.company_id.currency_id.id}}

    def action_my_payments(self):
        self.ensure_one();self.check_access('read')
        return {'type':'ir.actions.act_window','name':'Worker Payment History','res_model':'nx.commission.worker.payment',
            'view_mode':'list,form','domain':[('worker_id','=',self.id)]}

    def action_previous_unpaid_settlements(self):
        self.ensure_one()
        self.check_access('read')
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Previous Unpaid Settlements'),
            'res_model': 'nx.commission.settlement',
            'view_mode': 'list,form',
            'domain': [('worker_id', '=', self.id), ('company_id', '=', self.company_id.id),
                       ('month', '<', fields.Date.context_today(self).replace(day=1)),
                       ('state', 'in', ['approved', 'partial'])],
            'context': {'create': False},
        }


class Policy(models.Model):
    _inherit='nx.commission.company.policy'
    settlement_dashboard=fields.Html(compute='_compute_settlement_dashboard',sanitize=True,groups='nx_sales_commission_management.group_manager')

    def _compute_settlement_dashboard(self):
        for policy in self:
            buckets=defaultdict(lambda:{'pos':0,'cut':0,'stitch':0,'adjustments':0,'paid':0,'outstanding':0,'pending':0,'partial':0,'settled':0})
            for entry in self.env['nx.commission.earning'].search([('company_id','=',policy.company_id.id)]):
                bucket=buckets[entry.currency_id.name]
                bucket['adjustments' if entry.kind!='work' else {'pos_sale':'pos','cutting':'cut','stitching':'stitch'}[entry.operation]]+=entry.amount
            for payment in self.env['nx.commission.worker.payment'].search([('company_id','=',policy.company_id.id),('state','=','confirmed')]):
                buckets[payment.currency_id.name]['paid']+=payment.amount
            for settlement in self.env['nx.commission.settlement'].search([('company_id','=',policy.company_id.id),('state','!=','cancelled')]):
                bucket=buckets[settlement.currency_id.name]
                if settlement.state in ('draft','reviewed'):bucket['pending']+=1
                if settlement.state in ('approved','partial'):bucket['outstanding']+=settlement.remaining_payable
                if settlement.state=='partial':bucket['partial']+=1
                if settlement.state=='paid':bucket['settled']+=1
            chunks=[Markup('<div class="nx_worker_earnings"><strong>Monthly worker settlements — internal payout records</strong><p>Use Monthly Settlements to filter month, year, worker, role, company and payment status. Monetary totals remain separated by currency; pivot views count settlements only.</p>')]
            for currency,b in sorted(buckets.items()):
                chunks.append(Markup('<p>%s: POS %.2f · Cutting %.2f · Stitching %.2f · Adjustments %.2f · Total earned %.2f · Confirmed payouts %.2f · Approved outstanding %.2f</p>') % (escape(currency),b['pos'],b['cut'],b['stitch'],b['adjustments'],b['pos']+b['cut']+b['stitch']+b['adjustments'],b['paid'],b['outstanding']))
                chunks.append(Markup('<p>Pending %s · Partially paid %s · Paid %s</p>') % (b['pending'],b['partial'],b['settled']))
            chunks.append(Markup('</div>'));policy.settlement_dashboard=Markup('').join(chunks)
