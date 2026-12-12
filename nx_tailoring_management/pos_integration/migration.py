"""Stage-one ownership transfer. Never uninstall modules or delete records."""
from odoo.exceptions import UserError


OLD_MODULE = 'nx_tailoring_pos_integration'
NEW_MODULE = 'nx_tailoring_management'
NAVIGATION_XMLIDS = {
    'action_open_pos': 'ir.actions.server',
    'menu_open_pos': 'ir.ui.menu',
    'view_tailoring_order_form_pos': 'ir.ui.view',
}
SHARED_XMLIDS = {
    'model_tailoring_order': 'ir.model',
    'field_tailoring_order__id': 'ir.model.fields',
    'field_tailoring_order__display_name': 'ir.model.fields',
}


def adopt_legacy_pos_records(env):
    """Reuse legacy record IDs and retain old external IDs as noupdate aliases.

    The empty compatibility addon stays installed. No module state is changed.
    Unknown records or conflicting destinations abort instead of being merged.
    """
    Data = env['ir.model.data']
    asset_overrides = env['ir.asset'].with_context(active_test=False).search([]).filtered(
        lambda asset: (asset.path or '').startswith(OLD_MODULE + '/')
        or (asset.target or '').startswith(OLD_MODULE + '/')
    )
    if asset_overrides:
        raise UserError('Review database asset overrides referencing the legacy POS addon before upgrading: '
                        + ', '.join(str(asset.id) for asset in asset_overrides))
    legacy = Data.search([('module', '=', OLD_MODULE)])
    expected = {**NAVIGATION_XMLIDS, **SHARED_XMLIDS}
    moves = []
    # Validate every source and destination before making any change.
    for source in legacy:
        if source.name not in expected or source.model != expected[source.name]:
            raise UserError('Review unexpected legacy POS external ID before upgrading: '
                            + OLD_MODULE + '.' + source.name)
        if not env[source.model].browse(source.res_id).exists():
            raise UserError('Legacy POS external ID references a missing record: ' + source.name)
        target = Data.search([('module', '=', NEW_MODULE), ('name', '=', source.name)])
        if target and (target.model, target.res_id) != (source.model, source.res_id):
            raise UserError('Conflicting POS external ID; no records were merged: ' + source.name)
        if source.name in SHARED_XMLIDS and not target:
            raise UserError('The main addon does not own the expected shared model metadata: ' + source.name)
        if source.name in NAVIGATION_XMLIDS and not target:
            moves.append(source)
    for source in moves:
        name, model, res_id = source.name, source.model, source.res_id
        source.write({'module': NEW_MODULE})
        # ORM writes are deferred; release the old unique (module, name) key
        # before creating its compatibility alias in the same transaction.
        source.flush_recordset(['module'])
        Data.create({'module': OLD_MODULE, 'name': name, 'model': model,
                     'res_id': res_id, 'noupdate': True})
    # Protect legacy aliases when the empty bridge is upgraded. Referenced
    # actions, menus, views and shared model metadata retain their identities.
    Data.search([('module', '=', OLD_MODULE)]).write({'noupdate': True})
