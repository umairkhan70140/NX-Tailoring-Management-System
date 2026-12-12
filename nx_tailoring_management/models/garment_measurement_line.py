from odoo import api, fields, models
from odoo.exceptions import ValidationError


class GarmentMeasurementLine(models.Model):
    _name = 'tailoring.measurement.line'
    _description = 'Garment Measurement Line'
    _order = 'id asc'

    order_line_id = fields.Many2one(
        'tailoring.order.line',
        string='Garment Order Line',
        required=True,
        ondelete='cascade',
    )

    measurement_type_id = fields.Many2one(
        'tailoring.measurement.type',
        string='Measurement Definition',
        required=True,
        ondelete='restrict',
    )

    value = fields.Float(
        string='Measurement Value',
        required=True,
        digits=(10, 2),
        default=0.0,
    )

    unit = fields.Selection(
        related='measurement_type_id.unit',
        string='Unit',
        readonly=True,
    )

    @api.constrains('value')
    def _check_value(self):
        for line in self:
            if line.value < 0:
                raise ValidationError('Negative measurements are not allowed. Please enter a positive measurement.')
