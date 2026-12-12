from copy import deepcopy
from datetime import timedelta
from unittest.mock import patch

from freezegun import freeze_time
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import new_test_user
from odoo.addons.point_of_sale.tests.common import TestPoSCommon


@tagged('post_install','-at_install')
class TestPOSCommission(TestPoSCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.company_ids |= cls.company
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=cls.company.ids))
        cls.env['nx.commission.company.policy'].create({'company_id':cls.company.id})
        cls.cashier=new_test_user(cls.env,login='nx_pos_cashier',groups='base.group_user,point_of_sale.group_pos_user',company_id=cls.company.id,company_ids=[Command.set(cls.company.ids)])
        cls.other_cashier=new_test_user(cls.env,login='nx_pos_other_cashier',groups='base.group_user,point_of_sale.group_pos_user',company_id=cls.company.id,company_ids=[Command.set(cls.company.ids)])
        assert not cls.cashier.share and cls.company in cls.cashier.company_ids
        cls.worker=cls.env['nx.commission.worker'].create({'company_id':cls.company.id,'partner_id':cls.cashier.partner_id.id,'user_id':cls.cashier.id,'is_salesperson':True})
        cls.owner_worker=cls.env['nx.commission.worker'].create({'company_id':cls.company.id,'partner_id':cls.env.user.partner_id.id,'user_id':cls.env.uid,'is_salesperson':True})
        cls.other_worker=cls.env['nx.commission.worker'].create({'company_id':cls.company.id,'partner_id':cls.other_cashier.partner_id.id,'user_id':cls.other_cashier.id,'is_salesperson':True})
        category = cls.env['product.category'].create({'name': 'POS commission test category'})
        cls.product = cls.env['product.product'].create({
            'name': 'POS commission service', 'type': 'service', 'list_price': 100,
            'categ_id': category.id, 'taxes_id': [Command.clear()],
        })
        cls.basic_config.nx_commission_enabled=True

    def setUp(self):
        super().setUp()
        self.config=self.basic_config
        self.open_new_session()

    def rule(self,method='fixed',value=12.3456,worker=None):
        rule=self.env['nx.commission.rate.rule'].create({'name':'POS approved '+method,'operation':'pos_sale','method':method,'basis':'unit' if method=='fixed' else 'net_sale','value':value,'worker_id':worker.id if worker else False,'product_id':self.product.id,'nx_pos_counts_suits':method=='fixed'})
        rule.action_approve();return rule

    def sale(self,qty=1,discount=0,user=None,**extra):
        extra.setdefault('nx_salesperson_key', self.worker.id)
        data=self.create_ui_order_data([(self.product,qty,discount)],pos_order_ui_args=extra)
        data['lines'][0][2].pop('id',None)
        result=self.env['pos.order'].with_user(user or self.cashier).sync_from_ui([data])
        return self.env['pos.order'].browse(next(row['id'] for row in result['pos.order'] if row['uuid']==data['uuid'])),data

    def entries(self,order):
        return self.env['nx.commission.earning'].search([('source_module','=','nx_pos_commission'),('source_order_key','=',order.uuid)])

    def test_fixed_sale_and_repeated_sync(self):
        self.rule();order,data=self.sale(qty=2)
        entry=self.entries(order)
        self.assertEqual(order.nx_salesperson_id,self.worker)
        self.assertEqual(entry.amount,24.69)
        self.assertEqual(entry.pos_basis_amount,200)
        self.assertEqual(entry.pos_cashier_id,self.cashier)
        self.env['pos.order'].with_user(self.cashier).sync_from_ui([deepcopy(data)])
        order.with_user(self.cashier).action_pos_order_paid()
        self.assertEqual(self.entries(order),entry)
        self.assertEqual(self.worker.nx_pos_count,1)
        self.assertEqual(self.worker.nx_pos_earned,24.69)
        self.assertEqual(self.worker.total_earned,24.69)

    def test_percentage_discount_tax_excluded(self):
        self.rule('percentage',10)
        self.product.taxes_id=self.taxes['tax7']
        order,_=self.sale(qty=2,discount=25)
        self.assertEqual(self.entries(order).amount,15)
        self.assertEqual(self.entries(order).pos_basis_amount,150)

    def test_missing_rule_creates_review_not_zero(self):
        order,_=self.sale()
        self.assertFalse(self.entries(order))
        self.assertTrue(self.env['nx.pos.commission.review'].search([('order_key','=',order.id),('kind','=','exception')]))
        workspace = self.env['nx.commission.company.policy']
        profile = workspace.get_salesman_workspace_profile(self.company.id, self.worker.id)
        self.assertEqual(profile['sales_summary']['count'], 1)
        self.assertEqual(profile['sales_summary']['quantity'], 1)
        row, = profile['history']
        self.assertEqual(row['reference'], order.pos_reference)
        self.assertEqual(row['products'], [self.product.display_name])
        self.assertEqual(row['quantity'], 1)
        self.assertEqual(row['net_sales'][0]['value'], order.amount_total)
        self.assertFalse(row['applied_rate'])
        self.assertEqual(row['commission'][0]['value'], 0)
        self.assertIn('Missing approved rate', row['commission_status'][0])
        self.assertEqual(workspace.get_salesman_workspace_history_export(self.company.id, self.worker.id), [row])
        other = workspace.get_salesman_workspace_profile(self.company.id, self.other_worker.id)
        self.assertEqual(other['sales_summary']['count'], 0)
        self.assertFalse(other['history'])

    def test_paid_missing_rate_does_not_earn_when_retried_after_approval(self):
        order, data = self.sale()
        self.assertFalse(self.entries(order))
        self.rule()
        self.env['pos.order'].with_user(self.cashier).sync_from_ui([deepcopy(data)])
        order._nx_capture()
        self.assertFalse(self.entries(order))
        new_order, _ = self.sale()
        self.assertEqual(len(self.entries(new_order)), 1)

    def test_salesman_profile_default_rate_is_separate_from_earned_commission(self):
        old_order, data = self.sale()
        workspace = self.env['nx.commission.company.policy']
        company_id, worker_id = self.company.id, self.worker.id
        arguments = (company_id, worker_id)
        request = workspace.save_salesman_commission_request(*arguments, {
            'scope': 'all', 'method': 'fixed', 'value': 32,
        })
        self.assertFalse(workspace.get_salesman_workspace_profile(*arguments)['default_pos_commission']['rate'])
        workspace.approve_salesman_commission_request(*arguments, request)
        profile = workspace.get_salesman_workspace_profile(*arguments)
        self.assertEqual(profile['default_pos_commission']['rate']['value'], 32)
        self.assertEqual(profile['default_pos_commission']['scopes'], [])
        self.assertEqual(profile['commission'][0]['value'], 0)

        order, _ = self.sale(qty=4)
        self.env['pos.order'].with_user(self.cashier).sync_from_ui([deepcopy(data)])
        old_order._nx_capture()
        order._nx_capture()
        self.assertFalse(self.entries(old_order))
        self.assertEqual(len(self.entries(order)), 1)
        self.assertEqual(self.entries(order).amount, 128)
        profile = workspace.get_salesman_workspace_profile(*arguments)
        self.assertEqual(profile['suits'], 0)
        self.assertEqual(profile['sales_summary']['quantity'], 5)
        self.assertEqual(sum(item['value'] for item in profile['commission']), 128)
        self.assertEqual(profile['default_pos_commission']['rate']['value'], 32)
        directory = workspace.get_salesmen_workspace(company_id)
        row = next(item for item in directory['rows'] if item['id'] == worker_id)
        self.assertEqual(sum(item['value'] for item in row['commission']), 128)

        Rule = self.env['nx.commission.rate.rule']
        category = self.product.categ_id
        category_rule = Rule.create({
            'name': 'Category override', 'operation': 'pos_sale', 'worker_id': worker_id,
            'category_id': category.id, 'method': 'fixed', 'basis': 'unit', 'value': 11,
        })
        category_rule.action_approve()
        self.assertEqual(Rule.resolve_rate(company_id, 'pos_sale', self.product.id, worker_id)['rule_id'], category_rule.id)
        product_rule = self.rule(value=7, worker=self.worker)
        self.assertEqual(Rule.resolve_rate(company_id, 'pos_sale', self.product.id, worker_id)['rule_id'], product_rule.id)
        profile = workspace.get_salesman_workspace_profile(*arguments)
        self.assertEqual(profile['default_pos_commission']['scopes'], ['product', 'category'])
        self.assertEqual(profile['default_pos_commission']['rate']['value'], 32)
        self.assertEqual(self.entries(order).amount, 128)

    def test_default_posts_for_ordinary_lines_and_excludes_tip(self):
        workspace = self.env['nx.commission.company.policy']
        arguments = (self.company.id, self.worker.id)
        rule_id = workspace.save_salesman_commission_request(*arguments, {
            'scope': 'all', 'method': 'fixed', 'value': 32,
        })
        workspace.approve_salesman_commission_request(*arguments, rule_id)
        rule = self.env['nx.commission.rate.rule'].browse(rule_id)
        self.assertFalse(rule.product_id or rule.category_id)
        self.assertEqual(rule.worker_id, self.worker)

        before, _ = self.sale(date_order=fields.Datetime.to_string(rule.approved_at - timedelta(seconds=1)))
        self.assertFalse(self.entries(before))
        review = self.env['nx.pos.commission.review'].search([('order_key', '=', before.id)])
        self.assertTrue(review.missing_rate)

        one, _ = self.sale()
        self.assertEqual(self.entries(one).pos_rule_id, rule)
        self.assertEqual(self.entries(one).amount, 32)

        other, tip = self.env['product.product'].create([
            {'name': name, 'type': 'service', 'list_price': 100, 'taxes_id': [Command.clear()]}
            for name in ('Other ordinary product', 'Configured gratuity')
        ])
        self.config.tip_product_id = tip
        data = self.create_ui_order_data([(self.product, 1), (other, 3), (tip, 1)], pos_order_ui_args={
            'nx_salesperson_key': self.worker.id,
        })
        orders = self.env['pos.order'].with_user(self.cashier)
        result = orders.sync_from_ui([deepcopy(data)])
        order = orders.browse(next(row['id'] for row in result['pos.order'] if row['uuid'] == data['uuid']))
        entries = self.entries(order)
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries.pos_rule_id, rule)
        self.assertEqual(sorted(entries.mapped('amount')), [32, 96])
        self.assertEqual(set(entries.mapped('state')), {'posted'})
        self.assertEqual(sum(entries.mapped('pos_suit_quantity')), 0)
        orders.sync_from_ui([deepcopy(data)])
        order.action_pos_order_paid()
        self.assertEqual(self.entries(order), entries)
        self.assertFalse(self.entries(before))

        for period in ('today', 'week', 'month'):
            profile = workspace.get_salesman_workspace_profile(*arguments, period)
            history = [row for row in profile['history'] if row['reference'] == order.pos_reference]
            self.assertEqual(len(history), 3)
            self.assertCountEqual([row['commission_status'][0] for row in history],
                                  ['Commission posted', 'Commission posted', 'Excluded product'])
            self.assertEqual(sum(row['commission'][0]['value'] for row in history), 128)
            self.assertEqual(profile['sales_summary']['quantity'], 6)
            self.assertEqual(profile['commission'][0]['value'], 160)
            directory = workspace.get_salesmen_workspace(self.company.id, period)
            worker = next(row for row in directory['rows'] if row['id'] == self.worker.id)
            self.assertEqual(worker['commission'], profile['commission'])

        category = rule.copy({'category_id': self.product.categ_id.id, 'worker_id': False, 'value': 11})
        category.action_approve()
        category_order, _ = self.sale()
        self.assertEqual(self.entries(category_order).pos_rule_id, category)
        exact = self.rule(value=7)
        exact_order, _ = self.sale()
        self.assertEqual(self.entries(exact_order).pos_rule_id, exact)

    def test_three_product_commissions_salary_and_refund_history(self):
        workspace = self.env['nx.commission.company.policy']
        args = (self.company.id, self.worker.id)
        self.env['nx.commission.worker.salary'].create({
            'company_id': self.company.id, 'worker_id': self.worker.id, 'amount': 300,
        })
        rule_id = workspace.save_salesman_commission_request(*args, {
            'scope': 'all', 'method': 'fixed', 'value': 20,
        })
        workspace.approve_salesman_commission_request(*args, rule_id)
        products = self.product | self.env['product.product'].create([
            {'name': name, 'type': 'service', 'list_price': price, 'taxes_id': [Command.clear()]}
            for name, price in (('Denim Short', 25), ('Leather Belt', 30))
        ])
        data = self.create_ui_order_data([(product, 1) for product in products], pos_order_ui_args={
            'nx_salesperson_key': self.worker.id,
        })
        orders = self.env['pos.order'].with_user(self.cashier)
        result = orders.sync_from_ui([deepcopy(data)])
        order = orders.browse(next(row['id'] for row in result['pos.order'] if row['uuid'] == data['uuid']))
        entries = self.entries(order)
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries.pos_rule_id.id, rule_id)
        orders.sync_from_ui([deepcopy(data)])
        order.action_pos_order_paid()
        self.assertEqual(self.entries(order), entries)
        for period in ('today', 'week', 'month', 'year'):
            profile = workspace.get_salesman_workspace_profile(*args, period)
            self.assertEqual(profile['sales_summary'], {'count': 1, 'quantity': 3})
            self.assertEqual(profile['commission'][0]['value'], 60)
            self.assertEqual(profile['salary'][0]['value'], 300)
            start, end = workspace._reporting_dates(period, None, None)
            dashboard = workspace.get_owner_dashboard_rows(
                self.company.id, str(start), str(end), 'salesmen', self.worker.reference,
            )
            directory = workspace.get_salesmen_workspace(self.company.id, period, self.worker.reference)
            summary, = dashboard['rows']
            self.assertEqual(dashboard['rows'], directory['rows'])
            self.assertEqual(summary['quantity'], 3)
            self.assertEqual(summary['net_sales'][0]['value'], 155)
            self.assertEqual(summary['commission'], profile['commission'])
            self.assertEqual(summary['configured_commission']['rate']['value'], 20)
            history = profile['history']
            self.assertEqual(history, workspace.get_salesman_workspace_history_export(*args, period))
            self.assertCountEqual([row['products'][0] for row in history], products.mapped('display_name'))
            for row in history:
                self.assertEqual(row['reference'], order.pos_reference)
                self.assertEqual(row['applied_rate']['value'], 20)
                self.assertEqual(row['commission'][0]['value'], 20)

        refund, review, _ = self.refund(order)
        profile = workspace.get_salesman_workspace_profile(*args)
        self.assertEqual(profile['sales_summary'], {'count': 2, 'quantity': 2})
        refund_row = next(row for row in profile['history'] if row['reference'] == refund.pos_reference)
        self.assertEqual(refund_row['quantity'], -1)
        self.assertEqual(refund_row['commission_status'], [review.reason])
        self.assertFalse(refund_row['applied_rate'])
        self.assertEqual(profile['commission'][0]['value'], 60)

        review.write({'requested_amount': 20, 'resolution_note': 'Approve refund for one eligible unit'})
        review.action_approve_refund()
        profile = workspace.get_salesman_workspace_profile(*args)
        refund_row = next(row for row in profile['history'] if row['reference'] == refund.pos_reference)
        self.assertEqual(refund_row['commission_status'], ['Refund commission correction approved'])
        self.assertEqual(profile['commission'][0]['value'], 40)
        summary, = workspace.get_salesmen_workspace(self.company.id, query=self.worker.reference)['rows']
        self.assertEqual(summary['quantity'], 2)
        self.assertEqual(summary['net_sales'][0]['value'], 55)
        self.assertEqual(summary['commission'], profile['commission'])

    @freeze_time('2026-11-18 12:00:00')
    def test_salesman_performance_date_filters_include_paid_zero_commission_sales(self):
        workspace = self.env['nx.commission.company.policy']
        self.product.taxes_id = self.taxes['tax7']
        for qty, day in enumerate(('2026-11-18', '2026-11-17', '2026-11-01', '2026-01-01'), start=1):
            order, _ = self.sale(qty=qty, date_order=day + ' 12:00:00')
            self.assertFalse(self.entries(order))
            self.assertGreater(order.amount_tax, 0)
        for period, expected in (('today', 1), ('week', 3), ('month', 6), ('year', 10)):
            summary, = workspace.get_salesmen_workspace(
                self.company.id, period, self.worker.reference,
            )['rows']
            self.assertEqual(summary['quantity'], expected)
            self.assertEqual(summary['net_sales'][0]['value'], expected * 100)
            self.assertEqual(summary['commission'][0]['value'], 0)
            self.assertFalse(summary['configured_commission']['rate'])

    def test_salesman_performance_keeps_sales_and_earnings_currencies_separate(self):
        workspace = self.env['nx.commission.company.policy']
        first_rate = self.rule(value=20, worker=self.worker)
        first, _ = self.sale()
        self.config = self.other_currency_config
        self.config.nx_commission_enabled = True
        self.open_new_session()
        currency = self.config.currency_id
        workspace._for_company(self.company).write({
            'currency_mode': 'allowed', 'allowed_currency_ids': [Command.link(currency.id)],
        })
        product = self.env['product.product'].create({
            'name': 'Other currency product', 'type': 'service', 'list_price': 40, 'taxes_id': [Command.clear()],
        })
        other_rate = self.env['nx.commission.rate.rule'].create({
            'name': 'Other currency rate', 'operation': 'pos_sale', 'worker_id': self.worker.id,
            'product_id': product.id, 'currency_id': currency.id, 'method': 'fixed', 'basis': 'unit', 'value': 12,
        })
        other_rate.action_approve()
        data = self.create_ui_order_data([(product, 2)], pos_order_ui_args={'nx_salesperson_key': self.worker.id})
        orders = self.env['pos.order'].with_user(self.cashier)
        result = orders.sync_from_ui([data])
        second = orders.browse(next(row['id'] for row in result['pos.order'] if row['uuid'] == data['uuid']))
        summary, = workspace.get_salesmen_workspace(self.company.id, query=self.worker.reference)['rows']
        self.assertEqual(summary['quantity'], 3)
        self.assertEqual(summary['configured_commission']['scoped_count'], 2)
        self.assertFalse(summary['configured_commission']['rate'])
        self.assertEqual({item['currency']: item['value'] for item in summary['net_sales']}, {
            first.currency_id.name: first.amount_total, second.currency_id.name: second.amount_total,
        })
        self.assertEqual({item['currency']: item['value'] for item in summary['commission']}, {
            first_rate.currency_id.name: 20, other_rate.currency_id.name: 24,
        })

        data = self.create_ui_order_data([(product, 1)], pos_order_ui_args={'nx_salesperson_key': self.other_worker.id})
        orders.sync_from_ui([data])
        zero_commission, = workspace.get_salesmen_workspace(
            self.company.id, query=self.other_worker.reference,
        )['rows']
        self.assertEqual(zero_commission['commission'], [workspace._salesman_amount(currency, 0)])

    def preview(self, *items):
        return self.config.with_user(self.cashier).nx_preview_salesperson_commission(
            self.pos_session.id, [
                {'product_id': product.id, 'qty': qty, 'price_unit': product.lst_price, 'discount': discount,
                 'tax_ids': product.taxes_id.ids}
                for product, qty, discount in items
            ],
        )['quotes'][self.worker.id]

    def test_cart_estimate_matches_default_and_specific_posted_commission(self):
        workspace = self.env['nx.commission.company.policy']
        args = (self.company.id, self.worker.id)
        before, data = self.sale()
        self.assertEqual(self.preview((self.product, 1, 0))['missing'], 1)
        rule_id = workspace.save_salesman_commission_request(*args, {'scope': 'all', 'method': 'fixed', 'value': 32})
        workspace.approve_salesman_commission_request(*args, rule_id)
        self.assertEqual(self.preview((self.product, 1, 0))['amount'], 32)
        quote = self.preview((self.product, 4, 0))
        self.assertEqual(quote['amount'], 128)
        self.assertEqual(quote['rates'][0]['quantity'], 4)
        order, _ = self.sale(qty=4)
        self.assertEqual(self.entries(order).amount, quote['amount'])
        self.env['pos.order'].with_user(self.cashier).sync_from_ui([deepcopy(data)])
        self.assertFalse(self.entries(before))

        products = self.env['product.product'].create([
            {'name': 'Outside category', 'type': 'service', 'list_price': 40, 'taxes_id': [Command.clear()]},
            {'name': 'Category product', 'type': 'service', 'list_price': 50,
             'categ_id': self.product.categ_id.id, 'taxes_id': [Command.clear()]},
            {'name': 'Gratuity', 'type': 'service', 'list_price': 10, 'taxes_id': [Command.clear()]},
        ])
        ordinary, category_product, tip = products
        self.config.tip_product_id = tip
        self.assertFalse(self.preview((tip, 1, 0))['eligible'])
        Rule = self.env['nx.commission.rate.rule']
        category = Rule.create({
            'name': 'Category override', 'operation': 'pos_sale', 'method': 'fixed', 'basis': 'unit',
            'value': 11, 'category_id': self.product.categ_id.id,
        })
        category.action_approve()
        exact = self.rule(value=7)
        items = [(self.product, 1, 0), (category_product, 1, 0), (ordinary, 2, 0), (tip, 1, 0)]
        quote = self.preview(*items)
        self.assertEqual(quote['amount'], 82)
        self.assertEqual(sorted(rate['value'] for rate in quote['rates']), [7, 11, 32])
        cart = self.create_ui_order_data(items, pos_order_ui_args={'nx_salesperson_key': self.worker.id})
        orders = self.env['pos.order'].with_user(self.cashier)
        result = orders.sync_from_ui([deepcopy(cart)])
        order = orders.browse(next(row['id'] for row in result['pos.order'] if row['uuid'] == cart['uuid']))
        entries = self.entries(order)
        self.assertCountEqual(entries.pos_rule_id.ids, [exact.id, category.id, rule_id])
        self.assertEqual(sum(entries.mapped('amount')), quote['amount'])
        orders.sync_from_ui([deepcopy(cart)])
        order.action_pos_order_paid()
        self.assertEqual(self.entries(order), entries)

    def test_cart_estimate_uses_discounted_tax_exclusive_percentage_basis(self):
        self.product.taxes_id = self.taxes['tax7']
        self.rule('percentage', 10)
        quote = self.preview((self.product, 2, 25))
        self.assertEqual(quote['rates'][0]['basis_amount'], 150)
        self.assertEqual(quote['amount'], 15)
        order, _ = self.sale(qty=2, discount=25)
        self.assertEqual(self.entries(order).amount, quote['amount'])
        with self.assertRaises(AccessError):
            self.config.with_user(self.cashier).nx_preview_salesperson_commission(0, [])

    def test_default_in_different_allowed_currency_requires_review(self):
        currency = self.env.ref('base.EUR') if self.config.currency_id.name != 'EUR' else self.env.ref('base.USD')
        currency.active = True
        policy = self.env['nx.commission.company.policy']._for_company(self.company)
        policy.write({'currency_mode': 'allowed', 'allowed_currency_ids': [Command.link(currency.id)]})
        rule = self.env['nx.commission.rate.rule'].create({
            'name': 'Default in another currency', 'operation': 'pos_sale', 'worker_id': self.worker.id,
            'method': 'fixed', 'basis': 'unit', 'value': 32, 'currency_id': currency.id,
        })
        rule.action_approve()
        quote = self.preview((self.product, 1, 0))
        self.assertFalse(quote['rates'])
        self.assertIn('Rate and sale currencies differ', quote['errors'][0])
        order, _ = self.sale()
        self.assertNotEqual(order.currency_id, rule.currency_id)
        self.assertFalse(self.entries(order))
        review = self.env['nx.pos.commission.review'].search([('order_key', '=', order.id)])
        self.assertIn('Rate and sale currencies differ', review.reason)
        policy.require_approved_commission_before_pos_payment = True
        self.assertIn('Rate and sale currencies differ', self.preview((self.product, 1, 0))['block_reason'])
        with self.assertRaisesRegex(ValidationError, 'Rate and sale currencies differ'), self.cr.savepoint():
            self.sale()

    def test_strict_payment_policy_blocks_pending_and_allows_approved_default(self):
        workspace = self.env['nx.commission.company.policy']
        args = (self.company.id, self.worker.id)
        policy = workspace._for_company(self.company)
        self.assertFalse(policy.require_approved_commission_before_pos_payment)
        historical, _ = self.sale()
        self.assertFalse(self.entries(historical))
        with self.assertRaises(AccessError):
            workspace.with_user(self.cashier).set_pos_payment_approval(self.company.id, True)
        workspace.set_pos_payment_approval(self.company.id, True)
        draft_rule = workspace.save_salesman_commission_request(*args, {
            'scope': 'all', 'method': 'fixed', 'value': 40,
        })
        preview = self.config.with_user(self.cashier).nx_preview_salesperson_commission(
            self.pos_session.id, [{'product_id': self.product.id, 'qty': 4, 'price_unit': 100}],
        )
        self.assertTrue(preview['strict_approval'])
        quote = preview['quotes'][self.worker.id]
        self.assertIn(self.product.display_name, quote['block_reason'])
        self.assertIn('Commission Approval Required', quote['block_reason'])
        count = self.env['pos.order'].search_count([])
        with self.assertRaisesRegex(ValidationError, 'Commission Approval Required'), self.cr.savepoint():
            self.sale(qty=4)
        self.assertEqual(self.env['pos.order'].search_count([]), count)
        draft, _ = self.sale(qty=4, state='draft')
        with self.assertRaisesRegex(ValidationError, 'Commission Approval Required'):
            draft.with_user(self.cashier).action_pos_order_paid()
        self.assertEqual(draft.state, 'draft')
        self.assertFalse(self.entries(draft))

        workspace.approve_salesman_commission_request(*args, draft_rule)
        self.assertFalse(self.preview((self.product, 4, 0))['block_reason'])
        order, data = self.sale(qty=4)
        self.assertEqual(order.state, 'paid')
        earning = self.entries(order)
        self.assertEqual(len(earning), 1)
        self.assertEqual(earning.amount, 160)
        self.env['pos.order'].with_user(self.cashier).sync_from_ui([deepcopy(data)])
        order.action_pos_order_paid()
        historical.action_pos_order_paid()
        self.assertEqual(self.entries(order), earning)
        self.assertFalse(self.entries(historical))
        self.assertEqual(workspace.get_salesman_workspace_profile(*args)['commission'][0]['value'], 160)

    def test_strict_payment_dates_specific_rates_and_excluded_tip(self):
        workspace = self.env['nx.commission.company.policy']
        workspace.set_pos_payment_approval(self.company.id, True)
        today = fields.Date.context_today(self.env.user)
        Rule = self.env['nx.commission.rate.rule']
        common = {'operation': 'pos_sale', 'method': 'fixed', 'basis': 'unit', 'value': 10,
                  'worker_id': self.worker.id, 'category_id': self.product.categ_id.id}
        yesterday = fields.Datetime.now() - timedelta(days=1)
        expired = Rule.create(dict(common, name='Expired category', date_start=today - timedelta(days=2),
                                   date_end=today - timedelta(days=1)))
        with patch.object(fields.Datetime, 'now', return_value=yesterday):
            expired.action_approve()
        Rule.create(dict(common, name='Future category', date_start=today + timedelta(days=1))).action_approve()
        with self.assertRaisesRegex(ValidationError, 'Commission Approval Required'), self.cr.savepoint():
            self.sale()
        with self.assertRaisesRegex(ValidationError, 'Commission Approval Required'), self.cr.savepoint():
            self.sale(date_order=fields.Datetime.to_string(yesterday))

        self.config.tip_product_id = self.product
        self.assertFalse(self.preview((self.product, 1, 0))['block_reason'])
        excluded, _ = self.sale()
        self.assertEqual(excluded.state, 'paid')
        self.assertFalse(self.entries(excluded))
        self.config.tip_product_id = False
        category = Rule.create(dict(common, name='Current category', date_start=today, date_end=today))
        category.action_approve()
        order, _ = self.sale()
        self.assertEqual(self.entries(order).pos_rule_id, category)
        exact = self.rule(value=40)
        order, _ = self.sale()
        self.assertEqual(self.entries(order).pos_rule_id, exact)
        refund, review, _ = self.refund(order)
        self.assertEqual(refund.state, 'paid')
        self.assertEqual(refund.nx_salesperson_id, self.worker)
        self.assertEqual(review.kind, 'refund')
        self.assertFalse(self.entries(refund))

    def test_payment_rechecks_registration_after_draft_assignment(self):
        config = self.config.with_user(self.cashier)
        for change, message in (
            ({'active': False}, 'Salesman Inactive'),
            ({'is_salesperson': False, 'is_cutter': True}, 'Salesperson role'),
        ):
            with self.cr.savepoint() as savepoint:
                order, _ = self.sale(state='draft')
                self.worker.write(change)
                with self.assertRaisesRegex(ValidationError, message):
                    config.nx_preview_salesperson_commission(self.pos_session.id, [], worker_id=self.worker.id)
                with self.assertRaisesRegex(ValidationError, message):
                    order.with_user(self.cashier).action_pos_order_paid()
                self.assertEqual(order.state, 'draft')
                savepoint.rollback()
        with self.assertRaisesRegex(ValidationError, 'Salesman Not Registered'), self.cr.savepoint():
            self.sale(nx_salesperson_key=2147483647)

    def test_stock_checkout_skips_existing_delivery_reference(self):
        self.product.type = 'consu'
        picking_type = self.config.picking_type_id
        sequence = picking_type.sequence_id
        prefix, suffix = sequence._get_prefix_suffix()
        predicted = prefix + str(sequence.number_next_actual).zfill(sequence.padding) + suffix
        existing = self.env['stock.picking'].create({
            'name': predicted, 'picking_type_id': picking_type.id,
            'location_id': picking_type.default_location_src_id.id,
            'location_dest_id': picking_type.default_location_dest_id.id,
        })
        self.rule()
        order, _ = self.sale()
        self.assertEqual(len(order.picking_ids), 1)
        self.assertNotEqual(order.picking_ids.name, existing.name)
        self.assertEqual(existing.name, predicted)
        self.assertEqual(len(self.entries(order)), 1)

    def test_cashier_can_select_active_salesman_and_selection_is_audited(self):
        self.rule()
        order,_=self.sale(nx_salesperson_key=self.other_worker.id)
        self.assertEqual(order.nx_salesperson_id,self.other_worker)
        self.assertEqual(self.entries(order).worker_id,self.other_worker)
        self.assertFalse(self.env['nx.commission.earning'].search_count([
            ('source_order_key','=',order.uuid),('worker_id','=',self.worker.id),
        ]))
        self.assertEqual(order.nx_assigned_by_id,self.cashier)
        self.assertEqual(order.nx_attribution_history[-1]['to'],self.other_worker.id)
        order,_=self.sale(user=self.env.user,nx_salesperson_key=self.other_worker.id)
        self.assertEqual(order.nx_salesperson_id,self.other_worker)
        self.assertEqual(order.nx_assigned_by_id,self.env.user)
        self.assertEqual(order.nx_attribution_history[-1]['to'],self.other_worker.id)

    def test_unspecified_draft_is_saved_but_paid_order_requires_selection(self):
        draft_data=self.create_ui_order_data([(self.product,1)],pos_order_ui_args={'state':'draft'})
        draft_data['lines'][0][2].pop('id',None)
        draft=self.env['pos.order'].with_user(self.cashier).sync_from_ui([draft_data])
        order=self.env['pos.order'].browse(draft['pos.order'][0]['id'])
        self.assertFalse(order.nx_salesperson_id)
        self.assertFalse(self.entries(order))

        paid_data=self.create_ui_order_data([(self.product,1)],pos_order_ui_args={'state':'paid'})
        paid_data['lines'][0][2].pop('id',None)
        with self.assertRaises(ValidationError),self.cr.savepoint():
            self.env['pos.order'].with_user(self.cashier).sync_from_ui([paid_data])

    def test_direct_draft_state_change_cannot_bypass_payment(self):
        draft_data = self.create_ui_order_data([(self.product, 1)], pos_order_ui_args={'state': 'draft'})
        draft_data['lines'][0][2].pop('id', None)
        orders = self.env['pos.order'].with_user(self.cashier)
        result = orders.sync_from_ui([draft_data])
        order = orders.browse(result['pos.order'][0]['id'])
        for state in ('paid', 'done', 'invoiced'):
            with self.assertRaises(AccessError), self.cr.savepoint():
                order.write({'state': state})
        self.assertEqual(order.state, 'draft')
        self.assertFalse(self.entries(order))

    def test_product_scoped_suit_commission_aggregates_lines_and_updates_profile(self):
        self.rule(value=40, worker=self.worker)
        self.assertIn('nx_commission_enabled', self.config._load_pos_data_fields(self.config))
        self.assertIn('nx_commission_identity', self.config._load_pos_data_fields(self.config))
        identity=self.config.with_user(self.cashier).nx_commission_identity
        selected=next(item for item in identity['choices'] if item['id']==self.worker.id)
        self.assertEqual(selected['reference'],self.worker.reference)
        self.assertEqual(selected['phone'],self.worker.phone or '')
        self.assertTrue(selected['active'])
        data=self.create_ui_order_data([(self.product,2),(self.product,2)],pos_order_ui_args={
            'nx_salesperson_key':self.worker.id,
        })
        result=self.env['pos.order'].with_user(self.cashier).sync_from_ui([data])
        order=self.env['pos.order'].browse(next(row['id'] for row in result['pos.order'] if row['uuid']==data['uuid']))
        entries=self.entries(order)
        self.assertEqual(sum(entries.mapped('amount')),160)
        self.assertEqual(sum(entries.mapped('pos_suit_quantity')),4)
        profile=self.env['nx.commission.company.policy'].get_salesman_workspace_profile(
            self.company.id,self.worker.id,'month')
        self.assertEqual(profile['suits'],4)
        self.assertEqual(sum(item['value'] for item in profile['commission']),160)
        self.assertEqual(profile['rate'][0]['value'],40)
        history = [row for row in profile['history'] if row['order'] == order.name]
        self.assertEqual(len(history), 2)
        for row in history:
            self.assertEqual(row['suits'], 2)
            self.assertEqual(row['quantity'], 2)
            self.assertEqual(row['products'], [self.product.display_name])
            self.assertEqual(row['commission_status'], ['Commission posted'])
            self.assertEqual(row['applied_rate']['value'], 40)
            self.assertEqual(row['commission'][0]['value'], 80)

    def test_non_suit_product_does_not_receive_suit_commission(self):
        self.rule(value=40)
        fabric=self.env['product.product'].create({'name':'Ordinary fabric','type':'consu','list_price':15})
        data=self.create_ui_order_data([(self.product,4),(fabric,2)],pos_order_ui_args={
            'nx_salesperson_key':self.worker.id,
        })
        result=self.env['pos.order'].with_user(self.cashier).sync_from_ui([data])
        order=self.env['pos.order'].browse(next(row['id'] for row in result['pos.order'] if row['uuid']==data['uuid']))
        entries=self.entries(order)
        self.assertEqual(sum(entries.mapped('amount')),160)
        self.assertEqual(sum(entries.mapped('pos_suit_quantity')),4)
        self.assertTrue(self.env['nx.pos.commission.review'].search([
            ('order_key','=',order.id),('kind','=','exception'),
        ]))

    def test_missing_inactive_and_foreign_salesperson(self):
        self.worker.active=False
        with self.assertRaises(ValidationError),self.cr.savepoint():self.sale()
        self.worker.active=True
        foreign=self.env['res.company'].create({'name':'Foreign POS company'})
        self.env['nx.commission.company.policy'].with_company(foreign).create({'company_id':foreign.id})
        worker=self.env['nx.commission.worker'].with_company(foreign).create({'partner_id':self.env['res.partner'].create({'name':'Foreign salesperson'}).id,'is_salesperson':True})
        with self.assertRaises(ValidationError),self.cr.savepoint():self.sale(user=self.env.user,nx_salesperson_key=worker.id)
        with self.assertRaisesRegex(ValidationError, 'belongs to another company'):
            self.config.with_user(self.cashier).nx_preview_salesperson_commission(
                self.pos_session.id, [], worker_id=worker.id,
            )

    def test_partial_payment_and_failed_payment_never_earn(self):
        self.rule()
        data=self.create_ui_order_data([(self.product,1)],payments=[(self.bank_pm1,50)],pos_order_ui_args={'nx_salesperson_key':self.worker.id})
        with self.assertRaises(UserError),self.cr.savepoint():self.env['pos.order'].with_user(self.cashier).sync_from_ui([data])
        self.assertFalse(self.env['nx.commission.earning'].search([('operation','=','pos_sale')]))
        data=self.create_ui_order_data([(self.product,1)],payments=[(self.bank_pm1,100)],pos_order_ui_args={'nx_salesperson_key':self.worker.id})
        data['payment_ids'][0][2]['payment_status']='failed'
        result=self.env['pos.order'].with_user(self.cashier).sync_from_ui([data])
        order=self.env['pos.order'].browse(result['pos.order'][0]['id'])
        self.assertFalse(self.entries(order))

    def test_draft_persistence_and_cancel_no_earning(self):
        self.rule();order,_=self.sale(state='draft')
        self.assertEqual(order.nx_salesperson_id,self.worker)
        self.assertFalse(self.entries(order))
        order.action_pos_order_cancel()
        self.assertFalse(self.entries(order))

    def test_forged_metadata_and_snapshot_rejected(self):
        self.rule()
        for values in [{'nx_salesperson_id':self.other_worker.id},{'nx_assigned_by_id':self.env.uid},{'nx_attribution_history':[{'user':self.env.uid}]}]:
            with self.assertRaises(AccessError),self.cr.savepoint():self.sale(**values)
        with self.assertRaises(AccessError):
            self.env['nx.commission.earning'].with_user(self.cashier).create({'operation':'pos_sale','amount':9999})
        order,_=self.sale()
        with self.assertRaises(AccessError):
            order.with_user(self.cashier).write({'nx_salesperson_key':self.other_worker.id})
        self.assertEqual(order.nx_salesperson_id,self.worker)
        with self.assertRaises(AccessError):self.entries(order).write({'pos_rate_snapshot':{}})

    def refund(self,original,quantity=1):
        data=self.create_ui_order_data([(self.product,-quantity)])
        data['lines'][0][2]['refunded_orderline_id']=original.lines[0].id
        result=self.env['pos.order'].with_user(self.other_cashier).sync_from_ui([data])
        order=self.env['pos.order'].browse(next(row['id'] for row in result['pos.order'] if row['uuid']==data['uuid']))
        review=self.env['nx.pos.commission.review'].search([('order_key','=',order.id)])
        return order,review,data

    def test_partial_refund_preserves_original_and_requires_approval(self):
        self.rule(value=20);order,_=self.sale(qty=2);entry=self.entries(order)
        original=entry.read(['amount','quantity','pos_rate_snapshot','audit_snapshot'])
        refund,review,data=self.refund(order)
        self.assertEqual(refund.nx_salesperson_id,self.worker)
        self.assertEqual(len(review),1)
        self.assertEqual(review.original_id,entry)
        self.assertEqual(entry.net_amount,40)
        review.write({'requested_amount':20,'resolution_note':'Owner explicitly approves partial refund deduction'})
        with self.assertRaises(AccessError):review.with_user(self.cashier).action_approve_refund()
        review.action_approve_refund();review.action_approve_refund()
        self.assertEqual(entry.net_amount,20)
        self.assertEqual(entry.read(['amount','quantity','pos_rate_snapshot','audit_snapshot']),original)
        self.env['pos.order'].with_user(self.other_cashier).sync_from_ui([deepcopy(data)])
        self.assertEqual(len(self.env['nx.pos.commission.review'].search([('order_key','=',refund.id)])),1)
        self.assertEqual(len(entry.adjustment_ids),1)

    def test_full_refund_and_overdraw_protection(self):
        self.rule(value=20);order,_=self.sale();entry=self.entries(order)
        refund,review,_=self.refund(order)
        review.write({'requested_amount':21,'resolution_note':'Invalid excess deduction'})
        with self.assertRaises(ValidationError),self.cr.savepoint():review.action_approve_refund()
        self.assertEqual(entry.net_amount,20)
        review.requested_amount=20;review.action_approve_refund()
        self.assertEqual(entry.net_amount,0)
        self.assertEqual(self.worker.nx_pos_earned,0)
        self.assertEqual(self.worker.nx_pos_count,1)

    def test_commission_owner_without_pos_access_can_approve_refund(self):
        self.rule(value=20)
        order,_=self.sale()
        original=self.entries(order)
        refund,review,_=self.refund(order)
        owner=new_test_user(self.env,login='nx_pos_commission_owner',
            groups='base.group_user,nx_sales_commission_management.group_owner',
            company_id=self.company.id,company_ids=[Command.set(self.company.ids)])
        with self.assertRaises(AccessError),self.cr.savepoint():
            refund.with_user(owner).read(['company_id'])
        review.with_user(owner).write({
            'requested_amount':10,'resolution_note':'Owner explicitly approves refund deduction',
        })
        review.with_user(owner).action_approve_refund()
        self.assertEqual(review.reviewed_by_id,owner)
        self.assertEqual(original.amount,20)
        self.assertEqual(original.adjustment_ids.mapped('amount'),[-10])

    def test_no_customer_accounting_writes_from_ledger_or_review(self):
        self.rule(value=20);order,_=self.sale()
        models=['account.move','account.move.line','account.payment','account.partial.reconcile']
        counts={m:self.env[m].search_count([]) for m in models}
        payment=order.payment_ids.read(['amount','payment_method_id','currency_id','account_move_id'])
        money=order.read(['amount_total','amount_paid','amount_tax','amount_return','account_move'])
        order.with_user(self.cashier).action_pos_order_paid()
        self.assertEqual(order.payment_ids.read(['amount','payment_method_id','currency_id','account_move_id']),payment)
        self.assertEqual(order.read(['amount_total','amount_paid','amount_tax','amount_return','account_move']),money)
        self.assertEqual({m:self.env[m].search_count([]) for m in models},counts)
        self.assertIn('POS commissions',str(self.env['nx.commission.company.policy']._for_company(self.company).nx_pos_dashboard))

    def test_forged_subtotal_cannot_inflate_percentage_commission(self):
        self.rule('percentage',10)
        data=self.create_ui_order_data([(self.product,1)],pos_order_ui_args={'nx_salesperson_key':self.worker.id})
        data['lines'][0][2]['price_subtotal']=10000
        result=self.env['pos.order'].with_user(self.cashier).sync_from_ui([data])
        order=self.env['pos.order'].browse(next(row['id'] for row in result['pos.order'] if row['uuid']==data['uuid']))
        self.assertEqual(order.amount_total,100)
        self.assertEqual(self.entries(order).amount,10)

    def test_native_paid_payload_requires_server_payment_validation(self):
        self.rule(value=20)
        order,_=self.sale(state='paid')
        self.assertEqual(order.state,'paid')
        self.assertEqual(self.entries(order).amount,20)
        data=self.create_ui_order_data([(self.product,1)],pos_order_ui_args={'state':'paid'})
        with self.assertRaises(AccessError),self.cr.savepoint():
            self.env['pos.order'].with_user(self.cashier).with_context(_nx_pos_processing=True).create(data)

    def test_unconfirmed_terminal_status_cannot_earn(self):
        self.rule()
        for status in ('reversed','force_done','unknown'):
            with self.subTest(status=status):
                data=self.create_ui_order_data([(self.product,1)],payments=[(self.bank_pm1,100)],pos_order_ui_args={'nx_salesperson_key':self.worker.id})
                data['payment_ids'][0][2]['payment_status']=status
                result=self.env['pos.order'].with_user(self.cashier).sync_from_ui([data])
                order=self.env['pos.order'].browse(next(row['id'] for row in result['pos.order'] if row['uuid']==data['uuid']))
                self.assertFalse(self.entries(order))

    def test_disabled_config_keeps_native_sync(self):
        self.config.nx_commission_enabled=False
        self.worker.active=False
        order,_=self.sale(state='paid')
        self.assertEqual(order.state,'paid')
        self.assertFalse(self.entries(order))

    def test_mixed_returns_flag_new_sales_for_attribution_review(self):
        self.rule(value=20);original,_=self.sale()
        data=self.create_ui_order_data([(self.product,-0.5),(self.product,1)])
        data['lines'][0][2]['refunded_orderline_id']=original.lines[0].id
        result=self.env['pos.order'].with_user(self.other_cashier).sync_from_ui([data])
        order=self.env['pos.order'].browse(next(row['id'] for row in result['pos.order'] if row['uuid']==data['uuid']))
        self.assertFalse(self.entries(order))
        reviews=self.env['nx.pos.commission.review'].search([('order_key','=',order.id)])
        self.assertEqual(set(reviews.mapped('kind')),{'refund','exception'})

    def test_refund_cashier_without_worker_acl_uses_original_identity(self):
        self.rule();order,_=self.sale()
        self.env.flush_all();self.env.invalidate_all()
        with self.assertRaises(AccessError):
            self.worker.with_user(self.other_cashier).read(['company_id'])
        refund,review,_=self.refund(order,quantity=.5)
        self.assertEqual(refund.nx_salesperson_id,self.worker)
        self.assertEqual(review.original_id,self.entries(order))
        self.assertEqual(review.state,'open')
