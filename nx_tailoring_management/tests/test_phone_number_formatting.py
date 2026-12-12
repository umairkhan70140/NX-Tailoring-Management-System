from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from ..models.phone_utils import normalize_customer_phone, phone_identity, display_phone

@tagged('post_install', '-at_install', 'phone_number_formatting')
class TestPhoneNumberFormatting(TransactionCase):
    def test_mobile_validation(self):
        for text in ['03001234567', '0300-1234567']:
            self.assertEqual(normalize_customer_phone(text), '0300-1234567')
        for text in ['0300123456','030012345678','04001234567','+923001234567','ABC','0300-123-4567']:
            with self.assertRaises(ValidationError): normalize_customer_phone(text)
        self.assertEqual(phone_identity('+923001234567'), phone_identity('0300-1234567'))
        self.assertEqual(display_phone('+923001234567'), '0300-1234567')

    def test_save_reopen_and_contact_sync(self):
        order = self.env['tailoring.order'].create({'customer_name':'Pakistani phone test','customer_phone':'03001234567','gender':'gents','delivery_date':fields.Date.today()})
        self.assertEqual(order.partner_id.phone, '0300-1234567')
        order.customer_phone = '03219876543'
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertEqual(order.customer_phone, '0321-9876543')
        self.assertEqual(order.customer_id_code, '6543')
        with self.assertRaises(ValidationError), self.cr.savepoint(): order.customer_phone = '+12025550123'
        partner = self.env['res.partner'].create({'name':'Mobile contact','phone':'03001234567','is_tailoring_customer':True})
        self.assertEqual(partner.phone,'0300-1234567')
        with self.assertRaises(ValidationError), self.cr.savepoint(): partner.phone = '123'
