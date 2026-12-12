from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    logs = env['tailoring.order.reset.log'].search([('company_id', '=', False), ('order_id', '!=', False)])
    for log in logs:
        log.company_id = log.order_id.company_id
    rule = env.ref('nx_tailoring_management.tailoring_order_reset_log_comp_rule')
    rule.domain_force = "['|', ('company_id', 'in', company_ids), '&', ('company_id', '=', False), '|', ('order_id', '=', False), ('order_id.company_id', 'in', company_ids)]"
