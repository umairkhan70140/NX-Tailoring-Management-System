"""Run with Odoo shell on nx_fabric_dup_test_*; commits test fixtures only."""
from collections import Counter
import json
import threading
from unittest.mock import patch

from odoo import api, Command, fields
from psycopg2.errors import DeadlockDetected, SerializationFailure


def check_fabric_initialization_concurrency(env):
    if not env.cr.dbname.startswith('nx_fabric_dup_test_'):
        raise RuntimeError('A dedicated nx_fabric_dup_test_* database is required.')
    registry, uid = env.registry, env.uid
    context = dict(env.context, allowed_company_ids=env.companies.ids,
                   skip_auto_invoice=True)
    Line = env['tailoring.order.line']
    original = type(Line)._prepare_default_fabric_components
    output = []
    garments = env['tailoring.garment.type'].search([('active', '=', True)])
    for garment in garments:
        departments = [garment.gender, 'both'] if garment.gender != 'both' else ['gents', 'ladies', 'both']
        for department in departments:
            expected = Counter({'Fabric': 1})
            order = env['tailoring.order'].with_context(context).create({
                'customer_name': 'Concurrent fabric test fixture',
                'customer_phone': '03009994321', 'gender': department,
                'garment_type_id': garment.id, 'delivery_date': fields.Date.today(),
                'order_line_ids': [Command.create({'garment_type_id': garment.id})],
            })
            line_id = order.order_line_ids.id
            order.fabric_line_ids.unlink()  # Only blank fixtures, never historical rows.
            env.cr.commit()
            barrier, state = threading.Barrier(2), threading.local()
            successes, errors = [], []

            def prepare(records):
                if records.id == line_id and getattr(state, 'attempt', None) == 0:
                    barrier.wait(timeout=15)  # Both initial checks have observed no slots.
                return original(records)

            def worker():
                for attempt in range(4):
                    state.attempt = attempt
                    try:
                        with registry.cursor() as cr:
                            local = api.Environment(cr, uid, context)
                            local['tailoring.order.line'].browse(line_id).action_initialize_fabric()
                            cr.commit()
                        successes.append(attempt)
                        return
                    except (SerializationFailure, DeadlockDetected):
                        # Odoo's normal request layer retries these transactions too.
                        continue
                    except Exception as exc:
                        errors.append(repr(exc))
                        return
                errors.append('Transaction retry limit exceeded')

            with patch.object(type(Line), '_prepare_default_fabric_components', prepare):
                threads = [threading.Thread(target=worker, daemon=True) for _ in range(2)]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join(timeout=35)
                assert not any(thread.is_alive() for thread in threads), 'Concurrency timeout'
            assert not errors, errors
            assert len(successes) == 2, successes
            with registry.cursor() as cr:
                local = api.Environment(cr, uid, context)
                fabrics = local['tailoring.order.line.fabric'].search([('order_line_id', '=', line_id)])
                actual = Counter(fabrics.mapped('name'))
                assert actual == expected, (garment.name, department, actual, expected)
                output.append(dict(garment=garment.name, department=department,
                                   expected=dict(expected), actual=dict(actual),
                                   retries=successes, fabric_ids=fabrics.ids))
            env.invalidate_all()
    print('FABRIC_CONCURRENCY_PASSED', json.dumps(output, ensure_ascii=False))
    return output
