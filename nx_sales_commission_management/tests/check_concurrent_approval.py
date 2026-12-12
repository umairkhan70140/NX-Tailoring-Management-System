"""Run through `odoo shell` on an isolated nx_commission_* test database only.

Unlike TransactionCase, this check uses real committed transactions to exercise
Odoo's REPEATABLE READ isolation. It deliberately retains labeled test fixtures.
It is not imported by tests/__init__.py and must never be run on a live database.
"""
import json
import threading

from odoo import api
from odoo.exceptions import ValidationError
from psycopg2.errors import SerializationFailure


def check_concurrent_approval(env):
    if not env.cr.dbname.startswith('nx_commission_'):
        raise RuntimeError('Use a disposable nx_commission_* test database only.')
    company = env['res.company'].create({'name': 'Isolated concurrent rate approval check'})
    scoped = env(context=dict(env.context, allowed_company_ids=[company.id]))
    scoped['nx.commission.company.policy'].create({'company_id': company.id})
    rules = scoped['nx.commission.rate.rule'].create([
        {'name': name, 'operation': 'stitching', 'value': value, 'basis': 'unit'}
        for name, value in [('Concurrent A', 1), ('Concurrent B', 2)]])
    ids, company_id, registry, uid = rules.ids, company.id, env.registry, env.uid
    env.cr.commit()
    barrier, results, errors = threading.Barrier(2), [], []

    def approve(record_id):
        try:
            for attempt in range(3):
                with registry.cursor() as cr:
                    local = api.Environment(cr, uid, {'allowed_company_ids': [company_id]})
                    rule = local['nx.commission.rate.rule'].browse(record_id)
                    if attempt == 0:
                        assert rule.state == 'draft'
                        barrier.wait(timeout=15)
                    try:
                        rule.action_approve()
                        cr.commit()
                        results.append({'id': record_id, 'result': 'approved'})
                        return
                    except SerializationFailure:
                        cr.rollback()
                        # Odoo's HTTP/RPC layer normally retries the transaction.
                        continue
                    except ValidationError:
                        cr.rollback()
                        results.append({'id': record_id, 'result': 'overlap_rejected'})
                        return
            raise AssertionError('Serialization retry limit exceeded')
        except Exception as exc:
            errors.append(repr(exc))

    threads = [threading.Thread(target=approve, args=(record_id,), daemon=True) for record_id in ids]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert not any(thread.is_alive() for thread in threads), 'Concurrency check timed out'
    assert not errors, errors
    assert sorted(item['result'] for item in results) == ['approved', 'overlap_rejected'], results
    with registry.cursor() as cr:
        local = api.Environment(cr, uid, {'allowed_company_ids': [company_id]})
        assert local['nx.commission.rate.rule'].search_count([
            ('company_id', '=', company_id), ('state', '=', 'approved')]) == 1
    print('CONCURRENT_APPROVAL_PASSED', json.dumps(results))


if 'env' in globals():
    check_concurrent_approval(env)
