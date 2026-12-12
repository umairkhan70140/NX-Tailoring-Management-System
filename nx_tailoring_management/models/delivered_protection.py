"""Backend protection applies to direct child RPCs as well as order forms."""
from lxml import etree
from odoo import api, fields, models
from .tailoring_order import _ORDER_DELETION_TOKEN


class DeliveredRecordProtection(models.AbstractModel):
    _name = 'tailoring.delivered.protection'
    _description = 'Delivered Order Snapshot Protection'

    delivery_locked = fields.Boolean(compute='_compute_delivery_locked')

    @api.depends(lambda model: ['order_id.state'] if model._name == 'tailoring.order.line'
                 else ['order_line_id.order_id.state'])
    def _compute_delivery_locked(self):
        for record in self:
            record.delivery_locked = record._protected_orders().state == 'delivered'

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type == 'form':
            arch.append(etree.Element('field', name='delivery_locked', invisible='1'))
            for node in arch.xpath('.//field[not(ancestor::field)]'):
                node.set('readonly', 'delivery_locked or (%s)' % node.get('readonly', 'False'))
            for node in arch.xpath(".//button[@name='action_load_measurements' or @name='action_preview_measurements' or @name='action_save_customer_measurements' or @name='action_convert_unit']"):
                node.set('invisible', 'delivery_locked or (%s)' % node.get('invisible', 'False'))
        return arch, view

    def _protected_orders(self):
        lines = self if self._name == 'tailoring.order.line' else self.order_line_id
        return lines.order_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            field = 'order_id' if self._name == 'tailoring.order.line' else 'order_line_id'
            model = 'tailoring.order' if field == 'order_id' else 'tailoring.order.line'
            parent = self.env[model].browse(vals.get(field) or self.env.context.get('default_' + field))
            (parent if field == 'order_id' else parent.order_id)._check_delivered_edit()
        records = super().create(vals_list)
        # Fabric defaults may resolve the garment relationship inside create().
        records._protected_orders()._check_delivered_edit()
        return records

    def write(self, vals):
        self._protected_orders()._check_delivered_edit()
        field = 'order_id' if self._name == 'tailoring.order.line' else 'order_line_id'
        if vals.get(field):
            parent = self.env['tailoring.order' if field == 'order_id' else 'tailoring.order.line'].browse(vals[field])
            (parent if field == 'order_id' else parent.order_id)._check_delivered_edit()
        return super().write(vals)

    def unlink(self):
        if self.env.context.get('_order_deletion_token') is not _ORDER_DELETION_TOKEN:
            self._protected_orders()._check_delivered_edit()
        return super().unlink()


class ProtectedGarment(models.Model):
    _name = 'tailoring.order.line'
    _inherit = ['tailoring.order.line', 'tailoring.delivered.protection']


class ProtectedMeasurement(models.Model):
    _name = 'tailoring.measurement.line'
    _inherit = ['tailoring.measurement.line', 'tailoring.delivered.protection']


class ProtectedFabric(models.Model):
    _name = 'tailoring.order.line.fabric'
    _inherit = ['tailoring.order.line.fabric', 'tailoring.delivered.protection']


class ProtectedStyle(models.Model):
    _name = 'tailoring.style.answer'
    _inherit = ['tailoring.style.answer', 'tailoring.delivered.protection']
