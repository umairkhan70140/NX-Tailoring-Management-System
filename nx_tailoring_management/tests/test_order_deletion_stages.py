"""Deletion reverses a sale, never erases its accounting or reusable history."""
import json
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged('post_install', '-at_install', 'order_deletion_stages')
class TestOrderDeletionStages(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.income = cls.env['account.account'].create({'name': 'Delete income', 'code': 'NXDEL700', 'account_type': 'income'})
        cls.receivable = cls.env['account.account'].create({'name': 'Delete receivable', 'code': 'NXDEL110', 'account_type': 'asset_receivable', 'reconcile': True})
        cls.cash = cls.env['account.account'].create({'name': 'Delete bank', 'code': 'NXDEL100', 'account_type': 'asset_cash'})
        cls.sales = cls.env['account.journal'].create({'name': 'Deletion sales', 'code': 'NXDS', 'type': 'sale', 'default_account_id': cls.income.id})
        cls.bank = cls.env['account.journal'].create({'name': 'Deletion bank', 'code': 'NXDB', 'type': 'bank', 'default_account_id': cls.cash.id})
        cls.bank.inbound_payment_method_line_ids.payment_account_id = cls.cash
        product = cls.env['product.product'].create({'name': 'Deletion tailoring', 'type': 'service', 'property_account_income_id': cls.income.id})
        cls.garment = cls.env['tailoring.garment.type'].create({'name': 'Deletion test garment', 'gender': 'both', 'product_id': product.id})
        cls.tailor = cls.env['tailoring.tailor'].create({'name': 'Deletion test tailor'})
        cls.cutter = cls.env['tailoring.cutter'].create({'name': 'Deletion test cutter'})
        cls.staff = new_test_user(cls.env, login='nx_delete_stage_staff', groups='base.group_user,nx_tailoring_management.group_tailoring_user')

    def order(self, invoice=False):
        order = self.env['tailoring.order'].with_context(default_journal_id=self.sales.id).create({
            'customer_name': 'Deletion stages customer', 'customer_phone': '03001234567', 'gender': 'both',
            'delivery_date': fields.Date.today(),
        })
        self.env['tailoring.order.line'].create({'order_id': order.id, 'garment_type_id': self.garment.id,
                                                'price_unit': 3000, 'tailor_id': self.tailor.id})
        if invoice:
            order.partner_id.property_account_receivable_id = self.receivable
            order.with_context(default_journal_id=self.sales.id).action_create_invoice()
            order.invoice_id.invoice_line_ids.tax_ids = [Command.clear()]
        return order

    def confirm(self, orders):
        action = orders.action_open_deletion_wizard()
        return orders.env['tailoring.order.reset.wizard'].browse(action['res_id']).action_confirm_delete()

    def start(self, order):
        order.fabric_line_ids.cutter_id = self.cutter
        order.fabric_line_ids.action_confirm_cutting_completed()
        order.action_start_stitching()

    def pay(self, order, amount):
        return self.env['account.payment.register'].with_context(active_model='account.move', active_ids=order.invoice_id.ids).create({
            'journal_id': self.bank.id, 'amount': amount,
        })._create_payments()

    def test_production_stage_matrix_preserves_audit(self):
        # Odoo has no separate Draft selection: a new unscheduled Pending order is its draft.
        for state in ('new', 'pending', 'cutting', 'cut', 'stitching', 'done', 'delivered', 'cancelled'):
            with self.subTest(state=state):
                order = self.order(invoice=state == 'delivered')
                if state == 'new':
                    order.delivery_date = False
                if state == 'cutting':
                    order.fabric_line_ids.write({'cutting_status': 'in_progress', 'cutter_id': self.cutter.id})
                if state == 'cut':
                    order.fabric_line_ids.cutter_id = self.cutter
                    order.fabric_line_ids.action_confirm_cutting_completed()
                if state in ('stitching', 'done', 'delivered'):
                    self.start(order)
                if state in ('done', 'delivered'):
                    order.action_mark_done()
                if state == 'delivered':
                    order.invoice_id.action_post()
                    self.pay(order, 3000)
                    order.action_mark_delivered()
                if state == 'cancelled':
                    order.action_cancel()
                lines, fabrics, partner, reference = order.order_line_ids, order.fabric_line_ids, order.partner_id, order.name
                history_count = len(fabrics.cutting_history_ids)
                self.confirm(order)
                self.assertFalse(order.exists())
                self.assertFalse(lines.exists())
                self.assertFalse(fabrics.exists())
                self.assertTrue(partner.exists())
                log = self.env['tailoring.order.reset.log'].search([('order_reference', '=', reference), ('operation', '=', 'delete')])
                self.assertEqual(len(log), 1)
                self.assertFalse(log.order_id)
                self.assertEqual(log.administrator_id, self.env.user)
                self.assertEqual(log.company_id, self.env.company)
                self.assertEqual(len(json.loads(log.operational_history)['cutting_history']), history_count)

    def test_payment_matrix_preserves_money_and_reconciliations(self):
        for paid in (0, 500, 1000, 3000):
            with self.subTest(paid=paid):
                order = self.order(invoice=True)
                invoice = order.invoice_id
                invoice.action_post()
                payments = self.pay(order, paid) if paid else self.env['account.payment']
                before = payments.read(['amount', 'state', 'move_id', 'partner_id'])
                invoice_name = invoice.name
                self.confirm(order)
                self.assertTrue(invoice.exists())
                self.assertEqual(invoice.state, 'posted')
                self.assertEqual(invoice.name, invoice_name)
                self.assertEqual(invoice.amount_total, 3000)
                self.assertFalse(invoice.tailoring_order_id)
                self.assertFalse(invoice.line_ids.tailoring_line_id)
                self.assertEqual(invoice.amount_residual, 0)
                self.assertEqual(payments.read(['amount', 'state', 'move_id', 'partner_id']), before)
                credit = invoice.reversal_move_ids
                self.assertEqual(len(credit), 1)
                self.assertEqual(credit.state, 'posted')
                self.assertEqual(credit.amount_total, 3000)
                self.assertEqual(credit.amount_residual, paid)
                self.assertTrue(invoice.invoice_origin)

    def test_advance_and_draft_invoice(self):
        order = self.order(invoice=True)
        invoice = order.invoice_id
        order.advance_payment = 1000
        ref = order.name
        self.confirm(order)
        self.assertFalse(invoice.exists())
        audit = self.env['tailoring.order.reset.log'].search([('order_reference', '=', ref), ('operation', '=', 'delete')])
        self.assertEqual(audit.advance_received, 1000)
        self.assertEqual(audit.order_total, 3000)

    def test_confirmation_permissions_and_cross_company(self):
        order = self.order()
        with self.assertRaisesRegex(UserError, 'Confirm permanent deletion'):
            order.unlink()
        with self.assertRaisesRegex(UserError, 'Confirm permanent deletion'):
            order.with_context(_order_deletion_token=True).unlink()
        with self.assertRaises(AccessError):
            order.with_user(self.staff).action_open_deletion_wizard()
        with self.assertRaises(AccessError):
            order.with_user(self.staff).unlink()
        company = self.env['res.company'].create({'name': 'Other deletion company'})
        other = self.env['tailoring.order'].with_company(company).create({'customer_name': 'Other', 'customer_phone': '03001234567', 'gender': 'both'})
        user = new_test_user(self.env, login='nx_delete_stage_manager', groups='base.group_system,nx_tailoring_management.group_tailoring_manager', company_id=self.env.company.id)
        with self.assertRaises(AccessError):
            other.with_user(user).with_context(allowed_company_ids=[self.env.company.id]).action_open_deletion_wizard()
        self.assertTrue(other.exists())

    def test_batch_failure_rolls_back_credit_notes_and_all_deletions(self):
        first, second = self.order(invoice=True), self.order(invoice=True)
        (first | second).invoice_id.action_post()
        invoices = (first | second).invoice_id
        fabric_class = type(self.env['tailoring.order.line.fabric'])
        with patch.object(fabric_class, 'unlink', side_effect=UserError('Simulated dependent deletion failure')):
            with self.assertRaisesRegex(UserError, 'Simulated dependent'):
                self.confirm(first | second)
        self.assertTrue(first.exists() and second.exists())
        self.assertFalse(invoices.reversal_move_ids)
        self.assertEqual(invoices.tailoring_order_id, first | second)
        self.assertFalse(self.env['tailoring.order.reset.log'].search([('operation', '=', 'delete'), ('order_id', 'in', (first | second).ids)]))

    def test_shared_reusable_measurements_and_attachments_survive(self):
        order = self.order()
        line = order.order_line_ids
        definition = self.env['tailoring.measurement.type'].create({'name': 'Deletion measurement', 'unit': 'inch'})
        self.garment.measurement_type_ids = [Command.link(definition.id)]
        self.env['tailoring.measurement.line'].create({'order_line_id': line.id, 'measurement_type_id': definition.id, 'value_input': '34 1/2'})
        profile = line._sync_to_customer_measurement_profile()
        other = self.order()
        other.order_line_ids.measurement_source_line_id = line
        other.order_line_ids.measurement_line_ids.write({'value_input': '34 1/2', 'measurement_2': chr(34)})
        other_values = other.order_line_ids.measurement_line_ids.read(['value', 'input_text', 'measurement_2'])
        attachment = self.env['ir.attachment'].create({'name': 'Deletion evidence', 'res_model': order._name, 'res_id': order.id, 'datas': 'YWJj'})
        ref = order.name
        self.confirm(order)
        self.assertTrue(profile.exists())
        self.assertTrue(other.exists())
        self.assertFalse(other.order_line_ids.measurement_source_line_id)
        self.assertEqual(other.order_line_ids.measurement_line_ids.read(['value', 'input_text', 'measurement_2']), other_values)
        self.assertFalse(profile.source_line_id)
        self.assertEqual(profile.source_order_reference, ref)
        self.assertEqual(attachment.res_model, 'tailoring.order.reset.log')
        self.assertTrue(self.env[attachment.res_model].browse(attachment.res_id).exists())

    def test_accounting_failure_is_atomic(self):
        order = self.order(invoice=True)
        invoice = order.invoice_id
        invoice.action_post()
        with patch.object(type(invoice), 'action_post', side_effect=UserError('Accounting locked')):
            with self.assertRaisesRegex(UserError, 'Accounting locked'):
                self.confirm(order)
        self.assertTrue(order.exists())
        self.assertEqual(invoice.tailoring_order_id, order)
        self.assertFalse(invoice.reversal_move_ids)

    def test_existing_credit_note_blocks_duplicate_reversal(self):
        order = self.order(invoice=True)
        invoice = order.invoice_id
        invoice.action_post()
        credit = invoice._reverse_moves([{'date': fields.Date.today()}])
        credit.action_post()
        with self.assertRaisesRegex(UserError, 'already has a credit note'):
            self.confirm(order)
        self.assertTrue(order.exists())
        self.assertEqual(invoice.reversal_move_ids, credit)

    def test_no_accounting_permission_cannot_erase_invoice(self):
        order = self.order(invoice=True)
        invoice = order.invoice_id
        manager = new_test_user(self.env, login='nx_delete_stage_no_accounting', groups='base.group_user,nx_tailoring_management.group_tailoring_manager')
        with self.assertRaises(AccessError):
            self.confirm(order.with_user(manager))
        self.assertTrue(order.exists())
        self.assertEqual(order.invoice_id, invoice)

    def test_deleted_order_audit_keeps_company_isolation(self):
        order = self.order()
        reference = order.name
        self.confirm(order)
        audit = self.env['tailoring.order.reset.log'].search([('order_reference', '=', reference), ('operation', '=', 'delete')])
        company = self.env['res.company'].create({'name': 'Audit other company'})
        manager = new_test_user(self.env, login='nx_delete_audit_other_company', groups='base.group_user,nx_tailoring_management.group_tailoring_manager', company_id=company.id)
        self.assertFalse(self.env['tailoring.order.reset.log'].with_user(manager).with_context(allowed_company_ids=[company.id]).search([('id', '=', audit.id)]))
