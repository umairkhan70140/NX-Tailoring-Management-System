from odoo import _, api, fields, models, Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import SQL
from odoo.fields import Domain
import base64
import json
import logging
import io
import re
import zipfile
import unicodedata


from .phone_utils import normalize_customer_phone


# Internal capability: never accepted from JSON/RPC context.
_ORDER_DELETION_TOKEN = object()
_ORDER_RESET_TOKEN = object()
_logger = logging.getLogger(__name__)


# Backward-compatibility alias
normalize_pakistani_phone = normalize_customer_phone


class TailoringOrder(models.Model):
    _name = 'tailoring.order'
    _description = 'Tailoring Order'
    _order = 'id desc'

    stitching_started = fields.Boolean(readonly=True, copy=False, default=False)
    active = fields.Boolean(default=True, index=True)
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True,
        index=True,
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        readonly=True,
        default=lambda self: self._get_tailoring_currency(),
        help="Currency for tailoring order pricing and payments.",
    )
    reset_log_ids = fields.One2many(
        'tailoring.order.reset.log', 'order_id', string='Administrative Reset History',
        readonly=True, copy=False, groups='base.group_system,nx_tailoring_management.group_tailoring_manager',
    )

    @api.model
    def _get_tailoring_currency(self, company=None, strict=True):
        """A company default for new orders, never a historical recomputation."""
        company = company or self.env.company
        Parameter = self.env['ir.config_parameter'].sudo()
        key = 'nx_tailoring_management.tailoring_currency_id.%s' % company.id
        value = Parameter.get_param(key)
        legacy = not value
        # The former global preference has no company provenance. Retain it
        # only as the primary company's legacy default, not for other tenants.
        if not value and company == self.env.ref('base.main_company'):
            value = Parameter.get_param('nx_tailoring_management.tailoring_currency_id')
        if value:
            try:
                currency_id = int(value)
            except (ValueError, TypeError):
                if strict and not legacy:
                    raise UserError(_('The tailoring currency setting is invalid. Review Tailoring Settings.'))
                _logger.warning('Unusable tailoring currency preference for company %s; using its accounting currency for defaults/summary display, preserving historical currencies.', company.id)
                return company.currency_id
            currency = self.env['res.currency'].with_context(active_test=False).browse(currency_id).exists()
            if not currency or not currency.active:
                if strict and not legacy:
                    raise UserError(_('The configured tailoring currency is unavailable or inactive. Review Tailoring Settings.'))
                _logger.warning('Inactive tailoring currency preference for company %s; using its accounting currency for defaults/summary display, preserving historical currencies.', company.id)
                return company.currency_id
            return currency
        return company.currency_id

    # ==========================================
    # ORDER INFORMATION
    # ==========================================

    name = fields.Char(
        string='Order Reference',
        default='New',
        readonly=True,
        copy=False,
        required=True,
        index=True,
    )

    # Internal contact relationship for invoicing
    partner_id = fields.Many2one(
        'res.partner',
        string='Customer Contact',
        readonly=True,
        help='Automatically linked from customer details for invoices, receipts and customer history.',
        ondelete='restrict',
        copy=False,
        index=True,
    )

    # Manually entered customer details
    customer_name = fields.Char(
        string='Customer Name',
        required=True,
    )

    customer_phone = fields.Char(
        string='Customer Phone',
        required=True,
    )

    customer_id_code = fields.Char(
        string='Customer ID', compute='_compute_customer_id_code', store=True,
        readonly=True, index=True, copy=False,
        help='Last four numeric phone digits. This code is not unique and does not replace the order reference. '
             'At least four numeric digits are needed to generate it.',
    )

    @api.depends('customer_phone')
    def _compute_customer_id_code(self):
        for order in self:
            digits = ''.join(str(unicodedata.decimal(char)) for char in (order.customer_phone or '') if char.isdecimal())
            order.customer_id_code = digits[-4:] if len(digits) >= 4 else False

    @api.constrains('customer_phone')
    def _check_customer_phone_format(self):
        for order in self:
            if not order.customer_phone:
                continue
            normalize_customer_phone(order.customer_phone)

    gender = fields.Selection(
        [
            ('gents', 'Gents'),
            ('ladies', 'Ladies'),
            ('both', 'Both'),
        ],
        string='Suit Type',
        required=True,
    )

    garment_type_id = fields.Many2one(
        'tailoring.garment.type',
        string='Garment Type',
        required=False,
        readonly=True,
        help='Legacy order summary retained for compatibility. Select garments on order lines.',
    )

    suit_details = fields.Text(
        string='Suit Details',
    )

    price = fields.Float(
        string='Stitching Price',
        required=True,
        default=0.0,
        readonly=True,
        help='Legacy price retained for compatibility. Enter stitching prices on order lines.',
    )

    order_date = fields.Date(
        string='Order Date',
        default=fields.Date.context_today,
        required=True,
        index=True,
    )

    delivery_date = fields.Date(
        string='Delivery Date',
        required=False,
        copy=False,
        help="Confirmed delivery date for the tailoring order.",
        index=True,
    )

    # ==========================================
    # GARMENT ORDER LINES
    # ==========================================

    order_line_ids = fields.One2many(
        'tailoring.order.line',
        'order_id',
        string='Garments',
        copy=True,
    )

    auto_garment_filter = fields.Boolean(
        string='Auto Garment Types (based on Department)',
        default=True,
        help='Automatically filter available garment types based on the selected Department (Gents, Ladies, or Both).',
    )

    order_line_count = fields.Integer(
        string='Garments Count',
        compute='_compute_order_line_count',
        store=True,
    )

    @api.depends('order_line_ids')
    def _compute_order_line_count(self):
        for order in self:
            order.order_line_count = len(order.order_line_ids)

    # ==========================================
    # WORKSHOP & KANBAN TRACKING FIELDS
    # ==========================================

    quantity = fields.Integer(
        string='Quantity',
        compute='_compute_kanban_details',
        store=True,
    )

    tailor_id = fields.Many2one(
        'tailoring.tailor',
        string='Assigned Tailor',
        compute='_compute_kanban_details',
        store=True,
    )

    tailor_name = fields.Char(
        string='Tailor Name',
        compute='_compute_kanban_details',
        store=True,
    )

    kanban_garment_summary = fields.Char(compute='_compute_kanban_garment_summary')
    kanban_invoice_state = fields.Selection(string='Invoice Posting State', related='invoice_id.state', readonly=True)

    @api.depends('order_line_ids.garment_type_id.name', 'garment_type_id.name')
    def _compute_kanban_garment_summary(self):
        for order in self:
            garments = order.order_line_ids.garment_type_id or order.garment_type_id
            order.kanban_garment_summary = ', '.join(garments.mapped('name'))

    is_overdue = fields.Boolean(
        string='Is Overdue',
        compute='_compute_is_overdue',
    )

    @api.depends('delivery_date', 'state')
    def _compute_is_overdue(self):
        today = fields.Date.context_today(self)
        for order in self:
            order.is_overdue = bool(
                order.delivery_date
                and order.delivery_date < today
                and order.state not in ('done', 'delivered', 'cancelled')
            )

    @api.depends('order_line_ids.quantity', 'order_line_ids.tailor_id', 'order_line_ids.tailor_id.name')
    def _compute_kanban_details(self):
        for order in self:
            lines = order.order_line_ids
            if lines:
                order.quantity = sum(lines.mapped('quantity')) or 1
                tailors = lines.mapped('tailor_id').filtered(lambda t: t.name)
                if tailors:
                    order.tailor_id = tailors[0] if len(tailors) == 1 else False
                    order.tailor_name = ", ".join(tailors.mapped('name'))
                else:
                    order.tailor_id = False
                    order.tailor_name = "Unassigned"
            else:
                order.quantity = 1
                order.tailor_id = False
                order.tailor_name = "Unassigned"

    # ==========================================
    # WORKFLOW STAGES (EXACTLY 4)
    # ==========================================

    delivered_at = fields.Datetime(string='Actual Delivery Time', readonly=True, copy=False)

    state = fields.Selection(
        [
            ('pending', 'Pending'),
            ('stitching', 'Stitching'),
            ('done', 'Done'),
            ('delivered', 'Delivered'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        default='pending',
        group_expand=True,
        required=True,
        copy=False,
        index=True,
    )

    @api.model
    def _search(self, domain, *args, **kwargs):
        # Scope default cancellation visibility to the order navigation actions.
        # Archive remains Odoo's independent active_test mechanism.
        # Odoo fetch() explicitly disables active_test to read a known record.
        # Never turn a navigation filter into a record-access restriction.
        if (kwargs.get('active_test', True) and self.env.context.get('hide_cancelled')
                and not self.env.context.get('include_cancelled')):
            domain = Domain(domain) & Domain('state', '!=', 'cancelled')
        return super()._search(domain, *args, **kwargs)

    measurement_lang = fields.Selection([
        ('ur', 'Urdu'),
        ('en', 'English'),
    ], string='Measurement & Style Language', default='ur')

    measurement_readiness = fields.Selection([
        ('pending', 'Pending Measurements'),
        ('ready', 'Ready'),
    ], compute='_compute_measurement_readiness', string='Measurement Readiness')
    measurement_summary_details = fields.Text(compute='_compute_measurement_readiness')

    @api.depends('order_line_ids', 'order_line_ids.measurement_line_ids.value',
                 'order_line_ids.measurement_line_ids.selected',
                 'order_line_ids.interface_mode', 'order_line_ids.classic_schema',
                 'order_line_ids.measurement_line_ids.measurement_required',
                 'order_line_ids.measurement_line_ids.measurement_applicable',
                 'order_line_ids.style_answer_ids.choice_id')
    def _compute_measurement_readiness(self):
        for order in self:
            issues = order._measurement_blocking_reasons()
            order.measurement_readiness = 'pending' if issues else 'ready'
            order.measurement_summary_details = '\n'.join(issues) if issues else ''

    def _measurement_blocking_reasons(self):
        self.ensure_one()
        issues = []
        if not self.order_line_ids:
            issues.append(_('Add at least one garment order line.'))
            return issues

        for line in self.order_line_ids:
            garment_name = line.display_name or (line.garment_type_id.display_name if line.garment_type_id else _('Garment'))
            has_configured = bool(line.garment_type_id.measurement_template_ids or line.garment_type_id.measurement_type_ids or line.measurement_line_ids)
            category = line._category_measurements() if line.classic_available else line.measurement_line_ids
            has_values = any(m.value > 0 for m in category)
            if has_configured and not has_values:
                issues.append(_('%s: measurements are not recorded.') % garment_name)
                continue

            if line.classic_available:
                issues.extend(_('%s: %s') % (garment_name, error) for error in line._category_validation_errors())
            else:
                missing_req = line.measurement_line_ids.filtered(
                    lambda m: m.selected and m.template_line_id.required and (not m.value or m.value <= 0))
                if missing_req:
                    req_names = missing_req.mapped('measurement_label') or missing_req.mapped('template_line_id.english_label')
                    issues.append(_('%s: required measurements missing (%s).') % (garment_name, ', '.join(req_names)))

            if hasattr(line, '_applicable_style_options'):
                required_options = line._applicable_style_options().filtered('required')
                answered_options = line.style_answer_ids.filtered('choice_id').option_id
                missing_styles = required_options - answered_options
                if missing_styles:
                    issues.append(_('%s: required style options missing (%s).') % (garment_name, ', '.join(missing_styles.mapped('name'))))

        return issues

    def _fabric_blocking_reasons(self):
        """Fabric validation hooks. Overridden in fabric_management.py."""
        return []

    def _cutting_blocking_reasons(self):
        """Cutting validation hooks. Overridden in fabric_management.py."""
        return []

    def _validate_stitching_measurements(self):
        for order in self:
            issues = order._measurement_blocking_reasons()
            if issues:
                raise UserError(_('Cannot start stitching. Customer measurements are incomplete or not recorded. '
                                  'Please record all required garment measurements before starting stitching.')
                                + '\n\n' + '\n'.join(issues)
                                + '\n\n' + _('Open the Suit Details / Style Notes tab to record these measurements.'))

    def _validate_stitching_cutting(self):
        """Cutting is mandatory even for administrative/automated transitions."""
        for order in self:
            issues = order._cutting_blocking_reasons()
            if issues:
                raise UserError(_('Cutting is not completed for all garments. '
                                  'Please complete and confirm cutting before starting stitching.')
                                + '\n' + '\n'.join(issues))

    def _validate_stitching_readiness(self):
        for order in self:
            meas_issues = order._measurement_blocking_reasons()
            cut_issues = order._cutting_blocking_reasons()

            tailor_issues = []
            for line in order.order_line_ids:
                if not line.tailor_id:
                    line_name = line.display_name or (line.garment_type_id.display_name if line.garment_type_id else _('Garment'))
                    tailor_issues.append(_('%s: tailor assignment is required.') % line_name)

            date_issues = []
            if not order.delivery_date:
                date_issues.append(_('Delivery date is not set. Please specify a delivery date before starting stitching.'))

            if not meas_issues and not cut_issues and not tailor_issues and not date_issues:
                continue

            meas_status = _('Incomplete') if meas_issues else _('Complete')
            cut_status = _('Pending') if cut_issues else _('Complete')
            tailor_status = _('Missing') if tailor_issues else _('Complete')
            date_status = _('Missing') if date_issues else _('Complete')

            body = [
                _('Order Not Ready for Stitching'),
                '',
                _('Requirements Status:'),
                _('• Customer Measurements: %s') % meas_status,
                _('• Cutting Operation: %s') % cut_status,
                _('• Tailor Assignment: %s') % tailor_status,
                _('• Delivery Date: %s') % date_status,
                '',
            ]

            if cut_issues and not meas_issues:
                body.append(_('Cannot start stitching. Cutting is still pending. Complete and confirm cutting before stitching.'))
                body.append(_('Cutting is not completed for all garments. Please complete and confirm cutting before starting stitching.'))
            elif meas_issues:
                body.append(_('Cannot start stitching. Customer measurements are incomplete or not recorded. Please record all required garment measurements before starting stitching.'))
            elif tailor_issues:
                body.append(_('Cannot start stitching. Tailor assignment is required before starting stitching.'))
            elif date_issues:
                body.append(_('Cannot start stitching. Delivery date must be confirmed before starting stitching.'))

            body.append('')
            body.append(_('Action required:'))
            all_issues = []
            if meas_issues:
                all_issues.extend(meas_issues)
            if cut_issues:
                all_issues.extend(cut_issues)
            if tailor_issues:
                all_issues.extend(tailor_issues)
            if date_issues:
                all_issues.extend(date_issues)

            for issue in all_issues:
                body.append('  • ' + issue)

            raise UserError('\n'.join(body))

    def action_start_stitching(self):
        for order in self:
            if order.state != 'pending':
                raise UserError('Only Pending orders can start stitching.')
            skip_stitching = self.env.context.get('skip_stitching_validation') and (
                self.env.su or self.env.user.has_group('base.group_system')
            )
            if not skip_stitching:
                order._validate_stitching_readiness()
            order.state = 'stitching'

    def action_mark_done(self):
        for order in self:
            if order.state != 'stitching':
                raise UserError('Only Stitching orders can be marked Done.')
            order.state = 'done'

    def action_mark_delivered(self):
        for order in self:
            if order.state != 'done':
                raise UserError('Only Done orders can be delivered.')
            order.state = 'delivered'

    # ==========================================
    # ORDER TOTAL AND PAYMENT SUMMARY
    # ==========================================

    amount_total = fields.Monetary(
        string='Order Total',
        currency_field='currency_id',
        compute='_compute_amount_total',
        store=True,
    )

    advance_payment = fields.Monetary(
        string='Advance Received',
        currency_field='currency_id',
        default=0.0,
    )

    remaining_balance = fields.Monetary(
        string='Remaining Balance',
        currency_field='currency_id',
        compute='_compute_remaining_balance',
        store=True,
    )
    amount_paid = fields.Monetary(
        string='Total Amount Paid',
        currency_field='currency_id',
        compute='_compute_remaining_balance',
        store=True,
        help='Reconciled invoice settlement once posted; recorded advances before posting. Never added together.',
    )

    @api.depends('order_line_ids.price_subtotal')
    def _compute_amount_total(self):
        for order in self:
            order.amount_total = sum(order.order_line_ids.mapped('price_subtotal'))

    def _paid_amount_in_order_currency(self):
        self.ensure_one()
        invoice = self.invoice_id
        if invoice.state == 'posted' and invoice.move_type == 'out_invoice':
            paid = max(invoice.amount_total - invoice.amount_residual, 0.0)
            target_curr = self.currency_id or self.company_id.currency_id
            return invoice.currency_id._convert(
                paid, target_curr, invoice.company_id,
                invoice.invoice_date or fields.Date.context_today(self),
            )
        return self.advance_payment

    @api.depends('amount_total', 'advance_payment', 'company_id', 'currency_id',
                 'invoice_id.state', 'invoice_id.move_type', 'invoice_id.amount_total',
                 'invoice_id.amount_residual', 'invoice_id.currency_id', 'invoice_id.invoice_date')
    def _compute_remaining_balance(self):
        for order in self:
            order.amount_paid = order._paid_amount_in_order_currency()
            order.remaining_balance = max(order.amount_total - order.amount_paid, 0.0)

    def _validate_delivery_payment(self):
        if self.env.context.get('skip_delivery_payment_validation'):
            if self.env.su or self.env.user.has_group('base.group_system'):
                return
        message = _('Delivery is not allowed. Please collect the remaining customer payment '
                    'and confirm that the invoice is fully paid before delivering this order.')
        for order in self:
            invoice = order.sudo().invoice_id
            receivable = invoice.line_ids.filtered(lambda line: line.account_id.account_type == 'asset_receivable')
            order_curr = order.currency_id or order.company_id.currency_id
            if (not invoice or invoice.move_type != 'out_invoice' or invoice.state != 'posted'
                    or invoice.payment_state != 'paid' or not invoice.currency_id.is_zero(invoice.amount_residual)
                    or not receivable or any(not line.reconciled for line in receivable)
                    or invoice.company_id != order.company_id
                    or invoice.commercial_partner_id != order.partner_id.commercial_partner_id
                    or invoice.tailoring_order_id and invoice.tailoring_order_id != order
                    or not order_curr.is_zero(
                        max(order.amount_total - order.sudo()._paid_amount_in_order_currency(), 0.0))):
                raise UserError(message)

    # ==========================================
    # VALIDATIONS
    # ==========================================

    @api.constrains('advance_payment', 'amount_total')
    def _check_advance_payment(self):
        for order in self:
            if order.advance_payment < 0:
                raise ValidationError('Advance payment cannot be negative.')
            if order.advance_payment > order.amount_total:
                raise ValidationError('Advance payment cannot exceed the order total.')

    @api.constrains('order_date', 'delivery_date')
    def _check_delivery_date(self):
        for order in self:
            if (
                order.order_date
                and order.delivery_date
                and order.delivery_date < order.order_date
            ):
                raise ValidationError('Delivery date cannot be earlier than order date.')

    # ==========================================
    # CUSTOMER INVOICE RELATIONSHIP
    # ==========================================

    invoice_id = fields.Many2one(
        'account.move',
        string='Customer Invoice',
        readonly=True,
        copy=False,
        ondelete='restrict',
        index=True,
    )

    invoice_status = fields.Selection(
        related='invoice_id.payment_state',
        string='Invoice Payment Status',
        readonly=True,
    )

    def _lock_management_records(self):
        """Keep administrative corrections/deletion atomic with dependent work."""
        # Serialize management against changes to the order and its dependent work.
        # Insertions referencing these records are also protected by their FKs.
        self.env.flush_all()
        self.env.cr.execute(SQL(
            'SELECT id FROM tailoring_order WHERE id = ANY(%s) ORDER BY id FOR UPDATE', self.ids,
        ))
        self.invalidate_recordset()
        lines = self.env['tailoring.order.line'].sudo().search([('order_id', 'in', self.ids)])
        if lines:
            self.env.cr.execute(SQL(
                'SELECT id FROM tailoring_order_line WHERE id = ANY(%s) ORDER BY id FOR UPDATE', lines.ids,
            ))
            for model_name in ('tailoring.order.line.fabric', 'tailoring.measurement.line', 'tailoring.style.answer'):
                model = self.env[model_name]
                self.env.cr.execute(SQL(
                    'SELECT id FROM %s WHERE order_line_id = ANY(%s) ORDER BY id FOR UPDATE',
                    SQL.identifier(model._table), lines.ids,
                ))
            lines.invalidate_recordset()
            lines.fabric_line_ids.invalidate_recordset()
            lines.measurement_line_ids.invalidate_recordset(['value'])
        return lines

    def _linked_accounting_records(self):
        self.ensure_one()
        return (self.sudo().invoice_id | self.env['account.move'].sudo().search([
            ('tailoring_order_id', '=', self.id),
        ]) | self.env['account.move.line'].sudo().search([
            ('tailoring_line_id.order_id', '=', self.id),
        ]).move_id)

    def _financial_blocking_reasons(self, deleting=False):
        self.ensure_one()
        reasons = []
        if self.sudo().advance_payment:
            reasons.append(_('Recorded advance: %s') % self.advance_payment)
        for move in self._linked_accounting_records():
            label = move.display_name
            if deleting:
                reasons.append(_('Accounting record retained: %s (%s)') % (label, move.state))
                if move.posted_before:
                    reasons.append(_('Previously posted accounting record: %s') % label)
                if move.inalterable_hash:
                    reasons.append(_('Secured accounting hash: %s') % label)
            elif move.state == 'posted':
                reasons.append(_('Posted accounting record: %s') % label)
            elif move.move_type not in ('out_invoice', 'out_refund', 'in_invoice', 'in_refund'):
                reasons.append(_('Journal entry requires separate review: %s') % label)
            elif move.state not in ('draft', 'cancel'):
                reasons.append(_('Unresolved accounting state: %s (%s)') % (label, move.state))
            if move.payment_state in ('paid', 'partial', 'in_payment'):
                reasons.append(_('Payment activity on invoice: %s (%s)') % (label, move.payment_state))
            payments = move.matched_payment_ids | move.reconciled_payment_ids | move.origin_payment_id
            for payment in payments:
                reasons.append(_('Recorded payment: %s (%s)') % (payment.display_name, payment.state))
        return reasons

    def _operational_blocking_reasons(self, lines, allow_cutting=False):
        self.ensure_one()
        reasons = []
        if self.delivered_at:
            reasons.append(_('Actual delivery history exists.'))
        for model in ('stock.picking', 'stock.move'):
            for record in self.env[model].sudo().search([('origin', '=', self.name)]):
                if record.state != 'cancel':
                    reasons.append(_('Stock record requires resolution: %s (%s)') % (record.display_name, record.state))
        # A tailor assignment is planning, not proof of work. Actual cutting,
        # consumption and physical receipt/return history live on fabric records.
        for fabric in lines.fabric_line_ids:
            for label, value in (
                (_('Fabric receipt'), fabric.length_received),
                (_('Fabric consumption'), fabric.length_used),
                (_('Returned fabric'), fabric.returned_length),
                (_('Cutting confirmation'), fabric.cutting_confirmed),
                (_('Cutting confirmed by'), fabric.cutting_confirmed_by.display_name),
                (_('Cutting confirmation date'), fabric.cutting_confirmed_date),
                (_('Customer handover'), fabric.leftover_returned),
                (_('Return date'), fabric.return_date),
            ):
                if allow_cutting and label in (_('Cutting confirmation'), _('Cutting confirmed by'), _('Cutting confirmation date')):
                    continue
                if value:
                    reasons.append('%s — %s: %s' % (fabric.display_name, label, value))
            if fabric.status not in (('pending', 'ready', 'cutting') if allow_cutting else ('pending',)):
                reasons.append(_('Fabric workflow activity: %s (%s)') % (fabric.display_name, fabric.status))
            if fabric.pos_reference:
                reasons.append(_('Fabric POS reference: %s') % fabric.pos_reference)
        return reasons

    def _cancellation_blocking_reasons(self, lines=None):
        self.ensure_one()
        reasons = self._financial_blocking_reasons()
        if self.state not in ('pending', 'stitching'):
            reasons.append(_('Cancellation is allowed only in Pending or Stitching.'))
        if self.delivered_at:
            reasons.append(_('Actual delivery history exists.'))
        for model in ('stock.picking', 'stock.move'):
            for record in self.env[model].sudo().search([('origin', '=', self.name)]):
                if record.state != 'cancel':
                    reasons.append(_('Stock record requires resolution: %s (%s)') % (record.display_name, record.state))
        return reasons

    def _reset_blocking_reasons(self, lines):
        self.ensure_one()
        reasons = self._financial_blocking_reasons() + self._operational_blocking_reasons(lines, allow_cutting=True)
        if self.state not in ('stitching', 'cancelled'):
            reasons.append(_('Only Stitching or Cancelled orders can be reset.'))
        if any(log.previous_state in ('done', 'delivered') for log in self.sudo().reset_log_ids):
            reasons.append(_('Completed or delivered workflow history is retained.'))
        return reasons

    def _draft_invoice_deletion_reasons(self, move):
        """Read with elevation to find hidden dependencies; never elevate cleanup."""
        self.ensure_one()
        reasons = []
        if (move.state != 'draft' or move.move_type != 'out_invoice'
                or move.posted_before or move.inalterable_hash
                or move.payment_state in ('paid', 'partial', 'in_payment')
                or move.matched_payment_ids or move.reconciled_payment_ids or move.origin_payment_id
                or move.reversed_entry_id or move.reversal_move_ids
                or move.statement_line_id or move.tax_cash_basis_created_move_ids
                or move.line_ids.matched_debit_ids or move.line_ids.matched_credit_ids
                or move.line_ids.full_reconcile_id):
            reasons.append(_('Invoice %s has protected accounting or payment history.') % move.display_name)
        # Existing automatically generated invoices are identifiable by their
        # origin and exclusive garment-line links, including before this upgrade.
        product_lines = move.invoice_line_ids.filtered(lambda line: line.display_type == 'product')
        if (move.tailoring_order_id != self or move.company_id != self.company_id
                or move.partner_id != self.partner_id or move.invoice_origin != self.name
                or not product_lines or set(product_lines.tailoring_line_id.ids) != set(self.order_line_ids.ids)
                or any(line.tailoring_line_id.order_id != self for line in product_lines)
                or move.invoice_line_ids - product_lines
                or self.env['tailoring.order'].sudo().with_context(active_test=False).search_count([
                    ('invoice_id', '=', move.id), ('id', '!=', self.id)], limit=1)
                or self.env['account.move.line'].sudo().search_count([
                    ('tailoring_line_id', 'in', self.order_line_ids.ids), ('move_id', '!=', move.id)], limit=1)):
            reasons.append(_('Invoice %s is shared or cannot be verified as this order’s generated invoice.') % move.display_name)
        return reasons

    def _deletion_blocking_reasons(self, lines):
        """Only unsafe ownership/accounting relationships block deletion."""
        self.ensure_one()
        reasons = []
        for move in self._linked_accounting_records():
            products = move.invoice_line_ids.filtered(lambda item: item.display_type == 'product')
            if (move.company_id != self.company_id or move.partner_id != self.partner_id
                    or move.move_type != 'out_invoice' or move.tailoring_order_id != self
                    or any(item.tailoring_line_id not in lines for item in products)
                    or self.env['tailoring.order'].sudo().with_context(active_test=False).search_count([
                        ('invoice_id', '=', move.id), ('id', '!=', self.id)], limit=1)):
                reasons.append(_('Accounting document %s is shared or is not exclusively this order’s sales invoice.') % move.display_name)
            if move.state == 'posted' and move.reversal_move_ids.filtered(lambda item: item.state != 'cancel'):
                reasons.append(_('Invoice %s already has a credit note. Review that reversal in Accounting before deleting the order.') % move.display_name)
        return reasons

    def _check_order_deletion_access(self):
        if not (self.env.user.has_group('base.group_system')
                or self.env.user.has_group('nx_tailoring_management.group_tailoring_manager')):
            raise AccessError(_('You do not have permission to permanently delete tailoring orders.'))
        self.check_access('unlink')
        if any(order.company_id not in self.env.companies
               or order.company_id not in self.env.user.company_ids for order in self):
            raise AccessError(_('You cannot delete tailoring orders outside your authorized companies.'))

    def action_open_deletion_wizard(self):
        self._check_order_deletion_access()
        if not self:
            return False
        wizard = self.env['tailoring.order.reset.wizard'].create({
            'operation': 'delete', 'order_id': self[0].id,
            'order_ids': [Command.set(self.ids)], 'previous_state': self[0].state,
            'reason': _('Permanent deletion confirmed by an authorized user.'),
        })
        return {'type': 'ir.actions.act_window', 'name': _('Delete Tailoring Order'),
                'res_model': wizard._name, 'res_id': wizard.id, 'view_mode': 'form', 'target': 'new',
                'views': [(self.env.ref('nx_tailoring_management.view_order_reset_wizard').id, 'form')]}

    def unlink(self):
        self._check_order_deletion_access()
        if self.env.context.get('_order_deletion_token') is not _ORDER_DELETION_TOKEN:
            raise UserError(_('Confirm permanent deletion using the Delete action first.'))
        with self.env.cr.savepoint():
            return self._unlink_eligible_orders()

    def _deletion_snapshot(self, lines):
        """Retain operational evidence without keeping live order dependencies."""
        def values(records):
            names = [name for name, field in records._fields.items()
                     if field.store and field.type not in ('binary', 'one2many', 'many2many')]
            return records.read(names)
        return json.dumps({
            'order': values(self), 'garments': values(lines),
            'measurements': values(lines.measurement_line_ids),
            'style': values(self.env['tailoring.style.answer'].search([('order_line_id', 'in', lines.ids)])),
            'fabric': values(lines.fabric_line_ids),
            'cutting_history': values(lines.fabric_line_ids.cutting_history_ids),
            'accounting': values(self._linked_accounting_records().with_env(self.env)),
        }, default=str, ensure_ascii=False)

    def _prepare_accounting_for_deletion(self, invoices, audit):
        """Use standard credit notes; keep original payments/reconciliations intact."""
        for move in invoices:
            move.check_access('write')
            total_fields = ['amount_total', 'amount_tax', 'amount_untaxed', 'currency_id']
            original_totals = move.read(total_fields)
            original_ledger = move.line_ids.read(['debit', 'credit', 'amount_currency', 'price_unit'])
            if not self._draft_invoice_deletion_reasons(move):
                move.check_access('unlink')
                move.line_ids.check_access('unlink')
                super(TailoringOrder, self).write({'invoice_id': False})
                move.unlink()
                continue
            if move.state == 'posted':
                reversal = self.env['account.move.reversal'].with_context(
                    active_model='account.move', active_ids=move.ids,
                ).create({'date': fields.Date.context_today(self),
                          'reason': _('Deletion of tailoring order %s') % self.name,
                          'journal_id': move.journal_id.id, 'company_id': self.company_id.id})
                reversal.reverse_moves()
                credits = reversal.new_move_ids
                if len(credits) != 1:
                    raise UserError(_('Accounting did not generate exactly one credit note for %s.') % move.display_name)
                if credits.state == 'draft':
                    credits.action_post()
                if credits.state != 'posted':
                    raise UserError(_('The credit note for %s could not be posted.') % move.display_name)
                # Offset only the unpaid receivable. Existing customer payments
                # remain reconciled to the original invoice; paid funds become credit.
                for account in move.line_ids.account_id.filtered(lambda item: item.account_type == 'asset_receivable'):
                    receivables = (move.line_ids | credits.line_ids).filtered(
                        lambda item: item.account_id == account and not item.reconciled)
                    if receivables.filtered(lambda item: item.balance > 0) and receivables.filtered(lambda item: item.balance < 0):
                        receivables.reconcile()
                credits.write({'tailoring_order_id': False})
                for item in credits.invoice_line_ids.filtered('tailoring_line_id'):
                    item.write({'tailoring_line_id': False, 'price_unit': item.price_unit})
            elif move.state == 'draft':
                # A previously posted or otherwise protected draft is retained.
                # Cancellation is delegated to accounting, including lock checks.
                move.button_cancel()
            move.message_post(body=_('Tailoring order %(order)s was permanently deleted by %(user)s. '
                                     'Deletion audit: %(audit)s. Invoices, credit notes and payments are retained.',
                                     order=self.name, user=self.env.user.name, audit=audit.id))
            move.write({'tailoring_order_id': False})
            for item in move.invoice_line_ids.filtered('tailoring_line_id'):
                # Explicitly retain the price: unlinking the garment relation
                # otherwise invokes the existing product-price compute.
                item.write({'tailoring_line_id': False, 'price_unit': item.price_unit})
            if move.read(total_fields) != original_totals or move.line_ids.read(['debit', 'credit', 'amount_currency', 'price_unit']) != original_ledger:
                raise UserError(_('Detaching order references would change invoice %s. Deletion was rolled back.') % move.display_name)

    def _unlink_eligible_orders(self):
        if not self:
            return True
        # This private cleanup must only run inside the authorized unlink path.
        self._check_order_deletion_access()
        if self.env.context.get('_order_deletion_token') is not _ORDER_DELETION_TOKEN:
            raise AccessError(_('Deletion confirmation is required.'))
        lines = self._lock_management_records().with_env(self.env)
        invoices = self.env['account.move']
        for order in self:
            invoices |= order._linked_accounting_records().with_env(self.env)
        if invoices:
            invoices.check_access('read')
            self.env.cr.execute(SQL('SELECT id FROM account_move WHERE id = ANY(%s) ORDER BY id FOR UPDATE', invoices.ids))
            self.env.cr.execute(SQL('SELECT id FROM account_move_line WHERE move_id = ANY(%s) ORDER BY id FOR UPDATE', invoices.ids))
            invoices.invalidate_recordset()
            invoices.line_ids.invalidate_recordset()
        reasons = []
        for order in self:
            reasons += ['%s: %s' % (order.name, reason) for reason in
                        order._deletion_blocking_reasons(lines.filtered(lambda line: line.order_id == order))]
        if reasons:
            raise UserError(_('Deletion could not be completed safely:') + '\n' + '\n'.join(dict.fromkeys(reasons)))
        for order in self:
            order_lines = lines.filtered(lambda line: line.order_id == order)
            snapshot = order._deletion_snapshot(order_lines)
            # Narrow elevation for an immutable audit only, after authorization;
            # never elevate accounting, dependent cleanup or the order deletion.
            audit = self.env['tailoring.order.reset.log'].sudo().create({
                'order_id': order.id, 'order_reference': order.name, 'operation': 'delete',
                'company_id': order.company_id.id, 'previous_state': order.state,
                'administrator_id': self.env.user.id, 'reason': _('Permanent order deletion'),
                'customer_name': order.customer_name, 'currency_id': order.currency_id.id,
                'order_total': order.amount_total, 'amount_paid': order.amount_paid,
                'advance_received': order.advance_payment, 'remaining_balance': order.remaining_balance,
                'operational_history': snapshot,
            })
            for line in order_lines.filtered('save_as_measurement_template'):
                line._sync_to_customer_measurement_profile()
            order_invoices = invoices.filtered(lambda move: move.tailoring_order_id == order)
            order._prepare_accounting_for_deletion(order_invoices, audit)
            snapshot_data = json.loads(snapshot)
            retained_documents = order_invoices.exists()
            retained_documents |= retained_documents.reversal_move_ids
            snapshot_data['retained_accounting'] = retained_documents.read(
                ['name', 'state', 'amount_total', 'amount_residual', 'currency_id', 'invoice_origin', 'reversed_entry_id'])
            audit.write({'operational_history': json.dumps(snapshot_data, default=str, ensure_ascii=False)})
            # Retain uploaded evidence under its deletion audit, not a dead res_id.
            owners = [('tailoring.order', order.ids), ('tailoring.order.line', order_lines.ids),
                      ('tailoring.order.line.fabric', order_lines.fabric_line_ids.ids),
                      ('tailoring.measurement.line', order_lines.measurement_line_ids.ids),
                      ('tailoring.style.answer', self.env['tailoring.style.answer'].search([('order_line_id', 'in', order_lines.ids)]).ids),
                      ('tailoring.fabric.cutting.history', order_lines.fabric_line_ids.cutting_history_ids.ids)]
            for model, ids in owners:
                attachments = self.env['ir.attachment'].sudo().search([
                    ('res_model', '=', model), ('res_id', 'in', ids),
                ]).with_env(self.env)
                attachments.check_access('write')
                # The audit is deliberately read-only for managers. Elevate only
                # this evidence transfer after checking access to the originals.
                attachments.sudo().write({'res_model': audit._name, 'res_id': audit.id,
                                          'public': False, 'access_token': False})
        retained = invoices.exists()
        retained |= retained.reversal_move_ids
        financial_fields = ['amount_total', 'amount_residual', 'currency_id', 'state']
        ledger_fields = ['account_id', 'partner_id', 'debit', 'credit', 'amount_currency', 'currency_id', 'price_unit']
        self.env.flush_all()
        before_moves = retained.read(financial_fields)
        before_lines = retained.line_ids.read(ledger_fields)
        if lines:
            lines.fabric_line_ids.with_context(skip_fabric_history_check=True).unlink()
            lines.measurement_line_ids.unlink()
            lines.with_context(skip_sync_draft_invoice=True).unlink()
        result = super().unlink()
        self.env.flush_all()
        retained.invalidate_recordset()
        retained.line_ids.invalidate_recordset()
        if retained.read(financial_fields) != before_moves or retained.line_ids.read(ledger_fields) != before_lines:
            raise UserError(_('Deletion changed retained accounting amounts and was rolled back. Review the invoice dependencies in Accounting.'))
        return result

    def _check_admin_reset_access(self):
        if not (self.env.user.has_group('base.group_system') or self.env.user.has_group('nx_tailoring_management.group_tailoring_manager') or self.env.su):
            raise AccessError(_('Only administrators can reset tailoring orders.'))
        self.check_access('write')

    def action_open_reset_wizard(self):
        self.ensure_one()
        self._check_admin_reset_access()
        if self.state == 'pending':
            raise UserError(_('This order is already Pending.'))
        return {
            'type': 'ir.actions.act_window', 'name': _('Reset to Pending'),
            'res_model': 'tailoring.order.reset.wizard', 'view_mode': 'form', 'target': 'new',
            'views': [(self.env.ref('nx_tailoring_management.view_order_reset_wizard').id, 'form')],
            'context': dict(self.env.context, default_order_id=self.id, default_previous_state=self.state, default_operation='reset'),
        }

    def _check_cancel_access(self):
        self.check_access('write')
        if self.state == 'stitching' and not (self.env.user.has_group('base.group_system') or self.env.user.has_group('nx_tailoring_management.group_tailoring_manager') or self.env.su):
            raise AccessError(_('Only administrators can cancel an order after stitching has started.'))
        if self.state not in ('pending', 'stitching'):
            raise UserError(_('Cancellation is allowed only in Pending or Stitching.'))

    def action_cancel(self):
        """Cancel orders directly via backend/RPC, enforcing cancel access permissions."""
        for order in self:
            order._check_cancel_access()
            if order.state == 'cancelled':
                continue
            order._cancel_order(
                reason=_('Order cancelled by %s') % self.env.user.name,
                previous_state=order.state,
            )
        return True

    def action_open_cancel_wizard(self):
        self.ensure_one()
        self._check_cancel_access()
        if self.state == 'cancelled':
            raise UserError(_('This order is already Cancelled.'))
        return {
            'type': 'ir.actions.act_window', 'name': _('Cancel Order'),
            'res_model': 'tailoring.order.reset.wizard', 'view_mode': 'form', 'target': 'new',
            'views': [(self.env.ref('nx_tailoring_management.view_order_reset_wizard').id, 'form')],
            'context': dict(self.env.context, default_order_id=self.id,
                            default_previous_state=self.state, default_operation='cancel'),
        }

    def _cancel_order(self, reason, previous_state):
        self.ensure_one()
        self._check_cancel_access()
        reason = (reason or '').strip()
        if not reason:
            raise UserError(_('Enter a reason for cancelling this order.'))
        lines = self._lock_management_records()
        self._check_cancel_access()
        if self.state != previous_state or self.state == 'cancelled':
            raise UserError(_('The order status changed. Close this dialog and review the order again.'))
        reasons = self._cancellation_blocking_reasons(lines)
        if reasons:
            raise UserError(_('Cannot cancel this order. The following records require a separate correction:')
                            + '\n\n' + '\n'.join(reasons))

        history_items = []
        for line in lines:
            g_name = line.garment_type_id.name or _('Garment')
            for fabric in line.fabric_line_ids:
                f_details = []
                if fabric.fabric_source:
                    f_details.append(dict(fabric._fields['fabric_source'].selection).get(fabric.fabric_source, fabric.fabric_source))
                if fabric.length_received:
                    f_details.append(_('Received: %s %s') % (fabric.length_received, fabric.length_unit or 'm'))
                if fabric.cutter_id:
                    f_details.append(_('Cutter: %s') % fabric.cutter_id.name)
                if fabric.cutting_status:
                    f_details.append(_('Cutting: %s') % fabric.cutting_status)
                if fabric.length_used:
                    f_details.append(_('Used: %s %s') % (fabric.length_used, fabric.length_unit or 'm'))
                if fabric.status:
                    f_details.append(_('Status: %s') % fabric.status)
                detail_str = ', '.join(f_details) if f_details else _('No activity')
                history_items.append(f"{g_name} - {fabric.name}: {detail_str}")

        super(TailoringOrder, self).write({'state': 'cancelled'})
        self.env['tailoring.order.reset.log'].sudo().create({
            'order_id': self.id,
            'order_reference': self.name,
            'operation': 'cancel',
            'previous_state': previous_state,
            'administrator_id': self.env.user.id,
            'reason': reason,
            'operational_history': '\n'.join(history_items) if history_items else False,
        })
        return True

    def _reset_to_pending(self, reason, previous_state):
        """Private entry point: never expose a context flag bypassing workflow."""
        self.ensure_one()
        with self.env.cr.savepoint():
            self._check_admin_reset_access()
            reason = (reason or '').strip()
            if not reason:
                raise UserError(_('Enter a reason for resetting this order.'))
            lines = self._lock_management_records()
            if self.state != previous_state:
                raise UserError(_('The order status changed. Close this dialog and review the order again.'))
            reasons = self._reset_blocking_reasons(lines)
            if reasons:
                raise UserError(_('Cannot reset this order. Please archive it instead or resolve these blockers:')
                                + '\n\n' + '\n'.join(reasons))
            # A guarded exception to the forward-only transition rule. Normal ORM
            # access checks, constraints and computed fields continue to run.
            cutting_snapshot = json.dumps({
                'confirmations': lines.fabric_line_ids.read(['cutting_status', 'cutting_confirmed', 'cutting_confirmed_by', 'cutting_confirmed_date', 'cutter_id', 'tailor_id']),
                'history': lines.fabric_line_ids.cutting_history_ids.read(['cutting_status', 'cutting_date', 'confirmed_by_id', 'cutter_id', 'notes']),
            }, default=str, ensure_ascii=False)
            super(TailoringOrder, self).write({'state': 'pending'})
            lines.fabric_line_ids.filtered(lambda fabric: fabric.cutting_status != 'pending' or fabric.cutting_confirmed).with_context(
                _cutting_reset_token=_ORDER_RESET_TOKEN).action_revoke_cutting()
            self.env['tailoring.order.reset.log'].sudo().create({
                'order_id': self.id,
                'order_reference': self.name,
                'previous_state': previous_state,
                'administrator_id': self.env.user.id,
                'reason': reason,
                'operational_history': cutting_snapshot,
            })
            return True

    # ==========================================
    # FIND OR CREATE CUSTOMER CONTACT
    # ==========================================

    @api.model
    def _find_customer_partner(
        self, customer_name, customer_phone,
        existing_partner=False
    ):
        name = (customer_name or '').strip()
        phone = (customer_phone or '').strip()

        if not name:
            raise UserError('Please enter the customer name.')

        if existing_partner:
            if (
                existing_partner.name == name
                and (existing_partner.phone or '').strip() == phone
            ):
                return existing_partner

        Partner = self.env['res.partner']
        partner = Partner.browse()

        if phone:
            partner = Partner.search([
                ('name', '=', name),
                ('phone', '=', phone),
            ], limit=1)

        if not partner:
            partner = Partner.create({
                'name': name,
                'phone': phone or False,
                'customer_rank': 1,
            })

        return partner

    def _get_customer_partner(self):
        self.ensure_one()
        partner = self._find_customer_partner(
            self.customer_name,
            self.customer_phone,
            self.partner_id,
        )
        if self.partner_id != partner:
            self.with_context(skip_tailoring_partner_sync=True).write({
                'partner_id': partner.id,
            })
        return partner

    # ==========================================
    # THERMAL RECEIPT PRINTING (BROWSER PRINT)
    # ==========================================

    def action_print_counter_receipt(self):
        self.ensure_one()
        if not self.order_line_ids:
            raise UserError('Please add at least one garment before printing receipts.')
        return {
            'type': 'ir.actions.client',
            'tag': 'tailoring_print_receipt',
            'params': {
                'url': f'/tailoring/print/counter/{self.id}',
            }
        }

    def action_print_customer_receipt(self):
        self.ensure_one()
        if not self.order_line_ids:
            raise UserError('Please add at least one garment before printing receipts.')
        return {
            'type': 'ir.actions.client',
            'tag': 'tailoring_print_receipt',
            'params': {
                'url': f'/tailoring/print/customer/{self.id}',
            }
        }

    def action_print_tailor_receipt(self):
        self.ensure_one()
        if not self.order_line_ids:
            raise UserError('Please add at least one garment before printing receipts.')
        for line in self.order_line_ids:
            if not line.measurement_line_ids:
                raise UserError(
                    f'Please enter measurements for {line.garment_type_id.display_name}.'
                )
        return {
            'type': 'ir.actions.client',
            'tag': 'tailoring_print_receipt',
            'params': {
                'url': f'/tailoring/print/tailor/{self.id}',
            }
        }

    def action_print_all_receipts(self):
        self.ensure_one()
        if not self.order_line_ids:
            raise UserError('Please add at least one garment before printing receipts.')
        for line in self.order_line_ids:
            if not line.measurement_line_ids:
                raise UserError(
                    f'Please enter measurements for {line.garment_type_id.display_name}.'
                )
        return {
            'type': 'ir.actions.client',
            'tag': 'tailoring_print_receipt',
            'params': {
                'url': f'/tailoring/print/all/{self.id}',
            }
        }

    # ==========================================
    # CREATE ORDER AND GENERATE SEQUENCE
    # ==========================================

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            company = self.env['res.company'].browse(
                vals.get('company_id') or self.env.context.get('default_company_id') or self.env.company.id)
            company.check_access('read')
            vals.setdefault('currency_id', self._get_tailoring_currency(company).id)
            currency = self.env['res.currency'].with_context(active_test=False).browse(vals['currency_id']).exists()
            if not currency or not currency.active:
                raise UserError(_('Choose an active tailoring currency before creating an order.'))
            if 'stitching_started' in vals:
                raise AccessError(_('Stitching history is recorded automatically.'))
            if vals.get('state') in ('done', 'delivered'):
                vals['stitching_started'] = True
            if vals.get('customer_phone'):
                vals['customer_phone'] = normalize_customer_phone(vals['customer_phone'])
            if vals.get('state') == 'cancelled':
                raise UserError(_('Use Cancel Order and provide a reason.'))
            if vals.get('state') == 'delivered' or self.env.context.get('default_state') == 'delivered':
                raise UserError(_('Create a Pending order and use the paid delivery workflow.'))
            if vals.get('state') == 'stitching' or self.env.context.get('default_state') == 'stitching':
                raise UserError(_('Create a Pending order and use Start Stitching after confirming measurements and cutting.'))
            elif vals.get('delivered_at'):
                raise UserError(_('Actual delivery time is recorded by the delivery action.'))
            if vals.get('name', 'New') == 'New':
                vals['name'] = (
                    self.env['ir.sequence'].next_by_code('tailoring.order') or 'New'
                )

            if vals.get('customer_name'):
                partner = self._find_customer_partner(
                    vals.get('customer_name'),
                    vals.get('customer_phone'),
                    self.env['res.partner'].browse(vals.get('partner_id')).exists(),
                )
                vals['partner_id'] = partner.id

            if not vals.get('garment_type_id'):
                if vals.get('order_line_ids'):
                    for cmd in vals['order_line_ids']:
                        if isinstance(cmd, (list, tuple)) and len(cmd) >= 3 and isinstance(cmd[2], dict) and cmd[2].get('garment_type_id'):
                            vals['garment_type_id'] = cmd[2]['garment_type_id']
                            break
                if not vals.get('garment_type_id'):
                    gender = vals.get('gender') or 'gents'
                    default_garment = self.env['tailoring.garment.type'].search([('gender', 'in', (gender, 'both'))], limit=1)
                    if default_garment:
                        vals['garment_type_id'] = default_garment.id

        orders = super().create(vals_list)

        for order in orders:
            if order.order_line_ids and not order.invoice_id and not self.env.context.get('skip_auto_invoice'):
                order.action_create_invoice()

        return orders

    # ==========================================
    # UPDATE CUSTOMER AND HANDLE NEW GARMENTS
    # ==========================================

    def write(self, vals):
        if 'currency_id' in vals and any(order.currency_id.id != vals['currency_id'] for order in self):
            raise UserError(_('A saved order’s currency cannot be changed. Create a new order in the required currency; historical amounts are preserved.'))
        if 'company_id' in vals and any(order.company_id.id != vals['company_id'] for order in self):
            raise UserError(_('A saved order cannot be transferred to another company. Create a new order in that company.'))
        if 'stitching_started' in vals:
            raise AccessError(_('Stitching history cannot be changed manually.'))
        vals = dict(vals)
        if vals.get('state') in ('stitching', 'done', 'delivered'):
            vals['stitching_started'] = True
        if 'customer_phone' in vals and vals.get('customer_phone'):
            vals['customer_phone'] = normalize_customer_phone(vals['customer_phone'])
        if vals.get('state') == 'stitching':
            self._lock_management_records()
        if vals.get('state') == 'delivered':
            self._lock_management_records()
            invoices = self.sudo().invoice_id
            if invoices:
                self.env.cr.execute(SQL('SELECT id FROM account_move WHERE id = ANY(%s) ORDER BY id FOR UPDATE', invoices.ids))
                self.env.cr.execute(SQL('SELECT id FROM account_move_line WHERE move_id = ANY(%s) ORDER BY id FOR UPDATE', invoices.ids))
                invoices.invalidate_recordset()
        if 'delivered_at' in vals:
            raise UserError(_('Actual delivery time is preserved automatically.'))
        if (
            not self.env.context.get('skip_tailoring_partner_sync')
            and ('customer_name' in vals or 'customer_phone' in vals)
        ):
            for order in self:
                if order.invoice_id:
                    new_name = (vals.get('customer_name', order.customer_name) or '').strip()
                    new_phone = (vals.get('customer_phone', order.customer_phone) or '').strip()
                    if (
                        new_name != (order.customer_name or '').strip()
                        or new_phone != (order.customer_phone or '').strip()
                    ):
                        raise UserError(
                            'This order already has an invoice. '
                            'Review its linked customer before changing customer details.'
                        )

        if 'state' in vals:
            allowed_next = {
                'pending': 'stitching',
                'stitching': 'done',
                'done': 'delivered',
            }
            state_labels = dict(self._fields['state'].selection)
            for order in self:
                if vals['state'] != order.state:
                    expected = allowed_next.get(order.state)
                    if vals['state'] != expected:
                        if not expected:
                            raise UserError(
                                f"Order {order.name} is already '{state_labels.get(order.state, order.state)}' and cannot be moved to another stage."
                            )
                        raise UserError(
                            f"Stage skipping is not allowed. Order {order.name} is currently '{state_labels.get(order.state, order.state)}' "
                            f"and can only be moved to '{state_labels.get(expected, expected)}'. "
                            f"Workflow must follow: Pending → Stitching → Done → Delivered."
                        )

        skip_stitching = self.env.context.get('skip_stitching_validation') and (
            self.env.su or self.env.user.has_group('base.group_system')
        )
        if vals.get('state') == 'stitching':
            if skip_stitching:
                self._validate_stitching_cutting()
            else:
                self._validate_stitching_readiness()
        if vals.get('state') == 'delivered':
            self._validate_delivery_payment()
        result = super().write(vals)
        if vals.get('state') == 'stitching':
            if skip_stitching:
                self._validate_stitching_cutting()
            else:
                self._validate_stitching_readiness()
        if vals.get('state') == 'delivered':
            # Validate the final values too: an RPC may include invoice/line changes.
            self._validate_delivery_payment()
            for order in self.filtered(lambda order: not order.delivered_at):
                super(TailoringOrder, order).write({'delivered_at': fields.Datetime.now()})

        if self.env.context.get('skip_tailoring_partner_sync'):
            return result

        if 'customer_name' in vals or 'customer_phone' in vals:
            for order in self:
                partner = order._find_customer_partner(
                    order.customer_name,
                    order.customer_phone,
                    order.partner_id,
                )
                if order.partner_id != partner:
                    order.with_context(skip_tailoring_partner_sync=True).write({
                        'partner_id': partner.id,
                    })

        if 'order_line_ids' in vals or 'price' in vals:
            for order in self:
                if order.order_line_ids and not order.invoice_id and not self.env.context.get('skip_auto_invoice'):
                    order.action_create_invoice()
                elif order.invoice_id and order.invoice_id.state == 'draft':
                    order._sync_draft_invoice()

        return result

    # ==========================================
    # CREATE CUSTOMER INVOICE
    # ==========================================

    def _sync_draft_invoice(self):
        self.ensure_one()
        invoice = self.invoice_id
        if not invoice or invoice.state != 'draft':
            return
        partner = self._get_customer_partner()
        if invoice.partner_id != partner:
            invoice.partner_id = partner.id

        # Preserve any manual invoice lines not linked to this tailoring order
        manual_lines_data = []
        for ml in invoice.invoice_line_ids:
            if not ml.tailoring_line_id and f"Order {self.name}" not in (ml.name or ''):
                manual_lines_data.append({
                    'product_id': ml.product_id.id,
                    'name': ml.name,
                    'quantity': ml.quantity,
                    'price_unit': ml.price_unit,
                    'tax_ids': [Command.set(ml.tax_ids.ids)],
                })

        new_lines_commands = [Command.clear()]
        for line in self.order_line_ids:
            price_unit = line.price_unit
            if price_unit <= 0.0 and self.price > 0.0 and len(self.order_line_ids) == 1:
                price_unit = self.price
                line.with_context(skip_sync_draft_invoice=True).price_unit = self.price

            product = line.garment_type_id.product_id
            if not product and hasattr(line.garment_type_id, '_get_or_create_service_product'):
                product = line.garment_type_id._get_or_create_service_product()

            if product:
                new_lines_commands.append(Command.create({
                    'product_id': product.id,
                    'name': f'{line.garment_type_id.display_name} - Order {self.name}',
                    'quantity': line.quantity,
                    'price_unit': price_unit,
                    'tailoring_line_id': line.id,
                }))

        for ml_data in manual_lines_data:
            new_lines_commands.append(Command.create(ml_data))

        invoice.with_context(skip_sync_draft_invoice=True).write({
            'invoice_line_ids': new_lines_commands,
        })

    def action_create_invoice(self):
        self.ensure_one()
        self.check_access('write')
        if self.company_id not in self.env.companies:
            raise AccessError(_('Select the order company before creating its invoice.'))

        # Serialize concurrent invoice creation requests using PostgreSQL row-level lock
        self.env.cr.execute(SQL('SELECT id FROM tailoring_order WHERE id = %s FOR UPDATE', self.id))
        self.invalidate_recordset(['invoice_id'])

        if self.state == 'cancelled':
            raise UserError(_('Reset an eligible Cancelled order before creating an invoice.'))

        if not self.invoice_id:
            existing_invoice = self.env['account.move'].sudo().search([
                ('tailoring_order_id', '=', self.id),
                ('state', '!=', 'cancel'),
            ], limit=1)
            if existing_invoice:
                self.with_context(skip_tailoring_partner_sync=True).write({'invoice_id': existing_invoice.id})

        if self.invoice_id:
            if self.invoice_id.state == 'draft':
                self._sync_draft_invoice()
                return {
                    'type': 'ir.actions.act_window',
                    'name': 'Customer Invoice',
                    'res_model': 'account.move',
                    'view_mode': 'form',
                    'res_id': self.invoice_id.id,
                    'target': 'current',
                }
            raise UserError('An invoice is already linked to this order.')

        if not self.order_line_ids:
            raise UserError('Add at least one garment before creating an invoice.')

        partner = self._get_customer_partner()
        invoice_lines = []

        for line in self.order_line_ids:
            product = line.garment_type_id.product_id
            if not product and hasattr(line.garment_type_id, '_get_or_create_service_product'):
                product = line.garment_type_id._get_or_create_service_product()
            if not product:
                raise UserError(
                    f'Configure a Stitching Service Product for garment type: {line.garment_type_id.display_name}'
                )

            if line.quantity <= 0:
                raise UserError('Garment quantity must be greater than zero.')

            price_unit = line.price_unit
            if price_unit <= 0.0 and self.price > 0.0 and len(self.order_line_ids) == 1:
                price_unit = self.price
                line.price_unit = self.price

            if price_unit < 0:
                raise UserError('Stitching price cannot be negative.')

            invoice_lines.append(
                Command.create({
                    'product_id': product.id,
                    'name': f'{line.garment_type_id.display_name} - Order {self.name}',
                    'quantity': line.quantity,
                    'price_unit': price_unit,
                    'tailoring_line_id': line.id,
                })
            )

        invoice_vals = {
            'company_id': self.company_id.id,
            'move_type': 'out_invoice',
            'partner_id': partner.id,
            'invoice_date': fields.Date.context_today(self),
            'invoice_origin': self.name,
            'ref': self.name,
            'tailoring_order_id': self.id,
            'invoice_line_ids': invoice_lines,
        }
        order_curr = self.currency_id or self.company_id.currency_id
        if order_curr:
            invoice_vals['currency_id'] = order_curr.id

        invoice = self.env['account.move'].with_company(self.company_id).create(invoice_vals)

        self.with_context(skip_tailoring_partner_sync=True).write({
            'invoice_id': invoice.id,
        })

        return {
            'type': 'ir.actions.act_window',
            'name': 'Customer Invoice',
            'res_model': 'account.move',
            'view_mode': 'form',
            'res_id': invoice.id,
            'target': 'current',
        }

    # ==========================================
    # VIEW CUSTOMER INVOICE
    # ==========================================

    def action_view_invoice(self):
        self.ensure_one()

        if not self.invoice_id:
            raise UserError('No invoice has been created for this order.')

        return {
            'type': 'ir.actions.act_window',
            'name': 'Customer Invoice',
            'res_model': 'account.move',
            'view_mode': 'form',
            'res_id': self.invoice_id.id,
            'target': 'current',
        }

    def action_register_payment(self):
        """Open payment register wizard for the linked invoice directly from tailoring order."""
        self.ensure_one()
        self.check_access('write')
        if not self.invoice_id:
            self.action_create_invoice()
        self.invoice_id.check_access('write')
        if self.invoice_id.company_id != self.company_id:
            raise UserError(_('The invoice must belong to the order company.'))
        if self.invoice_id.state == 'draft':
            self.invoice_id.action_post()
        return {
            'name': _('Register Payment'),
            'res_model': 'account.payment.register',
            'view_mode': 'form',
            'views': [[False, 'form']],
            'target': 'new',
            'type': 'ir.actions.act_window',
            'context': {
                'active_model': 'account.move',
                'active_ids': self.invoice_id.ids,
            },
        }


class TailoringOrderResetLog(models.Model):
    _name = 'tailoring.order.reset.log'
    _description = 'Tailoring Order Management History'
    _order = 'performed_at desc, id desc'
    _rec_name = 'reason'

    operation = fields.Selection([('reset', 'Reset to Pending'), ('cancel', 'Cancel Order'), ('delete', 'Delete Order')],
                                 default='reset', required=True, readonly=True)
    order_id = fields.Many2one('tailoring.order', required=False, ondelete='set null', index=True)
    order_reference = fields.Char(string='Order Reference', readonly=True, index=True)
    previous_state = fields.Selection(
        selection=lambda self: self.env['tailoring.order']._fields['state'].selection,
        required=True, readonly=True,
    )
    administrator_id = fields.Many2one('res.users', string='Performed By', required=True, readonly=True, ondelete='restrict')
    performed_at = fields.Datetime(required=True, readonly=True, default=fields.Datetime.now)
    reason = fields.Text(required=True, readonly=True)
    operational_history = fields.Text(string='Operational History', readonly=True)
    company_id = fields.Many2one('res.company', readonly=True, index=True)
    customer_name = fields.Char(readonly=True)
    currency_id = fields.Many2one('res.currency', readonly=True)
    order_total = fields.Monetary(readonly=True)
    amount_paid = fields.Monetary(readonly=True)
    advance_received = fields.Monetary(readonly=True)
    remaining_balance = fields.Monetary(readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('order_id'):
                vals['company_id'] = self.env['tailoring.order'].browse(vals['order_id']).company_id.id
        return super().create(vals_list)
