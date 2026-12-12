from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['tailoring.order']._initialize_customer_history()
    env['tailoring.garment.type']._initialize_suit_classification()
