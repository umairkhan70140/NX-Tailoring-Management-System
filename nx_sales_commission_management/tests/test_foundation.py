from datetime import timedelta

from psycopg2 import IntegrityError
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install')
class TestCommissionFoundation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.company'].create({'name': 'NX Commission Test Company'})
        cls.other = cls.env['res.company'].create({'name': 'NX Commission Second Company'})
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=[cls.company.id]))
        cls.Policy = cls.env['nx.commission.company.policy']
        cls.Worker = cls.env['nx.commission.worker']
        cls.Rate = cls.env['nx.commission.rate.rule']
        cls.policy = cls.Policy.create({'company_id': cls.company.id})
        cls.other_policy = cls.Policy.with_company(cls.other).create({'company_id': cls.other.id})
        prefix = 'nx_sales_commission_management.'
        cls.manager = new_test_user(cls.env, login='nx_core_manager', groups=prefix + 'group_manager', company_id=cls.company.id, company_ids=[Command.set([cls.company.id])])
        cls.owner = new_test_user(cls.env, login='nx_core_owner', groups=prefix + 'group_owner', company_id=cls.company.id, company_ids=[Command.set([cls.company.id])])
        cls.staff = new_test_user(cls.env, login='nx_core_worker', groups=prefix + 'group_workshop', company_id=cls.company.id, company_ids=[Command.set([cls.company.id])])
        cls.salesperson = new_test_user(cls.env, login='nx_core_sales', groups=prefix + 'group_salesperson', company_id=cls.company.id, company_ids=[Command.set([cls.company.id])])
        cls.worker = cls.Worker.create({'partner_id': cls.staff.partner_id.id, 'user_id': cls.staff.id, 'is_cutter': True, 'is_tailor': True})
        cls.second_worker = cls.Worker.create({'partner_id': cls.env['res.partner'].create({'name': 'Second Worker'}).id, 'is_cutter': True})
        cls.category = cls.env['product.category'].create({'name': 'Commission Test Category'})
        cls.product = cls.env['product.product'].create({'name': 'Commission Test Garment', 'categ_id': cls.category.id})
        cls.today = fields.Date.today()

    def rule(self, **values):
        vals = {'name': 'Test Cutting Rate', 'operation': 'cutting', 'value': 120,
                'basis': 'unit', 'date_start': self.today - timedelta(days=10)}
        vals.update(values)
        return self.Rate.create(vals)

    def test_worker_multiple_roles_and_audit(self):
        self.assertTrue(self.worker.is_cutter and self.worker.is_tailor)
        self.assertTrue(self.worker.reference.startswith('NXW-'))
        self.assertEqual(self.worker.name, self.staff.partner_id.name)
        self.assertTrue(self.worker.create_uid)
        self.worker.with_user(self.manager).write({'is_salesperson': True})
        self.assertTrue(self.worker.is_salesperson)
        with self.assertRaises(UserError):
            self.worker.write({'partner_id': self.second_worker.partner_id.id})

    @mute_logger('odoo.sql_db')
    def test_duplicate_contact_and_user_prevention(self):
        with self.assertRaises(IntegrityError), self.cr.savepoint():
            self.Worker.create({'partner_id': self.worker.partner_id.id, 'is_tailor': True})
        with self.assertRaises(IntegrityError), self.cr.savepoint():
            self.Worker.create({'partner_id': self.env['res.partner'].create({'name': 'Third Contact'}).id, 'user_id': self.staff.id, 'is_tailor': True})
        self.worker.active = False
        with self.assertRaises(IntegrityError), self.cr.savepoint():
            self.Worker.create({'partner_id': self.worker.partner_id.id, 'is_tailor': True})

    def test_roles_required_and_policy_control(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.Worker.create({'partner_id': self.env['res.partner'].create({'name': 'No Role'}).id})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.policy.enable_cutter = False
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.policy.require_rate_approval = False
        with self.assertRaises(AccessError):
            self.policy.with_user(self.manager).write({'manager_can_approve': True})

    def test_read_own_profile_and_confidential_rates(self):
        own = self.rule(worker_id=self.worker.id)
        own.action_approve()
        default = self.rule()
        default.action_approve()
        other = self.rule(worker_id=self.second_worker.id)
        other.action_approve()
        self.assertEqual(self.Worker.with_user(self.staff).search([]), self.worker)
        self.assertEqual(self.Rate.with_user(self.staff).search([]), own)
        self.assertEqual(self.Rate.with_user(self.staff).browse(own.id).read(['can_approve'])[0]['can_approve'], False)
        with self.assertRaises(AccessError):
            self.worker.with_user(self.staff).write({'is_salesperson': True})
        with self.assertRaises(AccessError):
            other.with_user(self.staff).read(['value'])
        with self.assertRaises(AccessError):
            self.Rate.with_user(self.staff).resolve_rate(self.company.id, 'cutting')

    def test_company_isolation_and_rpc(self):
        remote_worker = self.Worker.with_company(self.other).create({'partner_id': self.env['res.partner'].create({'name': 'Other Company Worker'}).id, 'company_id': self.other.id, 'is_cutter': True})
        remote = self.Rate.with_company(self.other).create({'name': 'Other Company Rate', 'company_id': self.other.id, 'operation': 'cutting', 'basis': 'unit', 'value': 99})
        for user in [self.manager, self.owner, self.staff]:
            self.assertNotIn(remote_worker, self.Worker.with_user(user).search([]))
            self.assertNotIn(remote, self.Rate.with_user(user).search([]))
            with self.assertRaises(AccessError):
                remote.with_user(user).read(['value'])
            with self.assertRaises(AccessError):
                self.Rate.with_user(user).resolve_rate(self.other.id, 'cutting')
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.rule(worker_id=remote_worker.id)

    def test_fixed_percentage_and_invalid_values(self):
        self.rule().action_approve()
        percent = self.rule(operation='pos_sale', method='percentage', basis='net_sale', value=12.5)
        percent.action_approve()
        for vals in [{'value': -1}, {'method': 'percentage', 'value': 101}, {'value': float('inf')}]:
            with self.assertRaises(ValidationError), self.cr.savepoint():
                self.rule(**vals)
        undecided = self.rule(operation='stitching', basis='undecided')
        with self.assertRaises(ValidationError), self.cr.savepoint():
            undecided.action_approve()

    def test_dates_and_overlap(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.rule(date_end=self.today - timedelta(days=11))
        self.rule(date_end=self.today).action_approve()
        conflict = self.rule(date_start=self.today)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            conflict.action_approve()
        self.assertEqual(conflict.state, 'draft')
        self.rule(date_start=self.today + timedelta(days=1)).action_approve()
        self.assertEqual(self.Rate.resolve_rate(self.company.id, 'stitching')['status'], 'missing')

    def test_approval_permissions_and_forged_metadata(self):
        rule = self.rule()
        with self.assertRaises(AccessError):
            rule.with_user(self.manager).action_approve()
        with self.assertRaises(AccessError):
            rule.with_user(self.staff).action_approve()
        for vals in [{'state': 'approved'}, {'approved_by_id': self.owner.id}, {'version': 99}]:
            with self.assertRaises(AccessError):
                rule.with_user(self.manager).with_context(_nx_rate_internal=True).write(vals)
        with self.assertRaises(AccessError):
            self.rule(state='approved')
        self.policy.with_user(self.owner).manager_can_approve = True
        rule.with_user(self.manager).action_approve()
        self.assertEqual(rule.approved_by_id, self.manager)
        with self.assertRaises(UserError):
            rule.write({'value': 9})
        with self.assertRaises(UserError):
            rule.unlink()

    def test_versioning_preserves_past_and_future_resolution(self):
        rule = self.rule()
        rule.action_approve()
        original = rule.read(['value', 'date_start', 'date_end', 'currency_id'])[0]
        action = rule.action_new_version()
        revision = self.Rate.browse(action['res_id'])
        revision.write({'value': 150, 'date_start': self.today + timedelta(days=2)})
        self.assertEqual(rule.effective_date_end, False)
        revision.action_approve()
        self.assertEqual(rule.effective_date_end, self.today + timedelta(days=1))
        self.assertEqual(rule.read(['value', 'date_start', 'date_end', 'currency_id'])[0], original)
        self.assertEqual(self.Rate.resolve_rate(self.company.id, 'cutting', date=str(self.today))['rule_id'], rule.id)
        self.assertEqual(self.Rate.resolve_rate(self.company.id, 'cutting', date=str(self.today + timedelta(days=2)))['rule_id'], revision.id)
        with self.assertRaises(UserError):
            rule.action_new_version()
        copied = revision.copy({'name': 'Independent Draft'})
        self.assertEqual(copied.state, 'draft')
        self.assertFalse(copied.previous_version_id)
        self.assertEqual(copied.version, 1)

    def test_precedence_worker_product_and_category(self):
        default = self.rule()
        default.action_approve()
        category = self.rule(category_id=self.product.categ_id.id)
        category.action_approve()
        product = self.rule(product_id=self.product.id)
        product.action_approve()
        self.assertEqual(self.Rate.resolve_rate(self.company.id, 'cutting', self.product.id)['rule_id'], product.id)
        personal = self.rule(worker_id=self.worker.id)
        personal.action_approve()
        self.assertEqual(self.Rate.resolve_rate(self.company.id, 'cutting', self.product.id, self.worker.id)['rule_id'], personal.id)
        self.assertEqual(self.Rate.resolve_rate(self.company.id, 'cutting')['rule_id'], default.id)
        child = self.env['product.category'].create({'name': 'Child Category', 'parent_id': self.product.categ_id.id})
        other_product = self.env['product.product'].create({'name': 'Child Product', 'categ_id': child.id})
        child_rule = self.rule(category_id=child.id)
        child_rule.action_approve()
        self.assertEqual(self.Rate.resolve_rate(self.company.id, 'cutting', other_product.id)['rule_id'], child_rule.id)

    def test_currency_policy_and_defaults(self):
        currency = self.env['res.currency'].search([('id', '!=', self.company.currency_id.id), ('active', '=', True)], limit=1)
        if not currency:
            currency = self.env['res.currency'].with_context(active_test=False).search([('id', '!=', self.company.currency_id.id)], limit=1)
            currency.active = True
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.rule(currency_id=currency.id)
        self.policy.write({'currency_mode': 'allowed', 'allowed_currency_ids': [Command.link(currency.id)], 'default_fixed_basis': 'unit'})
        rule = self.rule(currency_id=currency.id)
        rule.action_approve()
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.policy.write({'currency_mode': 'company'})
        created = self.Rate.create({'name': 'Explicit Default Basis', 'operation': 'stitching', 'value': 100})
        self.assertEqual(created.basis, 'unit')
        self.assertEqual(self.policy.earning_policy, 'undecided')
        self.assertEqual(self.policy.settlement_policy, 'undecided')

    def test_archive_and_history_retention(self):
        rule = self.rule(worker_id=self.worker.id)
        rule.action_approve()
        self.worker.active = False
        with self.assertRaises(ValidationError):
            self.Rate.resolve_rate(self.company.id, 'cutting', worker_id=self.worker.id)
        with self.assertRaises(UserError):
            self.worker.unlink()
        with self.assertRaises(UserError):
            self.policy.unlink()
        self.assertEqual(rule.state, 'approved')

    def test_views_menus_and_internal_settlement_contract(self):
        for xmlid in ['worker_form', 'worker_list', 'worker_search', 'rate_form', 'rate_list', 'rate_search', 'policy_form', 'policy_dashboard', 'menu_root']:
            self.assertTrue(self.env.ref('nx_sales_commission_management.' + xmlid).exists())
        view = self.env['nx.commission.worker'].with_user(self.manager).get_views([(self.env.ref('nx_sales_commission_management.worker_form').id, 'form')])
        self.assertIn('<form', view['views']['form']['arch'])
        self.assertIn('nx.commission.earning', self.env.registry)
        self.assertIn('nx.commission.settlement', self.env.registry)
        self.assertIn('nx.commission.worker.payment', self.env.registry)
        self.assertNotIn('account_payment_id', self.env['nx.commission.worker.payment']._fields)
        self.assertNotIn('move_id', self.env['nx.commission.worker.payment']._fields)

    def test_clean_settings_keeps_essential_actions_and_hides_native_navigation(self):
        prefix = 'nx_sales_commission_management.'
        root = self.env.ref(prefix + 'menu_root')
        self.assertEqual(root.action, self.env.ref(prefix + 'action_owner_dashboard'))
        owned = self.env['ir.model.data'].search([
            ('module', '=', 'nx_sales_commission_management'), ('model', '=', 'ir.ui.menu'),
        ])
        menus = self.env['ir.ui.menu'].browse(owned.mapped('res_id')).exists().filtered('active')
        self.assertEqual(menus, root)
        self.assertFalse(root.child_id.filtered('active'))
        owner_sections = self.Policy.with_user(self.owner).get_owner_settings_sections()
        self.assertEqual([section['key'] for section in owner_sections], [
            'sales', 'workshop', 'payments',
        ])
        owner_actions = {action['id'] for section in owner_sections for action in section['actions']}
        essential = {
            'action_rates', 'action_reviews', 'action_earning_reviews', 'action_earning_adjustments',
            'action_settlement_reviews', 'action_policies', 'action_worker_links', 'action_assignments',
            'action_worker_salaries', 'action_settlements', 'action_worker_payments', 'action_payout_methods',
        }
        expected_actions = {self.env.ref(prefix + key).id for key in essential}
        if self.env['pos.config'].with_user(self.owner).has_access('read'):
            expected_actions.add(self.env.ref('point_of_sale.action_pos_config_tree').id)
        self.assertEqual(owner_actions, expected_actions)
        self.assertTrue(self.Policy.with_user(self.owner).get_owner_dashboard()['can_open_settings'])
        for key in ('action_workers', 'action_cutter_earnings', 'action_tailor_earnings', 'action_pos_earnings',
                    'action_outstanding_settlements', 'action_worker_payment_history'):
            action = self.env.ref(prefix + key)
            self.assertNotIn(action.id, owner_actions)
            self.assertTrue(action.exists())

    def test_settings_filters_shortcuts_by_manager_role(self):
        reporter = new_test_user(self.env, login='nx_clean_settings_reporter',
            groups='nx_sales_commission_management.group_owner_reporting', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)])
        sections = self.Policy.with_user(reporter).get_owner_settings_sections()
        self.assertEqual([section['key'] for section in sections], ['sales', 'payments'])
        actions = {item['id'] for section in sections for item in section['actions']}
        for xmlid in ('action_policies', 'action_worker_salaries', 'action_payout_methods',
                      'action_earning_reviews', 'action_worker_links', 'action_assignments'):
            self.assertNotIn(self.env.ref('nx_sales_commission_management.' + xmlid).id, actions)
        for worker in (self.staff, self.salesperson, self.manager):
            with self.assertRaises(AccessError):
                self.Policy.with_user(worker).get_owner_settings_sections()

    def test_same_contact_separate_company_and_admin_rights(self):
        worker = self.Worker.with_company(self.other).create({'partner_id': self.worker.partner_id.id, 'company_id': self.other.id, 'is_tailor': True})
        self.assertNotEqual(worker, self.worker)
        self.assertNotEqual(worker.reference, self.worker.reference)
        self.assertTrue(self.env.ref('base.user_admin').has_group('nx_sales_commission_management.group_owner'))
        with self.assertRaises(AccessError):
            self.Policy.with_user(self.manager).create({'company_id': self.company.id})
        with self.assertRaises(AccessError):
            self.Worker.with_user(self.staff).create({'partner_id': self.second_worker.partner_id.id, 'is_cutter': True})

    def test_revision_not_retroactive_and_draft_does_not_truncate(self):
        original = self.rule()
        original.action_approve()
        revision = self.Rate.browse(original.action_new_version()['res_id'])
        revision.date_start = self.today - timedelta(days=1)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            revision.action_approve()
        self.assertFalse(original.effective_date_end)
        revision.unlink()
        self.assertFalse(original.next_version_ids)
        self.assertEqual(self.Rate.resolve_rate(self.company.id, 'cutting')['rule_id'], original.id)

    @mute_logger('odoo.sql_db')
    def test_policy_uniqueness_disabled_operations_and_scope(self):
        with self.assertRaises(IntegrityError), self.cr.savepoint():
            self.Policy.create({'company_id': self.company.id})
        self.policy.enable_salesperson = False
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.rule(operation='pos_sale')
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.rule(category_id=self.category.id, product_id=self.product.id)
        with self.assertRaises(ValidationError):
            self.Rate.resolve_rate(self.company.id, 'pos_sale', worker_id=self.worker.id)
        with self.assertRaises(ValidationError):
            self.Rate.resolve_rate(self.company.id, 'cutting', worker_id=99999999)

    def test_defaults_and_native_form_loading(self):
        from odoo.tests import Form
        self.policy.default_fixed_basis = 'unit'
        with Form(self.Rate, view='nx_sales_commission_management.rate_form') as form:
            form.name = 'Native Form Rate'
            form.operation = 'stitching'
            form.value = 150
        self.assertEqual(form.record.basis, 'unit')
        self.assertEqual(form.record.currency_id, self.company.currency_id)

    def test_internal_serialization_counter_protected(self):
        with self.assertRaises(ValidationError):
            self.policy.write({'rate_lock_version': 100})
        before = self.policy.rate_lock_version
        rule = self.rule()
        rule.action_approve()
        self.assertGreater(self.policy.rate_lock_version, before)

    def test_context_defaults_cannot_publish_or_forge_rate_history(self):
        contexts = [
            {'default_state': 'approved'}, {'default_approved_by_id': self.owner.id},
            {'default_approved_at': str(fields.Datetime.now())},
            {'default_version': 99}, {'default_previous_version_id': 1},
            {'default_state': 'approved', '_nx_rate_internal': True},
        ]
        before = self.Rate.search_count([])
        for context in contexts:
            with self.subTest(context=context), self.assertRaises(AccessError), self.cr.savepoint():
                self.Rate.with_user(self.manager).with_context(**context).create({
                    'name': 'Untrusted defaults', 'operation': 'cutting', 'value': 9999, 'basis': 'unit'})
        self.assertEqual(self.Rate.search_count([]), before)
        draft = self.Rate.with_user(self.manager).with_context(default_state='draft', default_version=1).create({
            'name': 'Safe draft defaults', 'operation': 'cutting', 'value': 100, 'basis': 'unit'})
        self.assertEqual(draft.state, 'draft')
        self.assertFalse(draft.approved_by_id or draft.approved_at or draft.previous_version_id)
        with self.assertRaises(AccessError):
            draft.with_user(self.manager).with_context(default_state='approved', _nx_rate_internal=True).action_approve()
        with self.assertRaises(AccessError):
            draft.with_user(self.manager).with_context(_nx_rate_internal=True).write({'state': 'approved'})
        draft.with_user(self.owner).action_approve()
        self.assertEqual(draft.approved_by_id, self.owner)
        with self.assertRaises(UserError):
            draft.with_user(self.manager).write({'value': 1})

    def test_model_defaults_cannot_supply_approval_metadata(self):
        from unittest.mock import patch
        original = type(self.Rate).default_get
        injected = {'state': 'approved', 'version': 99, 'previous_version_id': 123,
                    'approved_by_id': self.owner.id, 'approved_at': str(fields.Datetime.now())}

        def forged_defaults(model, names):
            result = original(model, names)
            result.update({key: value for key, value in injected.items() if key in names})
            return result

        with patch.object(type(self.Rate), 'default_get', forged_defaults):
            rule = self.Rate.with_user(self.manager).create({
                'name': 'Server-owned draft metadata', 'operation': 'cutting', 'value': 10, 'basis': 'unit'})
        self.assertEqual(rule.state, 'draft')
        self.assertEqual(rule.version, 1)
        self.assertFalse(rule.previous_version_id or rule.approved_by_id or rule.approved_at)

    def test_context_defaults_preserve_versions_delegation_and_company_isolation(self):
        rule = self.rule()
        rule.with_user(self.owner).action_approve()
        previous = rule.read(['value', 'version', 'approved_by_id', 'approved_at'])
        action = rule.with_user(self.manager).action_new_version()
        revision = self.Rate.browse(action['res_id'])
        with self.assertRaises(AccessError):
            revision.with_user(self.manager).action_approve()
        self.policy.with_user(self.owner).manager_can_approve = True
        revision.with_user(self.manager).action_approve()
        self.assertEqual(revision.approved_by_id, self.manager)
        self.assertEqual(rule.read(['value', 'version', 'approved_by_id', 'approved_at']), previous)
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.Rate.with_user(self.manager).with_context(default_company_id=self.other.id).create({
                'name': 'Forbidden foreign default', 'operation': 'cutting', 'value': 10, 'basis': 'unit'})
