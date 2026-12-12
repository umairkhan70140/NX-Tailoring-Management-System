from odoo import _, api, models

from odoo.exceptions import ValidationError

from .common import require_manager, require_owner
from .owner_reporting import require_reporting


ADDON = 'nx_sales_commission_management.'
MANAGER = ADDON + 'group_manager'
OWNER = ADDON + 'group_owner'
INTEGRATION = ADDON + 'group_integration_manager'


class OwnerSettings(models.Model):
    _inherit = 'nx.commission.company.policy'

    @api.model
    def get_owner_settings_sections(self, company_id=False):
        """Expose the retained workflows without relying on legacy menus."""
        require_reporting(self)
        require_manager(self)
        sections = [
            ('sales', _('Sales & Commission'), 'percent', True, [
                ('point_of_sale.action_pos_config_tree', _('POS Registers'), OWNER),
                ('action_rates', _('Rate Rules and Exceptions'), MANAGER),
                ('action_policies', _('Company Policies'), OWNER),
            ]),
            ('workshop', _('Workshop'), 'scissors', True, [
                ('action_worker_links', _('Worker Mappings'), INTEGRATION),
                ('action_assignments', _('Work Assignments'), INTEGRATION),
                ('action_earning_reviews', _('Workshop Earning Reviews'), INTEGRATION),
            ]),
            ('payments', _('Payments & Approvals'), 'money', True, [
                ('action_reviews', _('POS Exceptions and Refunds'), MANAGER),
                ('action_earning_adjustments', _('Earning Adjustments'), MANAGER),
                ('action_settlement_reviews', _('Settlement Reviews'), MANAGER),
                ('action_worker_salaries', _('Monthly Salaries'), OWNER),
                ('action_settlements', _('Monthly Settlements'), MANAGER),
                ('action_worker_payments', _('Worker Payments'), MANAGER),
                ('action_payout_methods', _('Payout Methods'), OWNER),
            ]),
        ]
        result = []
        for key, label, icon, collapsed, shortcuts in sections:
            actions = []
            for xmlid, name, group in shortcuts:
                if not self.env.user.has_group(group):
                    continue
                # Odoo restricts technical action records to administrators.
                # Resolve only these allowlisted IDs, then check the target as
                # the current user. Opening the action keeps normal ACLs and rules.
                action = self.env.ref(xmlid if '.' in xmlid else ADDON + xmlid).sudo()
                if self.env[action.res_model].has_access('read'):
                    actions.append({'id': action.id, 'name': name})
            if actions:
                result.append({'key': key, 'name': label, 'icon': icon,
                               'collapsed': collapsed, 'actions': actions})
        if company_id:
            company = self._salesman_company(company_id)
            policy = self.search([('company_id', '=', company.id)], limit=1)
            for section in result:
                if section['key'] == 'sales':
                    section['pos_payment_approval'] = {
                        'company_id': company.id,
                        'required': policy.require_approved_commission_before_pos_payment,
                        'can_edit': self.env.user.has_group(OWNER),
                    }
        return result

    @api.model
    def set_pos_payment_approval(self, company_id, required):
        company = self._salesman_company(company_id)
        require_owner(self)
        if type(required) is not bool:
            raise ValidationError(_('Select whether approved commission is required before POS payment.'))
        policy = self._ensure_sales_commission_policy(company)
        policy.write({'require_approved_commission_before_pos_payment': required})
        return policy.require_approved_commission_before_pos_payment
