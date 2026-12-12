from odoo import api, SUPERUSER_ID
from odoo.addons.nx_tailoring_management.pos_integration.migration import adopt_legacy_pos_records


def migrate(cr, version):
    adopt_legacy_pos_records(api.Environment(cr, SUPERUSER_ID, {}))
