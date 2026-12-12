from lxml import etree

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged('post_install', '-at_install', 'delivery_payment')
class TestDeliveryPayment(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Order = cls.env['tailoring.order']
        cls.customer = cls.env['res.partner'].create({
            'name': 'Delivery payment customer', 'phone': '03001114567', 'is_tailoring_customer': True})
        cls.income = cls.env['account.account'].create({'name': 'Delivery income', 'code': 'NXDP700', 'account_type': 'income'})
        cls.receivable = cls.env['account.account'].create({'name': 'Delivery receivable', 'code': 'NXDP110', 'account_type': 'asset_receivable', 'reconcile': True})
        cls.cash = cls.env['account.account'].create({'name': 'Delivery bank', 'code': 'NXDP100', 'account_type': 'asset_cash'})
        cls.sales = cls.env['account.journal'].create({'name': 'Delivery sales', 'code': 'NDPS', 'type': 'sale', 'default_account_id': cls.income.id})
        cls.bank = cls.env['account.journal'].create({'name': 'Delivery bank', 'code': 'NDPB', 'type': 'bank', 'default_account_id': cls.cash.id})
        cls.bank.inbound_payment_method_line_ids.payment_account_id = cls.cash
        cls.customer.property_account_receivable_id = cls.receivable
        cls.product = cls.env['product.product'].create({'name': 'Delivery service', 'type': 'service', 'property_account_income_id': cls.income.id, 'taxes_id': [Command.clear()]})
        cls.measurement = cls.env['tailoring.measurement.type'].create({'name': 'Delivery chest', 'unit': 'inch'})
        cls.garment = cls.env['tailoring.garment.type'].create({'name': 'Delivery garment', 'gender': 'both', 'product_id': cls.product.id, 'measurement_type_ids': [Command.set(cls.measurement.ids)]})
        cls.env['tailoring.garment.fabric.requirement'].create({'garment_type_id': cls.garment.id, 'component_name': 'Delivery main fabric', 'suggested_length': 4})
        cls.fabric_type = cls.env['tailoring.fabric.type'].create({'name': 'Delivery test fabric type'})
        cls.cutter = cls.env['tailoring.cutter'].create({'name': 'Delivery test cutter'})
        cls.tailor = cls.env['tailoring.tailor'].create({'name': 'Delivery test tailor'})
        cls.staff = new_test_user(cls.env, login='nx_delivery_payment_staff', groups='base.group_user,nx_tailoring_management.group_tailoring_user')

    def order(self, posted=True, advance=2000):
        order = self.Order.with_context(default_journal_id=self.sales.id).create({
            'partner_id': self.customer.id, 'gender': 'both', 'delivery_date': fields.Date.today(),
            'order_line_ids': [Command.create({'garment_type_id': self.garment.id, 'quantity': 1, 'price_unit': 5000, 'tailor_id': self.tailor.id})],
            'advance_payment': advance})
        order.order_line_ids.measurement_line_ids.value = 40.0
        order.invoice_id.invoice_line_ids.tax_ids = [Command.clear()]
        if posted:
            order.invoice_id.action_post()
        order.fabric_line_ids.write({'fabric_name': 'Delivery test fabric', 'fabric_type_id': self.fabric_type.id,
                                     'custom_color': 'Navy', 'width': 56, 'length_received': 4,
                                     'cutter_id': self.cutter.id})
        order.fabric_line_ids.action_confirm_cutting()
        order.action_start_stitching()
        order.action_mark_done()
        return order

    def pay(self, order, amount):
        return self.env['account.payment.register'].with_context(
            active_model='account.move', active_ids=order.invoice_id.ids).create({
                'journal_id': self.bank.id, 'amount': amount, 'payment_date': fields.Date.today()})._create_payments()

    def assert_blocked(self, order):
        with self.assertRaisesRegex(UserError, 'Delivery is not allowed'), self.cr.savepoint():
            order.action_mark_delivered()
        self.assertEqual(order.state, 'done')
        with self.assertRaisesRegex(UserError, 'Delivery is not allowed'), self.cr.savepoint():
            order.write({'state': 'delivered'})

    def test_01_missing_draft_and_cancelled_invoices_block_delivery(self):
        order = self.order(posted=False, advance=5000)
        self.assertEqual(order.remaining_balance, 0)
        self.assert_blocked(order)
        order.invoice_id.button_cancel()
        self.assert_blocked(order)
        order.invoice_id = False
        self.assert_blocked(order)

    def test_02_multiple_reconciled_payments_update_balance_and_allow_delivery(self):
        order = self.order()
        self.assertEqual(order.remaining_balance, 5000)  # manual advance is not an accounting payment
        self.pay(order, 2000)
        self.assertEqual(order.amount_paid, 2000)
        self.assertEqual(order.remaining_balance, 3000)
        self.assert_blocked(order)
        self.pay(order, 500)
        self.assertEqual(order.amount_paid, 2500)
        self.assertEqual(order.remaining_balance, 2500)
        self.assert_blocked(order)
        self.pay(order, 2500)
        self.assertEqual(order.amount_paid, 5000)
        self.assertEqual(order.remaining_balance, 0)
        self.assertEqual(order.invoice_status, 'paid')
        self.assertTrue(order.invoice_id.currency_id.is_zero(order.invoice_id.amount_residual))
        before = order.invoice_id.read(['state', 'amount_total', 'amount_residual', 'payment_state', 'line_ids'])
        order.action_mark_delivered()
        self.assertEqual(order.state, 'delivered')
        self.assertTrue(order.delivered_at)
        self.assertEqual(order.invoice_id.read(['state', 'amount_total', 'amount_residual', 'payment_state', 'line_ids']), before)

    def test_03_delivered_order_and_children_lock_even_for_administrators(self):
        order = self.order()
        line = order.order_line_ids
        line.measurement_line_ids.value = 38
        fabric = self.env['tailoring.order.line.fabric'].create({'order_line_id': line.id, 'length_received': 4})
        self.pay(order, 5000)
        order.action_mark_delivered()
        for user in (self.env.user, self.staff):
            for record, values in ((order, {'delivery_date': fields.Date.today()}), (order, {'advance_payment': 0}),
                                   (line, {'price_unit': 10}), (line.measurement_line_ids, {'value': 40}),
                                   (fabric, {'length_received': 5})):
                with self.subTest(user=user.login, model=record._name):
                    with self.assertRaisesRegex(UserError, 'Delivered orders'), self.cr.savepoint():
                        record.with_user(user).write(values)
            with self.assertRaises(UserError), self.cr.savepoint():
                line.with_user(user).action_save_customer_measurements()
        with self.assertRaises(UserError), self.cr.savepoint():
            line.unlink()
        with self.assertRaises(UserError), self.cr.savepoint():
            self.env['tailoring.order.line'].with_context(default_order_id=order.id).create({'garment_type_id': self.garment.id, 'price_unit': 10})
        order.action_archive()
        order.action_unarchive()
        self.assertEqual(order.state, 'delivered')
        self.assertEqual(line.measurement_line_ids.value, 38)

    def test_04_forged_create_and_combined_status_write_are_blocked(self):
        with self.assertRaises(UserError), self.cr.savepoint():
            self.Order.with_context(default_state='delivered').create({'partner_id': self.customer.id})
        order = self.order()
        self.pay(order, 5000)
        with self.assertRaises(UserError), self.cr.savepoint():
            order.write({'state': 'delivered', 'invoice_id': False})
        self.assertEqual(order.state, 'done')

    def test_05_delivered_views_lock_admin_fields_but_keep_print_actions(self):
        order = self.order()
        self.pay(order, 5000)
        order.action_mark_delivered()
        view = etree.fromstring(order.get_view(self.env.ref('nx_tailoring_management.view_tailoring_order_form').id, 'form')['arch'])
        for name in ('customer_phone', 'order_line_ids', 'suit_details', 'advance_payment'):
            self.assertIn("state == 'delivered'", view.xpath(".//field[@name='%s']" % name)[0].get('readonly', ''))
        for name in ('action_print_counter_receipt', 'action_print_customer_receipt', 'action_print_tailor_receipt', 'action_print_all_receipts'):
            self.assertTrue(view.xpath(".//button[@name='%s']" % name))
        line = order.order_line_ids
        self.assertTrue(line.delivery_locked)
        child = etree.fromstring(line.get_view(self.env.ref('nx_tailoring_management.view_tailoring_order_line_form').id, 'form')['arch'])
        self.assertIn('delivery_locked', child.xpath(".//field[@name='quantity']")[0].get('readonly', ''))
        for report, records in (('counter', order), ('customer', order), ('tailor', line)):
            html, _ = self.env['ir.actions.report']._render_qweb_html('nx_tailoring_management.action_report_tailoring_' + report, records.ids)
            self.assertIn(order.name.encode(), html)

    def test_06_invoice_price_unit_and_draft_synchronization(self):
        order = self.Order.with_context(default_journal_id=self.sales.id).create({
            'partner_id': self.customer.id,
            'gender': 'both',
            'delivery_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.garment.id,
                    'quantity': 1,
                    'price_unit': 3500.0,
                })
            ],
        })
        inv = order.invoice_id
        self.assertTrue(inv)
        self.assertEqual(inv.state, 'draft')
        self.assertEqual(inv.amount_total, 3500.0)
        self.assertEqual(inv.invoice_line_ids[0].price_unit, 3500.0)

        # Web client form load recompute retains the line price
        inv.invoice_line_ids._compute_price_unit()
        self.assertEqual(inv.invoice_line_ids[0].price_unit, 3500.0)

        # Updating order line price in draft syncs to draft invoice
        order.order_line_ids.write({'price_unit': 4200.0})
        self.assertEqual(order.amount_total, 4200.0)
        self.assertEqual(inv.amount_total, 4200.0)
        self.assertEqual(inv.invoice_line_ids[0].price_unit, 4200.0)

        # Calling action_create_invoice returns action to existing draft invoice without error
        action = order.action_create_invoice()
        self.assertEqual(action.get('res_id'), inv.id)

        # Confirm and pay in full
        inv.action_post()
        self.pay(order, 4200.0)
        self.assertEqual(inv.payment_state, 'paid')
        self.assertEqual(order.invoice_status, 'paid')
        self.assertEqual(order.amount_paid, 4200.0)
        self.assertEqual(order.remaining_balance, 0.0)


    def test_receive_now_multiple_payments_and_idempotency(self):
        order = self.order(posted=False, advance=0)
        order.order_line_ids.write({'price_unit':3000, 'quantity':1})
        for amount, paid, balance in [(1000,1000,2000),(500,1500,1500),(1500,3000,0)]:
            action = order.action_receive_payment(amount)
            wizard = self.env['account.payment.register'].with_context(**action['context']).create({
                'journal_id':self.bank.id, 'amount':amount, 'payment_date':fields.Date.today()})
            payments = wizard._create_payments()
            self.assertEqual(wizard._create_payments(), payments)
            self.assertEqual(order.amount_paid, paid)
            self.assertEqual(order.remaining_balance, balance)
            self.assertEqual(order.advance_payment,1000)
        self.assertEqual(order.invoice_status,'paid')
        self.env.flush_all();self.env.invalidate_all()
        self.assertEqual(order.amount_paid,3000)
        self.assertEqual(order.remaining_balance,0)

    def test_receive_now_rejects_invalid_and_overpayments(self):
        order = self.order(posted=True, advance=0)
        for amount in (-1,0,5001,float('nan')):
            with self.assertRaises(UserError), self.cr.savepoint():order.action_receive_payment(amount)
        wizard = self.env['account.payment.register'].with_context(active_model='account.move', active_ids=order.invoice_id.ids).create({'journal_id':self.bank.id, 'amount':5001})
        with self.assertRaises(UserError), self.cr.savepoint():wizard._create_payments()

    def test_new_presets_and_historical_prices(self):
        order = self.order(posted=False,advance=0)
        for price in [2200,2400,2600,2800,3000,2755,1200]:
            order.order_line_ids.write({'price_unit':price, 'quantity':2})
            self.assertEqual(order.order_line_ids.price_subtotal,price*2)
            self.assertEqual(order.amount_total,price*2)
            self.assertEqual(order.invoice_id.amount_total,price*2)

    def test_automatic_receipts_use_accounting_and_durable_tokens(self):
        import uuid
        self.env.company.tailoring_receipt_journal_id = self.bank
        order = self.order(posted=False, advance=0)
        order.order_line_ids.write({'price_unit':3000,'quantity':1})
        for amount, total, balance in [(1000,1000,2000),(500,1500,1500),(1500,3000,0)]:
            token = str(uuid.uuid4())
            result = order.action_auto_receive_payment(amount, token)
            self.assertEqual(order.action_auto_receive_payment(amount, token), result)
            self.assertEqual(order.amount_paid,total)
            self.assertEqual(order.remaining_balance,balance)
            self.assertEqual(order.advance_payment,1000)
            payment = self.env['account.payment'].browse(result['payment_ids'])
            self.assertEqual(payment.date,fields.Date.today())
            self.assertEqual(payment.tailoring_receipt_token,token)
        self.assertEqual(order.invoice_status,'paid')
        with self.assertRaises(UserError),self.cr.savepoint():order.action_auto_receive_payment(1,str(uuid.uuid4()))

    def test_automatic_payment_failure_rolls_back_and_preserves_totals(self):
        import uuid
        self.env.company.tailoring_receipt_journal_id = self.bank
        order=self.order(posted=True,advance=0)
        before=order.amount_paid
        for amount in (-1,0,5001):
            with self.assertRaises(UserError),self.cr.savepoint():order.action_auto_receive_payment(amount,str(uuid.uuid4()))
        self.assertEqual(order.amount_paid,before)
        self.assertEqual(order.remaining_balance,5000)

    def test_default_price_custom_blank_and_historical_values(self):
        order=self.order(posted=False,advance=0)
        line=self.env['tailoring.order.line'].create({'order_id':order.id,'garment_type_id':self.garment.id})
        self.assertEqual(line.price_unit,2200)
        line.write({'is_custom_price':True,'price_unit':0})
        self.assertEqual(line.price_unit,0)
        line.price_unit=2755.5
        self.assertEqual(line.price_subtotal,2755.5)
        line.price_unit=1200
        self.assertEqual(line.price_unit,1200)

    def test_failed_automatic_receipt_can_retry_without_duplicate(self):
        import uuid
        order=self.order(posted=False,advance=0)
        token=str(uuid.uuid4())
        self.env.company.tailoring_receipt_journal_id=self.sales
        with self.assertRaises(UserError),self.cr.savepoint():
            order.action_auto_receive_payment(500,token)
        self.assertEqual(order.amount_paid,0)
        self.assertEqual(order.invoice_id.state,'draft')
        self.assertFalse(self.env['account.payment'].search([('tailoring_receipt_token','=',token)]))
        self.env.company.tailoring_receipt_journal_id=self.bank
        result=order.action_auto_receive_payment(500,token)
        self.assertEqual(order.action_auto_receive_payment(500,token),result)
        self.assertEqual(order.amount_paid,500)

    def test_advance_input_records_full_advance_once(self):
        import uuid
        self.env.company.tailoring_receipt_journal_id=self.bank
        order=self.order(posted=False,advance=0)
        token=str(uuid.uuid4())
        result=order.action_auto_receive_payment(5000,token,True)
        self.assertEqual(order.advance_payment,5000)
        self.assertEqual(order.amount_paid,5000)
        self.assertEqual(order.remaining_balance,0)
        self.assertEqual(order.action_auto_receive_payment(5000,token,True),result)
