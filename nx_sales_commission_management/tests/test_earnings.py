from psycopg2 import IntegrityError
from odoo import fields
from odoo.exceptions import AccessError,ValidationError
from odoo.tests import TransactionCase,tagged
from odoo.tools import mute_logger
from odoo.addons.nx_sales_commission_management.models.earning import _POST


@tagged('post_install','-at_install')
class TestEarningLedger(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company=cls.env['res.company'].create({'name':'Standalone ledger test company'})
        cls.env=cls.env(context=dict(cls.env.context,allowed_company_ids=[cls.company.id]))
        cls.env['nx.commission.company.policy'].create({'company_id':cls.company.id})
        cls.worker=cls.env['nx.commission.worker'].create({'partner_id':cls.env['res.partner'].create({'name':'Ledger identity'}).id,'is_cutter':True,'is_tailor':True})
        cls.Ledger=cls.env['nx.commission.earning']

    def values(self,**extra):
        vals={'worker_id':self.worker.id,'company_id':self.company.id,'currency_id':self.company.currency_id.id,
            'source_module':'test_adapter','source_order':'Test document','source_order_key':'1',
            'source_line_key':'1','source_assignment_key':'1','source_reference':'Test work source',
            'operation':'cutting','quantity':2,'unit_rate':10.1234,'amount':20.25,'work_cycle':1,
            'earning_date':fields.Date.today(),'occurred_at':fields.Datetime.now()}
        vals.update(extra);return vals

    @mute_logger('odoo.sql_db')
    def test_private_posting_and_database_idempotency(self):
        entry=self.Ledger._post_work(self.values())
        self.assertEqual(self.Ledger._post_work(self.values()),entry)
        with self.assertRaises(IntegrityError),self.cr.savepoint():
            self.Ledger.with_context(_nx_ledger_post=_POST).create(self.values(source_assignment_key='replacement'))
        with self.assertRaises(IntegrityError),self.cr.savepoint():
            self.Ledger.with_context(_nx_ledger_post=_POST).create(self.values(source_line_key='other line'))
        with self.assertRaises(AccessError):self.Ledger.with_context(_nx_ledger_post=True).create(self.values())
        with self.assertRaises(AccessError):entry.copy()

    def test_invalid_math_and_pos_reserved(self):
        for values in [self.values(amount=100),self.values(quantity=0),self.values(unit_rate=-1),self.values(operation='pos_sale')]:
            with self.assertRaises(ValidationError),self.cr.savepoint():
                self.Ledger._post_work(values)

    def test_mixed_currency_totals_never_summed(self):
        self.Ledger._post_work(self.values())
        other=self.env['res.currency'].with_context(active_test=False).search([('id','!=',self.company.currency_id.id)],limit=1)
        other.active=True
        values = self.values(currency_id=other.id, source_line_key='2', source_assignment_key='2')
        values['amount'] = other.round(values['quantity'] * values['unit_rate'])
        self.Ledger._post_work(values)
        self.assertTrue(self.worker.earnings_mixed_currency)
        self.assertEqual(self.worker.total_earned,0)
        self.assertEqual(len(self.worker.earning_ids.currency_id),2)
