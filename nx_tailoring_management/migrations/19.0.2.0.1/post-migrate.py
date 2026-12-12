from odoo import SUPERUSER_ID, api

def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    # Version 19.0.2.0.1: Ensure all standard and configured garment types have their measurement diagrams loaded
    Garment = env['tailoring.garment.type'].with_context(active_test=False)
    Garment._initialize_default_diagrams()

