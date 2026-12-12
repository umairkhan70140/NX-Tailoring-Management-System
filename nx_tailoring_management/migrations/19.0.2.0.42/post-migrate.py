"""Apply the approved tenant boundary without assigning unknown audit records."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env.ref('nx_tailoring_management.tailoring_order_reset_log_comp_rule').write({
        'domain_force': "[('company_id', 'in', company_ids)]",
    })
