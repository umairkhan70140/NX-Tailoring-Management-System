from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError

from ..common import check_company_access
from .common import GROUP, INTERNAL, require_integration


class GarmentCommissionRate(models.Model):
    _inherit = 'nx.commission.rate.rule'

    garment_type_id = fields.Many2one('tailoring.garment.type', string='Tailoring Garment',
                                      ondelete='restrict', index=True, tracking=True)
    workshop_cutter_id = fields.Many2one('tailoring.cutter', string='Workshop Cutter', ondelete='restrict', index=True)
    workshop_tailor_id = fields.Many2one('tailoring.tailor', string='Workshop Tailor', ondelete='restrict', index=True)
    workshop_garment_category = fields.Selection(
        [('gents', 'Gents'), ('ladies', 'Ladies'), ('both', 'Both')],
        string='Garment Category', default='both',
    )
    workshop_rate_active = fields.Boolean(string='Active', compute='_compute_workshop_rate_active')

    _workshop_cutter_draft_unique = models.UniqueIndex(
        "(company_id, workshop_cutter_id, garment_type_id) WHERE workshop_cutter_id IS NOT NULL AND state = 'draft'",
        'Edit the existing draft rate for this cutter and garment.',
    )
    _workshop_tailor_draft_unique = models.UniqueIndex(
        "(company_id, workshop_tailor_id, garment_type_id) WHERE workshop_tailor_id IS NOT NULL AND state = 'draft'",
        'Edit the existing draft rate for this tailor and garment.',
    )

    @api.depends('state', 'date_start', 'effective_date_end')
    @api.depends_context('tz')
    def _compute_workshop_rate_active(self):
        today = fields.Date.context_today(self)
        for rule in self:
            rule.workshop_rate_active = bool(
                rule.state == 'approved' and rule.date_start and rule.date_start <= today
                and (not rule.effective_date_end or rule.effective_date_end >= today)
            )

    @api.onchange('workshop_garment_category')
    def _onchange_workshop_garment_category(self):
        if (self.garment_type_id and self.workshop_garment_category in ('gents', 'ladies')
                and self.garment_type_id.gender not in (self.workshop_garment_category, 'both')):
            self.garment_type_id = False

    @api.constrains('workshop_garment_category', 'garment_type_id')
    def _check_workshop_garment_category(self):
        for rule in self.filtered('garment_type_id'):
            if (rule.workshop_garment_category in ('gents', 'ladies')
                    and rule.garment_type_id.gender not in (rule.workshop_garment_category, 'both')):
                raise ValidationError(_('Select a garment type that matches the garment category.'))

    def _check_inline_workshop_rate(self, operation='write'):
        self.ensure_one()
        require_integration(self, operation)
        if (self.company_id != self.env.company or not self.garment_type_id
                or not (self.worker_id or self.workshop_cutter_id or self.workshop_tailor_id)):
            raise AccessError(_('Select a workshop garment rate in the current company.'))
        self._require_garment_rate_editor(self.company_id)

    def action_nx_approve_workshop_garment_rate(self):
        self._check_inline_workshop_rate()
        self.action_approve()
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def action_nx_revise_workshop_garment_rate(self):
        self._check_inline_workshop_rate()
        self.action_new_version()
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def action_nx_delete_workshop_garment_rate(self):
        self._check_inline_workshop_rate('unlink')
        self.unlink()
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    @api.model
    def _may_manage_garment_rates(self, company):
        check_company_access(self, company)
        if self.env.su or self.env.user.has_group(GROUP):
            return True
        if not self.env.user.has_group('nx_sales_commission_management.group_manager'):
            return False
        policy = self.env['nx.commission.company.policy'].search([('company_id', '=', company.id)], limit=1)
        return bool(policy.manager_can_approve)

    @api.model
    def _require_garment_rate_editor(self, company):
        if not self._may_manage_garment_rates(company):
            raise AccessError(_('Only an Owner or an authorized Manager may change garment rates.'))

    @api.model_create_multi
    def create(self, vals_list):
        defaults = self.default_get(['company_id', 'garment_type_id'])
        for vals in vals_list:
            if vals.get('garment_type_id', defaults.get('garment_type_id')):
                company = self.env['res.company'].browse(vals.get('company_id') or defaults.get('company_id'))
                self._require_garment_rate_editor(company)
        return super().create(vals_list)

    def write(self, vals):
        for company in self.filtered(lambda rule: rule.garment_type_id or vals.get('garment_type_id')).company_id:
            self._require_garment_rate_editor(company)
        return super().write(vals)

    def unlink(self):
        for company in self.filtered('garment_type_id').company_id:
            self._require_garment_rate_editor(company)
        return super().unlink()

    @api.onchange('company_id', 'method')
    def _onchange_rate_defaults(self):
        super()._onchange_rate_defaults()
        if self.env.context.get('nx_workshop_garment_rates') and self.state == 'draft' and not self._origin.id:
            self.currency_id = self.env.ref('base.PKR')
            self.basis = 'unit'

    @api.model
    def _scope_fields(self):
        return super()._scope_fields() + ('garment_type_id', 'workshop_cutter_id', 'workshop_tailor_id')

    @api.constrains('workshop_cutter_id', 'workshop_tailor_id', 'garment_type_id', 'operation', 'worker_id', 'value')
    def _check_workshop_profile_scope(self):
        for rule in self:
            cutter, tailor = rule.workshop_cutter_id, rule.workshop_tailor_id
            if not (cutter or tailor):
                continue
            if (not rule.garment_type_id or rule.worker_id or (cutter and tailor)
                    or rule.operation != ('cutting' if cutter else 'stitching')):
                raise ValidationError(_('A profile rate must apply to one workshop profile, its operation and a garment type.'))
            if rule.value < 0:
                raise ValidationError(_('Workshop prices must be non-negative.'))
            (cutter or tailor).check_access('read')

    def _requires_commission_policy(self):
        return not self.garment_type_id

    @api.model
    def _apply_rate_defaults(self, company, vals):
        garment_id = vals['garment_type_id'] if 'garment_type_id' in vals else self.default_get(['garment_type_id']).get('garment_type_id')
        if garment_id:
            vals.setdefault('currency_id', self.env.ref('base.PKR').id)
            vals.setdefault('basis', 'unit')
        else:
            super()._apply_rate_defaults(company, vals)

    @api.constrains('date_start', 'date_end', 'method', 'basis', 'company_id', 'currency_id',
                    'operation', 'worker_id', 'product_id', 'category_id', 'previous_version_id', 'garment_type_id')
    def _check_configuration(self):
        super()._check_configuration()
        for rule in self.filtered('garment_type_id'):
            if (rule.operation not in ('cutting', 'stitching') or rule.method != 'fixed'
                    or rule.basis != 'unit' or not rule.currency_id.active or rule.currency_id != self.env.ref('base.PKR')
                    or rule.product_id or rule.category_id):
                raise ValidationError(_('Garment rates must be fixed per-unit cutting or stitching rates in active PKR.'))
            rule.garment_type_id.check_access('read')

    @api.model
    def _specificity(self, rule, product, worker):
        garment_id = self.env.context.get('_nx_cost_garment_id') or False
        # Generic core lookups must never consume garment-scoped rules; tailoring
        # estimates require an exact garment instead of silently using a global rate.
        if rule.garment_type_id.id != garment_id:
            return None
        if rule.workshop_cutter_id or rule.workshop_tailor_id:
            scope = self.env.context.get('_nx_assignment_profile_rate')
            if isinstance(scope, tuple) and len(scope) == 3 and scope[0] is INTERNAL and rule[scope[1]].id == scope[2]:
                return (2, 0, 0)
            return None
        return super()._specificity(rule, product, worker)

    @api.model
    def resolve_rate(self, company_id, operation, product_id=False, worker_id=False, date=False, garment_type_id=False):
        garment = self.env['tailoring.garment.type'].browse(garment_type_id).exists()
        if garment_type_id:
            if not garment or operation not in ('cutting', 'stitching'):
                raise ValidationError(_('Select an existing garment and cutting/stitching operation.'))
            garment.check_access('read')
        return super(GarmentCommissionRate, self.with_context(_nx_cost_garment_id=garment.id or False)).resolve_rate(
            company_id, operation, product_id=product_id, worker_id=worker_id, date=date)

    def _resolve_workshop_rate(self, company_id, operation, worker_id, garment):
        require_integration(self, 'read')
        garment.check_access('read')
        return self.with_context(_nx_cost_garment_id=garment.id)._resolve_rate(
            company_id, operation, worker_id=worker_id, use_commission_policy=False)

    def _resolve_assignment_garment_rate(self, company, operation, link, garment):
        require_integration(self, 'read')
        if not link.active or link.company_id != company:
            raise ValidationError(_('Select an active worker mapping for this company.'))
        profile = link.cutter_id if operation == 'cutting' else link.tailor_id
        if not profile.active:
            raise ValidationError(_('Select an active workshop profile.'))
        garment.check_access('read')
        return self.with_context(
            _nx_assignment_profile_rate=(INTERNAL, profile._nx_rate_scope_field, profile.id),
            _nx_cost_garment_id=garment.id,
        )._resolve_rate(company.id, operation, worker_id=link.worker_id.id,
                        approved_by_time=fields.Datetime.now())
