from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged('post_install', '-at_install', 'customer_id')
class TestCustomerId(TransactionCase):
    def order(self, phone, **extra):
        return self.env['tailoring.order'].create({
            'customer_name': 'Customer ID validation', 'customer_phone': phone, 'gender': 'gents',
            'garment_type_id': self.env.ref('nx_tailoring_management.garment_coat').id,
            'delivery_date': fields.Date.today(), **extra,
        })

    def test_phone_is_required(self):
        self.assertTrue(self.env['tailoring.order']._fields['customer_phone'].required)
        with self.assertRaisesRegex(UserError, 'customer phone'), self.cr.savepoint():
            self.order(False)

    def test_formats_and_preserves_leading_zeroes(self):
        for phone, expected in [('03001234567', '4567'), ('0300-1234567', '4567'),
                                ('0300-0000001', '0001')]:
            with self.subTest(phone=phone):
                order = self.order(phone)
                self.assertEqual(order.customer_id_code, expected)
                self.assertTrue(order.name.startswith('TAIL/'))
                order.flush_recordset(['customer_id_code'])
                order.invalidate_recordset(['customer_id_code'])
                self.assertEqual(order.customer_id_code, expected)

    def test_phone_edits_update_code_without_changing_order_reference(self):
        order = self.order('03001234567')
        reference = order.name
        order.customer_phone = '0321-0009876'
        self.assertEqual(order.customer_id_code, '9876')
        self.assertEqual(order.name, reference)
        self.assertFalse(self.env['tailoring.order'].search([
            ('id', '=', order.id), ('customer_id_code', '=', '4567')]))

    def test_collisions_archived_cancelled_and_other_pages_remain_searchable(self):
        first = self.order('03001234567')
        second = self.order('03217654567')
        third = self.order('03450004567')
        second.action_archive()
        third._cancel_order('Disposable customer search fixture', 'pending')
        user = new_test_user(self.env, login='nx_customer_search_staff', groups='base.group_user,nx_tailoring_management.group_tailoring_user')
        model = self.env['tailoring.order'].with_user(user).with_context(
            active_test=False, include_cancelled=True, hide_cancelled=False)
        result = model.search([('customer_id_code', '=', '4567')])
        self.assertTrue(set((first | second | third).ids) <= set(result.ids))
        self.assertEqual(len({first.name, second.name, third.name}), 3)
        self.assertNotIn(second, self.env['tailoring.order'].search([('customer_id_code', '=', '4567')]))
        self.assertFalse(model.search([('customer_id_code', '=', '9999')]))

    def test_short_numbers_do_not_get_invented_digits(self):
        unsaved = self.env['tailoring.order'].new({'customer_phone': '123'})
        self.assertFalse(unsaved.customer_id_code)
        field = self.env['tailoring.order']._fields['customer_id_code']
        self.assertTrue(field.store)
        self.assertTrue(field.index)
        self.assertTrue(field.readonly)

    def test_native_form_requires_phone_and_updates_readonly_customer_id(self):
        from odoo.tests import Form
        from lxml import etree

        garment = self.env.ref('nx_tailoring_management.garment_coat')
        form = Form(self.env['tailoring.order'].with_context(default_garment_type_id=garment.id))
        form.customer_name = 'Native Customer ID form'
        form.gender = 'gents'
        form.delivery_date = fields.Date.today()
        with self.assertRaises(AssertionError):
            form.save()
        form.customer_phone = '0300-1234567'
        self.assertEqual(form.customer_id_code, '4567')
        saved = form.save()
        self.assertEqual(saved.customer_id_code, '4567')
        view = self.env.ref('nx_tailoring_management.view_customer_id_order_search_list')
        arch = etree.fromstring(self.env['tailoring.order'].get_view(view.id, 'list')['arch'])
        self.assertEqual(arch.xpath('/list/field/@name'), [
            'name', 'customer_id_code', 'customer_name', 'customer_phone', 'state', 'order_date',
        ])
