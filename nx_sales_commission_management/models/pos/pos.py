import math
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

INTERNAL = object()
POST = object()
PROCESS = object()
PAID = object()


def manager(record):
    return record.env.su or record.env.user.has_group('nx_sales_commission_management.group_owner') or record.env.user.has_group('nx_sales_commission_management.group_override')


def source_access(order):
    order.check_access('write')
    if (order.company_id not in order.env.companies or order.company_id != order.config_id.company_id
            or not order.env.user.has_group('point_of_sale.group_pos_user')):
        raise AccessError(_('An authorized POS user and the register’s active company are required.'))


class Config(models.Model):
    _inherit = 'pos.config'
    nx_commission_enabled = fields.Boolean(string='NX Salesperson Commission')
    nx_commission_identity = fields.Json(compute='_compute_nx_identity')

    @api.model
    def _load_pos_data_fields(self, config):
        # Preserve Odoo's default all-fields behavior when the generic POS
        # loader returns an empty list, and explicitly include our bootstrap
        # fields if another installed addon supplies a restrictive whitelist.
        names = super()._load_pos_data_fields(config) or list(self._fields)
        return list(dict.fromkeys(names + ['nx_commission_enabled', 'nx_commission_identity']))

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_nx_identity(self):
        for config in self:
            config.check_access('read')
            workers = self.env['nx.commission.worker'].sudo().search([
                ('company_id', '=', config.company_id.id), ('active', '=', True), ('is_salesperson', '=', True)]) if config.company_id in self.env.companies else self.env['nx.commission.worker']
            config.nx_commission_identity = {
                'choices': [{
                    'id': worker.id,
                    'reference': worker.reference or '',
                    'name': worker.name,
                    'phone': worker.partner_id.phone or '',
                    'active': worker.active,
                } for worker in workers],
            }

    def nx_preview_salesperson_commission(self, session_id, cart, fiscal_position_id=False, partner_id=False, worker_id=False):
        """Quote a draft cart for the active salespeople on this register."""
        self.ensure_one()
        self.check_access('read')
        session = self.env['pos.session'].browse(session_id).exists()
        session.check_access('read')
        if (not self.env.user.has_group('point_of_sale.group_pos_user') or self.company_id not in self.env.companies
                or not self.nx_commission_enabled or self.module_pos_hr or not session
                or session.config_id != self or session.state != 'opened'):
            raise AccessError(_('An authorized open POS register is required to estimate commission.'))
        policy = self.env['nx.commission.company.policy'].sudo()._for_company(self.company_id)
        order = self._nx_commission_preview_order(session, cart, fiscal_position_id, partner_id)
        if worker_id:
            workers = order._nx_registered_salesperson(worker_id, policy)
        else:
            workers = self.env['nx.commission.worker'].sudo().search([
                ('company_id', '=', self.company_id.id), ('active', '=', True), ('is_salesperson', '=', True),
            ])
        checkout_at = fields.Datetime.now()
        bases = order._nx_payment_commission_bases()
        quotes = {}
        for worker in workers:
            breakdown = {}
            estimates, missing, errors = order._nx_payment_commission_quotes(worker, bases, checkout_at)
            for line, basis, rate, amount in estimates:
                row = breakdown.setdefault((rate['method'], rate['value']), {
                    'method': rate['method'], 'value': rate['value'], 'quantity': 0, 'basis_amount': 0, 'amount': 0,
                })
                row['quantity'] += line.qty
                row['basis_amount'] += basis
                row['amount'] += amount
            quotes[worker.id] = {
                'amount': self.currency_id.round(sum(row['amount'] for row in breakdown.values())),
                'rates': list(breakdown.values()), 'missing': len(missing), 'errors': errors,
                'eligible': bool(bases),
                'block_reason': order._nx_payment_commission_block(policy, missing, errors),
            }
        return {
            'currency': self.currency_id.name, 'decimals': self.currency_id.decimal_places, 'quotes': quotes,
            'strict_approval': policy.require_approved_commission_before_pos_payment,
        }

    def _nx_commission_preview_order(self, session, cart, fiscal_position_id, partner_id):
        company = self.company_id
        fiscal_position = self.env['account.fiscal.position'].browse(fiscal_position_id).exists()
        if fiscal_position and fiscal_position not in (self.default_fiscal_position_id | self.fiscal_position_ids):
            raise AccessError(_('The fiscal position is unavailable for this POS register.'))
        partner = self.env['res.partner'].browse(partner_id).exists()
        if partner:
            partner.check_access('read')
            if partner.company_id and partner.company_id != company:
                raise AccessError(_('The customer is unavailable for this POS company.'))
        if not isinstance(cart, list):
            raise ValidationError(_('Invalid POS cart for commission preview.'))
        values = []
        for item in cart:
            if not isinstance(item, dict) or type(item.get('product_id')) is not int:
                raise ValidationError(_('Invalid POS product for commission preview.'))
            product = self.env['product.product'].browse(item['product_id']).exists()
            if not product:
                raise ValidationError(_('A cart product is unavailable.'))
            product.check_access('read')
            if product.company_id and product.company_id != company:
                raise AccessError(_('A cart product belongs to another company.'))
            qty, price, discount = (item.get(field, 0) for field in ('qty', 'price_unit', 'discount'))
            if not all(type(value) in (int, float) and math.isfinite(value) for value in (qty, price, discount)):
                raise ValidationError(_('Invalid POS quantity, price or discount.'))
            Tax = self.env['account.tax']
            company_taxes = Tax._check_company_domain(company)
            taxes = product.taxes_id.filtered_domain(company_taxes)
            if 'tax_ids' in item:
                tax_ids = item['tax_ids']
                if not isinstance(tax_ids, list) or any(type(tax_id) is not int for tax_id in tax_ids):
                    raise ValidationError(_('Invalid POS taxes for commission preview.'))
                taxes = Tax.with_context(active_test=False).search(company_taxes + [('id', 'in', tax_ids)])
                if set(taxes.ids) != set(tax_ids):
                    raise AccessError(_('A cart tax is unavailable for this POS company.'))
            line = {
                'product_id': product.id, 'qty': qty, 'price_unit': price, 'discount': discount, 'tax_ids': [(6, 0, taxes.ids)],
            }
            if item.get('refund'):
                # Only the sign is needed to flag a cart requiring refund review.
                line['qty'] = -abs(qty) if qty else -1
            if 'reward_id' in self.env['pos.order.line']._fields and type(item.get('reward_id')) is int:
                line['reward_id'] = item['reward_id']
            values.append((0, 0, line))
        return self.env['pos.order'].with_company(company).new({
            'session_id': session.id, 'company_id': company.id, 'partner_id': partner.id,
            'fiscal_position_id': fiscal_position.id, 'lines': values,
        })

    @api.model_create_multi
    def create(self, values):
        for vals in values:
            enabled = vals.get('nx_commission_enabled', self.env.context.get('default_nx_commission_enabled', False))
            if enabled and not self.env.user.has_group('nx_sales_commission_management.group_owner'):
                raise AccessError(_('Only a commission Owner may enable POS commissions.'))
        configs = super().create(values)
        for company in configs.filtered('nx_commission_enabled').company_id:
            self.env['nx.commission.company.policy']._ensure_sales_commission_policy(company)
        return configs

    def write(self, values):
        if 'nx_commission_enabled' in values and not (self.env.su or self.env.user.has_group('nx_sales_commission_management.group_owner')):
            raise AccessError(_('Only a commission Owner may configure POS commissions.'))
        result = super().write(values)
        if values.get('nx_commission_enabled'):
            for company in self.company_id:
                self.env['nx.commission.company.policy']._ensure_sales_commission_policy(company)
        return result


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _prepare_picking_vals(self, partner, picking_type, location_id, location_dest_id):
        values = super()._prepare_picking_vals(partner, picking_type, location_id, location_dest_id)
        sequence = picking_type.sequence_id
        if not sequence or values.get('name') or self.env.context.get('default_name'):
            return values
        company = picking_type.company_id
        for _attempt in range(1000):
            name = sequence.next_by_id()
            if not self.sudo().search_count([('company_id', '=', company.id), ('name', '=', name)], limit=1):
                return dict(values, name=name)
        raise UserError(_('The POS delivery sequence is still generating existing references. Ask an inventory administrator to review the POS operation type.'))


class Order(models.Model):
    _inherit = 'pos.order'
    nx_salesperson_id = fields.Many2one('nx.commission.worker', readonly=True, ondelete='restrict', copy=False)
    nx_salesperson_key = fields.Integer(string='Salesperson Identity', copy=False)
    nx_salesperson_label = fields.Char(related='nx_salesperson_id.name', readonly=True)
    nx_assigned_by_id = fields.Many2one('res.users', readonly=True, ondelete='restrict', copy=False)
    nx_assigned_at = fields.Datetime(readonly=True, copy=False)
    nx_attribution_history = fields.Json(readonly=True, copy=False)

    @api.model
    def _load_pos_data_fields(self, config):
        names = super()._load_pos_data_fields(config) or list(self._fields)
        private = {'nx_salesperson_id','nx_assigned_by_id','nx_assigned_at','nx_attribution_history'}
        return list(dict.fromkeys([name for name in names if name not in private]
                                  + ['nx_salesperson_key', 'nx_salesperson_label']))

    def _nx_requires_salesperson(self):
        self.ensure_one()
        # Returns (including mixed carts) follow the existing manager review flow.
        return (self.config_id.nx_commission_enabled
                and any(line.qty > 0 for line in self.lines)
                and not any(line.qty < 0 or line.refunded_orderline_id for line in self.lines))

    def _nx_registered_salesperson(self, key, policy):
        self.ensure_one()
        worker = self.env['nx.commission.worker'].sudo().browse(key if type(key) is int else False).exists()
        if not worker:
            raise ValidationError(_('Salesman Not Registered. Select a registered Salesman from NX Sales & Commission Management.'))
        if worker.company_id != self.company_id:
            raise ValidationError(_('The selected Salesman belongs to another company.'))
        if not worker.active:
            raise ValidationError(_('Salesman Inactive. Select an active Salesman before payment.'))
        if not worker.is_salesperson:
            raise ValidationError(_('The selected worker does not have the Salesperson role.'))
        if not policy.enable_salesperson:
            raise ValidationError(_('POS salespeople are disabled by this company’s commission policy.'))
        return worker

    def _nx_set_salesperson(self, key=None):
        self.ensure_one()
        source_access(self)
        if not self.config_id.nx_commission_enabled:
            return
        if self.config_id.module_pos_hr:
            raise UserError(_('NX commissions require individually authenticated cashier accounts. Employee-PIN mode is not supported.'))
        # Read only the original attribution after validating POS source access.
        # Refund cashiers need not have access to another worker's profile.
        original = self.lines.refunded_orderline_id.order_id.sudo().nx_salesperson_id
        if len(original) > 1:
            raise ValidationError(_('Refund salesperson attribution is ambiguous; Manager review is required.'))
        if original:
            if original.company_id != self.company_id:
                raise ValidationError(_('The original Salesman belongs to another company.'))
            worker = original
        else:
            policy = self.env['nx.commission.company.policy'].sudo()._for_company(self.company_id)
            worker = self._nx_registered_salesperson(key, policy)
        if self.nx_salesperson_id == worker:
            return
        if self.state != 'draft' and self.nx_salesperson_id:
            raise AccessError(_('Validated salesperson attribution cannot be changed.'))
        history = list(self.nx_attribution_history or [])
        history.append({'from':self.nx_salesperson_id.id,'to':worker.id,'user':self.env.uid,'at':str(fields.Datetime.now()),'refund':bool(original)})
        self.with_context(_nx_pos_internal=INTERNAL).write({'nx_salesperson_id':worker.id,
            'nx_salesperson_key':worker.id,'nx_assigned_by_id':self.env.uid,
            'nx_assigned_at':fields.Datetime.now(),'nx_attribution_history':history})

    @api.model_create_multi
    def create(self, values):
        protected = {'nx_salesperson_id','nx_assigned_by_id','nx_assigned_at','nx_attribution_history'}
        if any(key in v for v in values for key in protected) or any(self.env.context.get('default_'+key) for key in protected):
            raise AccessError(_('Salesperson audit metadata is managed by the server.'))
        prepared = [dict(v, nx_salesperson_id=False, nx_assigned_by_id=False, nx_assigned_at=False, nx_attribution_history=False) for v in values]
        # Native sync requests paid on creation, then validates payment afterwards.
        # Only that private server path may normalize the requested state to Draft.
        if self.env.context.get('_nx_pos_processing') is PROCESS:
            for vals in prepared:
                if vals.get('state', 'draft') not in ('draft', 'paid'):
                    raise ValidationError(_('POS synchronization must request Draft or Paid validation.'))
                vals['state'] = 'draft'
        with self.env.cr.savepoint():
            orders = super().create(prepared)
            for order in orders:
                if order.config_id.nx_commission_enabled:
                    if order.state != 'draft':
                        raise AccessError(_('Create a draft and use the server payment validation workflow.'))
                    key = order.nx_salesperson_key or self.env.context.get('default_nx_salesperson_key')
                    # Draft orders may be saved before the cashier enters the
                    # payment workflow; attribution is mandatory at payment.
                    if key:
                        order._nx_set_salesperson(key)
            return orders

    def write(self, values):
        internal = self.env.context.get('_nx_pos_internal') is INTERNAL
        if (values.get('state') in ('paid', 'done', 'invoiced')
                and self.env.context.get('_nx_pos_paid') is not PAID
                and self.filtered(lambda order: order.state not in ('paid', 'done', 'invoiced')
                                  and (order.config_id.nx_commission_enabled or
                                       self.env['pos.session'].browse(values.get('session_id')).config_id.nx_commission_enabled))):
            raise AccessError(_('Use the POS payment validation workflow to complete this order.'))
        protected = {'nx_salesperson_id','nx_assigned_by_id','nx_assigned_at','nx_attribution_history'}
        if not internal and protected.intersection(values):
            raise AccessError(_('Salesperson audit metadata cannot be submitted manually.'))
        if not internal and 'nx_salesperson_key' in values:
            with self.env.cr.savepoint():
                for order in self:
                    if values['nx_salesperson_key'] != order.nx_salesperson_key:
                        order._nx_set_salesperson(values['nx_salesperson_key'])
                return super().write({k:v for k,v in values.items() if k!='nx_salesperson_key'})
        return super().write(values)

    @api.model
    def _process_order(self, order, existing_order):
        session = self.env['pos.session'].browse(order['session_id'])
        session.check_access('read')
        if session.config_id.nx_commission_enabled:
            if session.company_id not in self.env.companies:
                raise AccessError(_('This POS session belongs to another company.'))
            policy = self.env['nx.commission.company.policy'].sudo()._for_company(session.company_id)
            self.env.cr.execute('UPDATE nx_commission_company_policy SET rate_lock_version=rate_lock_version+1 WHERE id=%s',(policy.id,))
            return super(Order, self.with_context(_nx_pos_processing=PROCESS))._process_order(order, existing_order)
        return super()._process_order(order, existing_order)

    def action_pos_order_paid(self):
        with self.env.cr.savepoint():
            if self.config_id.nx_commission_enabled:
                source_access(self)
                self.env.cr.execute('SELECT id FROM pos_order WHERE id=%s FOR UPDATE',(self.id,))
                self.invalidate_recordset()
                if self.state not in ('paid', 'done', 'invoiced'):
                    needs_salesperson = self._nx_requires_salesperson()
                    if needs_salesperson or self.lines.refunded_orderline_id.order_id.sudo().nx_salesperson_id:
                        self._nx_set_salesperson(self.nx_salesperson_key)
                    if needs_salesperson:
                        policy = self.env['nx.commission.company.policy'].sudo()._for_company(self.company_id)
                        if policy.require_approved_commission_before_pos_payment:
                            now = fields.Datetime.now()
                            checkout_at = min(self.date_order, now)
                            bases = self._nx_payment_commission_bases()
                            # Check the server time so a delayed or backdated
                            # draft cannot use a rate that has since expired.
                            # Also check the recorded time used by capture.
                            for instant in dict.fromkeys((now, checkout_at)):
                                _, missing, errors = self._nx_payment_commission_quotes(
                                    self.nx_salesperson_id, bases, instant,
                                )
                                reason = self._nx_payment_commission_block(policy, missing, errors)
                                if reason:
                                    raise ValidationError(reason)
            result = super(Order, self.with_context(_nx_pos_paid=PAID)).action_pos_order_paid()
            if self.config_id.nx_commission_enabled:
                self._nx_capture()
            return result

    def _nx_payment_issue(self):
        self.ensure_one()
        if self.state not in ('paid','done','invoiced') or not self._is_pos_order_paid():
            return _('The sale has not passed full-payment validation.')
        actual = sum(self.payment_ids.mapped('amount'))
        if not self.currency_id.is_zero(actual-self.amount_paid):
            return _('Recorded payments do not match the validated paid total.')
        if any(p.payment_method_id.type=='pay_later' or p.payment_status not in (False, None, '', 'done') for p in self.payment_ids):
            return _('Deferred or unconfirmed payments are not commission-eligible.')
        if not self.payment_ids and not self.currency_id.is_zero(self.amount_total):
            return _('No successful payment was recorded.')
        return False

    def _nx_commission_basis(self, line):
        # Native tax/discount calculation returns values without writing the sale.
        # Never trust price_subtotal supplied in an offline/client payload.
        self.ensure_one()
        return line._compute_amount_line_all()['price_subtotal']

    def _nx_is_special_commission_line(self, line):
        config = self.config_id.sudo()
        product = line.product_id
        if product == self.env.ref('point_of_sale.product_product_tip', raise_if_not_found=False) or any(
            field in config._fields and product == config[field]
            for field in ('tip_product_id', 'discount_product_id', 'down_payment_product_id')
        ):
            return True
        if 'reward_id' not in line._fields:
            return False
        reward = line.reward_id.sudo().exists()
        return bool(reward and (not reward.program_id.company_id or reward.program_id.company_id == self.company_id)
                    and product in (reward.discount_line_product_id | reward.reward_product_ids))

    def _nx_payment_commission_bases(self):
        if any(line.qty < 0 or line.refunded_orderline_id for line in self.lines):
            return []
        bases = [(line, self._nx_commission_basis(line)) for line in self.lines
                 if line.qty > 0 and not self._nx_is_special_commission_line(line)]
        return [(line, basis) for line, basis in bases if basis > 0]

    def _nx_payment_commission_quotes(self, worker, bases, checkout_at):
        estimates, missing, errors = [], [], []
        sale_date = fields.Date.context_today(self, timestamp=checkout_at)
        for line, basis in bases:
            try:
                rate, rule, amount = self._nx_quote_commission_line(line, worker, basis, checkout_at, sale_date)
            except UserError as exc:
                errors.append(_('%(product)s — %(reason)s', product=line.product_id.display_name, reason=str(exc)))
                continue
            if rule:
                estimates.append((line, basis, rate, amount))
            else:
                missing.append(line.product_id.display_name)
        return estimates, list(dict.fromkeys(missing)), list(dict.fromkeys(errors))

    def _nx_payment_commission_block(self, policy, missing, errors):
        if not policy.enable_salesperson:
            return _('POS salespeople are disabled by this company’s commission policy.')
        if not policy.require_approved_commission_before_pos_payment or not (missing or errors):
            return False
        details = [_('Commission Approval Required. Contact the Commission Owner before payment.')]
        if missing:
            details.append(_('Products without an applicable approved commission rate — %s', ', '.join(missing)))
        return '\n'.join(details + errors)

    def _nx_quote_commission_line(self, line, worker, basis, checkout_at, sale_date):
        self.ensure_one()
        Rate = self.env['nx.commission.rate.rule'].sudo()
        rate = Rate._resolve_rate(
            self.company_id.id, 'pos_sale', product_id=line.product_id.id,
            worker_id=worker.id, date=sale_date, approved_by_time=checkout_at,
        )
        rule = Rate.browse(rate['rule_id'])
        if not rule:
            return rate, rule, 0
        if (rule.method, rule.basis) not in (('fixed', 'unit'), ('percentage', 'net_sale')):
            raise ValidationError(_('The approved commission rate has an invalid calculation basis.'))
        if rule.currency_id != self.currency_id:
            raise ValidationError(_('Rate and sale currencies differ; no conversion policy is assumed.'))
        amount = self.currency_id.round(line.qty * rule.value if rule.method == 'fixed' else basis * rule.value / 100)
        return rate, rule, amount

    def _nx_capture(self):
        self.ensure_one()
        source_access(self)
        issue = self._nx_payment_issue()
        reviews = self.env['nx.pos.commission.review'].sudo().search([
            ('company_id', '=', self.company_id.id), ('order_key', '=', self.id), ('kind', '=', 'exception'),
        ])
        review_by_line = {review.line_uuid: review for review in reviews}
        checkout_at = min(self.date_order, fields.Datetime.now())
        sale_date = fields.Date.context_today(self, timestamp=checkout_at)
        for line in self.lines:
            basis = self._nx_commission_basis(line)
            key = str(line.uuid)
            Earning = self.env['nx.commission.earning'].sudo()
            existing = Earning.search([('source_module','=','nx_pos_commission'),('company_id','=',self.company_id.id),('source_line_key','=',key),('kind','=','work')],limit=1)
            if existing:
                continue
            if line.refunded_orderline_id or line.qty < 0:
                self._nx_review(line, _('Refund requires approval; original earnings remain unchanged.'), refund=True, paid=not issue)
                continue
            if self.lines.refunded_orderline_id or any(item.qty < 0 for item in self.lines):
                self._nx_review(line, _('Mixed returns and new sales require explicit attribution review.'))
                continue
            if issue:
                self._nx_review(line, issue)
                continue
            if self._nx_is_special_commission_line(line):
                continue
            if line.qty<=0 or basis<=0:
                self._nx_review(line, _('Zero/negative eligible basis requires an explicit business decision.'))
                continue
            try:
                rate, rule, amount = self._nx_quote_commission_line(
                    line, self.nx_salesperson_id, basis, checkout_at, sale_date,
                )
            except UserError as exc:
                self._nx_review(line, str(exc))
                continue
            if not rule:
                self._nx_review(line, _('Missing approved rate. The sale was recorded without commission; configure and approve a rate from the Salesman profile for future sales.'), missing_rate=True)
                continue
            prior_review = review_by_line.get(key)
            if prior_review and (prior_review.missing_rate or rule.approved_at > prior_review.create_date):
                # A callback retry must not apply a newly published rate to a
                # paid line that was already reviewed under the earlier setup.
                continue
            snapshot = dict(rate,quantity=line.qty,eligible_amount=basis,method=rule.method,
                rate=rule.value,approved_at=str(rule.approved_at),checkout_at=str(checkout_at),currency_id=self.currency_id.id,worker_id=self.nx_salesperson_id.id,
                order_uuid=self.uuid,line_uuid=line.uuid,validated_by=self.env.uid)
            Earning.with_context(_nx_pos_post=POST)._post_work(dict(worker_id=self.nx_salesperson_id.id,company_id=self.company_id.id,
                currency_id=self.currency_id.id,source_module='nx_pos_commission',source_order=self.pos_reference or self.name,
                source_order_key=self.uuid,source_line_key=key,source_assignment_key=key,source_reference='%s / %s'%(self.pos_reference or self.name,line.product_id.display_name),
                operation='pos_sale',quantity=line.qty,pos_suit_quantity=line.qty if rule.nx_pos_counts_suits else 0,
                unit_rate=rule.value,amount=amount,work_cycle=1,
                earning_date=sale_date,occurred_at=fields.Datetime.now(),
                pos_order_key=self.id,pos_line_key=line.id,pos_session_key=self.session_id.id,pos_cashier_id=self.env.uid,
                pos_rule_id=rule.id,pos_basis_amount=basis,pos_rate_snapshot=snapshot,audit_snapshot=snapshot))

    def _nx_review(self, line, reason, refund=False, paid=False, missing_rate=False):
        from .review import REVIEW
        Review=self.env['nx.pos.commission.review'].sudo()
        domain=[('company_id','=',self.company_id.id),('line_uuid','=',line.uuid)]
        if Review.search_count(domain):return
        original=self.env['nx.commission.earning'].sudo().search([('source_module','=','nx_pos_commission'),('company_id','=',self.company_id.id),('source_line_key','=',line.refunded_orderline_id.uuid),('kind','=','work')],limit=1) if refund else self.env['nx.commission.earning']
        suit_refund = bool(paid and original and original.pos_suit_quantity and line.qty < 0
                           and original.currency_id == self.currency_id)
        Review.with_context(_nx_review=REVIEW).create({'company_id':self.company_id.id,'currency_id':self.currency_id.id,
            'order_key':self.id,'line_uuid':line.uuid,'source_reference':self.pos_reference or self.name,'reason':reason,
            'missing_rate': missing_rate,
            'kind':'refund' if refund else 'exception','original_id':original.id or False,
            'suit_refund_date': fields.Date.context_today(self, timestamp=self.date_order) if suit_refund else False,
            'suit_refund_quantity': abs(line.qty) if suit_refund else 0,
            'refund_quantity':abs(line.qty) if refund else 0,'refund_basis':abs(self._nx_commission_basis(line)) if refund else 0})
