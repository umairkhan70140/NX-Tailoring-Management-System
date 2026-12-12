from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class AccountMove(models.Model):
    _inherit = 'account.move'

    tailoring_order_id = fields.Many2one(
        'tailoring.order',
        string='Tailoring Order',
        readonly=True,
        copy=False,
        ondelete='restrict',
        check_company=True,
        help='Linked tailoring order reference.',
    )

    _active_tailoring_invoice_unique = models.UniqueIndex(
        "(tailoring_order_id) WHERE tailoring_order_id IS NOT NULL AND state != 'cancel'",
        'Only one active accounting document may be linked to a tailoring order.',
    )

    @api.model_create_multi
    def create(self, vals_list):
        if any(values.get('tailoring_order_id') for values in vals_list):
            # A cancellation and replacement can share one transaction. Flush
            # the explicit cancellation before PostgreSQL evaluates the index.
            self.flush_model(['state', 'tailoring_order_id'])
        return super().create(vals_list)

    @api.constrains('tailoring_order_id', 'state')
    def _check_unique_active_tailoring_order_invoice(self):
        for move in self:
            if move.tailoring_order_id and move.state != 'cancel':
                duplicate = self.search([
                    ('tailoring_order_id', '=', move.tailoring_order_id.id),
                    ('state', '!=', 'cancel'),
                    ('id', '!=', move.id),
                ], limit=1)
                if duplicate:
                    raise ValidationError(
                        _('A customer invoice (%s) is already linked to tailoring order %s.')
                        % (duplicate.name or str(duplicate.id), move.tailoring_order_id.name)
                    )

    def action_view_tailoring_order(self):
        self.ensure_one()
        if not self.tailoring_order_id:
            return False
        return {
            'type': 'ir.actions.act_window',
            'name': 'Tailoring Order',
            'res_model': 'tailoring.order',
            'view_mode': 'form',
            'res_id': self.tailoring_order_id.id,
            'target': 'current',
        }


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    tailoring_line_id = fields.Many2one(
        'tailoring.order.line',
        string='Tailoring Order Line',
        copy=False,
        ondelete='set null',
        index=True,
        help='Linked tailoring garment order line.',
    )

    @api.depends('product_id', 'product_uom_id', 'tailoring_line_id.price_unit')
    def _compute_price_unit(self):
        super()._compute_price_unit()
        for line in self:
            if line.tailoring_line_id:
                if line.tailoring_line_id.price_unit > 0.0:
                    line.price_unit = line.tailoring_line_id.price_unit
                elif line.tailoring_line_id.order_id and line.tailoring_line_id.order_id.price > 0.0:
                    line.price_unit = line.tailoring_line_id.order_id.price
            elif line.move_id.tailoring_order_id and (not line.price_unit or line.price_unit == 0.0):
                order = line.move_id.tailoring_order_id
                matching = order.order_line_ids.filtered(
                    lambda ol: ol.garment_type_id.product_id == line.product_id
                )
                if not matching and len(order.order_line_ids) == 1:
                    matching = order.order_line_ids
                if matching:
                    line.tailoring_line_id = matching[0].id
                    if matching[0].price_unit > 0.0:
                        line.price_unit = matching[0].price_unit
                    elif order.price > 0.0:
                        line.price_unit = order.price


