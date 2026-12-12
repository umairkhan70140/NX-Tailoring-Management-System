import math
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError, UserError

REVIEW=object()


class Review(models.Model):
    _name='nx.pos.commission.review'
    _description='POS Commission Exception and Refund Review'
    _inherit=['mail.thread','mail.activity.mixin']
    _rec_name='source_reference'
    company_id=fields.Many2one('res.company',required=True,readonly=True,ondelete='restrict',index=True)
    currency_id=fields.Many2one('res.currency',required=True,readonly=True,ondelete='restrict')
    order_key=fields.Integer(required=True,readonly=True)
    line_uuid=fields.Char(required=True,readonly=True,index=True)
    source_reference=fields.Char(required=True,readonly=True)
    reason=fields.Text(required=True,readonly=True)
    missing_rate=fields.Boolean(readonly=True)
    kind=fields.Selection([('exception','Exception'),('refund','Refund')],required=True,readonly=True)
    state=fields.Selection([('open','Open'),('approved','Approved correction'),('acknowledged','Acknowledged')],default='open',readonly=True,tracking=True)
    original_id=fields.Many2one('nx.commission.earning',readonly=True,ondelete='restrict')
    worker_id=fields.Many2one(related='original_id.worker_id', store=True, index=True)
    original_snapshot=fields.Json(related='original_id.pos_rate_snapshot',readonly=True)
    refund_quantity=fields.Float(readonly=True)
    suit_refund_quantity=fields.Float(readonly=True, digits=(16, 2))
    suit_refund_date=fields.Date(readonly=True, index=True)
    refund_basis=fields.Monetary(readonly=True)
    requested_amount=fields.Monetary(string='Explicit Commission Deduction',tracking=True)
    resolution_note=fields.Text(tracking=True)
    request_id=fields.Many2one('nx.commission.earning.adjustment',readonly=True,ondelete='restrict')
    reviewed_by_id=fields.Many2one('res.users',readonly=True,ondelete='restrict')
    reviewed_at=fields.Datetime(readonly=True)
    _line_unique=models.Constraint('UNIQUE(company_id,line_uuid)','This POS event already has a review.')

    @api.model_create_multi
    def create(self, values):
        if self.env.context.get('_nx_review') is not REVIEW:
            raise AccessError(_('POS reviews are generated only by trusted validation.'))
        return super(Review,self.with_context(mail_create_nosubscribe=True,mail_create_nolog=True)).create([dict(v,state='open',request_id=False,reviewed_by_id=False,reviewed_at=False,requested_amount=0,resolution_note=False) for v in values])

    def write(self, values):
        if self.env.context.get('_nx_review') is not REVIEW:
            self.check_access('write')
            if set(values)-{'requested_amount','resolution_note'} or any(r.state!='open' for r in self):
                raise AccessError(_('Use authorized review actions; reviewed events are immutable.'))
            if 'requested_amount' in values and (not math.isfinite(values['requested_amount']) or values['requested_amount']<0):
                raise ValidationError(_('Enter a finite non-negative proposed deduction.'))
        return super().write(values)

    def unlink(self):
        raise AccessError(_('POS commission reviews are retained for audit.'))

    def _lock_review(self):
        self.ensure_one();self.check_access('write')
        if not (self.env.su or self.env.user.has_group('nx_sales_commission_management.group_earning_approver')):
            raise AccessError(_('Owner or explicitly delegated earning approval permission is required.'))
        if self.company_id not in self.env.companies:
            raise AccessError(_('The review belongs to another company.'))
        policy=self.env['nx.commission.company.policy']._for_company(self.company_id)
        self.env.cr.execute('UPDATE nx_commission_company_policy SET rate_lock_version=rate_lock_version+1 WHERE id=%s',(policy.id,))
        self.env.cr.execute('SELECT id FROM nx_pos_commission_review WHERE id=%s FOR UPDATE',(self.id,))
        self.invalidate_recordset()

    def action_approve_refund(self):
        with self.env.cr.savepoint():
            self._lock_review()
            if self.state=='approved':return True
            if self.state!='open' or self.kind!='refund' or not self.original_id:
                raise UserError(_('Only a linked open refund can be approved. Ambiguous cases require manual review.'))
            # Commission approvers may lack POS read access. The authorized review
            # identifies the only order and company needed to validate payment.
            order=self.env['pos.order'].sudo().search([
                ('id','=',self.order_key),('company_id','=',self.company_id.id),
            ],limit=1)
            if not order or order._nx_payment_issue():
                raise ValidationError(_('The refund has not passed server payment validation.'))
            if not (self.resolution_note or '').strip() or self.requested_amount<=0 or not math.isfinite(self.requested_amount):
                raise ValidationError(_('Specify the approved deduction and reason. No refund formula is assumed.'))
            request=self.env['nx.commission.earning.adjustment'].create({'earning_id':self.original_id.id,
                'amount':-self.currency_id.round(self.requested_amount),'reason':'POS refund '+self.source_reference+': '+self.resolution_note})
            request.action_approve()
            self.with_context(_nx_review=REVIEW).write({'state':'approved','request_id':request.id,
                'reviewed_by_id':self.env.uid,'reviewed_at':fields.Datetime.now()})
        return True

    def action_acknowledge(self):
        self._lock_review()
        if self.state!='open' or not (self.resolution_note or '').strip():
            raise UserError(_('Add a reason to an open exception.'))
        return self.with_context(_nx_review=REVIEW).write({'state':'acknowledged','reviewed_by_id':self.env.uid,'reviewed_at':fields.Datetime.now()})
