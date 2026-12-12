"""Back up the obsolete selector before any schema cleanup can remove it."""
import base64
import hashlib
import json

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    cr.execute("""SELECT 1 FROM information_schema.columns
                  WHERE table_schema = current_schema()
                    AND table_name = 'tailoring_order_line_fabric'
                    AND column_name = 'requirement_id'""")
    if not cr.fetchone():
        return
    # Read the old column directly: the new registry intentionally has no field.
    cr.execute('SELECT to_jsonb(f) FROM tailoring_order_line_fabric f ORDER BY id')
    fabrics = [row[0] for row in cr.fetchall()]
    cr.execute('SELECT to_jsonb(r) FROM tailoring_garment_fabric_requirement r ORDER BY id')
    profiles = [row[0] for row in cr.fetchall()]
    payload = json.dumps({
        'database': cr.dbname, 'model': 'tailoring.order.line.fabric',
        'removed_column': 'requirement_id', 'fabrics': fabrics,
        'garment_requirements': profiles,
        'populated_values': sum(bool(row.get('requirement_id')) for row in fabrics),
    }, ensure_ascii=False, sort_keys=True, default=str).encode()
    env = api.Environment(cr, SUPERUSER_ID, {})
    # Link the backup to System-only settings, not to a shared customer record.
    params = env['ir.config_parameter']
    key = 'nx_tailoring_management.fabric_selector_removal_backup'
    params.set_param(key, hashlib.sha256(payload).hexdigest())
    parameter = params.search([('key', '=', key)], limit=1)
    env['ir.attachment'].create({
        'name': 'Fabric selector backup before 19.0.2.0.31.json',
        'datas': base64.b64encode(payload), 'mimetype': 'application/json',
        'res_model': 'ir.config_parameter', 'res_id': parameter.id, 'public': False,
    })
