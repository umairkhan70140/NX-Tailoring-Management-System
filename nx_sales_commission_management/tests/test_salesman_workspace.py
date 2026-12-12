from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestSalesmanWorkspace(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.company'].create({'name': 'NX Salesman Workspace Test'})
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=[cls.company.id]))
        cls.owner = new_test_user(
            cls.env, login='nx_salesman_workspace_owner',
            groups='nx_sales_commission_management.group_owner',
            company_id=cls.company.id, company_ids=[Command.set([cls.company.id])],
        )
        cls.Policy = cls.env['nx.commission.company.policy'].with_user(cls.owner)
        cls.Policy.create({'company_id': cls.company.id})
        cls.Workspace = cls.Policy
        cls.Worker = cls.env['nx.commission.worker'].with_user(cls.owner)

    def test_profile_commission_scope_approval_and_revision(self):
        worker_id = self.Workspace.save_salesman_workspace_profile(self.company.id, False, {'name': 'Commission workspace'})
        category = self.env['product.category'].create({'name': 'Commission workspace category'})
        product = self.env['product.product'].create({
            'name': 'Commission workspace variant', 'categ_id': category.id, 'available_in_pos': True,
        })
        arguments = (self.company.id, worker_id)
        with self.assertRaises(ValidationError):
            self.Workspace.save_salesman_commission_request(*arguments, {
                'scope': 'product', 'method': 'fixed', 'value': 30,
            })
        self.assertTrue(self.Worker.browse(worker_id).exists())
        broad = self.Workspace.save_salesman_commission_request(*arguments, {
            'scope': 'all', 'method': 'fixed', 'value': 1,
        })
        category_rule = self.Workspace.save_salesman_commission_request(*arguments, {
            'scope': 'category', 'category_id': category.id, 'method': 'percentage', 'value': 5,
        })
        product_rule = self.Workspace.save_salesman_commission_request(*arguments, {
            'scope': 'product', 'product_id': product.id, 'method': 'fixed', 'value': 10,
        })
        reporter = new_test_user(self.env, login='nx_workspace_commission_reporter',
                                 groups='nx_sales_commission_management.group_owner_reporting',
                                 company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        with self.assertRaises(AccessError):
            self.Workspace.with_user(reporter).approve_salesman_commission_request(*arguments, product_rule)
        Rate = self.env['nx.commission.rate.rule'].with_user(self.owner)
        resolve = lambda: Rate.resolve_rate(self.company.id, 'pos_sale', product.id, worker_id)['rule_id']
        for rule_id in (broad, category_rule, product_rule):
            self.Workspace.approve_salesman_commission_request(*arguments, rule_id)
            self.assertEqual(resolve(), rule_id)
        active = next(rule for rule in self.Workspace.get_salesman_commission_rules(*arguments) if rule['id'] == product_rule)
        revision = self.Workspace.save_salesman_commission_request(*arguments, {
            'method': 'fixed', 'value': 12, 'date_start': active['revision_start'],
        }, product_rule)
        self.assertEqual(Rate.browse(revision).previous_version_id, Rate.browse(product_rule))
        self.assertEqual(Rate.browse(product_rule).value, 10)
        self.assertEqual(resolve(), product_rule)

    def test_company_setup_on_first_salesman_keeps_existing_policy(self):
        company = self.env['res.company'].create({'name': 'NX First Salesman Company'})
        owner = new_test_user(self.env, login='nx_first_salesman_owner',
                              groups='nx_sales_commission_management.group_owner',
                              company_id=company.id, company_ids=[Command.set(company.ids)])
        workspace = self.Workspace.with_user(owner).with_context(allowed_company_ids=company.ids)
        workspace.save_salesman_workspace_profile(company.id, False, {'name': 'First worker'})
        self.assertEqual(workspace.search_count([('company_id', '=', company.id)]), 1)
        policy = workspace.search([('company_id', '=', company.id)])
        policy.write({'notes': 'Company configuration', 'enable_tailor': False})
        workspace.save_salesman_workspace_profile(company.id, False, {'name': 'Second worker'})
        self.assertEqual(workspace.search([('company_id', '=', company.id)]), policy)
        self.assertEqual(policy.notes, 'Company configuration')
        self.assertFalse(policy.enable_tailor)

    def test_create_without_financial_configuration_and_list_all_periods(self):
        values = {
            'name': 'NX Directory Salesman', 'phone': '03009900091', 'street': 'Gul Bahar',
            'street2': '#4', 'city': 'Peshawar', 'zip': '2300',
        }
        worker_id = self.Workspace.save_salesman_workspace_profile(self.company.id, False, values)
        worker = self.Worker.browse(worker_id)
        self.assertTrue(worker.exists())
        self.assertTrue(worker.is_salesperson)
        self.assertTrue(worker.active)
        self.assertEqual(worker.company_id, self.company)
        self.assertEqual(worker.partner_id.phone, values['phone'])
        self.assertEqual(worker.partner_id.street, values['street'])
        self.assertEqual(worker.partner_id.street2, values['street2'])
        self.assertEqual(worker.partner_id.city, values['city'])
        self.assertEqual(worker.partner_id.zip, values['zip'])
        self.assertFalse(self.env['nx.commission.worker.salary'].search_count([('worker_id', '=', worker.id)]))
        self.assertFalse(self.env['nx.commission.rate.rule'].search_count([('worker_id', '=', worker.id)]))

        for period in ('today', 'week', 'month', 'year'):
            result = self.Workspace.get_salesmen_workspace(self.company.id, period)
            row = next((item for item in result['rows'] if item['id'] == worker.id), None)
            self.assertIsNotNone(row, f'{worker.name} missing from the {period} directory')
            self.assertEqual(row['commission'][0]['value'], 0)
        self.assertTrue(any(row['id'] == worker.id for row in
                            self.Workspace.get_salesmen_workspace(self.company.id, 'month', values['name'])['rows']))
        self.assertTrue(any(row['id'] == worker.id for row in
                            self.Workspace.get_salesmen_workspace(self.company.id, 'month', values['phone'])['rows']))
        self.assertEqual(self.Workspace.get_salesman_workspace_profile(self.company.id, worker.id)['id'], worker.id)

        # A repeated request with the same identity reuses the contact/worker.
        self.assertEqual(self.Workspace.save_salesman_workspace_profile(self.company.id, False, values), worker.id)
        self.assertEqual(self.Worker.search_count([('company_id', '=', self.company.id), ('partner_id', '=', worker.partner_id.id)]), 1)

    def test_salary_only_creation(self):
        worker_id = self.Workspace.save_salesman_workspace_profile(self.company.id, False, {
            'name': 'Sangar Salary Only', 'phone': '03001234569', 'salary': '30000',
        })
        salary = self.env['nx.commission.worker.salary'].search([('worker_id', '=', worker_id)])
        self.assertEqual(len(salary), 1)
        self.assertEqual(salary.amount, 30000)
        self.assertFalse(self.env['nx.commission.rate.rule'].search_count([('worker_id', '=', worker_id)]))

    def test_missing_commission_product_does_not_rollback_salesman_or_salary(self):
        worker_id = self.Workspace.save_salesman_workspace_profile(self.company.id, False, {
            'name': 'Allem Gul', 'phone': '03001234567', 'street': 'Gul Bahar',
            'street2': '#4', 'city': 'Peshawar', 'zip': '2300', 'salary': '45000',
        })
        worker = self.Worker.browse(worker_id)
        self.assertTrue(worker.exists())
        self.assertTrue(worker.is_salesperson)
        self.assertEqual(worker.partner_id.street, 'Gul Bahar')
        self.assertEqual(worker.partner_id.street2, '#4')
        self.assertEqual(worker.partner_id.zip, '2300')
        self.assertEqual(self.env['nx.commission.worker.salary'].search_count([('worker_id', '=', worker_id)]), 1)

        self.env['product.product'].create([
            {'name': 'NX Draft Product A', 'company_id': self.company.id, 'available_in_pos': True},
            {'name': 'NX Draft Product B', 'company_id': self.company.id, 'available_in_pos': True},
        ])
        with self.assertRaises(ValidationError):
            self.Workspace.create_salesman_workspace_commission_draft(self.company.id, worker_id, '40')
        rows = self.Workspace.get_salesmen_workspace(self.company.id, 'today')['rows']
        self.assertTrue(any(row['id'] == worker_id for row in rows))
        self.assertEqual(self.Workspace.save_salesman_workspace_profile(self.company.id, False, {
            'name': 'Allem Gul', 'phone': '03001234567', 'street': 'Gul Bahar',
            'street2': '#4', 'city': 'Peshawar', 'zip': '2300', 'salary': '45000',
        }), worker_id)
        self.assertEqual(self.env['nx.commission.worker.salary'].search_count([('worker_id', '=', worker_id)]), 1)

    def test_product_scoped_commission_draft_without_salary(self):
        product = self.env['product.product'].create({
            'name': 'NX Salesman Test Suit', 'company_id': self.company.id, 'available_in_pos': True,
        })
        worker_id = self.Workspace.save_salesman_workspace_profile(self.company.id, False, {
            'name': 'Sangar Draft Only', 'phone': '03001234570',
        })
        draft_id = self.Workspace.create_salesman_workspace_commission_draft(
            self.company.id, worker_id, '22', product.id)
        self.assertFalse(self.env['nx.commission.worker.salary'].search_count([('worker_id', '=', worker_id)]))
        draft = self.env['nx.commission.rate.rule'].browse(draft_id)
        self.assertEqual(self.env['nx.commission.rate.rule'].search_count([('worker_id', '=', worker_id)]), 1)
        self.assertEqual(draft.state, 'draft')
        self.assertEqual(draft.product_id, product)
        self.assertEqual(draft.value, 22)
