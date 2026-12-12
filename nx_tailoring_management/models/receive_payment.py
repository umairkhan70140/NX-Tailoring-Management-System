"""Receive cash through Odoo's existing payment registration and reconciliation."""
import math
import uuid
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class ReceivePaymentOrder(models.Model):
    _inherit = 'tailoring.order'

    def action_receive_payment(self, amount):
        self.ensure_one()
        self.check_access('write')
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not math.isfinite(amount) or amount <= 0:
            raise UserError(_('Enter a positive Amount Received Now.'))
        if self.company_id not in self.env.companies:
            raise UserError(_('Select the order company before registering payment.'))
        if self.state in ('cancelled', 'delivered'):
            raise UserError(_('Payments cannot be received on cancelled or delivered orders.'))
        if self.invoice_id.state == 'draft' and self.advance_payment:
            raise UserError(_('The historical advance has not been reconciled. Reconcile it in Accounting before receiving an additional amount.'))
        with self.env.cr.savepoint():
            action = self.action_register_payment()
            invoice = self.invoice_id
            converted = self.currency_id._convert(amount, invoice.currency_id, self.company_id, fields.Date.context_today(self))
            if invoice.currency_id.compare_amounts(converted, invoice.amount_residual) > 0:
                raise UserError(_('Amount Received Now cannot exceed the unpaid invoice balance.'))
            action['context'].update(default_amount=converted, default_currency_id=invoice.currency_id.id, dont_redirect_to_payments=True)
            return action

    def action_auto_receive_payment(self, amount, token, as_advance=False):
        """Confirm one completed input through the existing accounting wizard."""
        self.ensure_one()
        self.check_access('write')
        if self.company_id not in self.env.companies:
            raise UserError(_('Select the order company before receiving payment.'))
        try:
            token = str(uuid.UUID(token))
        except (ValueError, TypeError, AttributeError):
            raise UserError(_('The receipt identifier is invalid. Refresh the order and retry.'))
        if isinstance(amount, bool) or not isinstance(amount, (float, int)) or not math.isfinite(amount) or amount <= 0:
            raise UserError(_('Enter a positive Amount Received Now.'))
        self.env.flush_all()
        self.env.cr.execute('SELECT id FROM tailoring_order WHERE id=%s FOR UPDATE', (self.id,))
        self.invalidate_recordset()
        previous = self.env['account.payment'].search([('tailoring_receipt_token', '=', token)], limit=1)
        if previous:
            previous.check_access('read')
            paid = previous.currency_id._convert(previous.amount, self.currency_id, self.company_id, previous.date)
            if (self.invoice_id not in previous.reconciled_invoice_ids or previous.company_id != self.company_id
                    or self.currency_id.compare_amounts(paid, amount)):
                raise UserError(_('This receipt identifier was already used for another payment. Refresh the order before entering a new receipt.'))
            return {'payment_ids': previous.ids}
        if self.state in ('cancelled', 'delivered'):
            raise UserError(_('Payments cannot be received on cancelled or delivered orders.'))
        if as_advance and (self.advance_payment or self.amount_paid or self.currency_id.compare_amounts(amount, self.amount_total) > 0):
            raise UserError(_('The initial advance has already been recorded or exceeds the order total. Use Amount Received Now for later payments.'))
        journal = self.company_id.tailoring_receipt_journal_id
        if not journal:
            journals = self.env['account.journal'].search([
                ('company_id', '=', self.company_id.id), ('type', 'in', ['cash', 'bank'])])
            journals = journals.filtered(lambda j: j.inbound_payment_method_line_ids.filtered(lambda m: m.payment_method_id.code == 'manual'))
            if len(journals) != 1:
                raise UserError(_('Configure the Automatic Receipt Journal in Tailoring Settings before receiving payment.'))
            journal = journals
        journal.check_access('read')
        methods = journal.inbound_payment_method_line_ids.filtered(lambda m: m.payment_method_id.code == 'manual')
        if journal.company_id != self.company_id or journal.type not in ('cash', 'bank') or len(methods) != 1:
            raise UserError(_('Configure one manual incoming payment method on the order company receipt journal.'))
        with self.env.cr.savepoint():
            action = self.action_receive_payment(amount)
            values = {'journal_id': journal.id, 'payment_method_line_id': methods.id,
                      'amount': action['context']['default_amount'],
                      'currency_id': self.invoice_id.currency_id.id,
                      'payment_date': fields.Date.context_today(self), 'payment_difference_handling': 'open'}
            wizard = self.env['account.payment.register'].with_context(**action['context']).create(values)
            payments = wizard._create_payments()
            if len(payments) != 1:
                raise UserError(_('A receipt must create exactly one accounting payment.'))
            if as_advance and not self.advance_payment:
                self.write({'advance_payment': amount})
            super(TailoringReceiptPayment, payments).write({'tailoring_receipt_token': token})
            return {'payment_ids': payments.ids}


class TailoringReceiptCompany(models.Model):
    _inherit = 'res.company'

    tailoring_receipt_journal_id = fields.Many2one(
        'account.journal', string='Automatic Receipt Journal', check_company=True,
        domain="[('company_id', '=', id), ('type', 'in', ['cash', 'bank'])]")


class TailoringReceiptSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    tailoring_receipt_journal_id = fields.Many2one(
        related='company_id.tailoring_receipt_journal_id', readonly=False,
        domain="[('company_id', '=', company_id), ('type', 'in', ['cash', 'bank'])]")


class TailoringReceiptPayment(models.Model):
    _inherit = 'account.payment'

    tailoring_receipt_token = fields.Char(copy=False, readonly=True, index=True)
    _tailoring_receipt_token_unique = models.Constraint(
        'UNIQUE(tailoring_receipt_token)', 'This receipt has already been registered.')

    @api.model_create_multi
    def create(self, vals_list):
        if any('tailoring_receipt_token' in vals for vals in vals_list):
            raise UserError(_('Receipt identifiers are managed by the server.'))
        return super().create(vals_list)

    def write(self, vals):
        if 'tailoring_receipt_token' in vals:
            raise UserError(_('Receipt identifiers are managed by the server.'))
        return super().write(vals)


class TailoringPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    tailoring_created_payment_ids = fields.Many2many('account.payment', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        if any('tailoring_created_payment_ids' in vals for vals in vals_list):
            raise UserError(_('Payment completion is managed by the server.'))
        return super().create(vals_list)

    def write(self, vals):
        if 'tailoring_created_payment_ids' in vals:
            raise UserError(_('Payment completion is managed by the server.'))
        return super().write(vals)

    def _create_payments(self):
        self.ensure_one()
        invoices = self.line_ids.move_id
        orders = invoices.tailoring_order_id
        if not orders:
            return super()._create_payments()
        self.check_access('write')
        invoices.check_access('write')
        if len(invoices) != 1 or len(orders) != 1 or invoices.company_id not in self.env.companies:
            raise UserError(_('Register tailoring payments for one invoice in an allowed company at a time.'))
        # Serialize confirmation retries and simultaneous receipts for this invoice.
        self.env.cr.execute('SELECT id FROM account_payment_register WHERE id=%s FOR UPDATE', (self.id,))
        self.invalidate_recordset(['tailoring_created_payment_ids'])
        if self.tailoring_created_payment_ids:
            return self.tailoring_created_payment_ids
        self.env.cr.execute('SELECT id FROM account_move WHERE id=%s FOR UPDATE', (invoices.id,))
        invoices.invalidate_recordset(['amount_residual', 'payment_state'])
        available = invoices.currency_id._convert(invoices.amount_residual, self.currency_id, invoices.company_id, self.payment_date)
        if not math.isfinite(self.amount) or self.currency_id.compare_amounts(self.amount, 0) <= 0 or self.currency_id.compare_amounts(self.amount, available) > 0:
            raise UserError(_('Receive a positive payment no greater than the unpaid invoice balance.'))
        if self.payment_difference_handling != 'open':
            raise UserError(_('Keep the unpaid balance open when receiving a tailoring payment.'))
        before_residual = invoices.amount_residual
        initial = invoices.currency_id.compare_amounts(before_residual, invoices.amount_total) == 0
        with self.env.cr.savepoint():
            payments = super()._create_payments()
            if invoices.currency_id.compare_amounts(invoices.amount_residual, before_residual) >= 0:
                raise UserError(_('The payment was not reconciled. Configure the journal receipt account and payment method before retrying.'))
            super(TailoringPaymentRegister, self).write({'tailoring_created_payment_ids': [(6, 0, payments.ids)]})
            amount = self.currency_id._convert(self.amount, orders.currency_id, orders.company_id, self.payment_date)
            if (initial and not orders.advance_payment and invoices.amount_residual > 0
                    and orders.currency_id.compare_amounts(amount, orders.amount_total) <= 0):
                orders.write({'advance_payment': amount})
            return payments
