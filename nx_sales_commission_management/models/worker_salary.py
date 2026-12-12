import math
from datetime import date

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .common import check_company_access, require_owner


class WorkerSalary(models.Model):
    _name = 'nx.commission.worker.salary'
    _description = 'Worker Monthly Salary'
    _order = 'first_month desc, id desc'
    _rec_name = 'worker_id'
    _check_company_auto = True

    worker_id = fields.Many2one('nx.commission.worker', required=True, ondelete='restrict', check_company=True, index=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, ondelete='restrict', index=True)
    currency_id = fields.Many2one('res.currency', required=True, default=lambda self: self.env.company.currency_id, ondelete='restrict')
    amount = fields.Monetary(required=True)
    first_month = fields.Date(required=True, default=lambda self: fields.Date.context_today(self).replace(day=1))
    last_month = fields.Date(help='Last eligible calendar month, inclusive. Enter its first day.')

    def _lock_salary_companies(self, companies):
        for company in companies.sorted('id'):
            policy = self.env['nx.commission.company.policy']._for_company(company)
            self.env.cr.execute(
                'UPDATE nx_commission_company_policy SET rate_lock_version=rate_lock_version+1 WHERE id=%s', (policy.id,)
            )

    @api.model_create_multi
    def create(self, vals_list):
        require_owner(self)
        prepared = []
        for vals in vals_list:
            company = self.env['res.company'].browse(
                vals.get('company_id') or self.env.context.get('default_company_id') or self.env.company.id)
            check_company_access(self, company)
            prepared.append(dict(vals, company_id=company.id))
        self._lock_salary_companies(self.env['res.company'].browse({v['company_id'] for v in prepared}))
        return super().create(prepared)

    def write(self, vals):
        require_owner(self)
        self.check_access('write')
        check_company_access(self)
        self._lock_salary_companies(self.company_id)
        if 'company_id' in vals:
            raise UserError(_('Create another salary to use a different company.'))
        snapshots = self.env['nx.commission.settlement'].sudo().search([('salary_rate_id', 'in', self.ids)])
        if snapshots and (
            set(vals) - {'last_month'}
            or (vals.get('last_month') and max(snapshots.mapped('month')) > fields.Date.to_date(vals['last_month']))
        ):
            raise UserError(_('Preserve existing salary snapshots. End the schedule after its last settled month and create a new salary.'))
        return super().write(vals)

    @api.constrains('worker_id', 'company_id', 'currency_id', 'amount', 'first_month', 'last_month')
    def _check_salary(self):
        for salary in self:
            if salary.first_month.day != 1 or (salary.last_month and (
                salary.last_month.day != 1 or salary.last_month < salary.first_month
            )):
                raise ValidationError(_('Enter an effective range using the first day of each eligible month.'))
            if not math.isfinite(salary.amount) or salary.amount <= 0 or salary.currency_id.is_zero(salary.amount):
                raise ValidationError(_('Enter a finite monthly salary greater than zero in the selected currency.'))
            if not self.env['nx.commission.company.policy']._for_company(salary.company_id)._allows_currency(salary.currency_id):
                raise ValidationError(_('The salary currency must be permitted by the company policy.'))
            if self.search_count([
                ('id', '!=', salary.id), ('worker_id', '=', salary.worker_id.id),
                ('company_id', '=', salary.company_id.id), ('first_month', '<=', salary.last_month or date.max),
                '|', ('last_month', '=', False), ('last_month', '>=', salary.first_month),
            ]):
                raise ValidationError(_('Only one monthly salary is allowed per worker and company for overlapping months.'))

    def unlink(self):
        raise UserError(_('Retain salary schedules for audit. Set a last eligible month instead.'))

    @api.model
    def _for_worker_month(self, worker, month, currency):
        # Called only after the settlement write and company checks. Managers
        # can review a payable amount without access to salary configuration.
        return self.sudo().search([
            ('worker_id', '=', worker.id), ('company_id', '=', worker.company_id.id),
            ('currency_id', '=', currency.id), ('first_month', '<=', month),
            '|', ('last_month', '=', False), ('last_month', '>=', month),
        ], limit=1)
