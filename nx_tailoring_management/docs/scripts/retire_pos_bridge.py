"""Explicit pre-upgrade entry point; never imported by addon initialization.

Local approval only. Requires official upgrade-util on --upgrade-path.
"""
import os
from psycopg2 import sql

from odoo.upgrade import util


OLD = 'nx_tailoring_pos_integration'
MAIN = 'nx_tailoring_management'
EXPECTED = {
    'action_open_pos': 'ir.actions.server',
    'menu_open_pos': 'ir.ui.menu',
    'view_tailoring_order_form_pos': 'ir.ui.view',
    'model_tailoring_order': 'ir.model',
    'field_tailoring_order__id': 'ir.model.fields',
    'field_tailoring_order__display_name': 'ir.model.fields',
}


def migrate(cr, version):
    # Explicit database-name opt-in prevents accidental automatic deployment.
    approved = os.environ.get('NX_POS_RETIREMENT_DISPOSABLE_DB')
    if not approved or not approved.startswith('nx_retirement_disposable_') or cr.dbname != approved:
        raise RuntimeError('Retirement is approved only for the named disposable local database')
    cr.execute('SELECT id, name, state FROM ir_module_module WHERE name IN %s', [(OLD, MAIN)])
    modules = {name: (ident, state) for ident, name, state in cr.fetchall()}
    if OLD not in modules:
        return  # repeated upgrades after successful retirement
    if MAIN not in modules or any(state != 'installed' for _, state in modules.values()):
        raise RuntimeError('Both addons must be installed and stage-one adoption completed')
    old_id = modules[OLD][0]
    cr.execute('SELECT name, model, res_id FROM ir_model_data WHERE module=%s ORDER BY name', [OLD])
    aliases = cr.fetchall()
    if {name: model for name, model, _ in aliases} != EXPECTED:
        raise RuntimeError('Unexpected legacy external IDs; aborting retirement')
    for name, model, res_id in aliases:
        cr.execute('SELECT model, res_id FROM ir_model_data WHERE module=%s AND name=%s', [MAIN, name])
        if cr.fetchone() != (model, res_id):
            raise RuntimeError('Non-identical XML-ID collision: ' + name)
        table = util.table_of_model(cr, model)
        cr.execute(sql.SQL('SELECT id FROM {} WHERE id=%s').format(sql.Identifier(table)), [res_id])
        if not cr.fetchone():
            raise RuntimeError('Missing referenced record: ' + name)
    for table in ('ir_model_constraint', 'ir_model_relation'):
        cr.execute(sql.SQL('SELECT count(*) FROM {} WHERE module=%s').format(sql.Identifier(table)), [old_id])
        if cr.fetchone()[0]:
            raise RuntimeError('Unexpected legacy constraint/relation metadata')
    cr.execute('SELECT module_id FROM ir_module_module_dependency WHERE name=%s', [OLD])
    if cr.fetchall():
        raise RuntimeError('Downstream legacy dependencies require separate review')
    cr.execute('SELECT name FROM ir_module_module_dependency WHERE module_id=%s', [old_id])
    if {row[0] for row in cr.fetchall()} != {MAIN}:
        raise RuntimeError('Upgrade the empty compatibility bridge before retirement')
    cr.execute("SELECT id FROM ir_asset WHERE path LIKE %s OR target LIKE %s", [OLD + '/%', OLD + '/%'])
    if cr.fetchall():
        raise RuntimeError('Legacy database asset overrides require review')
    util.merge_module(cr, OLD, MAIN)
    # The utility removes duplicate XML-ID metadata, never our referenced records:
    # the identity checks above exclude every conflicting-record deletion branch.
    for name, model, res_id in aliases:
        cr.execute('''INSERT INTO ir_model_data (module,name,model,res_id,noupdate)
                      VALUES (%s,%s,%s,%s,TRUE)''', [OLD, name, model, res_id])
        cr.execute('SELECT model,res_id FROM ir_model_data WHERE module=%s AND name=%s', [MAIN, name])
        if cr.fetchone() != (model, res_id):
            raise RuntimeError('Main XML-ID changed during retirement')
    cr.execute('SELECT id FROM ir_module_module WHERE name=%s', [OLD])
    if cr.fetchone():
        raise RuntimeError('Legacy registry record was not retired')
    cr.execute("SELECT id FROM ir_model_data WHERE model='ir.module.module' AND res_id=%s", [old_id])
    if cr.fetchone():
        raise RuntimeError('Legacy registry XML ID remains')
