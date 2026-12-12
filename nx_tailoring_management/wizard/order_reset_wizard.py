from odoo import _, api, fields, models
from ..models.tailoring_order import _ORDER_DELETION_TOKEN
from odoo.exceptions import AccessError, UserError


class TailoringOrderResetWizard(models.TransientModel):
    _name = 'tailoring.order.reset.wizard'
    _description = 'Confirm Administrative Tailoring Order Reset'

    operation = fields.Selection([('reset', 'Reset to Pending'), ('cancel', 'Cancel Order'), ('delete', 'Delete Order')],
                                 default='reset', required=True, readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            operation = vals.get('operation', self.env.context.get('default_operation', 'reset'))
            if operation in ('reset', 'delete') and not (
                self.env.user.has_group('base.group_system')
                or self.env.user.has_group('nx_tailoring_management.group_tailoring_manager')
                or self.env.su
            ):
                raise AccessError(_('Only administrators can reset tailoring orders.'))
        return super().create(vals_list)

    order_id = fields.Many2one('tailoring.order', required=True, readonly=True, ondelete='cascade')
    previous_state = fields.Selection(
        selection=lambda self: self.env['tailoring.order']._fields['state'].selection,
        required=True, readonly=True,
    )
    reason = fields.Text(required=True)

    def action_confirm_reset(self):
        self.ensure_one()
        self.check_access('write')
        if self.operation != 'reset':
            raise UserError(_('Open the Reset to Pending action.'))
        self.order_id._reset_to_pending(self.reason, self.previous_state)
        return {'type': 'ir.actions.act_window_close'}

    def action_confirm_cancel(self):
        self.ensure_one()
        self.check_access('write')
        if self.operation != 'cancel':
            raise UserError(_('Open the Cancel Order action.'))
        self.order_id._cancel_order(self.reason, self.previous_state)
        return {'type': 'ir.actions.act_window_close'}

    order_ids = fields.Many2many('tailoring.order', string='Orders to Delete', readonly=True,
                                 context={'active_test': False})
    deletion_summary = fields.Text(compute='_compute_deletion_summary')

    @api.depends('order_ids', 'order_ids.state', 'order_ids.amount_total', 'order_ids.amount_paid', 'order_ids.remaining_balance')
    def _compute_deletion_summary(self):
        for wizard in self:
            wizard.deletion_summary = '\n\n'.join(
                _('%(order)s — %(customer)s\nStatus: %(status)s\nTotal: %(total)s %(currency)s; Paid: %(paid)s; Remaining: %(remaining)s',
                  order=order.name, customer=order.customer_name,
                  status=dict(order._fields['state'].selection).get(order.state, order.state),
                  total=order.amount_total, currency=order.currency_id.name,
                  paid=order.amount_paid, remaining=order.remaining_balance)
                for order in wizard.order_ids)

    def action_confirm_delete(self):
        self.ensure_one()
        self.check_access('write')
        if self.operation != 'delete' or not self.order_ids:
            raise UserError(_('Open the Delete action for the selected orders.'))
        orders = self.order_ids.exists()
        orders._check_order_deletion_access()
        orders.with_context(_order_deletion_token=_ORDER_DELETION_TOKEN).unlink()
        return {'type': 'ir.actions.act_window', 'name': _('Tailoring Orders'),
                'res_model': 'tailoring.order', 'view_mode': 'list,form', 'target': 'current'}
