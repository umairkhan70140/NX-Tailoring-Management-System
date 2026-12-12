from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    # Version 19.0.2.0.0: Mandatory cutting validation before stitching
