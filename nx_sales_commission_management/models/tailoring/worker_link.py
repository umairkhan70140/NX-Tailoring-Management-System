from collections import defaultdict
import re

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError, UserError
from odoo.addons.nx_sales_commission_management.models.common import lock_workshop_company, require_owner

from .common import require_integration, check_company


class TailoringWorkerLink(models.Model):
    _name = 'nx.tailoring.worker.link'
    _description = 'Tailoring Worker Identity Mapping'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _rec_name = 'worker_id'

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company,
                                 ondelete='restrict', index=True, tracking=True)
    worker_id = fields.Many2one('nx.commission.worker', required=True, ondelete='restrict', check_company=True, tracking=True)
    cutter_id = fields.Many2one('tailoring.cutter', ondelete='restrict', tracking=True)
    tailor_id = fields.Many2one('tailoring.tailor', ondelete='restrict', tracking=True)
    active = fields.Boolean(default=True, tracking=True)
    notes = fields.Text()

    _worker_unique = models.Constraint('UNIQUE(company_id, worker_id)', 'This worker already has a mapping in this company, including archived mappings.')
    _cutter_unique = models.Constraint('UNIQUE(company_id, cutter_id)', 'This cutter is already mapped in this company.')
    _tailor_unique = models.Constraint('UNIQUE(company_id, tailor_id)', 'This tailor is already mapped in this company.')

    def _lock_mapping_company(self, company):
        lock_workshop_company(self, company)

    @api.model
    def _workshop_identity_name(self, record):
        return ' '.join((record.name or '').casefold().split())

    @api.model
    def _workshop_identity_key(self, record):
        phone = re.sub(r'[+() .-]', '', record.phone or '')
        name = self._workshop_identity_name(record)
        return (name, phone) if name and phone.isascii() and phone.isdecimal() and len(phone) >= 7 else None

    def _matching_workshop_worker(self, profile):
        profile_field = profile._nx_rate_profile_field
        key = self._workshop_identity_key
        identity = key(profile)
        Worker = self.env['nx.commission.worker']
        if not identity or self.sudo().with_context(active_test=False).search_count([
            (profile_field, '=', profile.id),
        ], limit=1):
            return Worker
        profiles = profile.with_context(active_test=False).search([]).filtered(lambda person: key(person) == identity)
        workers = Worker.with_context(active_test=False).search([
            ('company_id', '=', self.env.company.id),
        ]).filtered(lambda worker: key(worker) == identity)
        if len(profiles) != 1 or len(workers) != 1 or not workers.active or not workers[profile._nx_worker_role]:
            return Worker
        link = self.with_context(active_test=False).search([
            ('company_id', '=', self.env.company.id), ('worker_id', '=', workers.id),
        ])
        if link and (not link.active or link[profile_field] or self.env['nx.tailoring.work.assignment'].sudo().search_count([
            ('worker_link_id', '=', link.id),
        ], limit=1)):
            return Worker
        return workers

    def action_match_existing_workers(self):
        """Link confident matches only. Legacy profiles have no stable contact ID."""
        require_owner(self)
        require_integration(self, 'create')
        company = self.env.company
        self._lock_mapping_company(company)
        key = self._workshop_identity_key

        workers = self.env['nx.commission.worker'].with_context(active_test=False).search([
            ('company_id', '=', company.id),
        ])
        by_identity = defaultdict(list)
        for worker in workers:
            if identity := key(worker):
                by_identity[identity].append(worker)
        links = self.with_context(active_test=False).search([('company_id', '=', company.id)])
        by_worker = {link.worker_id.id: link for link in links}
        referenced = set(self.env['nx.tailoring.work.assignment'].sudo().search([
            ('company_id', '=', company.id), ('worker_link_id', 'in', links.ids),
        ]).worker_link_id.ids)
        additions = defaultdict(dict)
        for field, role in [('cutter_id', 'is_cutter'), ('tailor_id', 'is_tailor')]:
            legacy = self.env[self._fields[field].comodel_name].with_context(active_test=False).search([])
            # Never assign an already-mapped shared legacy profile to another company by inference.
            mapped = set(self.sudo().with_context(active_test=False).search([
                (field, 'in', legacy.ids),
            ])[field].ids)
            legacy_by_identity = defaultdict(list)
            for person in legacy:
                if identity := key(person):
                    legacy_by_identity[identity].append(person)
            for identity, people in legacy_by_identity.items():
                candidates = by_identity[identity]
                if len(people) != 1 or len(candidates) != 1:
                    continue
                person, worker = people[0], candidates[0]
                link = by_worker.get(worker.id)
                if not (person.active and worker.active and worker[role]) or person.id in mapped:
                    continue
                if link and (not link.active or link[field] or link.id in referenced):
                    continue
                additions[worker.id][field] = person.id
        for worker_id, values in additions.items():
            link = by_worker.get(worker_id)
            if link:
                link.write(values)
            else:
                self.create(dict(values, worker_id=worker_id, company_id=company.id))
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'message': _('Updated mappings for %s workers. Unmatched or ambiguous profiles remain for manual review.', len(additions)),
            'type': 'success', 'next': {'type': 'ir.actions.client', 'tag': 'reload'},
        }}

    @api.constrains('worker_id', 'company_id', 'cutter_id', 'tailor_id')
    def _check_mapping(self):
        for link in self:
            if not link.cutter_id and not link.tailor_id:
                raise ValidationError(_('Select an existing cutter, an existing tailor, or both.'))
            if link.worker_id.company_id != link.company_id:
                raise ValidationError(_('The central worker and mapping must belong to the same company.'))
            if (link.cutter_id and not link.worker_id.is_cutter) or (link.tailor_id and not link.worker_id.is_tailor):
                raise ValidationError(_('The central worker must have every mapped operation role.'))
            # Legacy staff are shared records without company_id. Their reuse in
            # another company requires a separate explicit central identity link.
            link.cutter_id.check_access('read')
            link.tailor_id.check_access('read')

    @api.model_create_multi
    def create(self, vals_list):
        require_integration(self, 'create')
        for vals in vals_list:
            check_company(self, self.env['res.company'].browse(vals.get('company_id') or self.env.company.id))
        return super().create(vals_list)

    def _lock_identity(self):
        require_integration(self)
        for link in self.sorted('id'):
            check_company(self, link.company_id)
            # Protect the first assignment/link-edit race under REPEATABLE READ.
            # Touch no business value or audit timestamp; stale writers retry.
            self.env.cr.execute('UPDATE nx_tailoring_worker_link SET write_date = write_date WHERE id = %s', (link.id,))
        self.invalidate_recordset(['worker_id', 'cutter_id', 'tailor_id', 'active'])

    def write(self, vals):
        require_integration(self)
        self._lock_identity()
        for link in self:
            check_company(self, link.company_id)
            if 'company_id' in vals and vals['company_id'] != link.company_id.id:
                raise UserError(_('Create another mapping for the other company.'))
            changed = any(field in vals and vals[field] != link[field].id for field in ('worker_id', 'cutter_id', 'tailor_id'))
            if changed and self.env['nx.tailoring.work.assignment'].search_count([('worker_link_id', '=', link.id)]):
                raise UserError(_('A referenced identity mapping cannot be changed. Preserve it and review the assignments.'))
        return super().write(vals)

    def unlink(self):
        require_integration(self, 'unlink')
        if self.env['nx.tailoring.work.assignment'].search_count([('worker_link_id', 'in', self.ids)]):
            raise UserError(_('Archive referenced mappings instead of deleting them.'))
        return super().unlink()
