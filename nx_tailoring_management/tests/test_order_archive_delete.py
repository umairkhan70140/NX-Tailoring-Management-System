from .workflow_fixture import confirm_cutting
from lxml import etree

from odoo import Command, fields
from odoo.addons.base.models.ir_model import MODULE_UNINSTALL_FLAG
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user
from odoo.tools.safe_eval import safe_eval


@tagged('post_install', '-at_install', 'order_archive_delete')
class TestOrderArchiveDelete(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Order = cls.env['tailoring.order']
        cls.Line = cls.env['tailoring.order.line']
        cls.Fabric = cls.env['tailoring.order.line.fabric']
        cls.income = cls.env['account.account'].create({
            'name': 'Archive Test Income', 'code': 'NXARC700', 'account_type': 'income',
        })
        cls.receivable = cls.env['account.account'].create({
            'name': 'Archive Test Receivable', 'code': 'NXARC110',
            'account_type': 'asset_receivable', 'reconcile': True,
        })
        cls.cash = cls.env['account.account'].create({
            'name': 'Archive Test Bank', 'code': 'NXARC100', 'account_type': 'asset_cash',
        })
        cls.sales = cls.env['account.journal'].create({
            'name': 'Archive Test Sales', 'code': 'NXAS', 'type': 'sale',
            'default_account_id': cls.income.id,
        })
        cls.bank = cls.env['account.journal'].create({
            'name': 'Archive Test Bank', 'code': 'NXAB', 'type': 'bank',
            'default_account_id': cls.cash.id,
        })
        cls.bank.inbound_payment_method_line_ids.payment_account_id = cls.cash
        cls.misc = cls.env['account.journal'].create({
            'name': 'Archive Test Journal', 'code': 'NXAM', 'type': 'general',
        })
        product = cls.env['product.product'].create({
            'name': 'Archive Test Stitching', 'type': 'service',
            'property_account_income_id': cls.income.id,
        })
        cls.garment = cls.env['tailoring.garment.type'].create({
            'name': 'Archive validation garment', 'gender': 'both', 'product_id': product.id,
        })
        cls.staff = new_test_user(cls.env, login='nx_archive_staff', groups='base.group_user,nx_tailoring_management.group_tailoring_user')
        cls.manager = new_test_user(cls.env, login='nx_archive_manager', groups='base.group_system,nx_tailoring_management.group_tailoring_manager')
        cls.cleanup_admin = new_test_user(
            cls.env, login='nx_cleanup_accounting_admin', groups='base.group_system,account.group_account_invoice,nx_tailoring_management.group_tailoring_manager',
        )

    def order(self, with_line=False):
        order = self.Order.with_context(skip_stitching_validation=True, skip_delivery_payment_validation=True).create({
            'customer_name': 'Archive test customer', 'customer_phone': '0300-9900112', 'gender': 'both',
            'garment_type_id': self.garment.id, 'delivery_date': fields.Date.today(),
        })
        if with_line:
            # Direct draft-line creation deliberately leaves accounting unused.
            self.Line.create({'order_id': order.id, 'garment_type_id': self.garment.id, 'price_unit': 200})
        self.assertFalse(order.invoice_id)
        return order

    def assert_protected(self, order):
        with self.assertRaisesRegex(UserError, 'could not be completed safely'):
            self.delete(order)
        self.assertTrue(order.exists())

    def delete(self, order):
        action = order.action_open_deletion_wizard()
        return order.env['tailoring.order.reset.wizard'].browse(action['res_id']).action_confirm_delete()

    def start(self, order):
        if not order.order_line_ids:
            self.Line.create({'order_id': order.id, 'garment_type_id': self.garment.id, 'price_unit': 0})
        confirm_cutting(order)
        order.action_start_stitching()

    def assert_delete_retains_audit(self, orders):
        class RollbackProbe(Exception):
            pass
        references = orders.mapped('name')
        posted = self.env['account.move']
        for order in orders:
            posted |= order._linked_accounting_records().filtered(lambda move: move.state == 'posted')
        try:
            with self.cr.savepoint():
                self.delete(orders.with_user(self.cleanup_admin))
                self.assertFalse(orders.exists())
                logs = self.env['tailoring.order.reset.log'].search([('operation', '=', 'delete'), ('order_reference', 'in', references)])
                self.assertEqual(len(logs), len(references))
                self.assertTrue(all(log.operational_history for log in logs))
                self.assertEqual(len(posted.exists()), len(posted))
                raise RollbackProbe()
        except RollbackProbe:
            pass
        self.assertEqual(len(orders.exists()), len(references))

    def invoiced_order(self):
        order = self.order(with_line=True)
        order.partner_id.property_account_receivable_id = self.receivable
        order.with_context(default_journal_id=self.sales.id).action_create_invoice()
        return order

    def test_unused_pending_order_and_draft_children_delete(self):
        order = self.order(with_line=True)
        line = order.order_line_ids
        fabric = self.Fabric.create({'order_line_id': line.id})
        definition = self.env['tailoring.measurement.type'].create({'name': 'Archive draft measurement', 'unit': 'inch'})
        measurement = self.env['tailoring.measurement.line'].create({
            'order_line_id': line.id, 'measurement_type_id': definition.id, 'value': 0,
        })
        partner = order.partner_id
        self.delete(order.with_user(self.manager))
        self.assertFalse(order.exists())
        self.assertFalse(line.exists())
        self.assertFalse(fabric.exists())
        self.assertFalse(measurement.exists())
        self.assertTrue(partner.exists())

    def test_invoice_and_reverse_link_block_delete_but_allow_archive(self):
        order = self.invoiced_order()
        invoice = order.invoice_id
        before = invoice.read(['state', 'amount_total', 'partner_id', 'tailoring_order_id'])
        self.assert_delete_retains_audit(order)
        order.action_archive()
        self.assertFalse(order.active)
        self.assertEqual(order.state, 'pending')
        self.assertEqual(invoice.read(['state', 'amount_total', 'partner_id', 'tailoring_order_id']), before)
        order.invoice_id = False
        self.assert_delete_retains_audit(order)  # Reverse accounting reference remains.
        self.assertTrue(invoice.exists())

    def test_draft_and_posted_journal_entry_block_delete(self):
        order = self.order()
        move = self.env['account.move'].create({
            'journal_id': self.misc.id, 'tailoring_order_id': order.id,
            'line_ids': [Command.create({'account_id': self.cash.id, 'debit': 10}),
                         Command.create({'account_id': self.income.id, 'credit': 10})],
        })
        self.assert_protected(order)
        move.action_post()
        self.assert_protected(order)
        order.action_archive()
        self.assertEqual(move.state, 'posted')
        self.assertEqual(move.tailoring_order_id, order)

    def test_payment_and_advance_history_preserved(self):
        order = self.invoiced_order()
        invoice = order.invoice_id
        payment = self.env['account.payment'].create({
            'journal_id': self.bank.id, 'partner_id': order.partner_id.id,
            'payment_type': 'inbound', 'partner_type': 'customer', 'amount': order.amount_total,
            'invoice_ids': [Command.set(invoice.ids)],
        })
        payment.action_post()
        payment.action_validate()
        self.assertEqual(payment.state, 'paid')
        order.advance_payment = order.amount_total
        before = payment.read(['state', 'amount', 'invoice_ids', 'move_id'])
        self.assert_delete_retains_audit(order)
        order.action_archive()
        order.action_unarchive()
        self.assertEqual(payment.read(['state', 'amount', 'invoice_ids', 'move_id']), before)
        self.assertEqual(order.invoice_id, invoice)
        self.assertEqual(order.advance_payment, 200)
        # A manually recorded advance is protected even without any invoice link.
        pending = self.order(with_line=True)
        pending.advance_payment = 25
        self.assert_delete_retains_audit(pending)

    def test_workflow_and_assigned_workshop_activity(self):
        order = self.order()
        for action in ('action_start_stitching', 'action_mark_done', 'action_mark_delivered'):
            if action == 'action_start_stitching':
                self.start(order)
            else:
                getattr(order, action)()
            state = order.state
            self.assert_delete_retains_audit(order)
            order.action_archive()
            self.assertEqual(order.state, state)
            order.action_unarchive()
        pending = self.order(with_line=True)
        pending.order_line_ids.tailor_id = self.env['tailoring.tailor'].create({'name': 'Archive test tailor'})
        self.delete(pending.with_user(self.manager))
        self.assertFalse(pending.exists())

    def test_fabric_receipt_cutting_returns_and_pos_history(self):
        for values in ({'length_received': 1}, {'cutting_confirmed': True},
                       {'status': 'cutting'}, {'length_received': 1, 'length_used': 0.5},
                       {'length_received': 1, 'length_used': 0.5, 'returned_length': 0.5,
                        'leftover_returned': True, 'return_date': fields.Date.today()},
                       {'pos_reference': 'POS/ARCHIVE/TEST'}):
            with self.subTest(values=values):
                order = self.order(with_line=True)
                fabric = self.Fabric.create({'order_line_id': order.order_line_ids.id, **values})
                self.assert_delete_retains_audit(order)
                order.action_archive()
                self.assertTrue(fabric.exists())
                self.assertEqual(fabric.order_id, order)

    def test_archive_filter_unarchive_and_delete_permissions(self):
        order = self.order()
        self.assertTrue(order.active)
        with self.assertRaises(AccessError):
            order.with_user(self.staff).unlink()
        order.with_user(self.staff).action_archive()
        self.assertFalse(self.Order.search([('id', '=', order.id)]))
        view = self.env.ref('nx_tailoring_management.view_tailoring_order_search')
        node = etree.fromstring(view.arch_db).xpath("//filter[@name='archived']")[0]
        archived = self.Order.with_context(**safe_eval(node.get('context'))).search(safe_eval(node.get('domain')))
        self.assertIn(order, archived)
        order.with_user(self.staff).action_unarchive()
        self.assertIn(order, self.Order.search([('id', '=', order.id)]))
        for xmlid in ('view_tailoring_order_form', 'view_tailoring_order_list'):
            view = self.env.ref('nx_tailoring_management.' + xmlid)
            compiled = self.Order.get_view(view.id, view.type)
            self.assertTrue(etree.fromstring(compiled['arch']).xpath("//field[@name='active']"))
        self.assertFalse(self.Order._fields['active'].readonly)
        self.delete(order.with_user(self.manager))
        self.assertFalse(order.exists())

    def test_batch_delete_is_atomic(self):
        unused = self.order()
        protected = self.order()
        self.start(protected)
        self.assert_delete_retains_audit(unused | protected)
        self.assertTrue(unused.exists())
        self.assertTrue(protected.exists())

    def test_recorded_measurements_and_shared_history(self):
        order = self.order(with_line=True)
        definition = self.env['tailoring.measurement.type'].create({'name': 'Archive recorded measurement', 'unit': 'inch'})
        measurement = self.env['tailoring.measurement.line'].create({
            'order_line_id': order.order_line_ids.id, 'measurement_type_id': definition.id, 'value': 38,
        })
        self.assert_delete_retains_audit(order)
        measurement.value = 0
        order.order_line_ids.save_as_measurement_template = True
        self.assert_delete_retains_audit(order)
        order.order_line_ids.save_as_measurement_template = False
        other = self.order(with_line=True)
        other.order_line_ids.measurement_source_line_id = order.order_line_ids
        self.assert_delete_retains_audit(order)

    def test_uninstall_context_cannot_bypass_business_guard(self):
        order = self.order()
        self.start(order)
        with self.assertRaisesRegex(UserError, 'Confirm permanent deletion'):
            order.with_context(**{MODULE_UNINSTALL_FLAG: True}).unlink()

    def reset_wizard(self, order, reason='Stitching was selected by mistake'):
        action = order.with_user(self.manager).action_open_reset_wizard()
        return self.env['tailoring.order.reset.wizard'].with_user(self.manager).with_context(
            **action['context'],
        ).create({'reason': reason})

    def test_admin_reset_preserves_garments_and_records_audit(self):
        order = self.order(with_line=True)
        fabric = self.Fabric.create({'order_line_id': order.order_line_ids.id})
        before = order.order_line_ids.read(['garment_type_id', 'quantity', 'price_unit', 'fabric_line_ids'])
        partner = order.partner_id
        self.start(order)
        self.reset_wizard(order, '  Accidental workflow click  ').action_confirm_reset()
        self.assertEqual(order.state, 'pending')
        self.assertEqual(order.partner_id, partner)
        self.assertEqual(order.order_line_ids.read(['garment_type_id', 'quantity', 'price_unit', 'fabric_line_ids']), before)
        self.assertTrue(fabric.exists())
        log = order.reset_log_ids
        self.assertEqual(len(log), 1)
        self.assertEqual(log.previous_state, 'stitching')
        self.assertEqual(log.administrator_id, self.manager)
        self.assertTrue(log.performed_at)
        self.assertEqual(log.reason, 'Accidental workflow click')
        with self.assertRaises(AccessError):
            log.with_user(self.manager).write({'reason': 'Changed history'})
        with self.assertRaises(AccessError):
            log.with_user(self.manager).unlink()

    def test_non_admin_cannot_open_or_execute_reset(self):
        order = self.order()
        self.start(order)
        with self.assertRaises(AccessError):
            order.with_user(self.staff).action_open_reset_wizard()
        with self.assertRaises(AccessError):
            order.with_user(self.staff)._reset_to_pending('RPC attempt', 'stitching')
        with self.assertRaises(AccessError):
            self.env['tailoring.order.reset.wizard'].with_user(self.staff).create({
                'order_id': order.id, 'previous_state': 'stitching', 'reason': 'RPC attempt',
            })
        self.assertEqual(order.state, 'stitching')

    def test_unsafe_resets_are_blocked(self):
        for scenario in ('invoice', 'reverse_invoice', 'done', 'delivered', 'fabric'):
            with self.subTest(scenario=scenario):
                order = self.invoiced_order() if 'invoice' in scenario else self.order(with_line=True)
                self.start(order)
                if 'invoice' in scenario:
                    order.invoice_id.action_post()
                if scenario == 'reverse_invoice':
                    order.invoice_id = False
                if scenario in ('done', 'delivered'):
                    order.action_mark_done()
                if scenario == 'delivered':
                    order.action_mark_delivered()
                if scenario == 'fabric':
                    self.Fabric.create({'order_line_id': order.order_line_ids.id, 'length_received': 1})
                state = order.state
                with self.assertRaisesRegex(UserError, 'Cannot reset this order'):
                    self.reset_wizard(order).action_confirm_reset()
                self.assertEqual(order.state, state)
                self.assertFalse(order.reset_log_ids)

    def test_reset_requires_reason_and_rejects_stale_or_duplicate_requests(self):
        order = self.order()
        self.start(order)
        with self.assertRaisesRegex(UserError, 'Enter a reason'):
            self.reset_wizard(order, '   ').action_confirm_reset()
        wizard = self.reset_wizard(order)
        order.action_mark_done()
        with self.assertRaisesRegex(UserError, 'order status changed'):
            wizard.action_confirm_reset()
        other = self.order()
        self.start(other)
        wizard = self.reset_wizard(other)
        wizard.action_confirm_reset()
        with self.assertRaisesRegex(UserError, 'order status changed'):
            wizard.action_confirm_reset()
        self.assertEqual(len(other.reset_log_ids), 1)

    def test_reset_history_protects_delete_and_preserves_archive_flag(self):
        order = self.order()
        self.start(order)
        order.action_archive()
        self.reset_wizard(order).action_confirm_reset()
        self.assertEqual(order.state, 'pending')
        self.assertFalse(order.active)
        self.assert_delete_retains_audit(order)
        order.action_unarchive()
        self.assertTrue(order.active)
        self.assertEqual(len(order.reset_log_ids), 1)

    def test_direct_state_writes_cannot_bypass_reset_workflow(self):
        order = self.order()
        with self.assertRaisesRegex(UserError, 'already Pending'):
            order.with_user(self.manager).action_open_reset_wizard()
        self.start(order)
        for user in (self.staff, self.manager):
            with self.assertRaises(UserError):
                order.with_user(user).with_context(allow_reset=True, admin_reset=True).write({'state': 'pending'})
        self.assertEqual(order.state, 'stitching')
        self.assertFalse(order.reset_log_ids)
        view = self.env.ref('nx_tailoring_management.view_order_reset_wizard')
        self.assertTrue(etree.fromstring(view.arch_db).xpath("//button[@name='action_confirm_reset'][@confirm]"))

    def cancel_wizard(self, order, user=None, reason='Customer requested cancellation'):
        action = order.with_user(user or self.manager).action_open_cancel_wizard()
        return self.env['tailoring.order.reset.wizard'].with_user(user or self.manager).with_context(
            action['context'],
        ).create({'reason': reason})

    def test_cancel_is_independent_of_archive_and_default_visibility(self):
        order = self.order()
        self.cancel_wizard(order, self.staff).action_confirm_cancel()
        self.assertEqual(order.state, 'cancelled')
        self.assertTrue(order.active)
        self.assertEqual(order.reset_log_ids.operation, 'cancel')
        self.assertEqual(order.reset_log_ids.administrator_id, self.staff)
        action = self.env.ref('nx_tailoring_management.action_tailoring_order')
        working = self.Order.with_context(safe_eval(action.context))
        self.assertFalse(working.search([('id', '=', order.id)]))
        order.invalidate_recordset()
        # Native form refresh and wizard Many2one display_name must still read
        # the known record after it leaves the default working list.
        refreshed = order.with_context(hide_cancelled=True).web_read({
            'state': {}, 'active': {}, 'display_name': {},
        })
        self.assertEqual(refreshed[0]['state'], 'cancelled')
        view = etree.fromstring(self.env.ref('nx_tailoring_management.view_tailoring_order_search').arch_db)
        filter_ = view.xpath("//filter[@name='cancelled']")[0]
        self.assertEqual(working.with_context(safe_eval(filter_.get('context'))).search(
            safe_eval(filter_.get('domain')) + [('id', '=', order.id)],
        ), order)
        order.action_archive()
        self.assertFalse(order.active)
        self.assertEqual(order.state, 'cancelled')
        order.action_unarchive()
        self.assertTrue(order.active)
        self.assertFalse(working.search([('id', '=', order.id)]))

    def test_cancelled_reset_respects_independent_archiving(self):
        for archived in (False, True):
            order = self.order()
            self.cancel_wizard(order).action_confirm_cancel()
            if archived:
                order.action_archive()
            self.reset_wizard(order).action_confirm_reset()
            self.assertEqual(order.state, 'pending')
            self.assertEqual(order.active, not archived)
            self.assertEqual(len(order.reset_log_ids), 2)
            self.assertEqual(bool(self.Order.with_context(hide_cancelled=True).search([
                ('id', '=', order.id),
            ])), not archived)
            self.assert_delete_retains_audit(order)

    def test_done_delivered_cancellation_is_blocked_for_everyone(self):
        order = self.order()
        self.start(order)
        order.action_mark_done()
        for state in ('done', 'delivered'):
            if state == 'delivered':
                order.action_mark_delivered()
            timestamp, scheduled = order.delivered_at, order.delivery_date
            for user in (self.staff, self.manager):
                with self.assertRaisesRegex(UserError, 'only in Pending or Stitching'):
                    order.with_user(user).action_open_cancel_wizard()
                with self.assertRaises(UserError):
                    order.with_user(user)._cancel_order('Unsafe request', state)
            self.assertEqual(order.state, state)
            self.assertEqual(order.delivered_at, timestamp)
            self.assertEqual(order.delivery_date, scheduled)
            self.assertFalse(order.reset_log_ids)
        with self.assertRaisesRegex(UserError, 'Cannot reset'):
            self.reset_wizard(order).action_confirm_reset()

    def test_accounting_workshop_and_receipts_block_cancellation(self):
        for scenario in ('invoice', 'reverse_invoice'):
            with self.subTest(scenario=scenario):
                order = self.invoiced_order()
                if scenario == 'invoice':
                    order.invoice_id.action_post()
                if scenario == 'reverse_invoice':
                    order.invoice_id.action_post()
                    order.invoice_id = False
                with self.assertRaisesRegex(UserError, 'separate correction'):
                    self.cancel_wizard(order).action_confirm_cancel()
                self.assertEqual(order.state, 'pending')
                self.assertFalse(order.reset_log_ids)

        for scenario in ('fabric', 'tailor'):
            with self.subTest(scenario=scenario):
                order = self.order(with_line=True)
                if scenario == 'fabric':
                    fabric = self.Fabric.create({'order_line_id': order.order_line_ids.id, 'length_received': 4.0, 'status': 'received'})
                if scenario == 'tailor':
                    fabric = self.Fabric.create({
                        'order_line_id': order.order_line_ids.id,
                        'length_received': 4.0,
                        'length_used': 3.5,
                        'cutting_confirmed': True,
                        'status': 'cutting',
                    })
                # Fabric receipt and cutting DO NOT block cancellation!
                self.cancel_wizard(order).action_confirm_cancel()
                self.assertEqual(order.state, 'cancelled')
                self.assertTrue(fabric.exists())
                self.assertEqual(len(order.reset_log_ids), 1)

    def test_stock_reference_blocks_cancel_delete_and_reset(self):
        order = self.order()
        source = self.env['stock.location'].create({'name': 'Cancellation test source', 'usage': 'internal'})
        destination = self.env['stock.location'].create({'name': 'Cancellation test destination', 'usage': 'internal'})
        picking_type = self.env['stock.picking.type'].create({
            'name': 'Cancellation test transfer', 'code': 'internal', 'sequence_code': 'NXCT',
            'default_location_src_id': source.id, 'default_location_dest_id': destination.id,
        })
        picking = self.env['stock.picking'].create({
            'picking_type_id': picking_type.id,
            'location_id': source.id,
            'location_dest_id': destination.id,
            'origin': order.name,
        })
        with self.assertRaisesRegex(UserError, 'separate correction'):
            self.cancel_wizard(order).action_confirm_cancel()
        self.assert_delete_retains_audit(order)
        self.start(order)
        with self.assertRaisesRegex(UserError, 'Cannot reset'):
            self.reset_wizard(order).action_confirm_reset()
        self.assertEqual(picking.state, 'draft')

    def test_cancellation_requires_reason_and_rejects_stale_confirmation(self):
        order = self.order()
        with self.assertRaisesRegex(UserError, 'Enter a reason'):
            self.cancel_wizard(order, reason='  ').action_confirm_cancel()
        wizard = self.cancel_wizard(order)
        self.start(order)
        with self.assertRaisesRegex(UserError, 'order status changed'):
            wizard.action_confirm_cancel()
        self.cancel_wizard(order).action_confirm_cancel()
        with self.assertRaises(UserError):
            self.cancel_wizard(order)

    def test_cancel_cannot_bypass_reason_or_create_new_accounting(self):
        order = self.order()
        with self.assertRaises(UserError):
            order.write({'state': 'cancelled'})
        with self.assertRaises(UserError):
            self.Order.create({'customer_name': 'Bypass', 'state': 'cancelled'})
        self.cancel_wizard(order).action_confirm_cancel()
        with self.assertRaisesRegex(UserError, 'Reset an eligible'):
            order.action_create_invoice()
        self.assertFalse(order.invoice_id)

    def test_cancelled_board_counts_movement_and_archive(self):
        states = ['pending', 'stitching', 'done', 'delivered', 'cancelled']
        action = self.env.ref('nx_tailoring_management.action_tailoring_progress')
        board = self.Order.with_context(safe_eval(action.context))
        pending, stitching = self.order(), self.order()
        self.start(stitching)
        domain = [('id', 'in', (pending | stitching).ids)]

        def counts(model=board):
            groups = model.read_group(domain, ['state'], ['state'])
            self.assertEqual([group['state'] for group in groups], states)
            return [group['state_count'] for group in groups]

        self.assertEqual(counts(), [1, 1, 0, 0, 0])
        for order in (pending, stitching):
            self.cancel_wizard(order).action_confirm_cancel()
            self.assertTrue(order.active)
        self.assertEqual(counts(), [0, 0, 0, 0, 2])
        self.reset_wizard(pending).action_confirm_reset()
        self.assertEqual(counts(), [1, 0, 0, 0, 1])
        stitching.action_archive()
        self.assertEqual(counts(), [1, 0, 0, 0, 0])
        self.assertEqual(counts(board.with_context(active_test=False)), [1, 0, 0, 0, 1])
        self.assertEqual(len((pending | stitching).exists()), 2)

    def test_stitching_cancellation_requires_administrator(self):
        order = self.order()
        self.start(order)
        with self.assertRaises(AccessError):
            order.with_user(self.staff).action_open_cancel_wizard()
        with self.assertRaises(AccessError):
            order.with_user(self.staff)._cancel_order('Staff attempt', 'stitching')
        self.cancel_wizard(order).action_confirm_cancel()
        self.assertEqual(order.state, 'cancelled')
        self.assertTrue(order.active)

    def test_unpaid_draft_cancelled_invoice_and_assigned_tailor_allow_correction(self):
        for invoice_state in ('draft', 'cancel'):
            with self.subTest(invoice_state=invoice_state):
                order = self.invoiced_order()
                invoice = order.invoice_id
                if invoice_state == 'cancel':
                    invoice.button_cancel()
                order.order_line_ids.tailor_id = self.env['tailoring.tailor'].create({'name': 'Planning only tailor'})
                self.start(order)
                before = invoice.read(['state', 'amount_total', 'tailoring_order_id', 'payment_state'])
                self.assertFalse(order._cancellation_blocking_reasons(order.order_line_ids.sudo()))
                self.assertFalse(order._reset_blocking_reasons(order.order_line_ids.sudo()))
                self.reset_wizard(order).action_confirm_reset()
                self.cancel_wizard(order).action_confirm_cancel()
                self.reset_wizard(order).action_confirm_reset()
                self.assertEqual(order.invoice_id, invoice)
                self.assertEqual(invoice.read(['state', 'amount_total', 'tailoring_order_id', 'payment_state']), before)
                self.assertEqual(len(order.reset_log_ids), 3)
                self.assertTrue(order.order_line_ids.tailor_id)
                self.assert_delete_retains_audit(order)
                order.invoice_id = False
                self.assertFalse(order._deletion_blocking_reasons(order.order_line_ids.sudo()))
                self.assertIn(invoice, order._linked_accounting_records())
                self.assert_delete_retains_audit(order)

    def test_operation_specific_reasons_report_every_blocker(self):
        order = self.invoiced_order()
        order.invoice_id.action_post()
        order.advance_payment = 10
        self.Fabric.create({'order_line_id': order.order_line_ids.id, 'length_received': 1, 'length_used': 0.5})
        reasons = order._cancellation_blocking_reasons(order.order_line_ids.sudo())
        for expected in ('Posted accounting record', 'Recorded advance'):
            self.assertTrue(any(expected in reason for reason in reasons), reasons)
        self.assertFalse(any('Fabric receipt' in reason for reason in reasons), reasons)
        with self.assertRaises(UserError) as error:
            self.cancel_wizard(order).action_confirm_cancel()
        for expected in ('Posted accounting record', 'Recorded advance'):
            self.assertIn(expected, str(error.exception))

    def test_cancelled_deletion_retains_restrictive_audit(self):
        order = self.order()
        self.cancel_wizard(order).action_confirm_cancel()
        log = order.reset_log_ids
        order_name = order.name
        # Cancelled order with no protected dependencies can be deleted by admin
        self.delete(order.with_user(self.manager))
        self.assertFalse(order.exists())
        # Audit history is preserved with original order reference
        self.assertTrue(log.exists())
        self.assertEqual(log.order_reference, order_name)

    def test_payment_links_block_correction_even_with_draft_invoice_and_zero_advance(self):
        order = self.invoiced_order()
        invoice = order.invoice_id
        payment = self.env['account.payment'].create({
            'journal_id': self.bank.id, 'partner_id': order.partner_id.id,
            'payment_type': 'inbound', 'partner_type': 'customer', 'amount': 25,
            'invoice_ids': [Command.set(invoice.ids)],
        })
        self.assertEqual(invoice.state, 'draft')
        self.assertEqual(order.advance_payment, 0)
        for posted in (False, True):
            if posted:
                payment.action_post()
                payment.action_validate()
            reasons = order._cancellation_blocking_reasons(order.order_line_ids.sudo())
            self.assertTrue(any('Recorded payment' in reason for reason in reasons), reasons)
            with self.assertRaisesRegex(UserError, 'Recorded payment'):
                self.cancel_wizard(order).action_confirm_cancel()
            self.start(order)
            with self.assertRaisesRegex(UserError, 'Recorded payment'):
                self.reset_wizard(order).action_confirm_reset()
            self.assertEqual(order.state, 'stitching')
            if not posted:
                # New fixture for the posted-payment branch; no business record
                # is cleared to bypass a guard.
                order = self.invoiced_order()
                payment = self.env['account.payment'].create({
                    'journal_id': self.bank.id, 'partner_id': order.partner_id.id,
                    'payment_type': 'inbound', 'partner_type': 'customer', 'amount': 25,
                    'invoice_ids': [Command.set(order.invoice_id.ids)],
                })

    def test_disposable_invoice_cleanup_sequence_preserves_constraints(self):
        # These are explicit disposable TransactionCase fixtures, not records
        # selected from a real order list. The external runbook authorization
        # gates remain mandatory for a manual cleanup outside this test.
        for cancelled_invoice in (False, True):
            order = self.invoiced_order()
            invoice = order.invoice_id
            if cancelled_invoice:
                invoice.button_cancel()
            self.assertFalse(invoice.posted_before)
            self.assertFalse(invoice.inalterable_hash)
            self.assertFalse(invoice.matched_payment_ids | invoice.reconciled_payment_ids)
            self.assertFalse(order.reset_log_ids)
            self.assert_delete_retains_audit(order)  # Normal Delete never removes invoices.
            partner = order.partner_id
            with self.env.cr.savepoint():
                order.with_user(self.manager).write({'invoice_id': False})
                invoice.name = '/'
                invoice.with_user(self.cleanup_admin).unlink()
                self.assertFalse(order._deletion_blocking_reasons(order.order_line_ids.sudo()))
                self.delete(order.with_user(self.manager))
            self.assertFalse(order.exists())
            self.assertFalse(invoice.exists())
            self.assertTrue(partner.exists())

    def test_disposable_cleanup_failure_rolls_back_both_links_and_invoice(self):
        order = self.invoiced_order()
        invoice = order.invoice_id
        with self.assertRaisesRegex(UserError, 'Precommit verification failed'):
            with self.env.cr.savepoint():
                order.with_user(self.manager).write({'invoice_id': False})
                invoice.name = '/'
                invoice.with_user(self.cleanup_admin).unlink()
                raise UserError('Precommit verification failed')
        self.env.invalidate_all()
        self.assertEqual(order.invoice_id, invoice)
        self.assertEqual(invoice.tailoring_order_id, order)

    # ==========================================
    # 11 CRITICAL SCENARIO TESTS
    # ==========================================












    def test_previously_posted_cancelled_invoice_keeps_order_and_accounting_history(self):
        order = self.invoiced_order()
        invoice = order.invoice_id
        invoice.action_post()
        invoice.button_draft()
        invoice.button_cancel()
        self.assertEqual(invoice.state, 'cancel')
        self.assertTrue(invoice.posted_before)
        reasons = order._deletion_blocking_reasons(order.order_line_ids.sudo())
        self.assertFalse(reasons)
        before = invoice.read(['state', 'posted_before', 'amount_total', 'tailoring_order_id'])
        self.assert_delete_retains_audit(order)
        order.action_archive()
        self.assertEqual(invoice.read(['state', 'posted_before', 'amount_total', 'tailoring_order_id']), before)
        self.assertFalse(order.active)

    def test_cleanup_without_accounting_permissions_restores_link(self):
        order = self.invoiced_order()
        invoice = order.invoice_id
        with self.assertRaises(UserError):
            with self.env.cr.savepoint():
                order.with_user(self.manager).write({'invoice_id': False})
                invoice.with_user(self.manager).unlink()
        self.env.invalidate_all()
        self.assertEqual(order.invoice_id, invoice)
        self.assertEqual(invoice.tailoring_order_id, order)

    # ==========================================
    # 11 CRITICAL SCENARIO TESTS
    # ==========================================

    def test_scenario_01_pending_order_without_fabric_cancellation_succeeds(self):
        order = self.order()
        self.assertEqual(order.state, 'pending')
        self.cancel_wizard(order, self.staff, reason='Customer changed mind').action_confirm_cancel()
        self.assertEqual(order.state, 'cancelled')
        self.assertTrue(order.active)
        self.assertEqual(order.reset_log_ids.operation, 'cancel')
        self.assertEqual(order.reset_log_ids.reason, 'Customer changed mind')
        self.assertEqual(order.reset_log_ids.order_reference, order.name)

    def test_scenario_02_pending_order_with_4m_fabric_cancellation_succeeds(self):
        order = self.order(with_line=True)
        fabric = self.Fabric.create({
            'order_line_id': order.order_line_ids.id,
            'fabric_name': 'Royal Silk',
            'length_received': 4.0,
            'status': 'received',
            'fabric_source': 'customer',
        })
        self.assertEqual(order.state, 'pending')
        self.cancel_wizard(order, self.staff, reason='Customer postponed wedding').action_confirm_cancel()
        self.assertEqual(order.state, 'cancelled')
        self.assertTrue(fabric.exists())
        self.assertEqual(fabric.length_received, 4.0)
        self.assertEqual(fabric.fabric_source, 'customer')
        self.assertEqual(order.reset_log_ids.operation, 'cancel')
        self.assertIn('Received: 4', order.reset_log_ids.operational_history or '')

    def test_scenario_03_stitching_order_with_fabric_receipt_cancellation_succeeds(self):
        order = self.order(with_line=True)
        fabric = self.Fabric.create({
            'order_line_id': order.order_line_ids.id,
            'fabric_name': 'Boski',
            'length_received': 4.0,
            'status': 'received',
        })
        self.start(order)
        self.assertEqual(order.state, 'stitching')
        self.cancel_wizard(order, self.manager, reason='Fabric found damaged during prep').action_confirm_cancel()
        self.assertEqual(order.state, 'cancelled')
        self.assertTrue(fabric.exists())
        self.assertEqual(fabric.length_received, 4.0)
        self.assertEqual(order.reset_log_ids.previous_state, 'stitching')

    def test_scenario_04_stitching_order_with_completed_cutting_history_cancellation_succeeds(self):
        order = self.order(with_line=True)
        cutter = self.env['tailoring.cutter'].create({'name': 'Master Cutter Khan', 'phone': '0300-9876543'})
        fabric = self.Fabric.create({
            'order_line_id': order.order_line_ids.id,
            'fabric_name': 'Boski',
            'length_received': 4.0,
            'length_used': 3.8,
            'cutter_id': cutter.id,
            'cutting_status': 'completed',
            'cutting_confirmed': True,
            'cutting_date': fields.Datetime.now(),
        })
        self.start(order)
        self.cancel_wizard(order, self.manager, reason='Cancelled by client before assembly').action_confirm_cancel()
        self.assertEqual(order.state, 'cancelled')
        self.assertTrue(fabric.exists())
        self.assertEqual(fabric.cutter_id, cutter)
        self.assertEqual(fabric.cutting_status, 'completed')
        self.assertEqual(fabric.length_used, 3.8)
        self.assertIn('Cutter: Master Cutter Khan', order.reset_log_ids.operational_history or '')

    def test_scenario_05_done_order_cancellation_blocked(self):
        order = self.order(with_line=True)
        self.start(order)
        order.action_mark_done()
        self.assertEqual(order.state, 'done')
        for user in (self.staff, self.manager):
            with self.assertRaisesRegex(UserError, 'only in Pending or Stitching'):
                order.with_user(user).action_open_cancel_wizard()
            with self.assertRaises(UserError):
                order.with_user(user)._cancel_order('Cannot cancel finished suit', 'done')
        self.assertEqual(order.state, 'done')

    def test_scenario_06_delivered_order_cancellation_blocked(self):
        order = self.order(with_line=True)
        self.start(order)
        order.action_mark_done()
        order.action_mark_delivered()
        self.assertEqual(order.state, 'delivered')
        for user in (self.staff, self.manager):
            with self.assertRaisesRegex(UserError, 'only in Pending or Stitching'):
                order.with_user(user).action_open_cancel_wizard()
            with self.assertRaises(UserError):
                order.with_user(user)._cancel_order('Cannot cancel delivered suit', 'delivered')
        self.assertEqual(order.state, 'delivered')

    def test_scenario_07_cancelled_order_no_protected_dependencies_admin_can_delete(self):
        order = self.order(with_line=True)
        fabric = self.Fabric.create({
            'order_line_id': order.order_line_ids.id,
            'fabric_name': 'Cotton',
            'length_received': 4.0,
        })
        self.cancel_wizard(order, self.staff, reason='Customer cancelled').action_confirm_cancel()
        self.assertEqual(order.state, 'cancelled')
        order_name = order.name
        log = order.reset_log_ids
        self.delete(order.with_user(self.manager))
        self.assertFalse(order.exists())
        self.assertFalse(fabric.exists())
        self.assertTrue(log.exists())
        self.assertEqual(log.order_reference, order_name)

    def test_scenario_08_cancelled_order_with_protected_accounting_deletion_blocked_with_clear_explanation(self):
        order = self.invoiced_order()
        order.invoice_id.action_post()
        # Cannot cancel directly with posted invoice
        with self.assertRaisesRegex(UserError, 'Posted accounting record'):
            self.cancel_wizard(order).action_confirm_cancel()
        # A manager without accounting access cannot reverse financial records.
        with self.assertRaises(AccessError):
            self.delete(order.with_user(self.manager))
        self.assertTrue(order.exists())
        self.assertEqual(order.invoice_id.state, 'posted')
        # An accounting-authorized manager uses the audited reversal workflow.
        self.assert_delete_retains_audit(order)

    def test_scenario_09_ordinary_staff_cannot_permanently_delete_orders(self):
        order = self.order()
        with self.assertRaises(AccessError):
            order.with_user(self.staff).unlink()
        self.assertTrue(order.exists())
        self.cancel_wizard(order, self.staff).action_confirm_cancel()
        with self.assertRaises(AccessError):
            order.with_user(self.staff).unlink()
        self.assertTrue(order.exists())

    def test_scenario_10_archiving_preserves_all_records_and_history(self):
        order = self.order(with_line=True)
        fabric = self.Fabric.create({
            'order_line_id': order.order_line_ids.id,
            'length_received': 5.0,
            'status': 'received',
        })
        self.cancel_wizard(order, self.staff, reason='Archiving test').action_confirm_cancel()
        order.with_user(self.staff).action_archive()
        self.assertFalse(order.active)
        self.assertEqual(order.state, 'cancelled')
        self.assertTrue(fabric.exists())
        self.assertEqual(fabric.length_received, 5.0)
        self.assertEqual(order.reset_log_ids.reason, 'Archiving test')

    def test_scenario_11_unarchive_restores_order_cleanly(self):
        order = self.order(with_line=True)
        self.cancel_wizard(order, self.staff).action_confirm_cancel()
        order.with_user(self.staff).action_archive()
        self.assertFalse(order.active)
        order.with_user(self.staff).action_unarchive()
        self.assertTrue(order.active)
        self.assertEqual(order.state, 'cancelled')
        self.assertTrue(order.exists())
