from odoo import SUPERUSER_ID, api
from odoo.tools.convert import convert_file


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    # Deactivate obsolete coat questions superseded by granular configuration
    for obs_key in ('style_coat_buttons', 'style_coat_pocket', 'style_coat_vent'):
        rec = env.ref(f'nx_tailoring_management.{obs_key}', raise_if_not_found=False)
        if rec and rec.active:
            rec.active = False
    # Reload style options and Urdu translations
    convert_file(env, 'nx_tailoring_management', 'data/style_option_data.xml', {}, mode='update', noupdate=False)
    convert_file(env, 'nx_tailoring_management', 'data/style_translation_data.xml', {}, mode='update', noupdate=False)
