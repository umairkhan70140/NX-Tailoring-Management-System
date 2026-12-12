from odoo import api, fields, models
from odoo.exceptions import UserError


class MeasurementHistoryWizard(models.TransientModel):
    _name = 'tailoring.measurement.history.wizard'
    _description = 'Preview Previous Customer Measurements'

    order_line_id = fields.Many2one('tailoring.order.line', required=True, ondelete='cascade')
    source_line_id = fields.Many2one('tailoring.order.line', compute='_compute_source')
    measurement_line_ids = fields.One2many(related='source_line_id.measurement_line_ids', readonly=True)

    @api.depends('order_line_id')
    def _compute_source(self):
        for wizard in self:
            wizard.source_line_id = wizard.order_line_id._previous_measurement_line() if wizard.order_line_id else False

    def action_apply(self):
        self.ensure_one()
        if not self.source_line_id:
            raise UserError('No previous compatible customer measurements were found.')
        self.order_line_id.action_load_measurements()
        return {'type': 'ir.actions.act_window_close'}
