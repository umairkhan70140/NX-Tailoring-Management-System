from odoo import _, api, fields, models
from odoo.exceptions import ValidationError, UserError
from .common import check_company_access, require_manager


class CommissionWorker(models.Model):
    _name = 'nx.commission.worker'
    _description = 'Commission Worker'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'name, id'

    partner_id = fields.Many2one('res.partner', required=True, ondelete='restrict', tracking=True,
                                 check_company=True, string='Worker Contact')
    name = fields.Char(related='partner_id.name', store=True, readonly=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company,
                                 ondelete='restrict', index=True, tracking=True)
    reference = fields.Char(readonly=True, copy=False, index=True)
    active = fields.Boolean(default=True, tracking=True)
    is_salesperson = fields.Boolean(string='Salesperson', tracking=True)
    is_cutter = fields.Boolean(string='Cutter', tracking=True)
    is_tailor = fields.Boolean(string='Tailor', tracking=True)
    user_id = fields.Many2one('res.users', string='Self-service User', ondelete='restrict', tracking=True,
                              domain=[('share', '=', False)])
    phone = fields.Char(related='partner_id.phone', readonly=True)
    email = fields.Char(related='partner_id.email', readonly=True)
    approved_rate_ids = fields.One2many('nx.commission.rate.rule', 'worker_id',
                                        domain=[('state', '=', 'approved')], readonly=True)
    notes = fields.Text(groups='nx_sales_commission_management.group_manager')

    _partner_company_unique = models.Constraint('UNIQUE(partner_id, company_id)', 'This contact already has a worker profile in this company, including archived profiles.')
    _user_company_unique = models.Constraint('UNIQUE(user_id, company_id)', 'Map a user to only one worker per company.')
    _reference_unique = models.Constraint('UNIQUE(reference)', 'Worker references must be unique.')

    def _validate_roles(self, policy):
        self.ensure_one()
        if not (self.is_salesperson or self.is_cutter or self.is_tailor):
            raise ValidationError(_('Select at least one worker role.'))
        if policy and self.active and any(getattr(self, role) and not getattr(policy, enabled) for role, enabled in (
                ('is_salesperson', 'enable_salesperson'), ('is_cutter', 'enable_cutter'), ('is_tailor', 'enable_tailor'))):
            raise ValidationError(_('An active worker role is disabled by the company policy.'))

    @api.constrains('partner_id', 'company_id', 'user_id', 'active', 'is_salesperson', 'is_cutter', 'is_tailor')
    def _check_identity(self):
        for worker in self:
            Policy = self.env['nx.commission.company.policy']
            if worker.is_salesperson:
                policy = Policy._for_company(worker.company_id)
            else:
                policy = Policy.search([('company_id', '=', worker.company_id.id)], limit=1)
            worker._validate_roles(policy)
            if worker.user_id and (worker.user_id.share or worker.company_id not in worker.user_id.company_ids):
                raise ValidationError(_('The mapped internal user must have access to the worker company.'))
            for rate in worker.approved_rate_ids:
                if not getattr(worker, rate._operation_worker_flag()):
                    raise ValidationError(_('An approved rate still uses this worker role.'))

    @api.model_create_multi
    def create(self, vals_list):
        require_manager(self)
        for vals in vals_list:
            check_company_access(self, self.env['res.company'].browse(vals.get('company_id') or self.env.company.id))
            if vals.get('reference'):
                raise ValidationError(_('Worker references are generated automatically.'))
        records = super().create(vals_list)
        # Database IDs give stable, concurrency-safe references without changing
        # global sequences, customer identifiers or pre-existing contacts.
        for record in records:
            super(CommissionWorker, record).write({'reference': 'NXW-%06d' % record.id})
        return records

    def write(self, vals):
        require_manager(self)
        self.check_access('write')
        check_company_access(self)
        if 'reference' in vals:
            raise UserError(_('Worker references cannot be edited.'))
        if 'company_id' in vals and any(w.company_id.id != vals['company_id'] for w in self):
            raise UserError(_('Create a separate worker profile for the other company.'))
        if 'partner_id' in vals and any(w.partner_id.id != vals['partner_id'] for w in self):
            raise UserError(_('Worker identity cannot be replaced; archive this profile and use the correct contact.'))
        return super().write(vals)

    def unlink(self):
        require_manager(self)
        if self.env['nx.commission.rate.rule'].search_count([('worker_id', 'in', self.ids)]):
            raise UserError(_('Workers referenced by rates must be archived, not deleted.'))
        return super().unlink()
