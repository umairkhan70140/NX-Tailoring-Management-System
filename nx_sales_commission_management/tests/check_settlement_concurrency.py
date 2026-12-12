"""Real transactions; run only through Odoo shell on disposable Step 7 test DBs."""
import hashlib
import json
import threading
from uuid import uuid4
from odoo import api, Command, fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import new_test_user
from psycopg2 import IntegrityError
from psycopg2.errors import SerializationFailure, DeadlockDetected, LockNotAvailable


def check(env):
    if not env.cr.dbname.startswith('nx_commission_step7_test_'):
        raise RuntimeError('A disposable Step 7 test database is required.')
    suffix=uuid4().hex[:8]
    company=env['res.company'].create({'name':'Settlement concurrency '+suffix})
    local=env(context=dict(env.context,allowed_company_ids=company.ids))
    local['nx.commission.company.policy'].create({'company_id':company.id,'settlement_policy':'internal_monthly'})
    owner=new_test_user(local,login='nx_payout_owner_'+suffix,groups='nx_sales_commission_management.group_owner',company_id=company.id,company_ids=[Command.set(company.ids)])
    worker=local['nx.commission.worker'].create({'partner_id':local['res.partner'].create({'name':'Concurrency worker '+suffix}).id,'is_cutter':True})
    worker2=local['nx.commission.worker'].create({'partner_id':local['res.partner'].create({'name':'Allocation worker '+suffix}).id,'is_cutter':True})
    method=local['nx.commission.payment.method'].create({'name':'Verified Cash '+suffix,'kind':'cash'})
    def earning(person):
        key=uuid4().hex
        return local['nx.commission.earning']._post_work({'worker_id':person.id,'company_id':company.id,'currency_id':company.currency_id.id,
            'source_module':'nx_settlement_concurrency_fixture','source_order':'Verified fixture '+suffix,'source_order_key':key,
            'source_line_key':key,'source_assignment_key':key,'source_reference':'Verified complete fixture work','operation':'cutting',
            'quantity':1,'unit_rate':1000,'amount':1000,'work_cycle':1,'earning_date':'2026-01-10','occurred_at':fields.Datetime.now()})
    first=earning(worker);second=earning(worker2)
    settlement=local['nx.commission.settlement'].create({'worker_id':worker.id,'month':'2026-01-01'})
    settlement.action_review();settlement.with_user(owner).action_approve()
    def payout(amount):return local['nx.commission.worker.payment'].create({'settlement_id':settlement.id,'amount':amount,'method_id':method.id})
    repeated=payout(600);competing=payout(300)|payout(300)
    allocations=local['nx.commission.settlement'].create([{'worker_id':worker2.id,'month':'2026-02-01'},{'worker_id':worker2.id,'month':'2026-03-01'}])
    immutable=(first|second).read(['amount','quantity','unit_rate','audit_snapshot','state','source_order_key'])
    def fingerprints(current):
        result={}
        for table in ['account_move','account_move_line','account_payment','account_partial_reconcile','account_full_reconcile']:
            current.cr.execute('SELECT row_to_json(t)::text FROM '+table+' t ORDER BY id')
            result[table]=hashlib.sha256(repr(current.cr.fetchall()).encode()).hexdigest()
        return result
    money=fingerprints(local);registry=env.registry;local.cr.commit()
    def pair(callback, expected=()):
        barrier=threading.Barrier(2);results=[];errors=[]
        def run(index):
            try:
                for attempt in range(5):
                    with registry.cursor() as cr:
                        current=api.Environment(cr,owner.id,{'allowed_company_ids':company.ids})
                        current['nx.commission.company.policy'].search([('company_id','=',company.id)]).read(['rate_lock_version'])
                        if attempt==0:barrier.wait(25)
                        try:
                            value=callback(current,index);cr.commit();results.append({'value':value,'retries':attempt});return
                        except (SerializationFailure,DeadlockDetected,LockNotAvailable):cr.rollback()
                        except expected as exc:
                            cr.rollback();results.append({'rejected':type(exc).__name__,'retries':attempt});return
                raise AssertionError('Transaction retry limit exceeded')
            except Exception as exc:errors.append(repr(exc))
        threads=[threading.Thread(target=run,args=(i,)) for i in range(2)]
        for thread in threads:thread.start()
        for thread in threads:thread.join(90)
        assert not errors and len(results)==2,(errors,results)
        local.cr.commit();local.invalidate_all();return results
    result={}
    result['same_confirmation']=pair(lambda e,i:e['nx.commission.worker.payment'].browse(repeated.id).action_confirm())
    assert settlement.total_paid==600 and repeated.state=='confirmed'
    result['competing_payouts']=pair(lambda e,i:e['nx.commission.worker.payment'].browse(competing.ids[i]).action_confirm(),(ValidationError,))
    assert sum('rejected' in r for r in result['competing_payouts'])==1 and settlement.total_paid==900
    request=str(uuid4())
    result['duplicate_request']=pair(lambda e,i:e['nx.commission.worker.payment'].create({'settlement_id':settlement.id,'amount':20,'method_id':method.id,'request_key':request}).id,(IntegrityError,))
    assert sum('rejected' in r for r in result['duplicate_request'])==1
    result['duplicate_period']=pair(lambda e,i:e['nx.commission.settlement'].create({'worker_id':worker.id,'month':'2026-02-01'}).id,(IntegrityError,))
    assert sum('rejected' in r for r in result['duplicate_period'])==1
    result['same_earning_allocation']=pair(lambda e,i:e['nx.commission.settlement'].browse(allocations.ids[i]).action_review(),(UserError,))
    assert sum('rejected' in r for r in result['same_earning_allocation'])==1
    assert local['nx.commission.settlement.line'].search_count([('earning_id','=',second.id),('active_allocation','=',True)])==1
    assert (first|second).read(['amount','quantity','unit_rate','audit_snapshot','state','source_order_key'])==immutable
    assert fingerprints(local)==money
    result.update({'company':company.id,'settlement':settlement.id,'confirmed_total':settlement.total_paid,'remaining':settlement.remaining_payable,
        'accounting_unchanged':True,'earnings_unchanged':True})
    print('STEP7_CONCURRENCY '+json.dumps(result),flush=True)
    return result
