"""Internal, append-only earnings; this is not an accounting/payment model."""
import math
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from .common import check_company_access, require_manager

_POST = object()


class CommissionEarning(models.Model):
    _name = 'nx.commission.earning'
    _description = 'Worker Earnings Ledger'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'reference'
    _order = 'earning_date desc, id desc'
    _check_company_auto = True

    reference = fields.Char(readonly=True, copy=False, index=True)
    worker_id = fields.Many2one('nx.commission.worker', required=True, check_company=True, ondelete='restrict', index=True, readonly=True)
    company_id = fields.Many2one('res.company', required=True, ondelete='restrict', index=True, readonly=True)
    currency_id = fields.Many2one('res.currency', required=True, ondelete='restrict', readonly=True)
    source_module = fields.Char(required=True, readonly=True, index=True)
    source_order = fields.Char(required=True, readonly=True)
    source_order_key = fields.Char(required=True, readonly=True)
    source_line_key = fields.Char(required=True, readonly=True, index=True)
    source_assignment_key = fields.Char(required=True, readonly=True, index=True)
    source_reference = fields.Char(required=True, readonly=True)
    garment_name = fields.Char(readonly=True)
    operation = fields.Selection([('cutting','Cutting'),('stitching','Stitching'),('pos_sale','POS Sale (reserved)')], required=True, readonly=True, index=True)
    pos_suit_quantity = fields.Float(string='Eligible POS Suit Units', readonly=True, digits=(16, 2))
    quantity = fields.Float(digits=(16,2), required=True, readonly=True, aggregator=False)
    unit_rate = fields.Float(string='Approved Unit Rate', digits=(16,4), readonly=True, aggregator=False)
    amount = fields.Monetary(string='Earned Amount', required=True, readonly=True, aggregator=False)
    work_cycle = fields.Integer(required=True, readonly=True)
    earning_date = fields.Date(required=True, readonly=True, index=True)
    occurred_at = fields.Datetime(required=True, readonly=True)
    state = fields.Selection([('posted','Posted')], default='posted', required=True, readonly=True)
    kind = fields.Selection([('work','Completed work'),('adjustment','Approved adjustment'),('reversal','Approved reversal')], required=True, default='work', readonly=True)
    origin_id = fields.Many2one('nx.commission.earning', string='Original Earning', ondelete='restrict', readonly=True, check_company=True)
    adjustment_ids = fields.One2many('nx.commission.earning','origin_id',readonly=True)
    request_id = fields.Many2one('nx.commission.earning.adjustment', ondelete='restrict', readonly=True, groups='nx_sales_commission_management.group_manager')
    reason = fields.Text(readonly=True)
    audit_snapshot = fields.Json(readonly=True, groups='nx_sales_commission_management.group_manager')
    net_amount = fields.Monetary(compute='_compute_net', string='Net with Adjustments', aggregator=False)

    _work_economic_unique = models.UniqueIndex("(company_id, source_module, source_line_key, operation, work_cycle) WHERE kind = 'work'", 'This operation/work cycle already has an earning.')
    _work_assignment_unique = models.UniqueIndex("(company_id, source_module, source_assignment_key, operation, work_cycle) WHERE kind = 'work'", 'This assignment already has an earning.')
    _request_unique = models.Constraint('UNIQUE(request_id)', 'An adjustment request can be posted only once.')
    _reversal_unique = models.UniqueIndex("(origin_id) WHERE kind = 'reversal'", 'An earning can have only one full reversal. Use an approved adjustment for subsequent corrections.')

    @api.depends('amount','adjustment_ids.amount')
    def _compute_net(self):
        for entry in self:
            entry.net_amount = entry.amount + sum(entry.adjustment_ids.mapped('amount')) if entry.kind == 'work' else entry.amount

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('_nx_ledger_post') is not _POST:
            raise AccessError(_('Earnings are posted only by trusted completion or approved adjustment actions.'))
        for vals in vals_list:
            vals.setdefault('pos_suit_quantity', 0)
            if vals.get('operation') != 'pos_sale' and vals['pos_suit_quantity']:
                raise ValidationError(_('Only validated POS earnings can include suit units.'))
            company = self.env['res.company'].browse(vals['company_id'])
            check_company_access(self, company)
            worker = self.env['nx.commission.worker'].browse(vals['worker_id'])
            if worker.company_id != company:
                raise ValidationError(_('Worker and earning must belong to the same company.'))
            if vals.get('operation') == 'pos_sale':
                self._validate_pos_values(vals)
            if any(not math.isfinite(vals.get(field,0)) for field in ('quantity','unit_rate','amount')):
                raise ValidationError(_('Earning numbers must be finite.'))
            if vals.get('kind','work') == 'work' and vals.get('operation') != 'pos_sale':
                if vals['quantity'] <= 0 or vals['quantity'] != int(vals['quantity']) or vals['unit_rate'] < 0 or vals['work_cycle'] < 1:
                    raise ValidationError(_('Completed work requires positive whole quantity, a valid cycle and a non-negative approved rate.'))
                expected = self.env['res.currency'].browse(vals['currency_id']).round(vals['quantity']*vals['unit_rate'])
                if vals['amount'] != expected:
                    raise ValidationError(_('Earning amount must equal rounded completed quantity times approved rate.'))
        # A production recorder may lack wage access. Never auto-subscribe that
        # recorder to confidential financial chatter through the scoped elevation.
        records = super(CommissionEarning,self.with_context(mail_create_nosubscribe=True,mail_create_nolog=True)).create(vals_list)
        for entry in records:
            super(CommissionEarning,entry).write({'reference':'NXE-%07d' % entry.id})
        return records

    @api.model
    def _validate_pos_values(self, values):
        raise ValidationError(_('POS earnings require the installed, validated POS adapter.'))

    def write(self, vals):
        raise AccessError(_('Posted earnings are append-only. Request an approved adjustment or reversal.'))

    def unlink(self):
        raise AccessError(_('Posted earnings and their audit trail cannot be deleted.'))

    def copy(self, default=None):
        raise AccessError(_('Ledger entries cannot be duplicated.'))

    @api.model
    def _post_work(self, values):
        """Private adapter contract. Caller must validate actual source completion."""
        company = self.env['res.company'].browse(values['company_id'])
        check_company_access(self,company)
        # Shared technical serialization boundary, including concurrent adjustments.
        policy = self.env['nx.commission.company.policy']._for_company(company)
        self.env.cr.execute('UPDATE nx_commission_company_policy SET rate_lock_version = rate_lock_version + 1 WHERE id = %s',(policy.id,))
        policy.invalidate_recordset(['rate_lock_version'])
        domain = [(key,'=',values[key]) for key in ('company_id','source_module','source_line_key','operation','work_cycle')]
        existing = self.search(domain+[('kind','=','work')],limit=1)
        if existing:
            return existing
        return self.with_context(_nx_ledger_post=_POST).create(dict(values,kind='work',state='posted'))


class EarningAdjustment(models.Model):
    _name = 'nx.commission.earning.adjustment'
    _description = 'Worker Earning Adjustment Request'
    _inherit = ['mail.thread','mail.activity.mixin']
    _rec_name = 'reason'
    _check_company_auto = True

    earning_id = fields.Many2one('nx.commission.earning',required=True,ondelete='restrict',tracking=True)
    company_id = fields.Many2one(related='earning_id.company_id',store=True,readonly=True)
    worker_id = fields.Many2one(related='earning_id.worker_id',store=True,readonly=True)
    currency_id = fields.Many2one(related='earning_id.currency_id',readonly=True)
    kind = fields.Selection([('adjustment','Signed adjustment'),('reversal','Full remaining reversal')],default='adjustment',required=True,tracking=True)
    amount = fields.Monetary(string='Requested Signed Amount',tracking=True)
    reason = fields.Text(required=True,tracking=True)
    state = fields.Selection([('draft','Draft'),('approved','Approved'),('rejected','Rejected')],default='draft',required=True,readonly=True,tracking=True)
    approved_by_id = fields.Many2one('res.users',readonly=True,ondelete='restrict')
    approved_at = fields.Datetime(readonly=True)
    posted_entry_id = fields.Many2one('nx.commission.earning',readonly=True,ondelete='restrict')

    @api.model_create_multi
    def create(self, vals_list):
        require_manager(self)
        for vals in vals_list:
            if set(vals) & {'company_id','worker_id','currency_id','approved_by_id','approved_at','posted_entry_id'} or vals.get('state','draft') != 'draft':
                raise AccessError(_('Request metadata is managed by the approval action.'))
            earning = self.env['nx.commission.earning'].browse(vals.get('earning_id'))
            earning.check_access('read')
            check_company_access(self,earning.company_id)
            if earning.kind != 'work':
                raise ValidationError(_('Request adjustments against the original work earning.'))
            if not (vals.get('reason') or '').strip() or not math.isfinite(vals.get('amount',0)):
                raise ValidationError(_('Provide a reason and finite amount.'))
        return super().create(vals_list)

    def write(self, vals):
        require_manager(self)
        self.check_access('write')
        self.env.cr.execute('SELECT id FROM nx_commission_earning_adjustment WHERE id IN %s ORDER BY id FOR UPDATE',(tuple(self.ids),))
        self.invalidate_recordset(['state'])
        if any(r.state != 'draft' for r in self):
            raise AccessError(_('Approved/rejected requests are immutable.'))
        if set(vals)-{'kind','amount','reason'}:
            raise AccessError(_('Request identity and approval metadata cannot be changed directly.'))
        if 'amount' in vals and not math.isfinite(vals['amount']):
            raise ValidationError(_('The amount must be finite.'))
        if 'reason' in vals and not (vals['reason'] or '').strip():
            raise ValidationError(_('Provide an adjustment reason.'))
        return super().write(vals)

    def _check_approver(self):
        if not (self.env.su or self.env.user.has_group('nx_sales_commission_management.group_earning_approver')):
            raise AccessError(_('Earning adjustments require an Owner or explicitly authorized earning approver.'))
        self.check_access('write')
        check_company_access(self,self.company_id)

    def action_approve(self):
        self.ensure_one()
        self._check_approver()
        with self.env.cr.savepoint():
            base = self.earning_id
            policy = self.env['nx.commission.company.policy']._for_company(base.company_id)
            self.env.cr.execute('UPDATE nx_commission_company_policy SET rate_lock_version = rate_lock_version + 1 WHERE id = %s',(policy.id,))
            policy.invalidate_recordset(['rate_lock_version'])
            self.env.cr.execute('SELECT id FROM nx_commission_earning_adjustment WHERE id = %s FOR UPDATE',(self.id,))
            self.invalidate_recordset()
            if self.state != 'draft':
                raise UserError(_('This request has already been reviewed.'))
            base.invalidate_recordset(['adjustment_ids','net_amount'])
            net = base.net_amount
            amount = -net if self.kind == 'reversal' else self.currency_id.round(self.amount)
            if not amount or net + amount < 0:
                raise ValidationError(_('An adjustment must be non-zero and cannot reduce this source earning below zero.'))
            if self.kind == 'reversal' and base.adjustment_ids.filtered(lambda e:e.kind == 'reversal'):
                raise ValidationError(_('A full reversal already exists; use an approved signed adjustment.'))
            values = {key:base[key].id if base._fields[key].type=='many2one' else base[key] for key in (
                'worker_id','company_id','currency_id','source_module','source_order','source_order_key',
                'source_line_key','source_assignment_key','source_reference','garment_name','operation','work_cycle')}
            values.update(kind=self.kind,origin_id=base.id,request_id=self.id,quantity=0,unit_rate=0,amount=amount,
                earning_date=fields.Date.context_today(self),occurred_at=fields.Datetime.now(),reason=self.reason,
                audit_snapshot={'original_earning':base.reference,'approved_by':self.env.uid,'reason':self.reason})
            posted = self.env['nx.commission.earning'].with_context(_nx_ledger_post=_POST).create(values)
            super(EarningAdjustment,self).write({'state':'approved','approved_by_id':self.env.uid,
                'approved_at':fields.Datetime.now(),'posted_entry_id':posted.id})
        return True

    def action_reject(self):
        self._check_approver()
        self.env.cr.execute('SELECT id FROM nx_commission_earning_adjustment WHERE id IN %s ORDER BY id FOR UPDATE',(tuple(self.ids),))
        self.invalidate_recordset()
        if any(r.state != 'draft' for r in self):
            raise UserError(_('Only draft requests can be rejected.'))
        return super().write({'state':'rejected','approved_by_id':self.env.uid,'approved_at':fields.Datetime.now()})

    def unlink(self):
        raise AccessError(_('Adjustment requests are retained for audit. Reject unused requests.'))
