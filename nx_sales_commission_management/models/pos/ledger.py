from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from .pos import POST


class RateRule(models.Model):
    _inherit = 'nx.commission.rate.rule'

    nx_pos_counts_suits = fields.Boolean(string='Count Product Units as POS Suits')

    def action_new_version(self):
        action = super().action_new_version()
        if self.nx_pos_counts_suits:
            self.browse(action['res_id']).nx_pos_counts_suits = True
        return action

    @api.constrains('nx_pos_counts_suits', 'operation', 'product_id')
    def _check_pos_suit_scope(self):
        if any(rule.nx_pos_counts_suits and (rule.operation != 'pos_sale' or not rule.product_id) for rule in self):
            raise ValidationError(_('Suit counting requires a product-specific POS commission rule.'))


class Ledger(models.Model):
    _inherit='nx.commission.earning'
    pos_order_key=fields.Integer(readonly=True,groups='nx_sales_commission_management.group_manager')
    pos_line_key=fields.Integer(readonly=True,groups='nx_sales_commission_management.group_manager')
    pos_session_key=fields.Integer(readonly=True,groups='nx_sales_commission_management.group_manager')
    pos_cashier_id=fields.Many2one('res.users',readonly=True,ondelete='restrict',groups='nx_sales_commission_management.group_manager')
    pos_rule_id=fields.Many2one('nx.commission.rate.rule',readonly=True,ondelete='restrict',groups='nx_sales_commission_management.group_manager')
    pos_basis_amount=fields.Monetary(string='Eligible POS Sales',readonly=True,aggregator=False)
    pos_rate_snapshot=fields.Json(readonly=True,groups='nx_sales_commission_management.group_manager')

    def _validate_pos_values(self, values):
        if values.get('kind','work')!='work':
            original=self.browse(values.get('origin_id')).exists()
            if values.get('pos_suit_quantity') or not original or original.operation!='pos_sale' or values.get('worker_id')!=original.worker_id.id or values.get('company_id')!=original.company_id.id or values.get('currency_id')!=original.currency_id.id:
                raise ValidationError(_('POS corrections must reference the original same-worker/company/currency earning.'))
            return
        if self.env.context.get('_nx_pos_post') is not POST:
            raise ValidationError(_('POS earnings require a trusted server completion event.'))
        line=self.env['pos.order.line'].browse(values.get('pos_line_key')).exists()
        order=line.order_id
        rule=self.env['nx.commission.rate.rule'].browse(values.get('pos_rule_id')).exists()
        snap=values.get('pos_rate_snapshot') or {}
        if not line or not rule or not order.config_id.nx_commission_enabled or order._nx_payment_issue() or line.qty<=0 or line.refunded_orderline_id:
            raise ValidationError(_('The POS source has not established eligible paid sales.'))
        basis=order._nx_commission_basis(line)
        expected={'pos_order_key':order.id,'pos_session_key':order.session_id.id,'company_id':order.company_id.id,
            'currency_id':order.currency_id.id,'worker_id':order.nx_salesperson_id.id,'source_module':'nx_pos_commission',
            'source_order_key':order.uuid,'source_line_key':line.uuid,'source_assignment_key':line.uuid,
            'work_cycle':1,'quantity':line.qty,'unit_rate':rule.value,'pos_basis_amount':basis}
        if any(values.get(key)!=value for key,value in expected.items()) or rule.state!='approved' or rule.currency_id!=order.currency_id or rule.company_id!=order.company_id:
            raise ValidationError(_('POS financial source identity or approved-rate evidence is inconsistent.'))
        if values.get('pos_suit_quantity', 0) != (line.qty if rule.nx_pos_counts_suits else 0):
            raise ValidationError(_('Suit units must match the configured product and validated POS line.'))
        if snap.get('rule_id')!=rule.id or snap.get('version')!=rule.version or snap.get('basis')!=rule.basis or snap.get('rate')!=rule.value or snap.get('eligible_amount')!=basis:
            raise ValidationError(_('POS rate snapshot does not match server evidence.'))
        amount=order.currency_id.round(line.qty*rule.value if rule.method=='fixed' else basis*rule.value/100)
        if values.get('amount')!=amount:
            raise ValidationError(_('POS earned amount must equal the approved operation-specific calculation.'))
