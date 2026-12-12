from odoo import fields, models


class MeasurementType(models.Model):
    _name = 'tailoring.measurement.type'
    _description = 'Tailoring Measurement Type'
    _order = 'name'

    name = fields.Char(
        string='Measurement Name',
        required=True
    )

    unit = fields.Selection([
        ('inch', 'Inches'),
        ('cm', 'Centimeters')
    ], string='Unit', required=True, default='inch')

    active = fields.Boolean(
        string='Active',
        default=True
    )
