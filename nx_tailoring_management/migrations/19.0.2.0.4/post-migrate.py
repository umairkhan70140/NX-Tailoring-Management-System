from odoo import SUPERUSER_ID, api
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    _logger.info("Migrating nx_tailoring_management to version 19.0.2.0.4: cleaning up obsolete fabric configuration menus, actions and views...")

    # 1. Obsolete Menu items
    menu_xml_ids = [
        'nx_tailoring_management.menu_tailoring_fabric_patterns',
        'nx_tailoring_management.menu_tailoring_fabric_length_presets',
        'nx_tailoring_management.menu_tailoring_fabric_width_presets',
        'nx_tailoring_management.menu_tailoring_garment_fabric_requirements',
    ]
    for xml_id in menu_xml_ids:
        menu = env.ref(xml_id, raise_if_not_found=False)
        if menu and menu.exists():
            _logger.info("Unlinking obsolete menu: %s", xml_id)
            menu.unlink()

    # Also clean up by name under menu_tailoring_config if external ID was already unlinked
    config_menu = env.ref('nx_tailoring_management.menu_tailoring_config', raise_if_not_found=False)
    if config_menu and config_menu.exists():
        obsolete_names = [
            'Fabric Patterns',
            'Fabric Length Presets',
            'Fabric Width Presets',
            'Garment Fabric Requirements',
        ]
        child_menus = env['ir.ui.menu'].search([('parent_id', '=', config_menu.id)])
        for child in child_menus:
            name_val = child.name or ''
            if isinstance(name_val, dict):
                name_val = name_val.get('en_US', '')
            if name_val in obsolete_names:
                _logger.info("Unlinking obsolete child menu by name: %s", name_val)
                child.unlink()

    # 2. Obsolete Window Actions
    action_xml_ids = [
        'nx_tailoring_management.action_tailoring_fabric_pattern',
        'nx_tailoring_management.action_tailoring_fabric_length_preset',
        'nx_tailoring_management.action_tailoring_fabric_width_preset',
        'nx_tailoring_management.action_tailoring_garment_fabric_requirement',
    ]
    for xml_id in action_xml_ids:
        action = env.ref(xml_id, raise_if_not_found=False)
        if action and action.exists():
            _logger.info("Unlinking obsolete action: %s", xml_id)
            action.unlink()

    # 3. Obsolete Views
    view_xml_ids = [
        'nx_tailoring_management.view_tailoring_fabric_pattern_list',
        'nx_tailoring_management.view_tailoring_fabric_pattern_form',
        'nx_tailoring_management.view_tailoring_fabric_length_preset_list',
        'nx_tailoring_management.view_tailoring_fabric_length_preset_form',
        'nx_tailoring_management.view_tailoring_fabric_width_preset_list',
        'nx_tailoring_management.view_tailoring_fabric_width_preset_form',
        'nx_tailoring_management.view_tailoring_garment_fabric_requirement_list',
        'nx_tailoring_management.view_tailoring_garment_fabric_requirement_form',
        'nx_tailoring_management.view_tailoring_garment_fabric_requirement_search',
        'nx_tailoring_management.view_garment_type_form_fabric_inherit',
    ]
    for xml_id in view_xml_ids:
        view = env.ref(xml_id, raise_if_not_found=False)
        if view and view.exists():
            _logger.info("Unlinking obsolete view: %s", xml_id)
            view.unlink()

    # 4. Clean up lingering ir.model.data entries
    all_xml_ids = menu_xml_ids + action_xml_ids + view_xml_ids
    for xml_id in all_xml_ids:
        mod, name = xml_id.split('.')
        model_data = env['ir.model.data'].search([
            ('module', '=', mod),
            ('name', '=', name),
        ])
        if model_data:
            model_data.unlink()

    _logger.info("Cleanup of obsolete fabric configuration items completed successfully.")
