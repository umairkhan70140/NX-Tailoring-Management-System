"""Completion adapter: no earnings from assignment/estimate rendering."""
from odoo import _,api,fields,models
from odoo.exceptions import AccessError,UserError
from .common import INTERNAL

_REVIEW = object()
_FLOOR = 'nx_tailoring_commission.earning_history_floor'


class TailoringEarningReview(models.Model):
    _name = 'nx.tailoring.earning.review'
    _description = 'Tailoring Earning Review'
    _inherit = ['mail.thread','mail.activity.mixin']
    _rec_name = 'source_reference'

    company_id = fields.Many2one('res.company',required=True,readonly=True,index=True,ondelete='restrict')
    source_reference = fields.Char(required=True,readonly=True)
    source_line_key = fields.Char(required=True,readonly=True,index=True)
    work_cycle = fields.Integer(required=True,readonly=True)
    operation = fields.Selection([('cutting','Cutting'),('stitching','Stitching')],required=True,readonly=True)
    reason = fields.Text(required=True,readonly=True,tracking=True)
    resolution_note = fields.Text()
    state = fields.Selection([('open','Open'),('resolved','Earning recorded'),('acknowledged','Acknowledged for manual review')],default='open',readonly=True,tracking=True)
    reviewed_by_id = fields.Many2one('res.users',readonly=True,ondelete='restrict')
    reviewed_at = fields.Datetime(readonly=True)
    _source_unique = models.Constraint('UNIQUE(company_id,source_line_key,operation,work_cycle)','A review already exists for this operation and cycle.')

    @api.model_create_multi
    def create(self, values):
        if self.env.context.get('_nx_review') is not _REVIEW:
            raise AccessError(_('Reviews are generated only by validated production events.'))
        return super(TailoringEarningReview,self.with_context(mail_create_nosubscribe=True,mail_create_nolog=True)).create(values)

    def write(self, vals):
        if self.env.context.get('_nx_review') is not _REVIEW:
            self.check_access('write')
            if set(vals)-{'resolution_note'} or any(r.state!='open' for r in self):
                raise AccessError(_('Use the review action; resolved review information is immutable.'))
        return super().write(vals)

    def unlink(self):
        raise AccessError(_('Earning reviews are retained for audit.'))

    def action_acknowledge(self):
        if not (self.env.su or self.env.user.has_group('nx_sales_commission_management.group_earning_approver')):
            raise AccessError(_('An earning approver must review this exception.'))
        self.check_access('write')
        self.env.cr.execute('SELECT id FROM nx_tailoring_earning_review WHERE id IN %s ORDER BY id FOR UPDATE',(tuple(self.ids),))
        self.invalidate_recordset()
        if any(r.state!='open' or not (r.resolution_note or '').strip() for r in self):
            raise UserError(_('Add a resolution note to an open review. This action posts no money.'))
        return self.with_context(_nx_review=_REVIEW).write({'state':'acknowledged','reviewed_by_id':self.env.uid,'reviewed_at':fields.Datetime.now()})


class TailoringLedgerLink(models.Model):
    _inherit = 'nx.commission.earning'

    assignment_id = fields.Many2one('nx.tailoring.work.assignment',readonly=True,ondelete='restrict',
        groups='nx_sales_commission_management.group_integration_manager')


class AssignmentEarningBoundary(models.Model):
    _inherit = 'nx.tailoring.work.assignment'

    earning_authorization_history_floor = fields.Integer(readonly=True,copy=False)
    earning_authorized_after_cutting = fields.Boolean(readonly=True,copy=False)

    @api.model
    def _creation_metadata_defaults(self):
        return dict(super()._creation_metadata_defaults(),
                    earning_authorization_history_floor=0,
                    earning_authorized_after_cutting=False)

    def write(self, vals):
        if {'earning_authorization_history_floor','earning_authorized_after_cutting'}.intersection(vals):
            raise AccessError(_('Completion eligibility metadata cannot be set manually.'))
        return super().write(vals)

    @api.model_create_multi
    def create(self, values):
        if any({'earning_authorization_history_floor','earning_authorized_after_cutting'}.intersection(v) for v in values):
            raise AccessError(_('Completion eligibility metadata is managed by authorization.'))
        return super().create(values)

    def _earning_authorization_issue(self):
        """Recheck persisted approval evidence, not just an authorized state flag."""
        self.ensure_one()
        snapshot = self.rate_snapshot or {}
        if not isinstance(snapshot, dict):
            return _('Authorization evidence is malformed. Explicit review is required.')
        legacy = self.worker_link_id.cutter_id if self.operation == 'cutting' else self.worker_link_id.tailor_id
        expected = {'company_id': self.company_id.id, 'currency': self.currency_id.name,
                    'operation': self.operation, 'worker_id': self.worker_id.id,
                    'worker_link_id': self.worker_link_id.id, 'legacy_worker_id': legacy.id,
                    'quantity': self.quantity, 'garment_id': self.garment_type_id.id,
                    'line_id': self.original_line_id, 'work_cycle': self.work_cycle,
                    'unit_rate': self.unit_rate, 'authorized_by': self.authorized_by_id.id}
        if (self.state != 'authorized' or not self.authorized_by_id or not self.authorized_at
                or not snapshot.get('authorized_at')
                or any(snapshot.get(key) != value for key, value in expected.items())):
            return _('Authorization evidence is incomplete or inconsistent. Explicit review is required.')
        if self.rate_mode == 'default':
            rule = self.rate_rule_id
            if (not rule or rule.state != 'approved' or rule.company_id != self.company_id
                    or snapshot.get('source') != 'approved_rule' or snapshot.get('rule_id') != rule.id
                    or snapshot.get('version') != rule.version or self.unit_rate != rule.value):
                return _('The frozen agreement lacks matching approved-rate evidence. Review is required.')
        elif (snapshot.get('source') != 'custom_job' or not (self.custom_reason or '').strip()
              or snapshot.get('reason') != self.custom_reason):
            return _('The custom agreement lacks its approved justification. Review is required.')
        return False

    def action_authorize(self):
        with self.env.cr.savepoint():
            result=super().action_authorize()
            for assignment in self:
                histories=assignment.line_id.fabric_line_ids.cutting_history_ids
                late=assignment.operation=='cutting' and any(f.cutting_confirmed and f.cutting_status=='completed'
                    for f in assignment.line_id.fabric_line_ids._applicable_summary_components())
                # New metadata only; never alter prior production or frozen rates.
                super(AssignmentEarningBoundary,assignment.with_context(_nx_assignment_internal=INTERNAL)).write({
                    'earning_authorization_history_floor':max(histories.ids,default=0),
                    'earning_authorized_after_cutting':late})
            return result


class EarningSourceLine(models.Model):
    _inherit = 'tailoring.order.line'

    @api.model
    def _initialize_earning_capture(self):
        config=self.env['ir.config_parameter'].sudo()
        if config.get_param(_FLOOR,default=None) is None:
            self.env.cr.execute('SELECT COALESCE(MAX(id),0) FROM tailoring_fabric_cutting_history')
            config.set_param(_FLOOR,str(self.env.cr.fetchone()[0]))

    def _nx_review(self, operation, reason):
        self.ensure_one()
        Review=self.env['nx.tailoring.earning.review'].sudo()
        domain=[('company_id','=',self.order_id.company_id.id),('source_line_key','=',str(self.id)),
                ('operation','=',operation),('work_cycle','=',self.order_id.nx_work_cycle)]
        existing=Review.search(domain,limit=1)
        if not existing:
            Review.with_context(_nx_review=_REVIEW).create(dict(company_id=self.order_id.company_id.id,
                source_reference='%s / %s' % (self.order_id.name,self.display_name),source_line_key=str(self.id),
                operation=operation,work_cycle=self.order_id.nx_work_cycle,reason=reason))
        elif existing.state == 'open' and existing.reason != reason:
            existing.with_context(_nx_review=_REVIEW).write({'reason':reason})

    def _nx_capture_earning(self, operation, occurred_at):
        """Private, called only after protected source events, never exposed to RPC."""
        self.ensure_one()
        self.check_access('write')
        order=self.order_id
        order.check_access('write')
        if order.company_id not in self.env.companies:
            raise AccessError(_('The completed operation belongs to another company.'))
        # Production actors are not granted financial access. Elevation is bounded
        # to this already-authorized line/company/cycle; results are not returned.
        Assignment=self.env['nx.tailoring.work.assignment'].sudo()
        assignments=Assignment.search([('line_id','=',self.id),('company_id','=',order.company_id.id),
            ('operation','=',operation),('work_cycle','=',order.nx_work_cycle),('state','=','authorized')])
        Earning=self.env['nx.commission.earning'].sudo()
        existing=Earning.search([('company_id','=',order.company_id.id),('source_module','=','nx_tailoring_commission'),
            ('source_line_key','=',str(self.id)),('operation','=',operation),('work_cycle','=',order.nx_work_cycle),('kind','=','work')],limit=1)
        if existing:
            if len(assignments)!=1 or existing.source_assignment_key!=str(assignments.id):
                self._nx_review(operation,_('This work cycle already earned against another agreement. Review an adjustment; never post a second full earning.'))
            return
        if len(assignments)!=1:
            self._nx_review(operation,_('Missing authorized assignment. Production is preserved; no zero or guessed earning was posted.'))
            return
        assignment=assignments
        reason=assignment._review_reason() or assignment._earning_authorization_issue()
        if reason:
            self._nx_review(operation,reason)
            return
        proof=[]
        if operation=='cutting':
            if order.state not in ('pending','stitching') or self._cutting_blocking_issues():
                return
            floor=int(self.env['ir.config_parameter'].sudo().get_param(_FLOOR,'0'))
            if assignment.earning_authorized_after_cutting:
                self._nx_review(operation,_('Cutting had already started completing before rate authorization. Manual earning policy review is required.'))
                return
            for fabric in self.fabric_line_ids._applicable_summary_components():
                histories=fabric.cutting_history_ids.sorted('id')
                boundary=max(histories.filtered(lambda h:h.cutting_status!='completed').ids,default=0)
                episode=histories.filtered(lambda h:h.id>boundary and h.cutting_status=='completed')
                if not episode or episode[0].id<=floor or episode[0].id<=assignment.earning_authorization_history_floor:
                    self._nx_review(operation,_('Historical or pre-authorization cutting cannot be automatically backfilled.'))
                    return
                if any(h.cutter_id!=assignment.worker_link_id.cutter_id for h in episode):
                    self._nx_review(operation,_('Confirmed cutting worker conflicts with the authorized worker snapshot.'))
                    return
                proof+=episode.ids
        elif order.state!='done' or self._cutting_blocking_issues():
            self._nx_review(operation,_('Stitching completion evidence requires Done and valid cutting confirmation.'))
            return
        if operation == 'stitching':
            for fabric in self.fabric_line_ids._applicable_summary_components():
                latest=fabric.cutting_history_ids.sorted('id')[-1:]
                if not latest or latest.cutting_status!='completed' or latest.cutter_id!=fabric.cutter_id:
                    self._nx_review(operation,_('Cutting flags lack matching protected confirmation history. Manual review is required.'))
                    return
        if assignment.authorized_at > occurred_at:
            self._nx_review(operation, _('Work was completed before its rate was authorized. Review is required.'))
            return
        snapshot=assignment.rate_snapshot or {}
        if (snapshot.get('worker_id')!=assignment.worker_id.id or snapshot.get('quantity')!=assignment.quantity
                or snapshot.get('unit_rate')!=assignment.unit_rate or snapshot.get('work_cycle')!=order.nx_work_cycle):
            self._nx_review(operation,_('Frozen assignment snapshot is inconsistent; explicit review is required.'))
            return
        entry=Earning._post_work(dict(worker_id=assignment.worker_id.id,company_id=order.company_id.id,
            currency_id=assignment.currency_id.id,source_module='nx_tailoring_commission',source_order=order.name,
            source_order_key=str(order.id),source_line_key=str(self.id),source_assignment_key=str(assignment.id),
            source_reference='%s / %s / cycle %s' % (order.name,self.display_name,order.nx_work_cycle),
            garment_name=assignment.garment_name,operation=operation,quantity=assignment.quantity,
            unit_rate=assignment.unit_rate,amount=assignment.currency_id.round(assignment.quantity*assignment.unit_rate),
            work_cycle=order.nx_work_cycle,earning_date=fields.Date.context_today(self,timestamp=occurred_at),
            occurred_at=occurred_at,assignment_id=assignment.id,
            audit_snapshot={'assignment':snapshot,'cutting_history_ids':proof,'production_actor':self.env.uid,'source_event_at':str(occurred_at)}))
        self.invalidate_recordset(['nx_workshop_labor_estimate', 'nx_workshop_labor_detail'])
        reviews=self.env['nx.tailoring.earning.review'].sudo().search([('company_id','=',order.company_id.id),
            ('source_line_key','=',str(self.id)),('operation','=',operation),('work_cycle','=',order.nx_work_cycle),('state','=','open')])
        if reviews:
            reviews.with_context(_nx_review=_REVIEW).write({'state':'resolved','resolution_note':'Recorded '+entry.reference,
                'reviewed_by_id':self.env.uid,'reviewed_at':fields.Datetime.now()})


class CuttingEarningEvent(models.Model):
    _inherit = 'tailoring.fabric.cutting.history'

    @api.model_create_multi
    def create(self, vals_list):
        with self.env.cr.savepoint():
            records=super().create(vals_list)  # Original token, ACL and company checks.
            for line in records.filtered(lambda h:h.cutting_status=='completed').order_line_id:
                line._nx_capture_earning('cutting',max(records.filtered(lambda h:h.order_line_id==line).mapped('cutting_date')))
            return records


class StitchingEarningEvent(models.Model):
    _inherit = 'tailoring.order'

    def write(self, vals):
        if vals.get('state')!='done':
            return super().write(vals)
        with self.env.cr.savepoint():
            self.check_access('write')
            self._lock_management_records()
            newly_done=self.filtered(lambda order:order.state!='done')
            result=super().write(vals)
            for order in newly_done:
                for line in order.order_line_ids:
                    line._nx_capture_earning('stitching',fields.Datetime.now())
            return result

    def _nx_review_existing_earnings(self, reason, cycle=None):
        for order in self:
            entries=self.env['nx.commission.earning'].sudo().search([('company_id','=',order.company_id.id),
                ('source_module','=','nx_tailoring_commission'),('source_order_key','=',str(order.id)),('kind','=','work'),
                ('work_cycle','=',cycle or order.nx_work_cycle)])
            for entry in entries:
                line=order.order_line_ids.filtered(lambda line:str(line.id)==entry.source_line_key)
                if line:
                    line._nx_review(entry.operation,reason)

    def _cancel_order(self, reason, previous_state):
        # Both the standard wizard and action_cancel reach this protected path.
        # Original permission, locking and cancellation checks must succeed first.
        with self.env.cr.savepoint():
            result=super()._cancel_order(reason, previous_state)
            self._nx_review_existing_earnings(_('Order cancelled. Existing earnings were preserved; any change requires approved adjustment.'))
            return result

    def _reset_to_pending(self, reason, previous_state):
        with self.env.cr.savepoint():
            self._check_admin_reset_access()
            self._nx_review_existing_earnings(_('Audited reset requested: earnings remain posted. Review any adjustment separately.'))
            return super()._reset_to_pending(reason,previous_state)
