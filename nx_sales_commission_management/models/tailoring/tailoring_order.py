from collections import defaultdict

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import format_amount
from .common import GROUP, require_integration


class CommissionOrder(models.Model):
    _inherit = 'tailoring.order'

    # Technical cycle metadata is not confidential monetary data. Keeping this
    # readable lets the existing generic deletion snapshot retain it safely.
    nx_work_cycle = fields.Integer(default=1, readonly=True, copy=False)
    nx_assignment_ids = fields.One2many('nx.tailoring.work.assignment', 'order_id', string='Worker Assignments', groups=GROUP, copy=False)
    nx_labor_currency_id = fields.Many2one('res.currency', compute='_compute_nx_totals', groups=GROUP)
    nx_total_labor_cost = fields.Monetary(compute='_compute_nx_totals', currency_field='nx_labor_currency_id', groups=GROUP)
    nx_estimated_shop_margin = fields.Monetary(compute='_compute_nx_totals', currency_field='nx_labor_currency_id', groups=GROUP)
    nx_cost_ready = fields.Boolean(compute='_compute_nx_totals', groups=GROUP)
    nx_cost_message = fields.Char(compute='_compute_nx_totals', groups=GROUP)

    @api.depends('order_line_ids.nx_cost_status', 'order_line_ids.nx_total_labor_cost',
                 'order_line_ids.price_subtotal', 'currency_id', 'state', 'nx_work_cycle',
                 'nx_assignment_ids.state', 'nx_assignment_ids.line_id')
    def _compute_nx_totals(self):
        pkr = self.env.ref('base.PKR')
        for order in self:
            lines = order.order_line_ids
            orphan = order.nx_assignment_ids.filtered(lambda a: not a.line_id and a.state == 'authorized')
            ready = bool(lines) and not orphan and all(line.nx_cost_status == 'ready' for line in lines)
            comparable = order.currency_id == pkr
            order.nx_labor_currency_id = pkr
            order.nx_total_labor_cost = sum(lines.mapped('nx_total_labor_cost')) if ready else 0
            order.nx_estimated_shop_margin = sum(lines.mapped('price_subtotal')) - order.nx_total_labor_cost if ready and comparable else 0
            order.nx_cost_ready = ready and comparable
            order.nx_cost_message = (_('Authorized estimates are complete. Margin is before unallocated materials and overheads.') if ready and comparable
                else _('PKR labor cannot be subtracted from a different selling currency; no margin conversion is assumed.') if ready
                else _('Estimates are incomplete or require review. Missing rates are not zero costs.'))

    def action_prepare_commission_assignments(self):
        require_integration(self)
        Assignment = self.env['nx.tailoring.work.assignment']
        Link = self.env['nx.tailoring.worker.link']
        with self.env.cr.savepoint():
            for order in self:
                if order.state not in ('pending', 'stitching') or not order.order_line_ids:
                    raise UserError(_('Save an open order with garment lines before preparing estimates.'))
                # A no-op row update makes concurrent Prepare calls retry with a fresh snapshot.
                self.env.cr.execute('UPDATE tailoring_order SET nx_work_cycle = nx_work_cycle WHERE id = %s', (order.id,))
                order.invalidate_recordset(['nx_work_cycle'])
                for line in order.order_line_ids:
                    for operation in ('cutting', 'stitching'):
                        existing = Assignment.search([('line_id', '=', line.id), ('operation', '=', operation),
                            ('work_cycle', '=', order.nx_work_cycle), ('state', '!=', 'cancelled')], limit=1)
                        if existing and (existing.state != 'draft' or existing.worker_link_id):
                            continue
                        legacy = line._nx_workshop_profiles(operation)
                        mapping = Link.browse()
                        if len(legacy) == 1:
                            mapping = Link.search([('company_id', '=', order.company_id.id),
                                ('cutter_id' if operation == 'cutting' else 'tailor_id', '=', legacy.id)], limit=1)
                        if not existing:
                            Assignment.create({'line_id': line.id, 'operation': operation, 'worker_link_id': mapping.id or False})
                        elif mapping:
                            existing.worker_link_id = mapping
        return True

    def action_open_commission_assignments(self):
        self.ensure_one()
        self.action_prepare_commission_assignments()
        action = self.env['ir.actions.actions']._for_xml_id('nx_sales_commission_management.action_assignments')
        return dict(action, domain=[('order_id', '=', self.id), ('work_cycle', '=', self.nx_work_cycle)])

    @api.model_create_multi
    def create(self, vals_list):
        if any('nx_work_cycle' in vals and vals['nx_work_cycle'] != 1 for vals in vals_list):
            raise AccessError(_('Work cycles are managed by the audited order reset.'))
        return super().create(vals_list)

    def write(self, vals):
        if 'nx_work_cycle' in vals:
            raise AccessError(_('Work cycles are managed by the audited order reset.'))
        if 'company_id' in vals:
            for order in self:
                if vals['company_id'] != order.company_id.id:
                    self.env.cr.execute('SELECT 1 FROM nx_tailoring_work_assignment WHERE order_id = %s LIMIT 1', (order.id,))
                    if self.env.cr.fetchone():
                        raise UserError(_('An order with labor estimate history cannot move to another company.'))
        return super().write(vals)

    def _reset_to_pending(self, reason, previous_state):
        # The original private method performs every permission, production,
        # accounting and history check before this technical cycle can advance.
        with self.env.cr.savepoint():
            result = super()._reset_to_pending(reason, previous_state)
            self.env.cr.execute('UPDATE tailoring_order SET nx_work_cycle = COALESCE(nx_work_cycle, 1) + 1 WHERE id = %s', (self.id,))
            self.invalidate_recordset(['nx_work_cycle'])
            self.modified(['nx_work_cycle'])
            return result


class CommissionGarmentLine(models.Model):
    _inherit = 'tailoring.order.line'

    nx_assignment_ids = fields.One2many('nx.tailoring.work.assignment', 'line_id', string='Worker Assignments', groups=GROUP, copy=False)
    nx_labor_currency_id = fields.Many2one('res.currency', compute='_compute_nx_cost', groups=GROUP)
    nx_cutter_id = fields.Many2one('nx.commission.worker', compute='_compute_nx_cost', groups=GROUP, string='Cutter')
    nx_tailor_id = fields.Many2one('nx.commission.worker', compute='_compute_nx_cost', groups=GROUP, string='Tailor')
    nx_cutting_rate = fields.Float(compute='_compute_nx_cost', digits=(16, 4), groups=GROUP, string='Cutting Rate (PKR)')
    nx_stitching_rate = fields.Float(compute='_compute_nx_cost', digits=(16, 4), groups=GROUP, string='Stitching Rate (PKR)')
    nx_cutting_cost = fields.Monetary(compute='_compute_nx_cost', currency_field='nx_labor_currency_id', groups=GROUP, string='Cutting Cost')
    nx_stitching_cost = fields.Monetary(compute='_compute_nx_cost', currency_field='nx_labor_currency_id', groups=GROUP, string='Stitching Cost')
    nx_total_labor_cost = fields.Monetary(compute='_compute_nx_cost', currency_field='nx_labor_currency_id', groups=GROUP, string='Total Labor Cost')
    nx_estimated_shop_margin = fields.Monetary(compute='_compute_nx_cost', currency_field='nx_labor_currency_id', groups=GROUP, string='Estimated Shop Margin')
    nx_margin_available = fields.Boolean(compute='_compute_nx_cost', groups=GROUP)
    nx_cost_status = fields.Selection([('missing', 'Not authorized'), ('review', 'Review required'), ('ready', 'Authorized estimate')], compute='_compute_nx_cost', groups=GROUP, string='Estimate Status')

    nx_workshop_labor_estimate = fields.Char(
        string='Cutter + Tailor Cost', compute='_compute_nx_workshop_labor_estimate', groups=GROUP)
    nx_workshop_labor_detail = fields.Char(
        string='Worker Cost Breakdown', compute='_compute_nx_workshop_labor_estimate', groups=GROUP)

    def _nx_workshop_profiles(self, operation):
        self.ensure_one()
        fabrics = self.fabric_line_ids._applicable_summary_components()
        return fabrics.cutter_id if operation == 'cutting' else self.tailor_id | fabrics.tailor_id

    def _nx_preview_worker_cost(self, operation, assignment, currency):
        self.ensure_one()
        if assignment and assignment.state == 'authorized':
            problem = assignment._review_reason()
            if not problem and assignment.currency_id == currency:
                return assignment.estimated_total, ''
            return None, problem or _('Authorized rate currency requires review.')
        profiles = self._nx_workshop_profiles(operation)
        if not profiles:
            return None, (_('Assign a Cutter in Fabric & Cutting Details.') if operation == 'cutting'
                          else _('Assign a Tailor to the garment.'))
        if len(profiles) != 1:
            return None, _('Conflicting worker assignments require review.')
        if not profiles.active:
            return None, _('The assigned workshop profile is inactive.')
        link = self.env['nx.tailoring.worker.link'].search([
            ('company_id', '=', self.order_id.company_id.id),
            ('cutter_id' if operation == 'cutting' else 'tailor_id', '=', profiles.id),
        ], limit=1)
        if not link:
            return None, _('Link the workshop profile to a central worker.')
        if assignment and assignment.rate_mode == 'custom':
            return None, _('Custom job rate awaits authorization.')
        try:
            quote = self.env['nx.commission.rate.rule']._resolve_assignment_garment_rate(
                self.order_id.company_id, operation, link, self.garment_type_id)
        except UserError as exc:
            return None, exc.args[0]
        if quote['status'] != 'found':
            return None, _('No applicable approved rate.')
        if (quote['method'], quote['basis'], quote['currency_id']) != ('fixed', 'unit', currency.id):
            return None, _('An approved fixed per-unit labor rate is required.')
        return currency.round(self.quantity * quote['value']), ''

    @api.depends_context('uid', 'company', 'allowed_company_ids')
    @api.depends('quantity', 'garment_type_id', 'price_subtotal', 'currency_id', 'order_id.company_id',
                 'order_id.state', 'order_id.nx_work_cycle', 'tailor_id', 'tailor_id.active',
                 'fabric_line_ids.cutter_id', 'fabric_line_ids.cutter_id.active',
                 'fabric_line_ids.tailor_id', 'fabric_line_ids.tailor_id.active',
                 'nx_assignment_ids.state', 'nx_assignment_ids.rate_mode', 'nx_assignment_ids.unit_rate',
                 'nx_assignment_ids.quantity', 'nx_assignment_ids.worker_link_id')
    def _compute_nx_workshop_labor_estimate(self):
        currency = self.env.ref('base.PKR')
        Earning = self.env['nx.commission.earning']
        posted = defaultdict(list)
        saved = self._origin
        if saved and Earning.has_access('read'):
            for entry in Earning.search([
                ('company_id', 'in', self.env.companies.ids), ('source_module', '=', 'nx_tailoring_commission'),
                ('source_line_key', 'in', [str(line_id) for line_id in saved.ids]),
                ('state', '=', 'posted'), ('kind', '=', 'work'),
            ]):
                posted[entry.company_id.id, entry.source_order_key, entry.source_line_key,
                       entry.work_cycle, entry.operation].append(entry)
        for line in self:
            line.nx_workshop_labor_estimate = _('Incomplete')
            line.nx_workshop_labor_detail = _('Select a garment, company and positive quantity.')
            order = line.order_id
            if order.company_id not in self.env.companies or not line.garment_type_id or line.quantity <= 0:
                continue
            assignments = line.nx_assignment_ids.filtered(
                lambda assignment: assignment.work_cycle == order.nx_work_cycle and assignment.state != 'cancelled')
            amounts = []
            detail = []
            earned = 0
            for operation, label in (('cutting', _('Cutting')), ('stitching', _('Stitching labor'))):
                entries = posted[order.company_id.id, str(order._origin.id), str(line._origin.id),
                                 order.nx_work_cycle, operation]
                if len(entries) == 1 and entries[0].currency_id == currency and entries[0].quantity == line.quantity:
                    value, reason = entries[0].amount, ''
                    earned += 1
                elif entries:
                    value, reason = None, _('Posted work quantity or currency requires review.')
                else:
                    assignment = assignments.filtered(lambda item: item.operation == operation)[:1]
                    if order.state not in ('pending', 'stitching'):
                        value, reason = None, _('No posted earning for this operation.')
                    else:
                        value, reason = line._nx_preview_worker_cost(operation, assignment, currency)
                if value is not None:
                    amounts.append(value)
                detail.append('%s: %s' % (label, reason if value is None else format_amount(self.env, value, currency)))
            if len(amounts) == 2:
                total = currency.round(sum(amounts))
                status = _('Posted work') if earned == 2 else _('Estimated')
                line.nx_workshop_labor_estimate = '%s · %s' % (format_amount(self.env, total, currency), status)
                if line.currency_id == currency:
                    contribution = format_amount(self.env, currency.round(line.price_subtotal - total), currency)
                    detail.append(_('Quoted contribution before other costs: %s', contribution))
                else:
                    detail.append(_('Contribution unavailable: selling and labor currencies differ.'))
            else:
                line.nx_workshop_labor_estimate = '%s · %s' % (_('Incomplete'), ' · '.join(detail))
            line.nx_workshop_labor_detail = ' · '.join(detail)

    @api.depends('quantity', 'garment_type_id', 'price_subtotal', 'currency_id', 'order_id.nx_work_cycle', 'order_id.state',
                 'nx_assignment_ids.state', 'nx_assignment_ids.quantity', 'nx_assignment_ids.unit_rate',
                 'nx_assignment_ids.review_message', 'nx_assignment_ids.worker_id')
    def _compute_nx_cost(self):
        pkr = self.env.ref('base.PKR')
        for line in self:
            current = line.nx_assignment_ids.filtered(lambda a: a.work_cycle == line.order_id.nx_work_cycle and a.state != 'cancelled')
            cutting = current.filtered(lambda a: a.operation == 'cutting')[:1]
            stitching = current.filtered(lambda a: a.operation == 'stitching')[:1]
            authorized = current.filtered(lambda a: a.state == 'authorized')
            review = any(a.review_message for a in current)
            ready = len(authorized) == 2 and not review
            line.nx_labor_currency_id = pkr
            line.nx_cutter_id = cutting.worker_id
            line.nx_tailor_id = stitching.worker_id
            line.nx_cutting_rate = cutting.unit_rate if cutting.state == 'authorized' else 0
            line.nx_stitching_rate = stitching.unit_rate if stitching.state == 'authorized' else 0
            line.nx_cutting_cost = cutting.estimated_total if cutting.state == 'authorized' else 0
            line.nx_stitching_cost = stitching.estimated_total if stitching.state == 'authorized' else 0
            line.nx_total_labor_cost = line.nx_cutting_cost + line.nx_stitching_cost
            line.nx_margin_available = ready and line.currency_id == pkr
            line.nx_estimated_shop_margin = line.price_subtotal - line.nx_total_labor_cost if line.nx_margin_available else 0
            line.nx_cost_status = 'review' if review else 'ready' if ready else 'missing'

    def write(self, vals):
        if 'order_id' in vals:
            for line in self:
                if vals['order_id'] != line.order_id.id:
                    self.env.cr.execute('SELECT 1 FROM nx_tailoring_work_assignment WHERE line_id = %s LIMIT 1', (line.id,))
                    if self.env.cr.fetchone():
                        raise UserError(_('A garment with labor estimate history cannot move to another order.'))
        return super().write(vals)
