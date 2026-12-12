from odoo import _, api, fields, models
from odoo.exceptions import ValidationError, UserError
from .common import check_company_access, lock_workshop_company, require_owner


class CommissionPolicy(models.Model):
    _name = 'nx.commission.company.policy'
    _description = 'Commission Company Policy'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'company_id'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company,
                                 ondelete='restrict', index=True, tracking=True)
    currency_id = fields.Many2one(related='company_id.currency_id', readonly=True)
    require_rate_approval = fields.Boolean(default=True, readonly=True,
        help='Approval is mandatory in the foundation release. Draft rules are never used for resolution.')
    require_approved_commission_before_pos_payment = fields.Boolean(
        string='Require Approved Commission Before POS Payment', default=False, tracking=True,
        help='Block checkout on commission-enabled registers if an eligible product has no applicable approved rate.',
    )
    profit_fabric_category_ids = fields.Many2many(
        'product.category', string='Fabric Product Categories', tracking=True,
        help='POS products in these categories and their descendants are classified as fabric.',
    )
    profit_account_mapping_ids = fields.One2many('nx.profit.account.mapping', 'policy_id', string='P&L Account Mapping')
    profit_reconciled_from = fields.Date(string='P&L Reconciled From', tracking=True)
    profit_reconciled_through = fields.Date(
        string='P&L Reconciled Through', tracking=True,
        help='Confirm only after POS, tailoring, inventory, payroll and operating expenses for the entire range '
             'are reconciled in the posted company accounts. The report does not post or reconcile entries.',
    )

    @api.constrains('profit_reconciled_from', 'profit_reconciled_through')
    def _check_profit_reconciliation_range(self):
        for policy in self:
            start, end = policy.profit_reconciled_from, policy.profit_reconciled_through
            if bool(start) != bool(end) or start and start > end:
                raise ValidationError(_('Enter both dates of a valid P&L reconciliation range.'))

    manager_can_approve = fields.Boolean(default=False, tracking=True)
    enable_salesperson = fields.Boolean(default=True, tracking=True)
    enable_cutter = fields.Boolean(default=True, tracking=True)
    enable_tailor = fields.Boolean(default=True, tracking=True)
    currency_mode = fields.Selection([('company', 'Company currency only'), ('allowed', 'Explicit allowed currencies')],
                                    default='company', required=True, tracking=True)
    allowed_currency_ids = fields.Many2many('res.currency', string='Additional Allowed Currencies',
                                           domain=[('active', '=', True)], tracking=True)
    default_fixed_basis = fields.Selection([('undecided', 'Not decided'), ('unit', 'Per unit')],
                                          default='undecided', required=True, tracking=True)
    default_percentage_basis = fields.Selection([('undecided', 'Not decided'), ('net_sale', 'Discounted tax-exclusive sale')],
                                               default='undecided', required=True, tracking=True)
    earning_policy = fields.Selection([('undecided', 'Completion rules are supplied by installed source integrations')],
                                     string='Automatic Earning Rules',
                                     default='undecided', required=True, readonly=True)
    settlement_policy = fields.Selection([('undecided', 'Not decided — integration not installed')],
                                        default='undecided', required=True, readonly=True)
    worker_count = fields.Integer(compute='_compute_counts')
    draft_rate_count = fields.Integer(compute='_compute_counts')
    approved_rate_count = fields.Integer(compute='_compute_counts')
    notes = fields.Text()
    rate_lock_version = fields.Integer(default=0, readonly=True, copy=False,
        help='Internal transaction serialization counter; not a financial amount.')

    _company_unique = models.Constraint('UNIQUE(company_id)', 'A company can have only one commission policy.')

    def _compute_counts(self):
        for policy in self:
            domain = [('company_id', '=', policy.company_id.id)]
            policy.worker_count = self.env['nx.commission.worker'].search_count(domain)
            policy.draft_rate_count = self.env['nx.commission.rate.rule'].search_count(domain + [('state', '=', 'draft')])
            policy.approved_rate_count = self.env['nx.commission.rate.rule'].search_count(domain + [('state', '=', 'approved')])

    def _allows_currency(self, currency):
        self.ensure_one()
        return bool(currency.active and (currency == self.currency_id or (
            self.currency_mode == 'allowed' and currency in self.allowed_currency_ids)))

    @api.model
    def _for_company(self, company):
        check_company_access(self, company)
        policy = self.search([('company_id', '=', company.id)], limit=1)
        if not policy:
            raise UserError(_('Ask a Commission Owner to save a Salesman profile or enable NX Salesperson Commission on a POS register to finish company setup.'))
        return policy

    def _ensure_sales_commission_policy(self, company):
        require_owner(self)
        check_company_access(self, company)
        domain = [('company_id', '=', company.id)]
        policy = self.search(domain, limit=1)
        if not policy:
            lock_workshop_company(self, company)
            policy = self.search(domain, limit=1) or self.create({'company_id': company.id})
        return policy

    @api.constrains('currency_mode', 'allowed_currency_ids', 'enable_salesperson', 'enable_cutter', 'enable_tailor')
    def _check_configuration(self):
        for policy in self:
            if any(not currency.active for currency in policy.allowed_currency_ids):
                raise ValidationError(_('Allowed currencies must be active.'))
            workers = self.env['nx.commission.worker'].search([('company_id', '=', policy.company_id.id)])
            for worker in workers:
                worker._validate_roles(policy)
            rates = self.env['nx.commission.rate.rule'].search([('company_id', '=', policy.company_id.id), ('state', '=', 'approved')])
            for rate in rates:
                if not policy._allows_currency(rate.currency_id):
                    raise ValidationError(_('This currency policy would invalidate an approved rate. Preserve its allowed currency.'))
                if not getattr(policy, rate._operation_policy_flag()):
                    raise ValidationError(_('An approved rate still uses this operation; the operation cannot be disabled.'))

    @api.model_create_multi
    def create(self, vals_list):
        require_owner(self)
        for vals in vals_list:
            if vals.get('rate_lock_version', 0) != 0:
                raise ValidationError(_('The rate serialization counter is managed internally.'))
            check_company_access(self, self.env['res.company'].browse(vals.get('company_id') or self.env.company.id))
            if vals.get('require_rate_approval', True) is not True:
                raise ValidationError(_('Rate approval cannot be disabled.'))
        return super().create(vals_list)

    def write(self, vals):
        require_owner(self)
        if 'rate_lock_version' in vals:
            raise ValidationError(_('The rate serialization counter is managed internally.'))
        self.check_access('write')
        check_company_access(self)
        if 'company_id' in vals and any(p.company_id.id != vals['company_id'] for p in self):
            raise UserError(_('Create another company policy instead of moving this one.'))
        if vals.get('require_rate_approval', True) is not True:
            raise ValidationError(_('Rate approval cannot be disabled.'))
        return super().write(vals)

    def unlink(self):
        require_owner(self)
        if any(self.env['nx.commission.worker'].with_context(active_test=False).search_count([('company_id', '=', p.company_id.id)])
               or self.env['nx.commission.rate.rule'].search_count([('company_id', '=', p.company_id.id)]) for p in self):
            raise UserError(_('Policies with workers or rates must be retained.'))
        return super().unlink()


PROFIT_CATEGORIES = [
    ('fabric_revenue', 'Fabric Sales Revenue'), ('retail_revenue', 'Other POS Product Revenue'),
    ('stitching_revenue', 'Stitching Revenue'), ('other_income', 'Other Verified Income'),
    ('fabric_cogs', 'Fabric Cost of Goods Sold'), ('retail_cogs', 'Other Retail Product COGS'),
    ('cutter', 'Cutter Cost'), ('tailor', 'Tailor Cost'), ('materials', 'Shop-Supplied Tailoring Materials'),
    ('other_direct', 'Other Direct Costs'), ('salaries', 'Employee Salaries'),
    ('sales_commission', 'Salesperson Commission'), ('rent', 'Rent'), ('electricity', 'Electricity'),
    ('internet', 'Internet'), ('other_operating', 'Other Operating Expenses'),
]
PROFIT_CATEGORY_TYPES = {
    **{key: ('income', 'income_other') for key, _label in PROFIT_CATEGORIES[:4]},
    **{key: ('expense_direct_cost',) for key, _label in PROFIT_CATEGORIES[4:10]},
    **{key: ('expense', 'expense_depreciation') for key, _label in PROFIT_CATEGORIES[10:]},
}


class ProfitAccountMapping(models.Model):
    _name = 'nx.profit.account.mapping'
    _description = 'Company Profit and Loss Account Mapping'
    _check_company_auto = True

    policy_id = fields.Many2one('nx.commission.company.policy', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='policy_id.company_id', store=True, index=True)
    account_id = fields.Many2one('account.account', required=True, ondelete='restrict', check_company=True)
    category = fields.Selection(PROFIT_CATEGORIES, required=True)
    _unique_account = models.Constraint('UNIQUE(policy_id, account_id)', 'Each account belongs to one P&L category per company.')

    @api.constrains('category', 'account_id')
    def _check_profit_category(self):
        for record in self:
            check_company_access(record)
            if record.account_id.account_type not in PROFIT_CATEGORY_TYPES[record.category]:
                raise ValidationError(_('The account type does not match the selected P&L category.'))

    @api.model_create_multi
    def create(self, values):
        require_owner(self)
        policies = self.env['nx.commission.company.policy'].browse([value['policy_id'] for value in values])
        policies.check_access('write')
        check_company_access(policies)
        return super().create(values)

    def write(self, values):
        require_owner(self)
        check_company_access(self)
        if 'policy_id' in values:
            raise ValidationError(_('Keep the mapping in its original company policy.'))
        return super().write(values)

    def unlink(self):
        require_owner(self)
        check_company_access(self)
        return super().unlink()
