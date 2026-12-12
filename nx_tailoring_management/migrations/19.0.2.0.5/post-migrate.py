from odoo import SUPERUSER_ID, api
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    _logger.info("Migrating nx_tailoring_management to version 19.0.2.0.5: removing Tailors menu from Configuration...")

    # 1. Unlink menu_tailoring_config_tailors by external ID
    menu = env.ref('nx_tailoring_management.menu_tailoring_config_tailors', raise_if_not_found=False)
    if menu and menu.exists():
        _logger.info("Unlinking obsolete menu_tailoring_config_tailors: %s", menu.id)
        menu.unlink()

    # 2. Also ensure no orphan 'Tailors' menu item remains under Configuration (parent: menu_tailoring_config)
    config_menu = env.ref('nx_tailoring_management.menu_tailoring_config', raise_if_not_found=False)
    if config_menu and config_menu.exists():
        children = env['ir.ui.menu'].search([
            ('parent_id', '=', config_menu.id),
        ])
        for child in children:
            name_val = child.name or ''
            if isinstance(name_val, dict):
                name_val = name_val.get('en_US', '')
            if name_val.strip() == 'Tailors':
                _logger.info("Unlinking child Tailors menu under Configuration: %s", child.id)
                child.unlink()
