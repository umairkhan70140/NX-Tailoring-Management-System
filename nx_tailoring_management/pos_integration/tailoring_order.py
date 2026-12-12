from odoo import _, api, models
from odoo.exceptions import AccessError


class TailoringOrder(models.Model):
    _inherit = 'tailoring.order'

    @api.model
    def _navigation_action(self, xmlid):
        # Visibility is not authorization: enforce permissions on RPC/routes too.
        self.check_access('read')
        if not self.env.user.has_group('point_of_sale.group_pos_user'):
            raise AccessError(_('You need Point of Sale access to use this navigation.'))
        self.env['pos.config'].check_access('read')
        action = self.env.ref(xmlid)
        return {
            'type': 'ir.actions.act_url',
            'url': '/odoo/action-%s' % action.id,
            'target': 'new',
        }

    @api.model
    def action_open_pos(self):
        # The native dashboard applies record rules/company access and offers
        # existing sessions or standard session opening; navigation creates none.
        return self._navigation_action('point_of_sale.action_pos_config_kanban')

    @api.model
    def action_open_stitching(self):
        # Open the existing list, with its standard New action. No default_get,
        # customer prefill, order creation or financial synchronization occurs.
        return self._navigation_action('nx_tailoring_management.action_tailoring_order')
