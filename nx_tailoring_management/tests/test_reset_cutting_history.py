"""Audited reset retains immutable history and requires new cutting confirmation."""
from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged('post_install', '-at_install', 'reset_cutting_history')
class TestResetCuttingHistory(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.garment = cls.env['tailoring.garment.type'].create({'name': 'Reset history garment', 'gender': 'both'})
        cls.tailor = cls.env['tailoring.tailor'].create({'name': 'Reset history tailor'})
        cls.cutter = cls.env['tailoring.cutter'].create({'name': 'Reset history cutter'})
        cls.manager = new_test_user(cls.env, login='reset_cut_manager', groups='base.group_user,nx_tailoring_management.group_tailoring_manager')
        cls.staff = new_test_user(cls.env, login='reset_cut_staff', groups='base.group_user,nx_tailoring_management.group_tailoring_user')

    def order(self):
        order = self.env['tailoring.order'].create({'customer_name': 'Reset history customer', 'customer_phone': '03001234567', 'gender': 'both', 'delivery_date': fields.Date.today()})
        self.env['tailoring.order.line'].create({'order_id': order.id, 'garment_type_id': self.garment.id, 'tailor_id': self.tailor.id, 'price_unit': 100})
        order.fabric_line_ids.cutter_id = self.cutter
        order.fabric_line_ids.action_confirm_cutting_completed()
        return order

    def wizard(self, order):
        action = order.action_open_reset_wizard()
        return order.env['tailoring.order.reset.wizard'].with_context(**action['context']).create({'reason': 'Authorized correction'})

    def test_reset_preserves_history_and_requires_fresh_cutting(self):
        for role in (self.env.user, self.manager):
            order = self.order()
            order.action_start_stitching()
            history = order.fabric_line_ids.cutting_history_ids
            original = history.read(['cutting_status', 'cutting_date', 'confirmed_by_id', 'cutter_id', 'notes'])
            lines = order.order_line_ids
            wizard = self.wizard(order.with_user(role))
            wizard.action_confirm_reset()
            self.assertEqual(order.state, 'pending')
            self.assertTrue(order.stitching_started)
            self.assertEqual(order.order_line_ids, lines)
            self.assertEqual(lines.tailor_id, self.tailor)
            self.assertEqual(history.read(['cutting_status', 'cutting_date', 'confirmed_by_id', 'cutter_id', 'notes']), original)
            self.assertEqual(len(order.fabric_line_ids.cutting_history_ids), len(history) + 1)
            self.assertFalse(order.fabric_line_ids.cutting_confirmed)
            self.assertEqual(order.fabric_line_ids.cutting_status, 'pending')
            self.assertEqual(order.reset_log_ids.administrator_id, role)
            self.assertTrue(order.reset_log_ids.operational_history)
            with self.assertRaises(UserError), self.cr.savepoint():
                order.with_context(skip_stitching_validation=True).write({'state': 'stitching'})
            with self.assertRaises(UserError), self.cr.savepoint():
                wizard.action_confirm_reset()
            order.fabric_line_ids.with_user(role).action_confirm_cutting_completed()
            order.action_start_stitching()
            with self.assertRaises(UserError), self.cr.savepoint():
                order.fabric_line_ids.with_user(self.staff).with_context(_cutting_reset_token=True).action_revoke_cutting()

    def test_cancelled_reset_and_staff_denial(self):
        order = self.order()
        with self.assertRaises(UserError):
            order.action_open_reset_wizard()
        order.action_cancel()
        with self.assertRaises(AccessError):
            order.with_user(self.staff).action_open_reset_wizard()
        self.wizard(order.with_user(self.manager)).action_confirm_reset()
        self.assertEqual(order.state, 'pending')
        self.assertFalse(order.fabric_line_ids.cutting_confirmed)

    def test_completed_and_delivered_remain_protected(self):
        order = self.order()
        order.action_start_stitching()
        order.action_mark_done()
        for state in ('done', 'delivered'):
            if state == 'delivered':
                order.with_context(skip_delivery_payment_validation=True).action_mark_delivered()
            history = order.fabric_line_ids.cutting_history_ids
            with self.assertRaises(UserError), self.cr.savepoint():
                self.wizard(order.with_user(self.manager)).action_confirm_reset()
            self.assertEqual(order.state, state)
            self.assertEqual(order.fabric_line_ids.cutting_history_ids, history)
