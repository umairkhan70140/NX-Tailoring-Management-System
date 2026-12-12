"""Retain tenant scope and provenance before source links become detachable."""
from odoo import SUPERUSER_ID, api
from odoo.addons.nx_tailoring_management.models.customer_measurements import CustomerMeasurementProfile
from odoo.addons.nx_tailoring_management.models.tailoring_order import TailoringOrder


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    profiles = env['tailoring.customer.measurement.profile'].with_context(active_test=False)
    for profile in profiles.search([('source_line_id', '!=', False)]):
        source = profile.source_line_id.order_id
        # Migration-only initialization; normal revision writes stay immutable.
        super(CustomerMeasurementProfile, profile).write({
            'company_id': source.company_id.id, 'source_order_reference': source.name,
        })
    orders = env['tailoring.order'].with_context(active_test=False)
    history = env['tailoring.order.reset.log'].search([
        ('previous_state', 'in', ['stitching', 'done', 'delivered']),
    ]).order_id
    started = orders.search([('state', 'in', ['stitching', 'done', 'delivered'])]) | history
    super(TailoringOrder, started).write({'stitching_started': True})
    # This rule was originally noupdate, so XML alone cannot upgrade it.
    env.ref('nx_tailoring_management.tailoring_customer_measurement_profile_comp_rule').write({
        'domain_force': "[('company_id', 'in', company_ids)]",
    })
