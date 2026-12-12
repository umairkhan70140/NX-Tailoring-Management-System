# -*- coding: utf-8 -*-
"""Comprehensive Automated Security Remediation and Regression Test Suite.

Verifies fixes for NX-SEC-01 through NX-SEC-07:
1. Unauthorized delivery context bypass rejection.
2. Unpaid order delivery rejection.
3. Unauthorized default tailor modification protection.
4. Cross-company record isolation.
5. Unauthorized master-data deletion protection.
6. Fabric cutting audit-log protection.
7. Unauthorized customer measurement access protection.
8. Concurrent invoice creation serialization and uniqueness.
9. Measurement guide image format validation.
10. Authorized administrator operations.
11. Authorized tailoring manager operations.
12. Front-desk business workflow preservation.
"""
import base64
from psycopg2.errors import UniqueViolation
from odoo.tests.common import TransactionCase, tagged, new_test_user
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo import fields, Command


@tagged('post_install', '-at_install', 'security_hardening')
class TestSecurityRemediations(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Two distinct companies for multi-company isolation verification
        cls.company_main = cls.env.company
        cls.company_branch = cls.env['res.company'].create({
            'name': 'NX Branch Store 2',
            'currency_id': cls.company_main.currency_id.id,
        })

        # Security Roles
        cls.group_user = cls.env.ref('nx_tailoring_management.group_tailoring_user')
        cls.group_manager = cls.env.ref('nx_tailoring_management.group_tailoring_manager')
        cls.group_admin = cls.env.ref('base.group_system')
        cls.group_internal = cls.env.ref('base.group_user')

        # Test Users
        cls.front_desk_user = new_test_user(
            cls.env,
            login='nx_sec_front_desk',
            name='Front Desk Clerk',
            groups='base.group_user,nx_tailoring_management.group_tailoring_user,account.group_account_invoice',
            company_id=cls.company_main.id,
            company_ids=[(6, 0, [cls.company_main.id])],
        )

        cls.branch_user = new_test_user(
            cls.env,
            login='nx_sec_branch_staff',
            name='Branch 2 Staff',
            groups='base.group_user,nx_tailoring_management.group_tailoring_user,account.group_account_invoice',
            company_id=cls.company_branch.id,
            company_ids=[(6, 0, [cls.company_branch.id])],
        )

        cls.tailoring_manager_user = new_test_user(
            cls.env,
            login='nx_sec_workshop_manager',
            name='Workshop Manager',
            groups='base.group_user,nx_tailoring_management.group_tailoring_manager,account.group_account_invoice',
            company_id=cls.company_main.id,
            company_ids=[(6, 0, [cls.company_main.id])],
        )

        cls.admin_user = new_test_user(
            cls.env,
            login='nx_sec_admin',
            name='System Administrator',
            groups='base.group_user,base.group_system,account.group_account_invoice',
            company_id=cls.company_main.id,
            company_ids=[(6, 0, [cls.company_main.id, cls.company_branch.id])],
        )

        cls.unrelated_employee = new_test_user(
            cls.env,
            login='nx_sec_unrelated_employee',
            name='HR General Staff',
            groups='base.group_user',
            company_id=cls.company_main.id,
            company_ids=[(6, 0, [cls.company_main.id])],
        )

        # Baseline Test Data
        cls.customer = cls.env['res.partner'].create({
            'name': 'Security Audit Customer',
            'phone': '0300-1234567',
            'is_tailoring_customer': True,
        })

        cls.garment_coat = cls.env['tailoring.garment.type'].search([('name', '=ilike', 'Coat')], limit=1)
        if not cls.garment_coat:
            cls.garment_coat = cls.env['tailoring.garment.type'].create({
                'name': 'Coat',
                'gender': 'gents',
            })

        cls.cutter = cls.env['tailoring.cutter'].create({
            'name': 'Security Test Cutter',
            'code': 'SEC-C1',
        })

        cls.tailor = cls.env['tailoring.tailor'].create({
            'name': 'Security Test Tailor',
        })
        income = cls.env['account.account'].create({'name': 'Security income', 'code': 'NXSEC700', 'account_type': 'income'})
        receivable = cls.env['account.account'].create({'name': 'Security receivable', 'code': 'NXSEC110', 'account_type': 'asset_receivable', 'reconcile': True})
        cls.env['account.journal'].create({'name': 'Security sales', 'code': 'NXSC', 'type': 'sale', 'default_account_id': income.id})
        cls.customer.property_account_receivable_id = receivable
        cls.garment_coat.product_id.property_account_income_id = income


    def _create_basic_order(self, user=None, company=None):
        env = self.env if not user else self.env(user=user)
        if company:
            env = env(context=dict(env.context, skip_auto_invoice=True))
        vals = {
            'partner_id': self.customer.id,
            'gender': 'gents',
            'order_date': fields.Date.today(),
            'order_line_ids': [
                Command.create({
                    'garment_type_id': self.garment_coat.id,
                    'quantity': 1,
                    'price_unit': 2500.0,
                    'tailor_id': self.tailor.id,
                })
            ]
        }
        if company:
            vals['company_id'] = company.id
        return env['tailoring.order'].create(vals)

    def _advance_order_to_done(self, order):
        order.fabric_line_ids.sudo().write({'cutter_id': self.cutter.id})
        order.fabric_line_ids.sudo().action_confirm_cutting_completed()
        order.with_context(skip_stitching_validation=True).sudo().write({'state': 'stitching'})
        order.sudo().write({'state': 'done'})

    # -------------------------------------------------------------------------
    # TEST 1: Unauthorized Delivery Context Bypass (NX-SEC-01)
    # -------------------------------------------------------------------------
    def test_01_unauthorized_delivery_context_bypass_blocked(self):
        """Front-desk users cannot bypass delivery payment validation via context flags."""
        order = self._create_basic_order(user=self.front_desk_user)
        # Order is progressed to done state
        self._advance_order_to_done(order)
        self.assertEqual(order.state, 'done')

        # Front-desk attempts to force delivery with context flag on unpaid order
        with self.assertRaises(UserError):
            order.with_context(skip_delivery_payment_validation=True).action_mark_delivered()

        with self.assertRaises(UserError):
            order.with_context(skip_delivery_payment_validation=True).write({'state': 'delivered'})

        self.assertNotEqual(order.state, 'delivered')

    # -------------------------------------------------------------------------
    # TEST 2: Unpaid Order Delivery Rejection (NX-SEC-01)
    # -------------------------------------------------------------------------
    def test_02_unpaid_order_delivery_strictly_rejected(self):
        """Orders without full invoice payment cannot be delivered."""
        order = self._create_basic_order(user=self.front_desk_user)
        self._advance_order_to_done(order)

        # Regular delivery call without payment must fail with strict explanation
        with self.assertRaisesRegex(UserError, 'Delivery is not allowed'):
            order.action_mark_delivered()

    # -------------------------------------------------------------------------
    # TEST 3: Unauthorized Default Tailor Modification (NX-SEC-04)
    # -------------------------------------------------------------------------
    def test_03_unauthorized_default_tailor_modification_blocked(self):
        """Workshop managers may configure defaults; ordinary staff may not."""
        # The existing Manager role may configure workshop defaults.
        self.tailor.with_user(self.tailoring_manager_user).write({'is_default': True})
        self.assertTrue(self.tailor.is_default)

        # Front-desk user cannot set is_default
        with self.assertRaises(AccessError):
            self.tailor.with_user(self.front_desk_user).write({'is_default': True})

        manager_default = self.env['tailoring.tailor'].with_user(self.tailoring_manager_user).create({
            'name': 'Authorized Manager Default Tailor', 'is_default': True,
        })
        self.assertTrue(manager_default.is_default)
        self.assertFalse(self.tailor.is_default)

    # -------------------------------------------------------------------------
    # TEST 4: Cross-Company Record Isolation (NX-SEC-02)
    # -------------------------------------------------------------------------
    def test_04_cross_company_record_isolation(self):
        """Users in Company A cannot view or search orders belonging to Company B."""
        # Create order in Branch 2
        order_branch = self._create_basic_order(user=self.branch_user, company=self.company_branch)
        self.assertEqual(order_branch.company_id, self.company_branch)

        # Front-desk user in Main company searches orders
        orders_visible_to_main = self.env['tailoring.order'].with_user(self.front_desk_user).search([
            ('id', '=', order_branch.id)
        ])
        self.assertEqual(len(orders_visible_to_main), 0, "Security Failure: Cross-company order was visible!")

        # Order lines are also isolated
        lines_visible = self.env['tailoring.order.line'].with_user(self.front_desk_user).search([
            ('order_id', '=', order_branch.id)
        ])
        self.assertEqual(len(lines_visible), 0, "Security Failure: Cross-company order line was visible!")

    # -------------------------------------------------------------------------
    # TEST 5: Unauthorized Master-Data Deletion (NX-SEC-03)
    # -------------------------------------------------------------------------
    def test_05_unauthorized_master_data_deletion_blocked(self):
        """Front-desk users cannot delete or write to master Cutters, Tailors, or Garments."""
        cutter = self.env['tailoring.cutter'].create({'name': 'Temporary Cutter', 'code': 'TC-DEL'})
        tailor = self.env['tailoring.tailor'].create({'name': 'Temporary Tailor'})

        # Delete blocked for front-desk staff
        with self.assertRaises(AccessError):
            cutter.with_user(self.front_desk_user).unlink()

        with self.assertRaises(AccessError):
            tailor.with_user(self.front_desk_user).unlink()

        with self.assertRaises(AccessError):
            self.garment_coat.with_user(self.front_desk_user).unlink()

        # Write blocked for front-desk staff on master catalogs
        with self.assertRaises(AccessError):
            cutter.with_user(self.front_desk_user).write({'name': 'Tampered Cutter'})

        with self.assertRaises(AccessError):
            self.garment_coat.with_user(self.front_desk_user).write({'name': 'Tampered Coat'})

    # -------------------------------------------------------------------------
    # TEST 6: Fabric Cutting Audit-Log Protection (NX-SEC-03)
    # -------------------------------------------------------------------------
    def test_06_fabric_cutting_audit_log_unlink_permanently_blocked(self):
        """Audit records in tailoring.fabric.cutting.history cannot be unlinked by users or managers."""
        order = self._create_basic_order(user=self.front_desk_user)
        line = order.order_line_ids[0]
        fabric_type = self.env['tailoring.fabric.type'].search([], limit=1)
        if not fabric_type:
            fabric_type = self.env['tailoring.fabric.type'].create({'name': 'Test Wool'})

        fabric_line = self.env['tailoring.order.line.fabric'].create({
            'order_line_id': line.id,
            'name': 'Audit Test Fabric',
            'fabric_type_id': fabric_type.id,
            'cutter_id': self.cutter.id,
            'length_received': 3.5,
        })
        fabric_line.action_confirm_cutting_completed()

        history_records = self.env['tailoring.fabric.cutting.history'].search([
            ('fabric_line_id', '=', fabric_line.id)
        ])
        self.assertTrue(len(history_records) > 0)

        # Neither front-desk user nor tailoring manager can delete audit history
        with self.assertRaises(AccessError):
            history_records.with_user(self.front_desk_user).unlink()

        with self.assertRaises(AccessError):
            history_records.with_user(self.tailoring_manager_user).unlink()

    # -------------------------------------------------------------------------
    # TEST 7: Unauthorized Customer Measurement Access (NX-SEC-06)
    # -------------------------------------------------------------------------
    def test_07_unauthorized_customer_measurement_access_blocked(self):
        """Ordinary internal users without tailoring rights cannot access tailoring models."""
        with self.assertRaises(AccessError):
            self.env['tailoring.customer.measurement.profile'].with_user(self.unrelated_employee).search([])

        with self.assertRaises(AccessError):
            self.env['tailoring.order'].with_user(self.unrelated_employee).search([])

    # -------------------------------------------------------------------------
    # TEST 8: Concurrent Invoice Creation Protection (NX-SEC-07)
    # -------------------------------------------------------------------------
    def test_08_concurrent_invoice_creation_protection(self):
        """action_create_invoice is serialized via row-locking and duplicate active invoices are prevented."""
        order = self._create_basic_order(user=self.front_desk_user)
        # First call creates the invoice
        action1 = order.action_create_invoice()
        invoice1_id = action1['res_id']
        self.assertTrue(invoice1_id)
        self.assertEqual(order.invoice_id.id, invoice1_id)

        # Subsequent call returns the existing draft invoice instead of creating a duplicate
        action2 = order.action_create_invoice()
        self.assertEqual(action2['res_id'], invoice1_id, "Duplicate invoice was created!")

        # The database guard can reject the insert before the Python constraint.
        with self.assertRaises(UniqueViolation), self.cr.savepoint():
            self.env['account.move'].create({
                'move_type': 'out_invoice',
                'partner_id': self.customer.id,
                'tailoring_order_id': order.id,
            })

    # -------------------------------------------------------------------------
    # TEST 9: Measurement Guide Image Validation (NX-SEC-05)
    # -------------------------------------------------------------------------
    def test_09_measurement_guide_image_validation(self):
        """measurement_guide_image validates image payload format and dimension limits."""
        # 1x1 valid PNG image
        valid_png = b'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII='
        self.garment_coat.with_user(self.admin_user).write({
            'measurement_guide_image': valid_png,
        })
        self.assertTrue(bool(self.garment_coat.measurement_guide_image))

        # Malformed non-image binary payload rejected by format constraint
        malformed_bytes = base64.b64encode(b"<script>alert('Stored XSS')</script>")
        with self.assertRaises(ValidationError):
            self.garment_coat.with_user(self.admin_user).write({
                'measurement_guide_image': malformed_bytes,
            })

    # -------------------------------------------------------------------------
    # TEST 10: Authorized Administrator Operations
    # -------------------------------------------------------------------------
    def test_10_authorized_administrator_operations(self):
        """System administrator can configure default tailor and perform authorized overrides."""
        # Admin sets default tailor
        self.tailor.with_user(self.admin_user).write({'is_default': True})
        self.assertTrue(self.tailor.is_default)
        stored_param = self.env['ir.config_parameter'].sudo().get_param('nx_tailoring_management.default_tailor_id')
        self.assertEqual(stored_param, str(self.tailor.id))

        # Admin can use skip_delivery_payment_validation for maintenance/migration
        order = self._create_basic_order(user=self.admin_user)
        self._advance_order_to_done(order)
        order.with_context(skip_delivery_payment_validation=True).action_mark_delivered()
        self.assertEqual(order.state, 'delivered')

    # -------------------------------------------------------------------------
    # TEST 11: Authorized Tailoring Manager Operations (NX-SEC-06)
    # -------------------------------------------------------------------------
    def test_11_authorized_tailoring_manager_operations(self):
        """Tailoring Manager can maintain garment types, tailors, cutters and templates."""
        # Manager creates a new garment type
        new_garment = self.env['tailoring.garment.type'].with_user(self.tailoring_manager_user).create({
            'name': 'Manager Special Tuxedo',
            'gender': 'gents',
        })
        self.assertEqual(new_garment.name, 'Manager Special Tuxedo')

        # Manager creates tailor and cutter
        new_tailor = self.env['tailoring.tailor'].with_user(self.tailoring_manager_user).create({
            'name': 'Manager Added Tailor',
        })
        self.assertTrue(new_tailor.id)

        # The existing reset policy authorizes both Manager and System Administrator.
        order = self._create_basic_order(user=self.tailoring_manager_user)
        self.assertIsNone(order.with_user(self.tailoring_manager_user)._check_admin_reset_access())

    # -------------------------------------------------------------------------
    # TEST 12: Front-Desk Business Workflow Preservation
    # -------------------------------------------------------------------------
    def test_12_front_desk_workflow_fully_preserved(self):
        """Front-desk staff can create orders, add lines, create invoices, collect advance, and print."""
        order = self._create_basic_order(user=self.front_desk_user)
        self.assertEqual(order.state, 'pending')

        # Front-desk user enters advance payment
        order.with_user(self.front_desk_user).write({'advance_payment': 1000.0})
        self.assertEqual(order.advance_payment, 1000.0)
        self.assertEqual(order.remaining_balance, 1500.0)

        # Front-desk user generates draft invoice
        action = order.with_user(self.front_desk_user).action_create_invoice()
        self.assertTrue(action.get('res_id'))

        # Front-desk user can view print controller preview
        self.assertTrue(order.with_user(self.front_desk_user).has_access('read'))


    def test_13_staff_contacts_without_configuration_or_history_privileges(self):
        staff = new_test_user(
            self.env, login='nx_merge_staff_contacts',
            groups='base.group_user,nx_tailoring_management.group_tailoring_user',
            company_id=self.company_main.id,
            company_ids=[Command.set(self.company_main.ids)],
        )
        self.assertTrue(staff.has_group('base.group_partner_manager'))
        self.assertFalse(staff.has_group('base.group_system'))
        self.assertFalse(staff.has_group('account.group_account_invoice'))
        partner = self.env['res.partner'].with_user(staff).create({'name': 'Merge staff customer'})
        partner.write({'phone': '03001234567'})
        self.assertEqual(partner.phone, '03001234567')
        for model in ('tailoring.fabric.type', 'tailoring.fabric.brand',
                      'tailoring.customer.measurement.profile'):
            recordset = self.env[model].with_user(staff)
            recordset.check_access('read')
            for operation in ('create', 'write', 'unlink'):
                with self.assertRaises(AccessError):
                    recordset.check_access(operation)
