"""Remove only the backed-up obsolete column; Odoo cleans its field metadata."""
import hashlib

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    cr.execute("""SELECT 1 FROM information_schema.columns
                  WHERE table_schema = current_schema()
                    AND table_name = 'tailoring_order_line_fabric'
                    AND column_name = 'requirement_id'""")
    if not cr.fetchone():
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    if 'requirement_id' in env['tailoring.order.line.fabric']._fields:
        raise RuntimeError('Another addon still defines the obsolete fabric selector. Column removal cancelled.')
    parameter = env['ir.config_parameter'].search([
        ('key', '=', 'nx_tailoring_management.fabric_selector_removal_backup'),
    ], limit=1)
    backup = env['ir.attachment'].search([
        ('res_model', '=', 'ir.config_parameter'), ('res_id', '=', parameter.id),
        ('name', '=', 'Fabric selector backup before 19.0.2.0.31.json'),
    ], order='id desc', limit=1)
    if not backup or hashlib.sha256(backup.raw).hexdigest() != parameter.value:
        raise RuntimeError('Fabric selector backup is missing or invalid. Column removal cancelled.')
    # No CASCADE: an unexpected external dependency must stop the upgrade.
    # This DDL and the backup are in the same Odoo upgrade transaction.
    cr.execute('ALTER TABLE tailoring_order_line_fabric DROP COLUMN requirement_id')
