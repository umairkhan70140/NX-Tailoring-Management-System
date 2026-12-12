"""Back up phone strings and localize valid historical Pakistani mobiles only."""
import base64, json
from odoo import api, SUPERUSER_ID
from odoo.addons.nx_tailoring_management.models.phone_utils import legacy_local_phone, normalize_customer_phone
from odoo.exceptions import ValidationError

def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env.flush_all()
    payload = {}
    cr.execute('SELECT id, phone FROM res_partner WHERE is_tailoring_customer OR id IN (SELECT partner_id FROM tailoring_order)')
    payload['partners'] = cr.fetchall()
    cr.execute('SELECT id, customer_phone FROM tailoring_order')
    payload['orders'] = cr.fetchall()
    param = env['ir.config_parameter'].create({'key': 'nx_tailoring_management.pakistan_phone_backup_36', 'value': 'Private phone backup before Pakistan-only formatting'})
    env['ir.attachment'].create({'name': 'Pakistani phone migration backup 36.json', 'datas': base64.b64encode(json.dumps(payload).encode()), 'mimetype': 'application/json', 'res_model': 'ir.config_parameter', 'res_id': param.id, 'public': False})
    env.flush_all()
    for kind, rows in payload.items():
        for record_id, original in rows:
            if not original: continue
            try: value = normalize_customer_phone(legacy_local_phone(original))
            except ValidationError: continue  # Retain foreign/invalid history, never guess or delete.
            if kind == 'partners':
                cr.execute('UPDATE res_partner SET phone=%s WHERE id=%s', (value, record_id))
            else:
                cr.execute('UPDATE tailoring_order SET customer_phone=%s WHERE id=%s', (value, record_id))
    env.invalidate_all(flush=False)
