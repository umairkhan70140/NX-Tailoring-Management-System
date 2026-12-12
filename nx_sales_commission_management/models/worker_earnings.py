from odoo import api,fields,models


class WorkerEarnings(models.Model):
    _inherit = 'nx.commission.worker'

    earning_ids = fields.One2many('nx.commission.earning','worker_id',readonly=True)
    earning_currency_id = fields.Many2one('res.currency',compute='_compute_earnings')
    earnings_mixed_currency = fields.Boolean(compute='_compute_earnings')
    total_earned = fields.Monetary(compute='_compute_earnings',currency_field='earning_currency_id',aggregator=False)
    cutting_earned = fields.Monetary(compute='_compute_earnings',currency_field='earning_currency_id',aggregator=False)
    stitching_earned = fields.Monetary(compute='_compute_earnings',currency_field='earning_currency_id',aggregator=False)
    current_month_earned = fields.Monetary(compute='_compute_earnings',currency_field='earning_currency_id',aggregator=False)
    completed_garments = fields.Float(compute='_compute_earnings',string='Completed Garments (Stitched Units)')
    completed_cutting_units = fields.Float(compute='_compute_earnings')

    @api.depends('earning_ids.amount','earning_ids.operation','earning_ids.earning_date','earning_ids.kind','earning_ids.quantity','earning_ids.currency_id')
    @api.depends_context('uid','allowed_company_ids','tz')
    def _compute_earnings(self):
        first = fields.Date.context_today(self).replace(day=1)
        today = fields.Date.context_today(self)
        for worker in self:
            entries = worker.earning_ids
            currencies = entries.currency_id
            worker.earnings_mixed_currency = len(currencies)>1
            worker.earning_currency_id = currencies if len(currencies)==1 else worker.company_id.currency_id
            worker.total_earned = sum(entries.mapped('amount')) if len(currencies)<=1 else 0
            worker.cutting_earned = sum(entries.filtered(lambda e:e.operation=='cutting').mapped('amount')) if len(currencies)<=1 else 0
            worker.stitching_earned = sum(entries.filtered(lambda e:e.operation=='stitching').mapped('amount')) if len(currencies)<=1 else 0
            worker.current_month_earned = sum(entries.filtered(lambda e:first<=e.earning_date<=today).mapped('amount')) if len(currencies)<=1 else 0
            worker.completed_garments = sum(entries.filtered(lambda e:e.kind=='work' and e.operation=='stitching').mapped('quantity'))
            worker.completed_cutting_units = sum(entries.filtered(lambda e:e.kind=='work' and e.operation=='cutting').mapped('quantity'))
