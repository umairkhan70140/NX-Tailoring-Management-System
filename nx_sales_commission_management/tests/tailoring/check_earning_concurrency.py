"""Real committed test transactions, never run against client/production data."""
import json
import threading
from odoo import api,fields
from psycopg2.errors import SerializationFailure


def check(env):
    if not env.cr.dbname.startswith(('nx_step5_','nx_commission_')) or '_test_' not in env.cr.dbname:
        raise RuntimeError('Use a disposable nx_step5_*_test_* database only.')
    pkr=env.ref('base.PKR');pkr.active=True
    company=env['res.company'].create({'name':'Concurrent earning isolated sample','currency_id':pkr.id})
    local=env(context=dict(env.context,allowed_company_ids=[company.id]))
    local['nx.commission.company.policy'].create({'company_id':company.id})
    worker=local['nx.commission.worker'].create({'partner_id':local['res.partner'].create({'name':'Concurrent paid craftsman'}).id,'is_cutter':True,'is_tailor':True})
    cutter=local['tailoring.cutter'].create({'name':'Concurrent earning cutter'})
    tailor=local['tailoring.tailor'].create({'name':'Concurrent earning tailor'})
    local['nx.tailoring.worker.link'].create({'worker_id':worker.id,'cutter_id':cutter.id,'tailor_id':tailor.id})
    garment=local['tailoring.garment.type'].create({'name':'Concurrent earning garment','gender':'both'})
    for operation,rate in [('cutting',0.004),('stitching',300)]:
        local['nx.commission.rate.rule'].create({'name':'Concurrent '+operation,'operation':operation,'garment_type_id':garment.id,'value':rate,'basis':'unit'}).action_approve()
    order=local['tailoring.order'].create({'customer_name':'Concurrent earnings customer','customer_phone':'03009876543',
        'company_id':company.id,'currency_id':pkr.id,'gender':'both','delivery_date':fields.Date.today()})
    line=local['tailoring.order.line'].create({'order_id':order.id,'garment_type_id':garment.id,'quantity':3,'tailor_id':tailor.id})
    line.fabric_line_ids.write({'cutter_id':cutter.id,'tailor_id':tailor.id})
    order.action_prepare_commission_assignments();order.nx_assignment_ids.action_authorize()
    ids={'order':order.id,'line':line.id,'company':company.id}
    registry,uid=env.registry,env.uid
    env.cr.commit()

    def run_pair(operation):
        barrier=threading.Barrier(2);results=[];errors=[]
        def run():
            try:
                for attempt in range(5):
                    with registry.cursor() as cr:
                        e=api.Environment(cr,uid,{'allowed_company_ids':[ids['company']]})
                        record=e['tailoring.order'].browse(ids['order'])
                        if attempt==0:
                            assert record.state in ('pending','stitching')
                            barrier.wait(timeout=20)
                        try:
                            if operation=='cutting':record.fabric_line_ids.action_confirm_cutting_completed()
                            else:record.write({'state':'done'})
                            cr.commit();results.append({'operation':operation,'retries':attempt});return
                        except SerializationFailure:cr.rollback()
                raise AssertionError('Retry limit exceeded')
            except Exception as exc:errors.append(repr(exc))
        threads=[threading.Thread(target=run,daemon=True) for _i in range(2)]
        for thread in threads:thread.start()
        for thread in threads:thread.join(timeout=45)
        assert not any(t.is_alive() for t in threads),'Concurrent test timed out'
        assert not errors,errors
        assert len(results)==2,results
        return results

    results=run_pair('cutting')
    with registry.cursor() as cr:
        e=api.Environment(cr,uid,{'allowed_company_ids':[ids['company']]})
        entries=e['nx.commission.earning'].search([('source_line_key','=',str(ids['line']))])
        assert len(entries)==1 and entries.amount==0.01,entries.read(['amount'])
        e['tailoring.order'].browse(ids['order']).with_context(skip_stitching_validation=True).action_start_stitching()
        cr.commit()
    results+=run_pair('stitching')
    with registry.cursor() as cr:
        e=api.Environment(cr,uid,{'allowed_company_ids':[ids['company']]})
        entries=e['nx.commission.earning'].search([('source_line_key','=',str(ids['line']))])
        assert len(entries)==2,entries.ids
        assert set(entries.mapped('operation'))=={'cutting','stitching'}
        assert sum(entries.mapped('amount'))==900.01
    print('EARNING_CONCURRENCY_PASSED',json.dumps(results))


if 'env' in globals():check(env)
