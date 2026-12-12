import base64
import binascii

from odoo import _
from odoo.exceptions import AccessError, ValidationError


def check_company_access(records, company=None):
    companies = company or records.company_id
    if any(item not in records.env.companies for item in companies):
        raise AccessError(records.env._('Select an authorized company before managing commission records.'))


def lock_workshop_company(records, company):
    check_company_access(records, company)
    # A row update serializes concurrent workshop changes under REPEATABLE READ.
    records.env.cr.execute('UPDATE res_company SET write_date = write_date WHERE id = %s', (company.id,))


def require_manager(records):
    if not (records.env.su or records.env.user.has_group('nx_sales_commission_management.group_manager')):
        raise AccessError(records.env._('Only commission managers and owners can perform this action.'))


def require_owner(records):
    if not (records.env.su or records.env.user.has_group('nx_sales_commission_management.group_owner')):
        raise AccessError(records.env._('Only commission owners can configure company policies.'))


def list_profile_documents(records, profile):
    """List ordinary documents attached to a company-scoped profile record."""
    profile.check_access('read')
    Attachment = records.env['ir.attachment']
    if not Attachment.has_access('read'):
        return []
    attachments = Attachment.search([
        ('res_model', '=', profile._name), ('res_id', '=', profile.id),
        ('res_field', '=', False), ('type', '=', 'binary'),
    ], order='create_date desc, id desc', limit=50)
    return [{
        'id': item.id, 'name': item.name, 'mimetype': item.mimetype or '',
        'created': str(item.create_date or ''), 'url': '/web/content/%s?download=true' % item.id,
    } for item in attachments]


def create_profile_document(records, profile, values):
    """Attach an owner-uploaded document to a validated company-scoped profile."""
    require_owner(records)
    profile.check_access('read')
    if not isinstance(values, dict) or set(values) != {'name', 'mimetype', 'datas'}:
        raise ValidationError(_('Select a valid document.'))
    name = values.get('name')
    mimetype = values.get('mimetype') or ''
    encoded = values.get('datas')
    if not isinstance(name, str) or not isinstance(mimetype, str) or not isinstance(encoded, str):
        raise ValidationError(_('Select a valid document.'))
    name = name.replace('\\', '/').split('/')[-1].strip()
    mimetype = mimetype.strip()
    if not name or len(name) > 255 or len(encoded) > 14_000_000:
        raise ValidationError(_('Document name or size is invalid. Files must be no larger than 10 MB.'))
    try:
        content = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError, UnicodeEncodeError):
        raise ValidationError(_('The selected document data is invalid.'))
    if not content or len(content) > 10 * 1024 * 1024:
        raise ValidationError(_('Files must be non-empty and no larger than 10 MB.'))
    attachment = records.env['ir.attachment'].create({
        'name': name, 'type': 'binary', 'datas': encoded,
        'mimetype': mimetype[:127] or 'application/octet-stream',
        'res_model': profile._name, 'res_id': profile.id,
    })
    return attachment.id
