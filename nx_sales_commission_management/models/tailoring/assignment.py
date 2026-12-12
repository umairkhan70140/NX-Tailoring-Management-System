import math

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from .common import INTERNAL, require_integration, check_company


class TailoringWorkAssignment(models.Model):
    _name = 'nx.tailoring.work.assignment'
    _description = 'Tailoring Labor Estimate and Worker Assignment'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'id desc'
    _rec_name = 'reference'

    reference = fields.Char(readonly=True, copy=False, index=True)
    order_id = fields.Many2one('tailoring.order', readonly=True, ondelete='set null', index=True, check_company=True)
    line_id = fields.Many2one('tailoring.order.line', string='Garment Line', ondelete='set null', index=True)
    order_reference = fields.Char(readonly=True, copy=False)
    original_line_id = fields.Integer(readonly=True, copy=False)
    garment_type_id = fields.Many2one('tailoring.garment.type', readonly=True, ondelete='restrict', index=True)
    garment_name = fields.Char(readonly=True, copy=False)
    company_id = fields.Many2one('res.company', required=True, readonly=True, ondelete='restrict', index=True)
    currency_id = fields.Many2one('res.currency', required=True, readonly=True, default=lambda self: self._pkr(), ondelete='restrict')
    operation = fields.Selection([('cutting', 'Cutting'), ('stitching', 'Stitching')], required=True, tracking=True)
    worker_link_id = fields.Many2one('nx.tailoring.worker.link', string='Worker Mapping', ondelete='restrict', check_company=True, tracking=True)
    worker_id = fields.Many2one(related='worker_link_id.worker_id', store=True, readonly=True)
    quantity = fields.Float(required=True, digits=(16, 2), tracking=True)
    work_cycle = fields.Integer(readonly=True, copy=False)
    rate_mode = fields.Selection([('default', 'Approved garment rule'), ('custom', 'Custom job rate')], required=True, default='default', tracking=True)
    custom_unit_rate = fields.Float(string='Custom Unit Rate (PKR)', digits=(16, 4), tracking=True)
    custom_reason = fields.Text(tracking=True)
    rate_rule_id = fields.Many2one('nx.commission.rate.rule', readonly=True, ondelete='restrict', check_company=True)
    unit_rate = fields.Float(string='Authorized Unit Rate (PKR)', digits=(16, 4), readonly=True, copy=False)
    rate_snapshot = fields.Json(readonly=True, copy=False)
    estimated_total = fields.Monetary(compute='_compute_total', store=True, string='Authorized Estimated Cost')
    custom_estimate_preview = fields.Monetary(compute='_compute_preview', string='Unapproved Custom Preview')
    state = fields.Selection([('draft', 'Draft'), ('authorized', 'Authorized estimate'), ('cancelled', 'Cancelled')], required=True, default='draft', readonly=True, copy=False, tracking=True)
    authorized_by_id = fields.Many2one('res.users', readonly=True, ondelete='restrict', copy=False)
    authorized_at = fields.Datetime(readonly=True, copy=False)
    cancel_reason = fields.Text(tracking=True)
    cancelled_by_id = fields.Many2one('res.users', readonly=True, ondelete='restrict', copy=False)
    cancelled_at = fields.Datetime(readonly=True, copy=False)
    review_message = fields.Char(compute='_compute_review')
    can_authorize = fields.Boolean(compute='_compute_can_authorize')

    _one_live_assignment = models.UniqueIndex(
        "(line_id, operation, work_cycle) WHERE state != 'cancelled' AND line_id IS NOT NULL",
        'Only one non-cancelled assignment per garment, operation and work cycle is allowed.')

    @api.onchange('line_id')
    def _onchange_line(self):
        if self.line_id and not self._origin.id:
            self.order_id = self.line_id.order_id
            self.company_id = self.order_id.company_id
            self.garment_type_id = self.line_id.garment_type_id
            self.quantity = self.line_id.quantity

    @api.model
    def _pkr(self):
        currency = self.env.ref('base.PKR')
        if not currency.active:
            raise UserError(_('Activate PKR and explicitly allow it in the company commission policy before preparing estimates.'))
        return currency

    @api.depends('quantity', 'unit_rate', 'state')
    def _compute_total(self):
        for assignment in self:
            assignment.estimated_total = assignment.currency_id.round(assignment.quantity * assignment.unit_rate) if assignment.state == 'authorized' or assignment.rate_snapshot else 0

    @api.depends('quantity', 'custom_unit_rate')
    def _compute_preview(self):
        for assignment in self:
            assignment.custom_estimate_preview = assignment.currency_id.round(assignment.quantity * assignment.custom_unit_rate)

    def _may_approve_custom(self):
        self.ensure_one()
        return (self.env.su or self.env.user.has_group('nx_sales_commission_management.group_owner')
                or self.env['nx.commission.company.policy']._for_company(self.company_id).manager_can_approve)

    @api.depends('rate_mode', 'state', 'company_id')
    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_can_authorize(self):
        for assignment in self:
            assignment.can_authorize = assignment.state == 'draft' and bool(assignment.company_id) and (
                assignment.rate_mode == 'default' or assignment._may_approve_custom())

    def _legacy_error(self):
        self.ensure_one()
        if not self.line_id or not self.worker_link_id:
            return _('Select a garment line and worker mapping.')
        link, line = self.worker_link_id, self.line_id
        if self.operation == 'cutting':
            cutters = line._nx_workshop_profiles('cutting')
            if not cutters:
                return _('Assign a Cutter in Fabric & Cutting Details or apply the selected worker to the workshop.')
            if not link.cutter_id or any(cutter != link.cutter_id for cutter in cutters):
                return _('The mapped cutter conflicts with the fabric cutting assignments. Review the workshop assignments.')
        else:
            tailors = line._nx_workshop_profiles('stitching')
            if not tailors:
                return _('Assign a Tailor to the garment or apply the selected worker to the workshop.')
            if not link.tailor_id or any(tailor != link.tailor_id for tailor in tailors):
                return _('The mapped tailor conflicts with the garment/fabric tailor. Review the workshop assignments.')
        return False

    def _review_reason(self):
        self.ensure_one()
        if not self.order_id or not self.line_id:
            return _('Original order or garment removed; estimate retained for audit.')
        if self.order_id.state == 'cancelled':
            return _('Order cancelled; estimate retained for review.')
        if self.work_cycle != self.order_id.nx_work_cycle:
            return _('Previous work cycle; prepare estimates for the current cycle.')
        if (self.line_id.order_id != self.order_id or self.garment_type_id != self.line_id.garment_type_id
                or self.quantity != self.line_id.quantity):
            return _('Garment or quantity changed; cancel and replace this estimate.')
        return self._legacy_error()

    @api.depends('state', 'line_id.quantity', 'line_id.garment_type_id', 'line_id.tailor_id',
                 'line_id.fabric_line_ids.cutter_id', 'line_id.fabric_line_ids.tailor_id',
                 'worker_link_id', 'order_id.nx_work_cycle', 'order_id.state')
    def _compute_review(self):
        for assignment in self:
            assignment.review_message = assignment._review_reason()

    @api.constrains('quantity', 'custom_unit_rate', 'worker_link_id', 'operation', 'company_id', 'line_id', 'currency_id')
    def _check_assignment(self):
        for assignment in self:
            if not math.isfinite(assignment.quantity) or assignment.quantity <= 0 or assignment.quantity != int(assignment.quantity):
                raise ValidationError(_('Assignment quantity must be a positive whole garment quantity.'))
            if not math.isfinite(assignment.custom_unit_rate) or assignment.custom_unit_rate < 0:
                raise ValidationError(_('The custom unit rate must be finite and non-negative.'))
            if assignment.currency_id.name != 'PKR':
                raise ValidationError(_('This phase supports PKR labor estimates only.'))
            if assignment.line_id and (assignment.line_id.order_id != assignment.order_id
                    or assignment.line_id.order_id.company_id != assignment.company_id):
                raise ValidationError(_('The garment, order and estimate must belong to the same company and order.'))
            if assignment.worker_link_id:
                link = assignment.worker_link_id
                flag = 'is_cutter' if assignment.operation == 'cutting' else 'is_tailor'
                if link.company_id != assignment.company_id or not getattr(link.worker_id, flag):
                    raise ValidationError(_('Select a same-company mapping with the correct worker role.'))

    def _lock_orders(self):
        orders = self.order_id.sorted('id')
        orders.check_access('write')
        orders.flush_recordset(['nx_work_cycle'])
        if orders:
            # Parent-first ordering matches the existing production/reset locks.
            self.env.cr.execute('SELECT id FROM tailoring_order WHERE id IN %s ORDER BY id FOR UPDATE', (tuple(orders.ids),))
            orders.invalidate_recordset(['nx_work_cycle', 'state'])
        lines = self.line_id.sorted('id')
        if lines:
            lines.check_access('write')
            lines.flush_recordset()
            self.env.cr.execute('SELECT id FROM tailoring_order_line WHERE id IN %s ORDER BY id FOR UPDATE', (tuple(lines.ids),))
            lines.invalidate_recordset(['quantity', 'garment_type_id', 'tailor_id', 'order_id'])
        self.flush_recordset()
        if self:
            self.env.cr.execute('SELECT id FROM nx_tailoring_work_assignment WHERE id IN %s ORDER BY id FOR UPDATE', (tuple(self.ids),))
            self.invalidate_recordset()

    def _ensure_open(self):
        for assignment in self:
            check_company(self, assignment.company_id)
            if not assignment.order_id or not assignment.line_id:
                raise UserError(_('Historical orphan estimates cannot be changed.'))
            assignment.line_id.check_access('write')
            if assignment.order_id.state not in ('pending', 'stitching'):
                raise UserError(_('Estimate changes require an open Pending or Stitching order.'))

    @api.model
    def _creation_metadata_defaults(self):
        # Extend this hook for adapter-owned eligibility metadata. Public creates
        # always start as clean drafts; only authorization can freeze an agreement.
        return {'reference': False, 'order_reference': False, 'original_line_id': 0,
                'garment_name': False, 'work_cycle': 0, 'rate_rule_id': False,
                'unit_rate': 0, 'rate_snapshot': False, 'authorized_by_id': False,
                'authorized_at': False, 'cancelled_by_id': False, 'cancelled_at': False,
                'worker_id': False, 'estimated_total': 0, 'state': 'draft'}

    @api.model_create_multi
    def create(self, vals_list):
        require_integration(self, 'create')
        metadata = self._creation_metadata_defaults()
        if any('default_' + key in self.env.context and self.env.context['default_' + key] != value
               for key, value in metadata.items()):
            raise AccessError(_('Authorization and snapshot metadata cannot be supplied through context defaults.'))
        protected = set(metadata) - {'state'}
        prepared = []
        for incoming in vals_list:
            vals = dict(incoming)
            for field in ('quantity', 'custom_unit_rate'):
                if field in vals and not math.isfinite(vals[field]):
                    raise ValidationError(_('Quantities and rates must be finite.'))
            if protected.intersection(vals) or vals.get('state', 'draft') != 'draft':
                raise AccessError(_('Use estimate actions to set authorization and snapshot metadata.'))
            line = self.env['tailoring.order.line'].browse(vals.get('line_id') or self.env.context.get('default_line_id')).exists()
            if not line:
                raise ValidationError(_('Select a saved garment line.'))
            line.check_access('write')
            order = line.order_id
            order.check_access('write')
            check_company(self, order.company_id)
            if order.state not in ('pending', 'stitching'):
                raise UserError(_('Prepare assignments only on an open Pending or Stitching order.'))
            self.env.cr.execute('SELECT id FROM tailoring_order WHERE id = %s FOR UPDATE', (order.id,))
            order.invalidate_recordset(['nx_work_cycle'])
            for field, actual in [('order_id', order.id), ('company_id', order.company_id.id), ('garment_type_id', line.garment_type_id.id)]:
                if field in vals and vals[field] != actual:
                    raise ValidationError(_('Order, company and garment are derived from the selected garment line.'))
                vals[field] = actual
            policy = self.env['nx.commission.company.policy']._for_company(order.company_id)
            currency = self._pkr()
            if not policy._allows_currency(currency):
                raise ValidationError(_('The company commission policy must explicitly permit PKR.'))
            if vals.get('currency_id', currency.id) != currency.id:
                raise ValidationError(_('Select PKR for this estimate.'))
            link = self.env['nx.tailoring.worker.link'].browse(vals.get('worker_link_id'))
            if link:
                link.check_access('read')
                if link.company_id != order.company_id:
                    raise ValidationError(_('The worker mapping belongs to another company.'))
                link._lock_identity()
            quantity = vals.get('quantity', line.quantity)
            if quantity != line.quantity:
                raise ValidationError(_('An assignment must cover the whole garment-line quantity; split allocations are not supported.'))
            # Fill every protected field explicitly before super applies defaults.
            # Related worker identity is derived from the validated mapping.
            vals = dict(metadata, **vals)
            vals.update(worker_id=link.worker_id.id or False, line_id=line.id,
                        currency_id=currency.id, quantity=quantity, work_cycle=order.nx_work_cycle,
                        order_reference=order.name, original_line_id=line.id, garment_name=line.garment_type_id.name)
            prepared.append(vals)
        records = super().create(prepared)
        for record in records:
            super(TailoringWorkAssignment, record).write({'reference': 'NXTA-%06d' % record.id})
        return records

    def write(self, vals):
        require_integration(self)
        for field in ('quantity', 'custom_unit_rate'):
            if field in vals and not math.isfinite(vals[field]):
                raise ValidationError(_('Quantities and rates must be finite.'))
        self._lock_orders()
        self._ensure_open()
        if vals.get('worker_link_id'):
            link = self.env['nx.tailoring.worker.link'].browse(vals['worker_link_id'])
            link.check_access('read')
            if any(link.company_id != a.company_id for a in self):
                raise ValidationError(_('The worker mapping belongs to another company.'))
            link._lock_identity()
        internal = self.env.context.get('_nx_assignment_internal') is INTERNAL
        protected = {'reference', 'order_id', 'line_id', 'company_id', 'currency_id', 'garment_type_id',
                     'order_reference', 'original_line_id', 'garment_name', 'work_cycle', 'state',
                     'unit_rate', 'rate_rule_id', 'rate_snapshot', 'authorized_by_id', 'authorized_at',
                     'cancelled_by_id', 'cancelled_at', 'worker_id', 'estimated_total'}
        if not internal and protected.intersection(vals):
            raise AccessError(_('Estimate identity, state and snapshots are managed through explicit actions.'))
        if not internal and any(a.state == 'cancelled' for a in self):
            raise UserError(_('Cancelled estimate history cannot be edited.'))
        if not internal and any(a.state != 'draft' for a in self) and set(vals) - {'cancel_reason'}:
            raise UserError(_('Authorized estimates are immutable. Cancel and replace the estimate.'))
        if 'quantity' in vals and any(vals['quantity'] != a.line_id.quantity for a in self):
            raise ValidationError(_('Use the whole current garment-line quantity.'))
        if not internal and {'worker_link_id', 'rate_mode', 'quantity', 'custom_unit_rate', 'custom_reason', 'operation'}.intersection(vals):
            vals = dict(vals, rate_rule_id=False, unit_rate=0, rate_snapshot=False)
        return super().write(vals)

    def unlink(self):
        require_integration(self, 'unlink')
        self._lock_orders()
        self._ensure_open()
        if any(a.state != 'draft' for a in self):
            raise UserError(_('Authorized or cancelled estimates are audit history and cannot be deleted.'))
        return super().unlink()

    def action_load_default(self):
        require_integration(self)
        with self.env.cr.savepoint():
            self._lock_orders()
            self._ensure_open()
            for assignment in self:
                if assignment.state != 'draft' or assignment.rate_mode != 'default':
                    raise UserError(_('Load a default on a draft using Approved garment rule mode.'))
                rate = assignment._resolve_default()
                assignment.with_context(_nx_assignment_internal=INTERNAL).write({'rate_rule_id': rate.id, 'unit_rate': rate.value})
        return True

    def _resolve_default(self):
        self.ensure_one()
        if not self.worker_link_id:
            raise UserError(_('Select the worker mapping first.'))
        result = self.env['nx.commission.rate.rule']._resolve_assignment_garment_rate(
            self.company_id, self.operation, self.worker_link_id, self.garment_type_id)
        if result['status'] != 'found':
            raise UserError(_('No approved rate for this worker, garment and operation. Configure a rate or request a custom job approval.'))
        rate = self.env['nx.commission.rate.rule'].browse(result['rule_id'])
        if rate.currency_id != self.currency_id or rate.method != 'fixed' or rate.basis != 'unit':
            raise ValidationError(_('The selected rate must be a fixed per-garment PKR rate.'))
        return rate

    def action_authorize(self):
        require_integration(self)
        with self.env.cr.savepoint():
            self._lock_orders()
            self._ensure_open()
            for assignment in self:
                if assignment.state != 'draft':
                    raise UserError(_('Only draft estimates can be authorized.'))
                problem = assignment._review_reason()
                if problem:
                    raise UserError(problem)
                link = assignment.worker_link_id
                legacy = link.cutter_id if assignment.operation == 'cutting' else link.tailor_id
                flag = 'is_cutter' if assignment.operation == 'cutting' else 'is_tailor'
                if not link.active or not link.worker_id.active or not legacy.active or not getattr(link.worker_id, flag):
                    raise ValidationError(_('Select an active mapping, worker and legacy craftsman.'))
                policy = self.env['nx.commission.company.policy']._for_company(assignment.company_id)
                self.env.cr.execute('UPDATE nx_commission_company_policy SET rate_lock_version = rate_lock_version + 1 WHERE id = %s', (policy.id,))
                policy.invalidate_recordset(['rate_lock_version'])
                enabled = policy.enable_cutter if assignment.operation == 'cutting' else policy.enable_tailor
                if not enabled or not policy._allows_currency(assignment.currency_id):
                    raise ValidationError(_('The company policy must enable this operation and currency.'))
                if assignment.rate_mode == 'custom':
                    if not assignment._may_approve_custom():
                        raise AccessError(_('Custom job rates require Owner approval or explicitly delegated Manager approval.'))
                    if not (assignment.custom_reason or '').strip():
                        raise ValidationError(_('Explain the custom job rate, including any explicitly approved zero rate.'))
                    unit, rate = assignment.custom_unit_rate, self.env['nx.commission.rate.rule']
                    source = {'source': 'custom_job', 'reason': assignment.custom_reason}
                else:
                    rate = assignment._resolve_default()
                    unit = rate.value
                    source = {'source': 'approved_rule', 'rule_id': rate.id, 'version': rate.version,
                              'rule_name': rate.name, 'rule_approved_by': rate.approved_by_id.id,
                              'rule_approved_at': str(rate.approved_at), 'effective_start': str(rate.date_start),
                              'effective_end': str(rate.effective_date_end) if rate.effective_date_end else False}
                snapshot = dict(source, company_id=assignment.company_id.id, currency='PKR', operation=assignment.operation,
                                worker_id=assignment.worker_id.id, worker_name=assignment.worker_id.name,
                                worker_link_id=link.id, legacy_worker_id=legacy.id, quantity=assignment.quantity,
                                garment_id=assignment.garment_type_id.id, garment_name=assignment.garment_name,
                                order_reference=assignment.order_reference, line_id=assignment.original_line_id,
                                work_cycle=assignment.work_cycle, unit_rate=unit,
                                authorized_by=self.env.user.id, authorized_at=str(fields.Datetime.now()))
                assignment.with_context(_nx_assignment_internal=INTERNAL).write({
                    'state': 'authorized', 'unit_rate': unit, 'rate_rule_id': rate.id or False,
                    'rate_snapshot': snapshot, 'authorized_by_id': self.env.user.id, 'authorized_at': fields.Datetime.now()})
        return True

    def action_cancel(self):
        require_integration(self)
        with self.env.cr.savepoint():
            self._lock_orders()
            self._ensure_open()
            for assignment in self:
                if assignment.state == 'cancelled' or not (assignment.cancel_reason or '').strip():
                    raise UserError(_('Enter a cancellation reason on a non-cancelled estimate.'))
            self.with_context(_nx_assignment_internal=INTERNAL).write({
                'state': 'cancelled', 'cancelled_by_id': self.env.user.id, 'cancelled_at': fields.Datetime.now()})
        return True

    def action_apply_worker(self):
        """Explicit planning action only; never rewrite cutting confirmations."""
        require_integration(self)
        with self.env.cr.savepoint():
            self._lock_orders()
            self._ensure_open()
            for assignment in self:
                if assignment.state != 'draft' or assignment.order_id.state != 'pending' or not assignment.worker_link_id:
                    raise UserError(_('Apply a worker only from a Pending order draft estimate with a mapping.'))
                fabrics = assignment.line_id.fabric_line_ids
                if fabrics.cutting_history_ids or any(f.cutting_confirmed or f.cutting_status != 'pending' for f in fabrics):
                    raise UserError(_('Use the existing controlled workshop workflow to review assignments with cutting history.'))
                if assignment.operation == 'cutting':
                    if not assignment.worker_link_id.cutter_id:
                        raise UserError(_('This mapping has no cutter.'))
                    fabrics.write({'cutter_id': assignment.worker_link_id.cutter_id.id})
                else:
                    if not assignment.worker_link_id.tailor_id:
                        raise UserError(_('This mapping has no tailor.'))
                    assignment.line_id.write({'tailor_id': assignment.worker_link_id.tailor_id.id})
                    fabrics.write({'tailor_id': assignment.worker_link_id.tailor_id.id})
        return True

    def copy(self, default=None):
        raise UserError(_('Use Prepare Assignments on the order to create a current-cycle estimate.'))
