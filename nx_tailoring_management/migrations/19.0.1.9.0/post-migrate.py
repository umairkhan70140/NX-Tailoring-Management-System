from odoo import SUPERUSER_ID, api
from odoo.tools.convert import convert_file


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    # Reload style options and Urdu translations for Waistcoat and other garments
    convert_file(env, 'nx_tailoring_management', 'data/style_option_data.xml', {}, mode='update', noupdate=False)
    convert_file(env, 'nx_tailoring_management', 'data/style_translation_data.xml', {}, mode='update', noupdate=False)
