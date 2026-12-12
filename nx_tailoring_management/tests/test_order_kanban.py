from .workflow_fixture import confirm_cutting
from .phone_fixture import fixture_phone
from lxml import etree

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'order_kanban')
class TestOrderKanban(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.garment = cls.env.ref('nx_tailoring_management.garment_coat')
        cls.second_garment = cls.env.ref('nx_tailoring_management.garment_shirt')
        income = cls.env['account.account'].create({
            'name': 'Kanban Test Revenue', 'code': 'NXKB700', 'account_type': 'income',
        })
        cls.journal = cls.env['account.journal'].create({
            'name': 'Kanban Test Sales', 'code': 'NXKB', 'type': 'sale',
            'default_account_id': income.id,
        })
        for garment in cls.garment | cls.second_garment:
            garment.product_id.write({'property_account_income_id': income.id, 'taxes_id': [Command.clear()]})

    def _order(self, **values):
        return self.env['tailoring.order'].with_context(default_journal_id=self.journal.id).create({
            'customer_name': 'Kanban Validation Customer', 'customer_phone': fixture_phone('Kanban Validation Customer'), 'gender': 'gents',
            'garment_type_id': self.garment.id, 'delivery_date': fields.Date.today(),
            **values,
        })

    def test_empty_stages_and_original_technical_selection(self):
        order = self._order()
        groups = self.env['tailoring.order'].read_group(
            [('id', '=', order.id)], ['state'], ['state'], lazy=True,
        )
        self.assertEqual([group['state'] for group in groups], ['pending', 'stitching', 'done', 'delivered', 'cancelled'])
        self.assertEqual([group['state_count'] for group in groups], [1, 0, 0, 0, 0])
        self.assertEqual(dict(order._fields['state'].selection)['done'], 'Done')
        empty = self.env['tailoring.order'].read_group([('id', '=', 0)], ['state'], ['state'])
        self.assertEqual(len(empty), 5)

    def test_multiple_garments_quantity_and_tailors(self):
        tailor = self.env['tailoring.tailor'].create({'name': 'Kanban Test Tailor', 'specialization': 'gents'})
        order = self._order(order_line_ids=[
            Command.create({'garment_type_id': self.garment.id, 'quantity': 2, 'price_unit': 100, 'tailor_id': tailor.id}),
            Command.create({'garment_type_id': self.second_garment.id, 'quantity': 3, 'price_unit': 50, 'tailor_id': tailor.id}),
        ])
        self.assertEqual(order.quantity, 5)
        self.assertIn(self.garment.name, order.kanban_garment_summary)
        self.assertIn(self.second_garment.name, order.kanban_garment_summary)
        self.assertEqual(order.tailor_name, tailor.name)
        self.assertEqual(order.amount_total, 350)

    def test_workflow_buttons_and_group_membership_preserve_data(self):
        order = self._order().with_context(skip_stitching_validation=True, skip_delivery_payment_validation=True)
        self.env['tailoring.order.line'].create({'order_id': order.id, 'garment_type_id': self.garment.id, 'price_unit': 0})
        confirm_cutting(order)
        before = order.read(['customer_name', 'partner_id', 'delivery_date', 'amount_total', 'advance_payment', 'invoice_id'])
        with self.assertRaises(UserError):
            order.write({'state': 'done'})
        for action, expected in [
            ('action_start_stitching', 'stitching'), ('action_mark_done', 'done'),
            ('action_mark_delivered', 'delivered'),
        ]:
            getattr(order, action)()
            self.assertEqual(order.state, expected)
            groups = self.env['tailoring.order'].read_group([('id', '=', order.id)], ['state'], ['state'])
            self.assertEqual([g['state'] for g in groups if g['state_count']], [expected])
        with self.assertRaises(UserError):
            order.write({'state': 'pending'})
        self.assertEqual(order.read(list(before[0].keys() - {'id'})), before)

    def test_zero_order_balance_does_not_change_invoice_payment_status(self):
        order = self._order(order_line_ids=[Command.create({
            'garment_type_id': self.garment.id, 'quantity': 1, 'price_unit': 100,
        })], advance_payment=100)
        self.assertEqual(order.remaining_balance, 0)
        self.assertEqual(order.kanban_invoice_state, 'draft')
        self.assertNotEqual(order.invoice_status, 'paid')
        before = order.invoice_id.read(['state', 'payment_state', 'amount_total', 'invoice_line_ids'])
        order.read(['kanban_garment_summary', 'kanban_invoice_state', 'quantity', 'tailor_name'])
        self.assertEqual(order.invoice_id.read(list(before[0].keys() - {'id'})), before)

    def test_board_uses_scoped_renderer_and_prevents_dragging(self):
        view = self.env.ref('nx_tailoring_management.view_tailoring_order_kanban')
        arch = etree.fromstring(view.arch_db)
        self.assertEqual(arch.get('js_class'), 'nx_tailoring_kanban')
        self.assertEqual(arch.get('records_draggable'), 'false')
        self.assertEqual(arch.get('groups_draggable'), 'false')
        self.assertIn('Stitched Suits', view.arch_db)
        self.assertTrue(arch.xpath("//field[@name='invoice_status']"))
