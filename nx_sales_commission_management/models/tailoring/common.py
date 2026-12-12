from odoo.exceptions import AccessError

GROUP = 'nx_sales_commission_management.group_integration_manager'
INTERNAL = object()


def require_integration(records, operation='write'):
    if not (records.env.su or records.env.user.has_group(GROUP)):
        raise AccessError(records.env._('Tailoring commission management permission is required.'))
    records.check_access(operation)


def check_company(records, company):
    if not company or company not in records.env.companies:
        raise AccessError(records.env._('Select an authorized company for this estimate.'))
