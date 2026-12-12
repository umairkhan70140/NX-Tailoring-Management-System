"""Real transaction security checks; isolated disposable test databases only.

Not imported into TransactionCase. Retains labeled fixtures. Unique fixture names
allow repeat runs. Explicit retries model Odoo's RPC transaction retry boundary.
"""
import json
import threading
from uuid import uuid4

from odoo import api, Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests.common import new_test_user
from psycopg2.errors import DeadlockDetected, LockNotAvailable, SerializationFailure


def check(env):
    if not env.cr.dbname.startswith(('nx_commission_', 'nx_step5_')) or '_test_' not in env.cr.dbname:
        raise RuntimeError('Use a disposable commission/Step 5 test database only.')
    suffix = uuid4().hex[:10]
    pkr = env.ref('base.PKR')
    pkr.active = True
    company = env['res.company'].create({'name': 'Security concurrency test ' + suffix, 'currency_id': pkr.id})
    local = env(context=dict(env.context, allowed_company_ids=[company.id]))
    local['nx.commission.company.policy'].create({'company_id': company.id})
    manager = new_test_user(local, login='nx_security_manager_' + suffix,
        groups='nx_sales_commission_management.group_integration_manager', company_id=company.id,
        company_ids=[Command.set([company.id])])
    owner = new_test_user(local, login='nx_security_owner_' + suffix,
        groups='nx_sales_commission_management.group_owner', company_id=company.id,
        company_ids=[Command.set([company.id])])
    worker = local['nx.commission.worker'].create({'partner_id': local['res.partner'].create({'name': 'Security craftsman ' + suffix}).id,
                                                 'is_cutter': True, 'is_tailor': True})
    cutter = local['tailoring.cutter'].create({'name': 'Security cutter ' + suffix})
    tailor = local['tailoring.tailor'].create({'name': 'Security tailor ' + suffix})
    link = local['nx.tailoring.worker.link'].create({'worker_id': worker.id, 'cutter_id': cutter.id, 'tailor_id': tailor.id})
    garment = local['tailoring.garment.type'].create({'name': 'Security garment ' + suffix, 'gender': 'both'})
    for operation, value in [('cutting', 100), ('stitching', 300)]:
        local['nx.commission.rate.rule'].create({'name': operation + suffix, 'operation': operation,
            'garment_type_id': garment.id, 'value': value, 'basis': 'unit'}).with_user(owner).action_approve()
    order = local['tailoring.order'].create({'customer_name': 'Security customer ' + suffix,
        'customer_phone': '03001234567', 'company_id': company.id, 'currency_id': pkr.id,
        'gender': 'both', 'delivery_date': fields.Date.today()})
    line = local['tailoring.order.line'].create({'order_id': order.id, 'garment_type_id': garment.id,
                                               'quantity': 2, 'tailor_id': tailor.id})
    line.fabric_line_ids.write({'cutter_id': cutter.id, 'tailor_id': tailor.id})
    order.action_prepare_commission_assignments()
    order.nx_assignment_ids.with_user(owner).action_authorize()
    line.fabric_line_ids.with_user(manager).action_confirm_cutting_completed()
    entry = local['nx.commission.earning'].search([('source_line_key', '=', str(line.id))])
    assert len(entry) == 1 and entry.amount == 200
    money_fields = ['amount_total', 'amount_paid', 'advance_payment', 'remaining_balance', 'currency_id', 'invoice_id']
    fingerprint = order.read(money_fields)
    frozen = entry.read(['amount', 'unit_rate', 'quantity', 'audit_snapshot'])
    history = line.fabric_line_ids.cutting_history_ids
    history_before = history.read(['cutting_status', 'cutting_date', 'confirmed_by_id', 'cutter_id'])
    requests = local['nx.commission.earning.adjustment'].with_user(manager).create([
        {'earning_id': entry.id, 'amount': -150, 'reason': 'Concurrent authorized correction ' + suffix}
        for _index in range(2)])
    ids = {'company': company.id, 'order': order.id, 'line': line.id, 'link': link.id,
           'earning': entry.id, 'manager': manager.id, 'owner': owner.id, 'requests': requests.ids}
    registry = env.registry
    env.cr.commit()

    def pair(callback, uid):
        barrier = threading.Barrier(2)
        results, errors = [], []

        def run(index):
            try:
                for attempt in range(5):
                    with registry.cursor() as cr:
                        current = api.Environment(cr, uid, {'allowed_company_ids': [ids['company']]})
                        # Establish snapshots before simultaneous calls.
                        current['tailoring.order'].browse(ids['order']).read(['state'])
                        if attempt == 0:
                            barrier.wait(timeout=20)
                        try:
                            result = callback(current, index)
                            cr.commit()
                            results.append({'result': result, 'retries': attempt})
                            return
                        except (SerializationFailure, DeadlockDetected, LockNotAvailable):
                            cr.rollback()
                raise AssertionError('Retry limit exceeded')
            except Exception as exc:
                errors.append(repr(exc))

        threads = [threading.Thread(target=run, args=(index,), daemon=True) for index in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=60)
        assert not any(thread.is_alive() for thread in threads), 'Concurrent check timed out'
        assert not errors, errors
        assert len(results) == 2, results
        return results

    def attack(current, index):
        try:
            if index == 0:
                current['nx.commission.rate.rule'].with_context(default_state='approved').create({
                    'name': 'Forbidden approval ' + suffix, 'operation': 'cutting', 'value': 9999, 'basis': 'unit'})
            else:
                current['nx.tailoring.work.assignment'].with_context(default_state='authorized', default_unit_rate=9999).create({
                    'line_id': ids['line'], 'operation': 'cutting', 'worker_link_id': ids['link']})
        except AccessError:
            return 'forgery_rejected'
        raise AssertionError('Unauthorized context defaults were accepted')

    def cancel(current, index):
        wizard = current['tailoring.order.reset.wizard'].create({'operation': 'cancel',
            'order_id': ids['order'], 'previous_state': 'pending', 'reason': 'Concurrent cancellation ' + suffix})
        try:
            wizard.action_confirm_cancel()
            return 'cancelled'
        except UserError:
            return 'stale_rejected'

    def adjust(current, index):
        request = current['nx.commission.earning.adjustment'].browse(ids['requests'][index])
        try:
            request.action_approve()
            return 'adjustment_posted'
        except ValidationError:
            return 'overdraw_rejected'

    results = {'forgery': pair(attack, ids['manager']), 'cancellation': pair(cancel, ids['manager']),
               'adjustment': pair(adjust, ids['owner'])}
    assert sorted(item['result'] for item in results['cancellation']) == ['cancelled', 'stale_rejected']
    assert sorted(item['result'] for item in results['adjustment']) == ['adjustment_posted', 'overdraw_rejected']
    with registry.cursor() as cr:
        current = api.Environment(cr, env.uid, {'allowed_company_ids': [ids['company']]})
        order = current['tailoring.order'].browse(ids['order'])
        entry = current['nx.commission.earning'].browse(ids['earning'])
        reviews = current['nx.tailoring.earning.review'].search([('source_line_key', '=', str(ids['line']))])
        assert order.state == 'cancelled' and len(reviews) == 1
        assert order.read(money_fields) == fingerprint
        assert entry.read(['amount', 'unit_rate', 'quantity', 'audit_snapshot']) == frozen
        assert history.with_env(current).read(['cutting_status', 'cutting_date', 'confirmed_by_id', 'cutter_id']) == history_before
        assert entry.net_amount == 50 and len(entry.adjustment_ids) == 1
        assert current['account.move'].search_count([('company_id', '=', ids['company'])]) == 0
        assert current['account.payment'].search_count([('company_id', '=', ids['company'])]) == 0
    print('SECURITY_CONCURRENCY_PASSED', json.dumps(results))


if 'env' in globals():
    check(env)
