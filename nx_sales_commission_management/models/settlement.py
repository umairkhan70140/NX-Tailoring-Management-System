"""Monthly allocation of immutable earnings. No accounting or bank integration."""
import calendar
import math
from uuid import UUID, uuid4

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from .common import check_company_access, require_manager, require_owner

_SNAPSHOT = object()


def _clean_defaults(model, values):
    for name, value in values.items():
        if 'default_' + name in model.env.context and model.env.context['default_' + name] != value:
            raise AccessError(model.env._('Workflow and audit defaults cannot supply authority.'))


def _lock(records):
    records.ensure_one()
    records.check_access('write')
    check_company_access(records)
    policy = records.env['nx.commission.company.policy']._for_company(records.company_id)
    # Same transaction serialization boundary as earnings and approved adjustments.
    records.env.cr.execute('UPDATE nx_commission_company_policy SET rate_lock_version=rate_lock_version+1 WHERE id=%s', (policy.id,))
    records.env.cr.execute('SELECT id FROM ' + records._table + ' WHERE id=%s FOR UPDATE', (records.id,))
    records.invalidate_recordset()
    return policy


def _not_self(record):
    worker = record.worker_id
    if worker.user_id == record.env.user or worker.partner_id == record.env.user.partner_id:
        raise AccessError(record.env._('A beneficiary cannot authorize their own settlement or payment.'))


class Policy(models.Model):
    _inherit = 'nx.commission.company.policy'
    settlement_policy = fields.Selection(selection_add=[('internal_monthly', 'Separate monthly settlements — internal payouts only')],
        ondelete={'internal_monthly': 'set default'}, readonly=False)


class Settlement(models.Model):
    _name = 'nx.commission.settlement'
    _description = 'Monthly Worker Settlement'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'reference'
    _order = 'month desc, id desc'
    _check_company_auto = True

    reference = fields.Char(readonly=True, copy=False)
    worker_id = fields.Many2one('nx.commission.worker', required=True, ondelete='restrict', check_company=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda s:s.env.company, ondelete='restrict', index=True)
    currency_id = fields.Many2one('res.currency', required=True, default=lambda s:s.env.company.currency_id, ondelete='restrict')
    month = fields.Date(string='Settlement Month', required=True, default=lambda s:fields.Date.context_today(s).replace(day=1), index=True)
    end_date = fields.Date(readonly=True)
    state = fields.Selection([('draft','Draft'),('reviewed','Reviewed'),('approved','Approved'),('partial','Partially Paid'),('paid','Paid'),('cancelled','Cancelled')], default='draft', required=True, readonly=True, tracking=True, index=True)
    revision = fields.Integer(default=0, readonly=True)
    line_ids = fields.One2many('nx.commission.settlement.line','settlement_id', readonly=True)
    payment_ids = fields.One2many('nx.commission.worker.payment','settlement_id', readonly=True)
    review_ids = fields.One2many('nx.commission.settlement.review','settlement_id', readonly=True)
    pos_total = fields.Monetary(string='POS Completed Sales Commissions', compute='_compute_amounts', store=True, aggregator=False)
    cutting_total = fields.Monetary(string='Cutting Completed Work', compute='_compute_amounts', store=True, aggregator=False)
    stitching_total = fields.Monetary(string='Stitching Completed Work', compute='_compute_amounts', store=True, aggregator=False)
    adjustments_total = fields.Monetary(string='Approved Signed Adjustments', compute='_compute_amounts', store=True, aggregator=False)
    salary_rate_id = fields.Many2one('nx.commission.worker.salary', readonly=True, copy=False, ondelete='restrict')
    salary_total = fields.Monetary(string='Fixed Monthly Salary', readonly=True, copy=False, aggregator=False)
    total_earned = fields.Monetary(compute='_compute_amounts', store=True, aggregator=False)
    total_paid = fields.Monetary(compute='_compute_amounts', store=True, aggregator=False)
    remaining_payable = fields.Monetary(compute='_compute_amounts', store=True, aggregator=False)
    previous_outstanding = fields.Monetary(string='Older Unpaid Settlements (separate)', compute='_compute_previous', aggregator=False)
    reviewed_by_id = fields.Many2one('res.users', readonly=True, ondelete='restrict')
    reviewed_at = fields.Datetime(readonly=True)
    approved_by_id = fields.Many2one('res.users', readonly=True, ondelete='restrict')
    approved_at = fields.Datetime(readonly=True)
    notes = fields.Text(tracking=True)
    review_reason = fields.Text(string='Review / Cancellation Reason', tracking=True)
    _period_unique = models.UniqueIndex("(worker_id, company_id, currency_id, month) WHERE state != 'cancelled'", 'An active settlement already exists for this worker, company, currency and month.')

    @api.onchange('worker_id')
    def _onchange_worker(self):
        for record in self:
            if record.worker_id and not record._origin.id:
                record.company_id=record.worker_id.company_id
                record.currency_id=record.company_id.currency_id

    @api.onchange('month')
    def _onchange_month(self):
        for record in self:
            if record.month:
                record.month=record.month.replace(day=1)
                record.end_date=record.month.replace(day=calendar.monthrange(record.month.year,record.month.month)[1])

    @api.depends('revision','line_ids.amount','line_ids.revision','line_ids.operation','line_ids.kind','payment_ids.state','payment_ids.amount','salary_total')
    def _compute_amounts(self):
        for record in self:
            lines = record.line_ids.filtered(lambda l:l.revision == record.revision)
            work = lines.filtered(lambda l:l.kind == 'work')
            record.pos_total = sum(work.filtered(lambda l:l.operation == 'pos_sale').mapped('amount'))
            record.cutting_total = sum(work.filtered(lambda l:l.operation == 'cutting').mapped('amount'))
            record.stitching_total = sum(work.filtered(lambda l:l.operation == 'stitching').mapped('amount'))
            record.adjustments_total = sum((lines-work).mapped('amount'))
            record.total_earned = record.currency_id.round(sum(lines.mapped('amount')) + record.salary_total)
            record.total_paid = record.currency_id.round(sum(record.payment_ids.filtered(lambda p:p.state == 'confirmed').mapped('amount')))
            record.remaining_payable = record.currency_id.round(record.total_earned-record.total_paid)

    @api.depends('worker_id.settlement_ids.remaining_payable','worker_id.settlement_ids.state','worker_id.settlement_ids.month','month','currency_id')
    @api.depends_context('uid','allowed_company_ids')
    def _compute_previous(self):
        for record in self:
            older = self.search([('worker_id','=',record.worker_id.id),('company_id','=',record.company_id.id),
                ('currency_id','=',record.currency_id.id),('month','<',record.month),('state','in',['approved','partial'])]) if record.month else self.browse()
            record.previous_outstanding = sum(older.mapped('remaining_payable'))

    def _check_policy(self):
        if self.worker_id.company_id != self.company_id:
            raise ValidationError(_('Worker and settlement must belong to the same company.'))
        policy = self.env['nx.commission.company.policy']._for_company(self.company_id)
        if policy.settlement_policy != 'internal_monthly':
            raise UserError(_('An Owner must explicitly enable separate monthly internal settlements in Company Policies.'))
        if not policy._allows_currency(self.currency_id):
            raise ValidationError(_('The settlement currency must be active and permitted by the company policy.'))
        if self.worker_id.company_id != self.company_id:
            raise ValidationError(_('Worker and settlement must belong to the same company.'))

    @api.model_create_multi
    def create(self, values):
        require_manager(self)
        metadata = {'state':'draft','reference':False,'revision':0,'reviewed_by_id':False,'reviewed_at':False,'approved_by_id':False,'approved_at':False,'salary_rate_id':False,'salary_total':0}
        _clean_defaults(self, metadata)
        prepared=[]
        for incoming in values:
            if set(incoming)-{'worker_id','company_id','currency_id','month','notes','review_reason'}:
                raise AccessError(_('Settlement snapshots and workflow metadata are server-managed.'))
            vals=dict(incoming)
            company=self.env['res.company'].browse(vals.get('company_id') or self.env.context.get('default_company_id') or self.env.company.id)
            check_company_access(self,company)
            worker=self.env['nx.commission.worker'].with_context(active_test=False).browse(vals.get('worker_id') or self.env.context.get('default_worker_id'))
            worker.check_access('read')
            if not worker.exists() or worker.company_id != company:
                raise ValidationError(_('Select an existing worker from the settlement company.'))
            month=fields.Date.to_date(vals.get('month') or self.env.context.get('default_month') or fields.Date.context_today(self)).replace(day=1)
            vals.update(metadata,company_id=company.id,worker_id=worker.id,
                currency_id=vals.get('currency_id') or self.env.context.get('default_currency_id') or company.currency_id.id,
                month=month,end_date=month.replace(day=calendar.monthrange(month.year,month.month)[1]))
            prepared.append(vals)
        records=super(Settlement,self.with_context(mail_create_nosubscribe=True,mail_create_nolog=True)).create(prepared)
        for record in records:
            record._check_policy()
            super(Settlement,record).write({'reference':'NXS-%07d'%record.id})
        return records

    def write(self, values):
        require_manager(self)
        for record in self:
            _lock(record)
        if set(values)-{'notes','review_reason'} or any(r.state == 'cancelled' for r in self):
            raise AccessError(_('Use settlement workflow actions; identity and snapshots cannot be edited.'))
        if 'notes' in values and any(r.state not in ('draft','reviewed') for r in self):
            raise AccessError(_('Approved settlement notes and snapshots are frozen. Use a review.'))
        return super().write(values)

    def unlink(self):
        raise AccessError(_('Settlements are retained for audit. Cancel an eligible unpaid settlement instead.'))

    def copy(self, default=None):
        raise AccessError(_('Create a separate eligible period instead of duplicating a settlement.'))

    def action_review(self):
        require_manager(self)
        self.ensure_one();_lock(self);self._check_policy()
        if self.state != 'draft':
            raise UserError(_('Only a draft settlement can be reviewed.'))
        if self.search_count([('worker_id','=',self.worker_id.id),('company_id','=',self.company_id.id),('currency_id','=',self.currency_id.id),('month','<',self.month),('state','=','draft')]):
            raise UserError(_('Review or cancel the older open settlement first so late entries enter the next open period.'))
        allocated=self.env['nx.commission.settlement.line'].search([('active_allocation','=',True),('company_id','=',self.company_id.id),('worker_id','=',self.worker_id.id),('currency_id','=',self.currency_id.id)]).mapped('earning_id').ids
        earnings=self.env['nx.commission.earning'].search([('worker_id','=',self.worker_id.id),('company_id','=',self.company_id.id),
            ('currency_id','=',self.currency_id.id),('state','=','posted'),('earning_date','<=',self.end_date),('id','not in',allocated)],order='earning_date,id')
        salary = self.env['nx.commission.worker.salary']._for_worker_month(self.worker_id, self.month, self.currency_id)
        if not earnings and not salary:
            raise UserError(_('No unallocated posted earnings or monthly salary are eligible for this period.'))
        revision=self.revision+1
        for entry in earnings:
            if entry.kind != 'work' and (not entry.request_id or entry.request_id.state != 'approved'):
                raise ValidationError(_('Only approved posted corrections are eligible.'))
            self.env['nx.commission.settlement.line'].with_context(_nx_snapshot=_SNAPSHOT).create({
                'settlement_id':self.id,'earning_id':entry.id,'company_id':self.company_id.id,'worker_id':self.worker_id.id,
                'currency_id':self.currency_id.id,'revision':revision,'active_allocation':True,'amount':entry.amount,
                'operation':entry.operation,'kind':entry.kind,'earning_date':entry.earning_date,
                'late_entry':entry.earning_date < self.month,
                'snapshot':{'reference':entry.reference,'source':entry.source_reference,'earning_date':str(entry.earning_date),
                    'operation':entry.operation,'kind':entry.kind,'amount':entry.amount,'quantity':entry.quantity,
                    'unit_rate':entry.unit_rate,'work_cycle':entry.work_cycle,'currency_id':entry.currency_id.id}})
        super().write({
            'revision': revision, 'state': 'reviewed', 'reviewed_by_id': self.env.uid,
            'reviewed_at': fields.Datetime.now(), 'salary_rate_id': salary.id or False,
            'salary_total': self.currency_id.round(salary.amount) if salary else 0,
        })
        if self.total_earned < 0:
            self._new_review('negative','Negative settlement balance requires Owner review; no recovery or payout was assumed.')
        return True

    def action_approve(self):
        self.ensure_one();_lock(self);self._check_policy();_not_self(self)
        if not (self.env.su or self.env.user.has_group('nx_sales_commission_management.group_settlement_approver')):
            raise AccessError(_('Owner or explicitly delegated settlement approval is required.'))
        if self.state != 'reviewed':
            raise UserError(_('Only a reviewed settlement can be approved.'))
        if self.total_earned < 0 or self.review_ids.filtered(lambda r:r.state == 'open'):
            raise UserError(_('Resolve the Owner review first. Negative balances cannot be approved for payment.'))
        for line in self.line_ids.filtered(lambda l:l.revision == self.revision):
            entry=line.earning_id
            if not line.active_allocation or entry.amount != line.amount or entry.company_id != self.company_id or entry.worker_id != self.worker_id or entry.currency_id != self.currency_id:
                raise ValidationError(_('Settlement evidence does not match its immutable source.'))
        super().write({'state':'paid' if self.currency_id.is_zero(self.total_earned) else 'approved',
            'approved_by_id':self.env.uid,'approved_at':fields.Datetime.now()})
        return True

    def _new_review(self, kind, reason, payment=None):
        self.ensure_one()
        existing=self.review_ids.filtered(lambda r:r.kind == kind and r.state == 'open' and r.payment_id == (payment or self.env['nx.commission.worker.payment']))
        if existing:return existing
        return self.env['nx.commission.settlement.review'].with_context(_nx_snapshot=_SNAPSHOT).create({
            'settlement_id':self.id,'payment_id':payment.id if payment else False,'kind':kind,'reason':reason,
            'company_id':self.company_id.id,'worker_id':self.worker_id.id})

    def action_request_cancellation(self):
        require_manager(self)
        self.ensure_one();_lock(self)
        if not (self.review_reason or '').strip() or self.state == 'cancelled':
            raise UserError(_('Enter a cancellation reason on an active settlement.'))
        if self.state == 'draft':
            super().write({'state':'cancelled'})
            self.flush_recordset(['state'])
        else:
            self._new_review('cancellation',self.review_reason)
        return True

    def action_oldest_unpaid(self):
        self.ensure_one();self.check_access('read');check_company_access(self)
        return {'type':'ir.actions.act_window','name':_('Older unpaid settlements — pay each separately'),
            'res_model':self._name,'view_mode':'list,form','domain':[('worker_id','=',self.worker_id.id),('company_id','=',self.company_id.id),
                ('currency_id','=',self.currency_id.id),('state','in',['approved','partial']),('month','<',self.month)],'context':{'order':'month asc,id asc'}}


class SettlementLine(models.Model):
    _name='nx.commission.settlement.line'
    _description='Immutable Settlement Earning Snapshot'
    _order='earning_date,id'
    settlement_id=fields.Many2one('nx.commission.settlement',required=True,ondelete='restrict',index=True)
    earning_id=fields.Many2one('nx.commission.earning',required=True,ondelete='restrict',index=True)
    company_id=fields.Many2one('res.company',required=True,ondelete='restrict',index=True)
    worker_id=fields.Many2one('nx.commission.worker',required=True,ondelete='restrict')
    currency_id=fields.Many2one('res.currency',required=True,ondelete='restrict')
    revision=fields.Integer(required=True)
    active_allocation=fields.Boolean(default=True,readonly=True)
    amount=fields.Monetary(required=True,readonly=True)
    operation=fields.Selection([('pos_sale','POS Sale'),('cutting','Cutting'),('stitching','Stitching')],required=True,readonly=True)
    kind=fields.Selection([('work','Completed work'),('adjustment','Approved adjustment'),('reversal','Approved reversal')],required=True,readonly=True)
    earning_date=fields.Date(required=True,readonly=True)
    late_entry=fields.Boolean(readonly=True)
    snapshot=fields.Json(readonly=True)
    _earning_unique=models.UniqueIndex('(earning_id) WHERE active_allocation','An earning is already allocated to a settlement.')

    @api.model_create_multi
    def create(self, values):
        if self.env.context.get('_nx_snapshot') is not _SNAPSHOT:
            raise AccessError(_('Only the settlement review action may allocate earnings.'))
        return super().create(values)

    def write(self, values):
        if self.env.context.get('_nx_snapshot') is not _SNAPSHOT or set(values) != {'active_allocation'} or values['active_allocation'] is not False:
            raise AccessError(_('Settlement earning snapshots are immutable.'))
        return super().write(values)

    def unlink(self):
        raise AccessError(_('Settlement snapshots are retained for audit.'))


class PaymentMethod(models.Model):
    _name='nx.commission.payment.method'
    _description='Internal Worker Payout Method'
    name=fields.Char(required=True)
    company_id=fields.Many2one('res.company',required=True,default=lambda s:s.env.company,ondelete='restrict',index=True)
    kind=fields.Selection([('cash','Cash'),('bank','Bank transfer'),('other','Other')],required=True)
    active=fields.Boolean(default=True)
    _name_company=models.Constraint('UNIQUE(company_id,name)','The payout method already exists for this company.')

    @api.model_create_multi
    def create(self, values):
        require_owner(self)
        prepared=[]
        for incoming in values:
            vals=dict(incoming,company_id=incoming.get('company_id') or self.env.context.get('default_company_id') or self.env.company.id)
            check_company_access(self,self.env['res.company'].browse(vals['company_id']));prepared.append(vals)
        return super().create(prepared)

    def write(self, values):
        require_owner(self);self.check_access('write');check_company_access(self)
        if 'company_id' in values:
            raise AccessError(_('Payout methods cannot move between companies.'))
        return super().write(values)

    def unlink(self):
        raise AccessError(_('Archive payout methods to preserve payment history.'))


class WorkerPayment(models.Model):
    _name='nx.commission.worker.payment'
    _description='Internal Worker Payment Record'
    _inherit=['mail.thread','mail.activity.mixin']
    _rec_name='reference'
    _order='payment_date desc,id desc'
    reference=fields.Char(readonly=True,copy=False)
    settlement_id=fields.Many2one('nx.commission.settlement',required=True,ondelete='restrict',index=True)
    company_id=fields.Many2one('res.company',required=True,readonly=True,ondelete='restrict',index=True)
    worker_id=fields.Many2one('nx.commission.worker',required=True,readonly=True,ondelete='restrict',index=True)
    currency_id=fields.Many2one('res.currency',required=True,readonly=True,ondelete='restrict')
    amount=fields.Monetary(required=True,tracking=True,aggregator=False)
    payment_date=fields.Date(required=True,default=fields.Date.context_today,tracking=True)
    method_id=fields.Many2one('nx.commission.payment.method',required=True,ondelete='restrict',tracking=True)
    external_reference=fields.Char(tracking=True)
    request_key=fields.Char(default=lambda s:str(uuid4()),required=True,readonly=True,copy=False)
    state=fields.Selection([('draft','Draft'),('confirmed','Confirmed'),('cancelled','Cancelled')],required=True,default='draft',readonly=True,tracking=True)
    confirmed_by_id=fields.Many2one('res.users',readonly=True,ondelete='restrict')
    confirmed_at=fields.Datetime(readonly=True)
    notes=fields.Text(tracking=True)
    correction_reason=fields.Text(tracking=True)
    _request_unique=models.Constraint('UNIQUE(company_id,request_key)','This payout request has already been recorded.')
    _positive=models.Constraint('CHECK(amount>0)','Worker payments must be positive.')

    @api.onchange('settlement_id')
    def _onchange_settlement(self):
        for record in self:
            record.company_id=record.settlement_id.company_id
            record.worker_id=record.settlement_id.worker_id
            record.currency_id=record.settlement_id.currency_id

    def _validate_payment(self):
        for record in self:
            if not math.isfinite(record.amount) or record.amount <= 0 or record.currency_id.is_zero(record.amount):
                raise ValidationError(_('Enter a finite positive amount in currency precision.'))
            if record.company_id != record.settlement_id.company_id or record.worker_id != record.settlement_id.worker_id or record.currency_id != record.settlement_id.currency_id or record.method_id.company_id != record.company_id:
                raise ValidationError(_('Payment, method, worker and settlement must share a company and currency.'))
            if not record.method_id.active:
                raise ValidationError(_('Select an active payout method.'))

    def _require_payment_approver(self):
        if not (self.env.su or self.env.user.has_group('nx_sales_commission_management.group_payment_approver')):
            raise AccessError(_('Owner or explicitly delegated worker payment authority is required.'))

    @api.model_create_multi
    def create(self, values):
        self._require_payment_approver()
        metadata={'state':'draft','reference':False,'confirmed_by_id':False,'confirmed_at':False}
        _clean_defaults(self,metadata)
        prepared=[]
        for incoming in values:
            if set(incoming)-{'settlement_id','amount','payment_date','method_id','external_reference','notes','request_key','correction_reason'}:
                raise AccessError(_('Payment identity and confirmation evidence are server-managed.'))
            vals=dict(incoming)
            settlement=self.env['nx.commission.settlement'].browse(vals.get('settlement_id') or self.env.context.get('default_settlement_id'))
            _lock(settlement)
            if settlement.state not in ('approved','partial'):
                raise UserError(_('Record payouts only against a selected approved unpaid settlement.'))
            try:
                key = str(UUID(vals.get('request_key') or self.env.context.get('default_request_key') or str(uuid4())))
            except (ValueError, TypeError, AttributeError):
                raise ValidationError(_('A valid payout request identifier is required.'))
            if not math.isfinite(vals.get('amount',0)):
                raise ValidationError(_('Payment amount must be finite.'))
            vals['amount']=settlement.currency_id.round(vals.get('amount',0))
            if vals['amount'] <= 0:
                raise ValidationError(_('Worker payouts must be positive in currency precision.'))
            vals['external_reference'] = (vals.get('external_reference', self.env.context.get('default_external_reference')) or '').strip() or False
            vals.update(metadata,settlement_id=settlement.id,company_id=settlement.company_id.id,worker_id=settlement.worker_id.id,
                currency_id=settlement.currency_id.id,request_key=key)
            prepared.append(vals)
        records=super(WorkerPayment,self.with_context(mail_create_nosubscribe=True,mail_create_nolog=True)).create(prepared)
        for record in records:
            record._validate_payment()
            super(WorkerPayment,record).write({'reference':'NXWP-%07d'%record.id})
        return records

    def write(self, values):
        require_manager(self)
        for record in self:_lock(record.settlement_id)
        self.invalidate_recordset()
        if all(p.state == 'confirmed' for p in self) and set(values) == {'correction_reason'}:
            return super().write(values)
        self._require_payment_approver()
        if any(p.state != 'draft' for p in self) or set(values)-{'amount','payment_date','method_id','external_reference','notes','correction_reason'}:
            raise AccessError(_('Confirmed payments are immutable; request an Owner review.'))
        if 'amount' in values:
            if not math.isfinite(values['amount']):raise ValidationError(_('Payment amount must be finite.'))
            values=dict(values,amount=self.currency_id.round(values['amount']))
        if 'external_reference' in values:
            values = dict(values, external_reference=(values['external_reference'] or '').strip() or False)
        result=super().write(values);self._validate_payment();return result

    def unlink(self):
        raise AccessError(_('Payment history cannot be deleted.'))

    def copy(self, default=None):
        raise AccessError(_('Create a new explicitly identified payout instead of copying a payment.'))

    def action_confirm(self):
        self.ensure_one();self.check_access('write');check_company_access(self);_not_self(self)
        self._require_payment_approver()
        settlement=self.settlement_id;_lock(settlement)
        self.env.cr.execute('SELECT id FROM nx_commission_worker_payment WHERE id=%s FOR UPDATE',(self.id,));self.invalidate_recordset()
        if self.state == 'confirmed':return True
        self._validate_payment()
        if self.state != 'draft' or settlement.state not in ('approved','partial'):
            raise UserError(_('Only a draft payout for an approved unpaid settlement can be confirmed.'))
        if settlement.currency_id.compare_amounts(self.amount,settlement.remaining_payable)>0:
            raise ValidationError(_('This payment exceeds the selected settlement outstanding balance.'))
        if self.external_reference and self.search_count([
            ('company_id', '=', self.company_id.id), ('method_id', '=', self.method_id.id),
            ('external_reference', '=', self.external_reference), ('state', '=', 'confirmed'),
        ]):
            raise ValidationError(_('A confirmed payout already uses this payment reference and method.'))
        super().write({'state':'confirmed','confirmed_by_id':self.env.uid,'confirmed_at':fields.Datetime.now()})
        settlement.invalidate_recordset(['total_paid','remaining_payable'])
        super(Settlement,settlement).write({'state':'paid' if settlement.currency_id.is_zero(settlement.remaining_payable) else 'partial'})
        return True

    def action_cancel(self):
        self._require_payment_approver()
        self.ensure_one();self.check_access('write');_lock(self.settlement_id);self.invalidate_recordset()
        if self.state != 'draft':raise UserError(_('Confirmed payments require Owner review and cannot be cancelled.'))
        return super().write({'state':'cancelled'})

    def action_request_correction(self):
        require_manager(self);self.ensure_one();self.check_access('read');_lock(self.settlement_id)
        if self.state != 'confirmed' or not (self.correction_reason or '').strip():
            raise UserError(_('A confirmed payout and explicit correction reason are required.'))
        self.settlement_id._new_review('payout',self.correction_reason,self)
        return True


class SettlementReview(models.Model):
    _name='nx.commission.settlement.review'
    _description='Owner Settlement and Payout Review'
    _inherit=['mail.thread','mail.activity.mixin']
    _rec_name='reason'
    settlement_id=fields.Many2one('nx.commission.settlement',required=True,ondelete='restrict',readonly=True,index=True)
    payment_id=fields.Many2one('nx.commission.worker.payment',ondelete='restrict',readonly=True)
    company_id=fields.Many2one('res.company',required=True,ondelete='restrict',readonly=True,index=True)
    worker_id=fields.Many2one('nx.commission.worker',required=True,ondelete='restrict',readonly=True)
    kind=fields.Selection([('negative','Negative balance'),('cancellation','Settlement cancellation'),('payout','Confirmed payout correction')],required=True,readonly=True)
    reason=fields.Text(required=True,readonly=True)
    state=fields.Selection([('open','Open'),('acknowledged','Owner reviewed'),('cancelled','Unpaid settlement cancelled')],default='open',readonly=True,tracking=True)
    resolution=fields.Text(tracking=True)
    reviewed_by_id=fields.Many2one('res.users',readonly=True,ondelete='restrict')
    reviewed_at=fields.Datetime(readonly=True)
    _open_unique=models.UniqueIndex("(settlement_id,kind,COALESCE(payment_id,0)) WHERE state='open'",'This event already has an open Owner review.')

    @api.model_create_multi
    def create(self, values):
        if self.env.context.get('_nx_snapshot') is not _SNAPSHOT:
            raise AccessError(_('Use the protected settlement/payment review actions.'))
        return super().create([dict(v,state='open',reviewed_by_id=False,reviewed_at=False,resolution=False) for v in values])

    def write(self, values):
        require_owner(self);self.check_access('write');check_company_access(self)
        for record in self:_lock(record.settlement_id)
        if set(values) != {'resolution'} or any(r.state != 'open' for r in self):
            raise AccessError(_('Owner review history is immutable after resolution.'))
        return super().write(values)

    def action_resolve(self):
        self.ensure_one();require_owner(self);self.check_access('write');_lock(self.settlement_id);_not_self(self)
        if self.state != 'open' or not (self.resolution or '').strip():
            raise UserError(_('Add an explicit Owner resolution to an open review.'))
        # This records a decision, not a fictitious cash recovery or earning change.
        return super().write({'state':'acknowledged','reviewed_by_id':self.env.uid,'reviewed_at':fields.Datetime.now()})

    def action_cancel_unpaid(self):
        self.ensure_one();require_owner(self);self.check_access('write');_lock(self.settlement_id);_not_self(self)
        settlement=self.settlement_id
        if self.kind != 'cancellation' or self.state != 'open' or not (self.resolution or '').strip() or settlement.total_paid or settlement.state in ('paid','cancelled'):
            raise UserError(_('Only an open justified review of an unpaid settlement can release its allocation. Confirmed payouts remain unchanged.'))
        settlement.line_ids.filtered('active_allocation').with_context(_nx_snapshot=_SNAPSHOT).write({'active_allocation':False})
        super(Settlement,settlement).write({'state':'cancelled'})
        settlement.flush_recordset(['state'])
        settlement.line_ids.flush_recordset(['active_allocation'])
        return super().write({'state':'cancelled','reviewed_by_id':self.env.uid,'reviewed_at':fields.Datetime.now()})

    def unlink(self):
        raise AccessError(_('Owner review history cannot be deleted.'))
