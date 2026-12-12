"""Committed-transaction smoke check. Run via Odoo shell on a disposable test DB.

Not imported by TransactionCase. Retains clearly labeled local test fixtures.
"""
import json
import threading
from odoo import api, fields
from psycopg2.errors import SerializationFailure


def check_concurrent_prepare(env):
    if not (env.cr.dbname.startswith(('nx_tailoring_commission_', 'nx_commission_')) and '_test' in env.cr.dbname):
        raise RuntimeError('Use a disposable commission test database only.')
    pkr = env.ref('base.PKR')
    if not pkr.active:
        raise RuntimeError('Explicitly configure PKR in this isolated test database first.')
    company = env['res.company'].create({'name': 'Concurrent Prepare isolated check', 'currency_id': pkr.id})
    scoped = env(context=dict(env.context, allowed_company_ids=[company.id]))
    scoped['nx.commission.company.policy'].create({'company_id': company.id})
    garment = scoped['tailoring.garment.type'].create({'name': 'Concurrent Prepare sample garment', 'gender': 'both'})
    order = scoped['tailoring.order'].create({'customer_name': 'Concurrent Prepare sample customer',
        'customer_phone': '03009999999', 'company_id': company.id, 'currency_id': pkr.id,
        'gender': 'both', 'delivery_date': fields.Date.today()})
    line = scoped['tailoring.order.line'].create({'order_id': order.id, 'garment_type_id': garment.id, 'tailor_id': False})
    order_id, line_id, company_id, uid, registry = order.id, line.id, company.id, env.uid, env.registry
    env.cr.commit()
    barrier, results, errors = threading.Barrier(2), [], []

    def prepare():
        try:
            for attempt in range(4):
                with registry.cursor() as cr:
                    local = api.Environment(cr, uid, {'allowed_company_ids': [company_id]})
                    record = local['tailoring.order'].browse(order_id)
                    if attempt == 0:
                        assert record.state == 'pending'
                        barrier.wait(timeout=15)
                    try:
                        record.action_prepare_commission_assignments()
                        cr.commit()
                        results.append({'result': 'prepared', 'serialization_retries': attempt})
                        return
                    except SerializationFailure:
                        cr.rollback()
            raise AssertionError('Transaction retry limit exceeded')
        except Exception as exc:
            errors.append(repr(exc))

    threads = [threading.Thread(target=prepare, daemon=True) for _index in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=35)
    assert not any(thread.is_alive() for thread in threads), 'Concurrency check timed out'
    assert not errors, errors
    assert len(results) == 2, results
    with registry.cursor() as cr:
        local = api.Environment(cr, uid, {'allowed_company_ids': [company_id]})
        assignments = local['nx.tailoring.work.assignment'].search([('line_id', '=', line_id)])
        assert len(assignments) == 2, assignments.ids
        assert set(assignments.mapped('operation')) == {'cutting', 'stitching'}
        assert all(a.state == 'draft' and not a.worker_id and not a.rate_snapshot for a in assignments)
    print('CONCURRENT_PREPARE_PASSED', json.dumps(results))


if 'env' in globals():
    check_concurrent_prepare(env)
