from datetime import datetime, time, timedelta

from freezegun import freeze_time

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from .pos.test_pos_commission import TestPOSCommission
from .tailoring.test_integration import TestTailoringCommission


@tagged('post_install', '-at_install')
class TestPOSProfitReporting(TestPOSCommission):
    def report(self, **kwargs):
        return self.env['nx.commission.company.policy'].get_owner_profit_report(self.company.id, **kwargs)

    def test_combined_verified_pos_contribution_and_incomplete_books(self):
        self.product.list_price = 1500
        self.product.standard_price = 1000
        self.rule(value=40, worker=self.worker)
        order, _ = self.sale(qty=4)
        self.product.standard_price = 1200
        report = self.report(mode='combined', source='pos')
        row, = report['rows']
        self.assertEqual((row['qty'], row['unit_price'], row['unit_cost']), (4, 1500, 1000))
        self.assertEqual((row['revenue'], row['cost'], row['profit']), (6000, 4160, 1840))
        self.assertEqual(report['operational_totals'][0]['revenue'], 6000)
        self.assertIsNone(report['accounting']['net'])
        self.assertEqual(self.report(mode='combined', source='gain')['total'], 1)
        self.assertEqual(self.report(mode='combined', source='loss_history')['total'], 0)
        policy = self.env['nx.commission.company.policy']
        detail = policy.get_owner_profit_detail(self.company.id, 'pos', order.lines.id, mode='combined')
        self.assertEqual(detail, row)
        order.lines.is_total_cost_computed = False
        self.assertIsNone(self.report(mode='combined')['rows'][0]['profit'])
        self.assertEqual(self.report(mode='combined', source='gain')['total'], 0)

    def test_combined_fifo_uses_attributable_native_stock_valuation(self):
        self.product.write({'type': 'consu', 'is_storable': True, 'standard_price': 25})
        self.product.categ_id.with_company(self.company).property_cost_method = 'fifo'
        source = self.env.ref('stock.stock_location_suppliers')
        destination = self.config.picking_type_id.default_location_src_id
        receipt = self.env['stock.move'].create({
            'product_id': self.product.id, 'product_uom': self.product.uom_id.id,
            'product_uom_qty': 10, 'location_id': source.id, 'location_dest_id': destination.id,
            'company_id': self.company.id,
        })
        receipt._action_confirm()
        receipt.quantity = 10
        receipt.picked = True
        receipt._action_done()
        self.rule(value=10)
        order, _ = self.sale(qty=4)
        moves = order.picking_ids.move_ids
        self.assertTrue(moves and all(move.state == 'done' and move.is_out for move in moves))
        row, = self.report(mode='combined', source='pos')['rows']
        self.assertEqual(row['valuation_move_ids'], moves.ids)
        self.assertEqual(row['components'][0]['value'], order.currency_id.round(sum(moves.mapped('value'))))
        self.assertEqual((row['cost'], row['profit']), (140, 260))

    def test_combined_ceo_statement_vendor_bills_and_exports(self):
        from base64 import b64decode
        from ..models.policy import PROFIT_CATEGORIES, PROFIT_CATEGORY_TYPES

        company = self.env['res.company'].create({
            'name': 'PKR Monthly Statement Fixture', 'currency_id': self.env.ref('base.PKR').id,
        })
        self.env.user.company_ids |= company
        env = self.env['account.move'].with_company(company).env
        policy_model = env['nx.commission.company.policy']
        policy = policy_model.create({'company_id': company.id})
        today = fields.Date.context_today(policy)
        period = dict(period='today', mode='combined')
        accounts = {}
        optional = {'other_income', 'materials', 'other_direct'}
        for index, (key, label) in enumerate(PROFIT_CATEGORIES):
            if key not in optional:
                accounts[key] = env['account.account'].create({
                    'name': label, 'code': 'NXST%02d' % index, 'account_type': PROFIT_CATEGORY_TYPES[key][0],
                })
        asset, payable = env['account.account'].create([
            {'name': 'Statement asset', 'code': 'NXSTA', 'account_type': 'asset_current'},
            {'name': 'Statement supplier payable', 'code': 'NXSTP', 'account_type': 'liability_payable', 'reconcile': True},
        ])
        ledger = env['account.journal'].create({'name': 'Statement postings', 'code': 'NXST', 'type': 'general'})
        bills = env['account.journal'].create({'name': 'Statement vendor bills', 'code': 'NXVB', 'type': 'purchase'})
        supplier = env['res.partner'].create({'name': 'Statement supplier', 'supplier_rank': 1})
        supplier.property_account_payable_id = payable

        def post(amounts):
            move = env['account.move'].create({
                'journal_id': ledger.id, 'date': today, 'line_ids': [
                    Command.create({'account_id': target.id, 'name': target.name, 'balance': amount})
                    for target, amount in amounts
                ],
            })
            move.action_post()
            return move

        def bill(target, value, kind='in_invoice', posted=True):
            move = env['account.move'].create({
                'move_type': kind, 'partner_id': supplier.id, 'journal_id': bills.id,
                'date': today, 'invoice_date': today, 'invoice_line_ids': [
                    Command.create({'name': target.name, 'account_id': target.id, 'quantity': 1,
                                    'price_unit': value, 'tax_ids': [Command.clear()]}),
                ],
            })
            if posted:
                move.action_post()
            return move

        post([(asset, 500000), (accounts['fabric_revenue'], -300000), (accounts['retail_revenue'], -50000),
              (accounts['stitching_revenue'], -150000)])
        post([(accounts['fabric_cogs'], 180000), (accounts['retail_cogs'], 30000), (accounts['cutter'], 20000),
              (accounts['tailor'], 40000), (asset, -270000)])
        post([(accounts['salaries'], 70000), (accounts['sales_commission'], 15000),
              (accounts['other_operating'], 10000), (asset, -95000)])
        rent = bill(accounts['rent'], 26000)
        bill(accounts['rent'], 1000, kind='in_refund')
        bill(accounts['electricity'], 8000)
        bill(accounts['internet'], 2000)
        bill(asset, 100000)  # Resale inventory or a prepayment remains on the balance sheet.
        post([(payable, 26000), (asset, -26000)])  # Paying a posted bill creates no additional expense.
        report = policy_model.get_owner_profit_report(company.id, **period)
        self.assertEqual((report['accounting']['revenue'], report['accounting']['cost']), (500000, 400000))
        self.assertIsNone(report['accounting']['net'])
        policy.write({
            'profit_reconciled_from': today, 'profit_reconciled_through': today,
            'profit_fabric_category_ids': [Command.set(self.product.categ_id.ids)],
            'profit_account_mapping_ids': [Command.create({'account_id': account.id, 'category': key})
                                           for key, account in accounts.items()],
        })
        draft = bill(accounts['rent'], 3000, posted=False)
        draft_report = policy_model.get_owner_profit_report(company.id, **period)['accounting']
        self.assertEqual(draft_report['cost'], 400000)
        self.assertIsNone(draft_report['net'])
        draft.button_cancel()
        report = policy_model.get_owner_profit_report(company.id, **period)
        totals = report['accounting']
        self.assertEqual(totals['currency'], 'PKR')
        self.assertEqual(tuple(totals[key] for key in ('revenue', 'direct', 'gross', 'operating_total', 'cost', 'net', 'margin')),
                         (500000, 270000, 230000, 130000, 400000, 100000, 20))
        self.assertEqual({row['key']: row['amount'] for row in totals['statement']}['rent'], 25000)
        dashboard = policy_model.get_owner_dashboard(period='today', company_id=company.id)['profit_loss']
        self.assertEqual((dashboard['net'], dashboard['gross'], dashboard['operating_total']), (100000, 230000, 130000))
        rent_rows = policy_model.get_owner_profit_report(company.id, source='mapped_rent', **period)['rows']
        self.assertCountEqual([row['cost'] for row in rent_rows], [26000, -1000])
        row = next(row for row in rent_rows if row['record_id'] == rent.id)
        self.assertEqual(policy_model.get_owner_profit_detail(company.id, 'expenses', row['id'], **period), row)
        csv = policy_model.get_owner_profit_export(company.id, source='expenses', **period)
        self.assertIn(['Gross Profit', 230000], csv)
        self.assertIn(['Net result', 100000], csv)
        excel = policy_model.get_owner_profit_file(company.id, 'today', None, None, 'expenses', '', 'date', True, 'xlsx')
        self.assertTrue(b64decode(excel['data']).startswith(b'PK'))
        with self.assertRaises(AccessError):
            policy_model.with_user(self.cashier).get_owner_profit_report(company.id, **period)
        post([(accounts['rent'], 100000), (asset, -100000)])
        self.assertEqual(policy_model.get_owner_profit_report(company.id, **period)['accounting']['net'], 0)
        post([(accounts['rent'], 500), (asset, -500)])
        self.assertEqual(policy_model.get_owner_profit_report(company.id, **period)['accounting']['net'], -500)

    def test_pos_snapshot_commission_return_and_missing_data(self):
        self.rule(value=10, worker=self.worker)
        self.product.standard_price = 30
        # The native test helper's no-tax branch omits the discount when it
        # builds the subtotal. Send the amounts the browser would serialize.
        data = self.create_ui_order_data([{
            'product': self.product, 'quantity': 2, 'discount': 10,
            'price_subtotal': 180, 'price_subtotal_incl': 180,
        }], pos_order_ui_args={'nx_salesperson_key': self.worker.id})
        data['lines'][0][2].pop('id', None)
        orders = self.env['pos.order'].with_user(self.cashier)
        synced = orders.sync_from_ui([data])
        order = self.env['pos.order'].browse(synced['pos.order'][0]['id'])
        self.product.standard_price = 70
        report = self.report()
        row = report['rows'][0]
        self.assertEqual((row['qty'], row['revenue'], row['cost'], row['profit']), (2, 180, 80, 100))
        self.assertEqual([part['value'] for part in row['components']], [60, 20])
        self.assertEqual(report['summary']['pos']['values'][0]['value'], 100)
        self.assertEqual(self.report(mode='loss')['summary']['pos']['values'][0]['value'], 0)
        order.lines.price_subtotal = 9999
        self.assertEqual(self.report()['rows'][0]['revenue'], 180)
        self.assertEqual(report['summary']['net'],
                         self.env['nx.commission.company.policy'].get_owner_dashboard()['profit'])

        refund, review, _ = self.refund(order)
        pending = next(row for row in self.report()['rows'] if row['id'] == refund.lines.id)
        self.assertIsNone(pending['profit'])
        self.assertEqual(self.report(mode='loss')['total'], 0)
        review.write({'requested_amount': 10, 'resolution_note': 'Approved per returned unit'})
        review.action_approve_refund()
        rows = {row['id']: row for row in self.report()['rows']}
        self.assertEqual(rows[order.lines.id]['profit'], 100)
        returned = rows[refund.lines.id]
        self.assertEqual((returned['revenue'], returned['cost'], returned['profit']), (-100, -40, -60))
        self.assertEqual(self.report()['summary']['pos']['values'][0]['value'], 40)
        losses = self.report(mode='loss')
        self.assertEqual(losses['rows'], [returned])
        self.assertEqual(losses['summary']['pos']['values'][0]['value'], 60)
        self.assertEqual(losses['summary']['net']['values'], [])
        order.lines.is_total_cost_computed = False
        self.assertTrue(all(row['profit'] is None for row in self.report()['rows']))

    def test_loss_history_filters_pagination_export_and_security(self):
        self.rule(value=10, worker=self.worker)
        self.product.standard_price = 110
        losses = self.env['pos.order']
        for qty in range(1, 12):
            order, _ = self.sale(qty=qty)
            losses |= order
        self.product.standard_price = 30
        profitable, _ = self.sale(qty=50)
        self.product.standard_price = 0
        incomplete, _ = self.sale()
        self.sale(state='draft')
        policy = self.env['nx.commission.company.policy']

        def report(**kw):
            return self.report(mode='loss', **kw)

        Ledger = self.env['nx.commission.earning']
        ledger_before = Ledger.search([('company_id', '=', self.company.id)]).read(['amount', 'write_date'])
        for period in ('today', 'week', 'month', 'year'):
            self.assertEqual(report(period=period)['total'], 11)
        today = fields.Date.context_today(self).isoformat()
        selected = report(period='custom', date_from=today, date_to=today, sort='loss')
        self.assertEqual(selected['counts'], {'all': 11, 'pos': 11, 'tailoring': 0})
        self.assertEqual((selected['pages'], len(selected['rows'])), (2, 10))
        self.assertEqual(selected['rows'][0]['profit'], -220)
        self.assertEqual(report(sort='loss', page=2)['rows'][0]['profit'], -20)
        self.assertEqual(report(sort='loss', descending=False)['rows'][0]['profit'], -20)
        self.assertEqual(report(sort='date', descending=True)['rows'][0]['id'], losses[-1].lines.id)
        self.assertEqual(report(source='tailoring')['total'], 0)
        for query in (losses[0].pos_reference or losses[0].name, self.product.name, self.worker.name):
            self.assertTrue(report(query=query)['rows'])
        self.assertEqual(report(query='no matching transaction')['total'], 0)
        self.assertEqual(selected['summary']['pos']['values'][0]['value'], 1320)
        self.assertEqual(selected['summary']['pos']['missing'], 1)
        self.assertNotIn('comparison', selected['summary']['pos']['values'][0])
        # The large profitable sale offsets the transaction losses. Incomplete
        # business-wide expenses still prevent a reliable net result.
        self.assertGreater(sum(row['profit'] or 0 for page in (1, 2) for row in self.report(page=page)['rows']), 0)
        self.assertEqual(selected['summary']['net']['values'], [])
        self.assertEqual(selected['summary']['net'], policy.get_owner_dashboard()['loss'])
        csv = policy.get_owner_profit_export(self.company.id, source='pos', sort='loss', mode='loss')
        self.assertEqual(len(csv), 12)
        first = dict(zip(*csv[:2]))
        self.assertEqual((first['Revenue'], first['Cost'], first['Historical product cost'],
                          first['Commission'], first['Loss']), (1100, 1320, 1210, 110, -220))
        for order in (profitable, incomplete):
            with self.assertRaises(AccessError):
                policy.get_owner_profit_detail(self.company.id, 'pos', order.lines.id, mode='loss')
        shared = policy.get_owner_profit_detail(self.company.id, 'pos', losses[0].lines.id)
        self.assertEqual(policy.get_owner_profit_detail(self.company.id, 'pos', losses[0].lines.id, mode='loss'), shared)
        for method, args in (('get_owner_profit_report', (self.company.id,)),
                             ('get_owner_profit_export', (self.company.id,)),
                             ('get_owner_profit_detail', (self.company.id, 'pos', losses[0].lines.id))):
            with self.assertRaises(AccessError):
                getattr(policy.with_user(self.cashier), method)(*args, mode='loss')
        foreign = self.env['res.company'].create({'name': 'Outside Loss Report Company'})
        with self.assertRaises(AccessError):
            policy.with_context(allowed_company_ids=self.company.ids).get_owner_profit_report(foreign.id, mode='loss')
        self.assertEqual(Ledger.search([('company_id', '=', self.company.id)]).read(['amount', 'write_date']), ledger_before)

    def test_loss_previous_period_uses_complete_nonzero_baseline(self):
        today = fields.Date.context_today(self)
        yesterday = today - timedelta(days=1)
        with freeze_time(datetime.combine(yesterday, time(12))):
            self.rule(value=10, worker=self.worker)
            self.product.standard_price = 110
            self.sale()
        with freeze_time(datetime.combine(today, time(12))):
            self.sale(qty=2)
            pos = self.report(period='today', mode='loss')['summary']['pos']
            self.assertEqual((pos['values'][0]['value'], pos['values'][0]['comparison']), (40, 100))
            self.product.standard_price = 0
            self.sale()
            self.assertNotIn('comparison', self.report(period='today', mode='loss')['summary']['pos']['values'][0])

    def test_native_pos_invoice_is_not_reported_twice(self):
        self.rule(value=10, worker=self.worker)
        self.product.standard_price = 30
        order, _ = self.sale()
        tailoring = self.env['tailoring.order'].create({
            'customer_name': 'Profit overlap customer', 'customer_phone': '03001234567',
            'company_id': self.company.id, 'gender': 'both', 'delivery_date': fields.Date.today(),
        })
        garment = self.env['tailoring.garment.type'].create({'name': 'Profit overlap garment', 'gender': 'both'})
        garment_line = self.env['tailoring.order.line'].create({
            'order_id': tailoring.id, 'garment_type_id': garment.id, 'quantity': 1, 'price_unit': 100,
        })
        income = self.env['account.account'].create({'name': 'Profit overlap income', 'code': 'NXPOV7', 'account_type': 'income'})
        journal = self.env['account.journal'].create({
            'name': 'Profit overlap sales', 'code': 'NXPV', 'type': 'sale', 'default_account_id': income.id,
        })
        partner = self.env['res.partner'].create({'name': 'Profit overlap bill contact'})
        partner.property_account_receivable_id = self.env['account.account'].create({
            'name': 'Profit overlap receivable', 'code': 'NXPOV1', 'account_type': 'asset_receivable', 'reconcile': True,
        })
        move = self.env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': partner.id, 'journal_id': journal.id,
            'invoice_date': fields.Date.today(), 'tailoring_order_id': tailoring.id,
            'invoice_line_ids': [Command.create({'name': 'Linked service', 'account_id': income.id,
                                                  'quantity': 1, 'price_unit': 100, 'tailoring_line_id': garment_line.id}),
                                 Command.create({'name': 'Unlinked accessory', 'account_id': income.id,
                                                 'quantity': 1, 'price_unit': 20})],
        })
        move.action_post()
        self.assertEqual(self.report()['counts'], {'all': 2, 'pos': 1, 'tailoring': 1})
        order.account_move = move
        self.assertEqual(self.report()['counts'], {'all': 1, 'pos': 1, 'tailoring': 0})

    def test_search_pages_sort_export_periods_and_security(self):
        self.rule(value=10, worker=self.worker)
        self.product.standard_price = 30
        orders = self.env['pos.order']
        for qty in range(1, 12):
            order, _ = self.sale(qty=qty)
            orders |= order
        self.sale(qty=50, state='draft')
        report = self.report(source='pos', sort='profit', descending=True)
        self.assertEqual(report['counts'], {'all': 11, 'pos': 11, 'tailoring': 0})
        self.assertEqual((report['total'], report['pages'], len(report['rows'])), (11, 2, 10))
        self.assertEqual(report['rows'][0]['qty'], 11)
        self.assertEqual(self.report(page=2, sort='profit')['rows'][0]['qty'], 1)
        for search in (orders[0].pos_reference or orders[0].name, self.product.name, self.worker.name):
            self.assertTrue(self.report(query=search)['rows'])
        self.assertFalse(self.report(query='no such transaction')['rows'])
        Policy = self.env['nx.commission.company.policy']
        export = Policy.get_owner_profit_export(self.company.id, source='pos', query=self.product.name)
        self.assertEqual(len(export), 12)
        self.assertEqual(len(Policy.get_owner_profit_export(self.company.id, source='tailoring')), 1)
        detail = Policy.get_owner_profit_detail(self.company.id, 'pos', orders[0].lines.id)
        self.assertEqual(detail['profit'], 60)
        for period in ('today', 'week', 'month', 'year'):
            self.assertEqual(self.report(period=period)['total'], 11)
        yesterday = (fields.Date.today() - timedelta(days=1)).isoformat()
        self.assertFalse(self.report(period='custom', date_from=yesterday, date_to=yesterday)['rows'])
        with self.assertRaises(AccessError):
            Policy.with_user(self.cashier).get_owner_profit_export(self.company.id)
        with self.assertRaises(AccessError):
            Policy.with_user(self.cashier).get_owner_profit_detail(self.company.id, 'pos', orders[0].lines.id)
        foreign = self.env['res.company'].create({'name': 'Profit test inaccessible company'})
        reporter = new_test_user(self.env, login='nx_profit_restricted_reporter',
            groups='nx_sales_commission_management.group_owner_reporting,point_of_sale.group_pos_user',
            company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        reporting = Policy.with_user(reporter).with_context(allowed_company_ids=self.company.ids)
        self.assertEqual(reporting.get_owner_profit_report(self.company.id)['counts']['pos'], 11)
        with self.assertRaises(AccessError):
            reporting.get_owner_profit_report(foreign.id)


@tagged('post_install', '-at_install')
class TestTailoringProfitReporting(TestTailoringCommission):
    def _profit_invoice_fixture(self):
        income = self.env['account.account'].create({'name': 'Profit test sales', 'code': 'NXPR700', 'account_type': 'income'})
        receivable = self.env['account.account'].create({
            'name': 'Profit test receivable', 'code': 'NXPR110', 'account_type': 'asset_receivable', 'reconcile': True,
        })
        journal = self.env['account.journal'].create({
            'name': 'Profit test sales', 'code': 'NXPR', 'type': 'sale', 'default_account_id': income.id,
        })
        product = self.env['product.product'].create({
            'name': 'Profit test stitching', 'type': 'service', 'property_account_income_id': income.id,
        })
        garment = self.env['tailoring.garment.type'].create({
            'name': 'Profit test garment', 'gender': 'both', 'product_id': product.id,
        })
        self.defaults(garment=garment)
        return garment, journal, receivable

    def _profit_posted_garment(self, garment, journal, receivable, price, complete=True):
        order, line = self.order(garment=garment, quantity=2, price=price)
        order.name = f'NX-LOSS-JOB-{order.id:08d}'
        line.fabric_line_ids.fabric_source = 'customer'
        if complete:
            order.action_prepare_commission_assignments()
            order.nx_assignment_ids.action_authorize()
            line.fabric_line_ids.action_confirm_cutting_completed()
            order.with_context(skip_stitching_validation=True).action_start_stitching()
            order.action_mark_done()
        order.partner_id.property_account_receivable_id = receivable
        if not order.invoice_id:
            order.with_context(default_journal_id=journal.id).action_create_invoice()
        invoice = order.invoice_id
        invoice.invoice_line_ids.tax_ids = [Command.clear()]
        invoice.action_post()
        return order, line

    def test_posted_stitching_costs_and_material_gaps(self):
        garment, journal, receivable = self._profit_invoice_fixture()
        order, line = self._profit_posted_garment(garment, journal, receivable, 2200)

        def report(**kwargs):
            return self.Policy.get_owner_profit_report(self.company.id, source='tailoring', **kwargs)

        row = report(query=self.worker.name)['rows'][0]
        self.assertEqual((row['qty'], row['revenue'], row['cost'], row['profit']), (2, 4400, 800, 3600))
        self.assertEqual([part['value'] for part in row['components']], [200, 600, 0])
        combined, = report(mode='combined')['rows']
        self.assertEqual(combined['revenue'], 4400)
        self.assertEqual(combined['profit'], 3600)
        self.assertTrue(combined['workers_by_role']['stitching'])

        self.assertIn('(Cutter)', row['workers'])
        self.assertIn('(Tailor)', row['workers'])
        self.assertEqual(len(report(query=order.name)['rows']), 1)
        self.assertEqual(len(report(query=garment.name)['rows']), 1)
        line.fabric_line_ids.fabric_source = 'store'
        self.assertIsNone(report()['rows'][0]['profit'])

    def test_only_completed_negative_tailoring_contribution_is_a_loss(self):
        garment, journal, receivable = self._profit_invoice_fixture()
        loss, _ = self._profit_posted_garment(garment, journal, receivable, 300)
        profitable, _ = self._profit_posted_garment(garment, journal, receivable, 2200)
        incomplete, _ = self._profit_posted_garment(garment, journal, receivable, 300, complete=False)

        def report(**kw):
            return self.Policy.get_owner_profit_report(self.company.id, source='tailoring', mode='loss', **kw)

        result = report(query=self.worker.name)
        self.assertEqual(result['counts'], {'all': 1, 'tailoring': 1, 'pos': 0})
        row = result['rows'][0]
        self.assertEqual((row['reference'], row['qty'], row['revenue'], row['cost'], row['profit']),
                         (loss.name, 2, 600, 800, -200))
        self.assertTrue(row['customer'])
        self.assertEqual([part['value'] for part in row['components']], [200, 600, 0])
        self.assertEqual(result['summary']['tailoring']['values'][0]['value'], 200)
        self.assertEqual(result['summary']['tailoring']['missing'], 1)
        self.assertEqual(report(query=profitable.name)['total'], 0)
        self.assertEqual(report(query=incomplete.name)['total'], 0)
        csv = self.Policy.get_owner_profit_export(self.company.id, source='tailoring', mode='loss')
        self.assertEqual(len(csv), 2)
        exported = dict(zip(*csv))
        self.assertEqual((exported['Cutting cost'], exported['Stitching cost'], exported['Material cost'],
                          exported['Loss']), (200, 600, 0, -200))
