from odoo import api, fields, models
from odoo.exceptions import UserError


class TailoringReceiptWizard(models.TransientModel):
    _name = 'tailoring.receipt.wizard'
    _description = 'Print Tailoring Receipt'

    receipt_type = fields.Selection([
        ('counter', 'Counter Copy'),
        ('customer', 'Customer Copy'),
        ('tailor', 'Tailor Copy'),
    ], string='Receipt Type', required=True, default='counter')

    order_id = fields.Many2one(
        'tailoring.order',
        string='Order Reference',
        required=True,
    )

    partner_id = fields.Many2one(
        'res.partner',
        string='Customer',
        related='order_id.partner_id',
        readonly=True,
    )

    delivery_date = fields.Date(
        string='Delivery Date',
        related='order_id.delivery_date',
        readonly=True,
    )

    garment_line_id = fields.Many2one(
        'tailoring.order.line',
        string='Garment / Tailor Work',
        help='Leave empty to print tailor copy for all garments in this order.',
    )

    measurement_lang = fields.Selection([
        ('ur', 'Urdu'),
        ('en', 'English'),
    ], string='Language', default='ur')

    @api.onchange('order_id')
    def _onchange_order_id(self):
        self.garment_line_id = False
        if self.order_id and self.order_id.measurement_lang:
            self.measurement_lang = self.order_id.measurement_lang

    def action_print_receipt(self):
        self.ensure_one()

        if not self.order_id:
            raise UserError("Please select a tailoring order.")

        if self.receipt_type == 'counter':
            action = self.order_id.action_print_counter_receipt()

        elif self.receipt_type == 'customer':
            action = self.order_id.action_print_customer_receipt()

        elif self.receipt_type == 'tailor':
            if self.measurement_lang:
                self.order_id.measurement_lang = self.measurement_lang
                self.order_id.order_line_ids.measurement_lang = self.measurement_lang
            action = self.order_id.action_print_tailor_receipt()
        else:
            raise UserError("Invalid receipt type.")

        # Close only the receipt dialog, after its document has loaded and the
        # client has requested printing. Printing from an order keeps it open.
        action['params'] = dict(action.get('params', {}), close_after_print=True)
        return action
