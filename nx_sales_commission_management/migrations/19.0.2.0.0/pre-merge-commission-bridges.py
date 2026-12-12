"""Merge ownership before Odoo loads the consolidated registry.

Also pass this file to --pre-upgrade-scripts when upgrading an installed
four-addon database. Re-running it during the central upgrade is a no-op.
"""

import json
import logging

_logger = logging.getLogger(__name__)

DESTINATION = 'nx_sales_commission_management'
BRIDGES = {
    'nx_tailoring_commission': {},
    'nx_pos_commission': {'worker_form': 'pos_worker_summary_form'},
}


def migrate(cr, version):
    cr.execute("SELECT name, state FROM ir_module_module WHERE name IN %s", [tuple(BRIDGES)])
    states = dict(cr.fetchall())
    if not states:
        return

    from odoo.upgrade import util

    # Odoo queues installed dependents as 'to upgrade' when upgrading the
    # central addon. Their records are still installed and must be transferred.
    unsafe_states = {name: state for name, state in states.items()
                     if state not in ('installed', 'to upgrade', 'uninstalled', 'uninstallable')}
    if unsafe_states:
        raise util.MigrationError(f'Complete or roll back pending bridge module operations: {unsafe_states!r}')

    cr.execute("""
        SELECT DISTINCT m.name, d.name
        FROM ir_module_module_dependency d
        JOIN ir_module_module m ON m.id = d.module_id
        WHERE d.name IN %s AND m.name NOT IN %s
          AND m.state IN ('installed', 'to install', 'to upgrade')
    """, [tuple(states), (DESTINATION, *BRIDGES)])
    if dependers := cr.fetchall():
        raise util.MigrationError(f'Update external addon dependencies before merging commission bridges: {dependers!r}')

    for old, rename in BRIDGES.items():
        if old not in states:
            continue
        # The official merge can discard unrelated records on collisions.
        # Refuse unknown collisions and explicitly rename the known POS view.
        cr.execute("""
            SELECT src.name, dest.name
            FROM ir_model_data src
            JOIN ir_model_data dest ON dest.name =
                COALESCE((%s::jsonb)->>src.name, src.name)
            WHERE src.module = %s AND dest.module = %s
              AND (src.model, src.res_id) IS DISTINCT FROM (dest.model, dest.res_id)
        """, [json.dumps(rename), old, DESTINATION])
        if collisions := cr.fetchall():
            raise util.MigrationError(f'Unexpected XML ID collisions while merging {old}: {collisions!r}')
        _logger.info('Merging %s (%s) into %s', old, states[old], DESTINATION)
        util.merge_module(cr, old, DESTINATION, xmlid_mapping=rename)
