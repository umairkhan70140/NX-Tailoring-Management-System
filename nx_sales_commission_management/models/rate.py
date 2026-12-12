import math
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from .common import check_company_access, lock_workshop_company, require_manager

# An RPC context cannot manufacture this process-local capability.
_INTERNAL = object()


class CommissionRateRule(models.Model):
    _name = 'nx.commission.rate.rule'
    _description = 'Commission Rate Rule'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'date_start desc, id desc'

    name = fields.Char(required=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company,
                                 ondelete='restrict', index=True, tracking=True)
    currency_id = fields.Many2one('res.currency', required=True, default=lambda self: self.env.company.currency_id,
                                  ondelete='restrict', tracking=True)
    operation = fields.Selection([('pos_sale', 'POS Sale'), ('cutting', 'Cutting'), ('stitching', 'Stitching')], required=True, tracking=True)
    method = fields.Selection([('fixed', 'Fixed amount'), ('percentage', 'Percentage')], required=True, default='fixed', tracking=True)
    value = fields.Float(string='Rate Value', required=True, digits=(16, 4), tracking=True)
    basis = fields.Selection([('undecided', 'Not decided'), ('unit', 'Per unit'), ('net_sale', 'Discounted tax-exclusive sale')],
                              required=True, default='undecided', tracking=True)
    product_id = fields.Many2one('product.product', ondelete='restrict', check_company=True, tracking=True)
    category_id = fields.Many2one('product.category', ondelete='restrict', string='Product Category', tracking=True)
    worker_id = fields.Many2one('nx.commission.worker', ondelete='restrict', check_company=True, tracking=True)
    date_start = fields.Date(required=True, default=fields.Date.context_today, tracking=True)
    date_end = fields.Date(tracking=True, help='Inclusive original end date. Approved successors can shorten the effective period.')
    effective_date_end = fields.Date(compute='_compute_effective_end', string='Effective End')
    state = fields.Selection([('draft', 'Draft'), ('approved', 'Approved')], required=True, default='draft', readonly=True, copy=False, tracking=True)
    version = fields.Integer(default=1, readonly=True, copy=False)
    previous_version_id = fields.Many2one('nx.commission.rate.rule', readonly=True, copy=False, ondelete='restrict')
    next_version_ids = fields.One2many('nx.commission.rate.rule', 'previous_version_id', readonly=True)
    approved_by_id = fields.Many2one('res.users', readonly=True, copy=False, ondelete='restrict')
    approved_at = fields.Datetime(readonly=True, copy=False)
    revision_note = fields.Text(tracking=True)
    can_approve = fields.Boolean(compute='_compute_can_approve')

    _successor_unique = models.Constraint('UNIQUE(previous_version_id)', 'A rate version can have only one successor. Use its existing draft revision.')

    @api.onchange('company_id', 'method')
    def _onchange_rate_defaults(self):
        if self.state == 'draft' and not self._origin.id and self.company_id:
            policy = self.env['nx.commission.company.policy'].search([('company_id', '=', self.company_id.id)], limit=1)
            self.currency_id = self.company_id.currency_id
            self.basis = (policy.default_percentage_basis if self.method == 'percentage' else policy.default_fixed_basis) if policy else 'undecided'

    def _operation_worker_flag(self):
        self.ensure_one()
        return {'pos_sale': 'is_salesperson', 'cutting': 'is_cutter', 'stitching': 'is_tailor'}[self.operation]

    def _operation_policy_flag(self):
        return {'pos_sale': 'enable_salesperson', 'cutting': 'enable_cutter', 'stitching': 'enable_tailor'}[self.operation]

    @api.model
    def _scope_fields(self):
        """Bridge modules must extend this for any additional applicability dimension."""
        return ('company_id', 'operation', 'worker_id', 'product_id', 'category_id')

    def _scope_domain(self):
        self.ensure_one()
        return [(field, '=', self[field].id if self._fields[field].type == 'many2one' else self[field]) for field in self._scope_fields()]

    @api.depends('date_end', 'next_version_ids.state', 'next_version_ids.date_start')
    def _compute_effective_end(self):
        for rule in self:
            end = rule.date_end
            for successor in rule.next_version_ids.filtered(lambda r: r.state == 'approved'):
                cutoff = successor.date_start - timedelta(days=1)
                end = min(end, cutoff) if end else cutoff
            rule.effective_date_end = end

    def _may_approve(self):
        return (self.env.su or self.env.user.has_group('nx_sales_commission_management.group_owner')
                or (self.env.user.has_group('nx_sales_commission_management.group_manager')
                    and self.env['nx.commission.company.policy'].search([
                        ('company_id', '=', self.company_id.id)], limit=1).manager_can_approve))

    @api.depends_context('uid', 'allowed_company_ids')
    @api.depends('company_id', 'state')
    def _compute_can_approve(self):
        for rule in self:
            rule.can_approve = rule.state == 'draft' and bool(rule.company_id) and rule._may_approve()

    def _lock_companies(self):
        # A row UPDATE is necessary under Odoo's REPEATABLE READ isolation.
        # An advisory lock alone leaves a waiting transaction's snapshot stale.
        # PostgreSQL raises serialization failure for that transaction; Odoo's
        # RPC retry then checks overlap against a fresh snapshot. This counter
        # changes no policy choice, financial value or modification audit date.
        workshop_rates = self.filtered(lambda rule: not rule._requires_commission_policy())
        for company in workshop_rates.company_id.sorted('id'):
            lock_workshop_company(self, company)
        for company in (self - workshop_rates).company_id.sorted('id'):
            policy = self.env['nx.commission.company.policy']._for_company(company)
            self.env.cr.execute(
                'UPDATE nx_commission_company_policy SET rate_lock_version = rate_lock_version + 1 WHERE id = %s',
                (policy.id,))
            policy.invalidate_recordset(['rate_lock_version'])

    def _requires_commission_policy(self):
        return True

    @api.model
    def _apply_rate_defaults(self, company, vals):
        policy = self.env['nx.commission.company.policy']._for_company(company)
        vals.setdefault('currency_id', company.currency_id.id)
        vals.setdefault('basis', policy.default_percentage_basis if vals.get('method') == 'percentage'
                        else policy.default_fixed_basis)

    @api.constrains('date_start', 'date_end', 'value', 'method', 'basis', 'company_id', 'currency_id',
                    'operation', 'worker_id', 'product_id', 'category_id', 'previous_version_id')
    def _check_configuration(self):
        for rule in self:
            if not math.isfinite(rule.value) or rule.value < 0 or (rule.method == 'percentage' and rule.value > 100):
                raise ValidationError(_('Rates must be finite and non-negative; percentages cannot exceed 100.'))
            if rule.date_end and rule.date_end < rule.date_start:
                raise ValidationError(_('The end date must be on or after the start date.'))
            if rule.product_id and rule.category_id:
                raise ValidationError(_('Choose a product or a category, not both.'))
            if rule._requires_commission_policy():
                policy = self.env['nx.commission.company.policy']._for_company(rule.company_id)
                if not policy._allows_currency(rule.currency_id):
                    raise ValidationError(_('This active currency is not permitted by the company commission policy.'))
                if not getattr(policy, rule._operation_policy_flag()):
                    raise ValidationError(_('This operation is disabled by the company policy.'))
            if rule.worker_id and (rule.worker_id.company_id != rule.company_id or not getattr(rule.worker_id, rule._operation_worker_flag())):
                raise ValidationError(_('The worker must belong to this company and have the operation role.'))
            if rule.previous_version_id:
                previous = rule.previous_version_id
                if previous.state != 'approved' or rule.version != previous.version + 1 or any(rule[f] != previous[f] for f in rule._scope_fields()):
                    raise ValidationError(_('A revision must retain its approved predecessor scope and follow its version.'))
                if rule.date_start <= previous.date_start:
                    raise ValidationError(_('A revision must start after its predecessor.'))

    @api.model_create_multi
    def create(self, vals_list):
        require_manager(self)
        internal = self.env.context.get('_nx_rate_internal') is _INTERNAL
        # ORM defaults are applied after this override. Context/default_get must
        # never supply authority or history metadata behind the values guard.
        metadata = {'state': 'draft', 'version': 1, 'previous_version_id': False,
                    'approved_by_id': False, 'approved_at': False}
        if any('default_' + key in self.env.context and self.env.context['default_' + key] != value
               for key, value in metadata.items()):
            raise AccessError(_('Approval and revision metadata cannot be supplied through context defaults.'))
        prepared = []
        for incoming in vals_list:
            vals = dict(incoming)
            if 'value' in vals and not math.isfinite(vals['value']):
                raise ValidationError(_('Rates must be finite.'))
            company = self.env['res.company'].browse(vals.get('company_id') or self.env.company.id)
            check_company_access(self, company)
            self._apply_rate_defaults(company, vals)
            if vals.get('state', 'draft') != 'draft' or vals.get('approved_by_id') or vals.get('approved_at'):
                raise AccessError(_('Use Approve to publish a rate.'))
            if not internal and (vals.get('previous_version_id') or vals.get('version', 1) != 1):
                raise AccessError(_('Use New Version to create a rate revision.'))
            # Explicit values also take precedence over ir.default/default_get.
            vals.update(state='draft', approved_by_id=False, approved_at=False)
            vals.setdefault('version', 1)
            vals.setdefault('previous_version_id', False)
            prepared.append(vals)
        return super().create(prepared)

    def write(self, vals):
        require_manager(self)
        if 'value' in vals and not math.isfinite(vals['value']):
            raise ValidationError(_('Rates must be finite.'))
        self.check_access('write')
        check_company_access(self)
        self._lock_companies()
        self.invalidate_recordset(['state'])
        internal = self.env.context.get('_nx_rate_internal') is _INTERNAL
        if any(rule.state == 'approved' for rule in self):
            raise UserError(_('Approved rates are immutable. Create a new version.'))
        protected = {'state', 'version', 'previous_version_id', 'approved_by_id', 'approved_at'}
        if not internal and protected.intersection(vals):
            raise AccessError(_('Approval and version metadata cannot be set directly.'))
        if 'company_id' in vals and any(r.company_id.id != vals['company_id'] for r in self):
            raise UserError(_('Create a separate rule for the other company.'))
        return super().write(vals)

    def unlink(self):
        require_manager(self)
        self.check_access('unlink')
        self._lock_companies()
        self.invalidate_recordset(['state'])
        if any(rule.state == 'approved' for rule in self):
            raise UserError(_('Approved rate history cannot be deleted.'))
        return super().unlink()

    def action_approve(self):
        require_manager(self)
        self.check_access('write')
        check_company_access(self)
        self._lock_companies()
        self.invalidate_recordset(['state', 'next_version_ids'])
        for rule in self:
            if not rule._may_approve():
                raise AccessError(_('Only an owner or an explicitly authorized manager may approve rates.'))
            if rule.state != 'draft':
                raise UserError(_('Only draft rates can be approved.'))
            rule._check_configuration()
            expected = 'unit' if rule.method == 'fixed' else 'net_sale'
            if rule.basis != expected:
                raise ValidationError(_('Choose the explicit calculation basis appropriate to this rate method before approval.'))
            if rule.worker_id and not rule.worker_id.active:
                raise ValidationError(_('An inactive worker cannot receive a new approved rate.'))
            if rule.previous_version_id and rule.date_start < fields.Date.context_today(rule):
                raise ValidationError(_('A revision cannot retrospectively shorten approved rate history.'))
        self.with_context(_nx_rate_internal=_INTERNAL).write({
            'state': 'approved', 'approved_by_id': self.env.user.id, 'approved_at': fields.Datetime.now()})
        self.invalidate_recordset(['effective_date_end'])
        for rule in self:
            others = self.search(rule._scope_domain() + [('state', '=', 'approved'), ('id', '!=', rule.id)])
            for other in others:
                if (not rule.effective_date_end or other.date_start <= rule.effective_date_end) and (
                        not other.effective_date_end or rule.date_start <= other.effective_date_end):
                    raise ValidationError(_('Approved rules with the same scope must not overlap. Create a version or use non-overlapping dates.'))
        return True

    def action_new_version(self):
        self.ensure_one()
        require_manager(self)
        self.check_access('write')
        check_company_access(self)
        self._lock_companies()
        if self.state != 'approved' or self.next_version_ids:
            raise UserError(_('Select an approved rate without an existing successor.'))
        today = fields.Date.context_today(self)
        start = max(today, self.date_start + timedelta(days=1))
        vals = {'name': self.name, 'company_id': self.company_id.id, 'currency_id': self.currency_id.id,
                'method': self.method, 'value': self.value, 'basis': self.basis, 'date_start': start,
                'previous_version_id': self.id, 'version': self.version + 1}
        for field in self._scope_fields():
            vals[field] = self[field].id if self._fields[field].type == 'many2one' else self[field]
        revision = self.with_context(_nx_rate_internal=_INTERNAL).create(vals)
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': revision.id, 'view_mode': 'form', 'target': 'current'}

    def copy(self, default=None):
        self.ensure_one()
        defaults = dict(default or {})
        defaults.update(state='draft', version=1, previous_version_id=False, approved_by_id=False, approved_at=False)
        return super().copy(defaults)

    @api.model
    def _specificity(self, rule, product, worker):
        """Bridge hook: extend matching/ranking when garment applicability is added."""
        if rule.worker_id and rule.worker_id != worker:
            return None
        if rule.product_id:
            return (bool(rule.worker_id), 2, 0) if rule.product_id == product else None
        if rule.category_id:
            category, distance = product.categ_id if product else self.env['product.category'], 0
            while category:
                if category == rule.category_id:
                    return (bool(rule.worker_id), 1, -distance)
                category, distance = category.parent_id, distance + 1
            return None
        return (bool(rule.worker_id), 0, 0)

    @api.model
    def resolve_rate(self, company_id, operation, product_id=False, worker_id=False, date=False):
        """Return a rule snapshot or explicit missing status; never create earnings."""
        return self._resolve_rate(company_id, operation, product_id, worker_id, date)

    def _resolve_rate(self, company_id, operation, product_id=False, worker_id=False, date=False,
                      use_commission_policy=True, approved_by_time=False):
        require_manager(self)
        company = self.env['res.company'].browse(company_id).exists()
        if not company:
            raise ValidationError(_('Select a valid company.'))
        check_company_access(self, company)
        policy = self.env['nx.commission.company.policy']._for_company(company) if use_commission_policy else False
        if operation not in dict(self._fields['operation'].selection):
            raise ValidationError(_('Select a valid operation.'))
        product = self.env['product.product'].browse(product_id).exists()
        worker = self.env['nx.commission.worker'].browse(worker_id).exists()
        if product:
            product.check_access('read')
            if product.company_id and product.company_id != company:
                raise ValidationError(_('The product belongs to another company.'))
        if worker_id and not worker:
            raise ValidationError(_('Select an existing worker.'))
        if product_id and not product:
            raise ValidationError(_('Select an existing product.'))
        if worker:
            worker.check_access('read')
            role = {'pos_sale': 'is_salesperson', 'cutting': 'is_cutter', 'stitching': 'is_tailor'}[operation]
            if worker.company_id != company or not worker.active or not getattr(worker, role):
                raise ValidationError(_('Select an active worker from this company with the operation role.'))
        if policy and not getattr(policy, {'pos_sale': 'enable_salesperson', 'cutting': 'enable_cutter', 'stitching': 'enable_tailor'}[operation]):
            raise ValidationError(_('This operation is disabled.'))
        on_date = fields.Date.to_date(date) if date else fields.Date.context_today(self)
        candidates = self.search([('company_id', '=', company.id), ('operation', '=', operation),
                                  ('state', '=', 'approved'), ('date_start', '<=', on_date)])
        if approved_by_time:
            candidates = candidates.filtered(lambda rule: rule.approved_at and rule.approved_at <= approved_by_time)
        matches = []
        for rule in candidates:
            end = rule.effective_date_end
            if approved_by_time and rule.next_version_ids.filtered(
                lambda successor: successor.state == 'approved'
                and (not successor.approved_at or successor.approved_at > approved_by_time)
            ):
                # A successor published after checkout cannot shorten the
                # predecessor's validity at the time of that checkout.
                end = rule.date_end
            if end and end < on_date:
                continue
            rank = self._specificity(rule, product, worker)
            if rank is not None:
                if operation == 'pos_sale':
                    worker_specific, product_scope, category_distance = rank
                    rank = (product_scope, worker_specific, category_distance)
                matches.append((rank, rule))
        if not matches:
            return {'status': 'missing', 'rule_id': False, 'reason': 'Missing-rate review required'}
        matches.sort(key=lambda item: item[0], reverse=True)
        if len(matches) > 1 and matches[0][0] == matches[1][0]:
            raise ValidationError(_('Ambiguous approved rates require manager review.'))
        rule = matches[0][1]
        if (policy and not policy._allows_currency(rule.currency_id)) or (not policy and not rule.currency_id.active):
            raise ValidationError(_('The selected rate currency requires policy review.'))
        return {'status': 'found', 'rule_id': rule.id, 'version': rule.version, 'method': rule.method,
                'value': rule.value, 'basis': rule.basis, 'currency_id': rule.currency_id.id,
                'date_start': str(rule.date_start), 'date_end': str(rule.effective_date_end) if rule.effective_date_end else False}
