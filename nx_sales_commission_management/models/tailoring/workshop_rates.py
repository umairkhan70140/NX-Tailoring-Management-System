from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .common import GROUP, require_integration


class WorkshopGarmentRates(models.AbstractModel):
    _name = 'nx.workshop.garment.rates'
    _description = 'Workshop access to central garment rates'

    nx_rate_worker_id = fields.Many2one(
        'nx.commission.worker', string='Central Worker', compute='_compute_nx_workshop_rates', groups=GROUP)
    nx_rate_contact_id = fields.Many2one(
        'res.partner', string='Worker Contact', compute='_compute_nx_workshop_rates', readonly=False, groups=GROUP)
    nx_rate_company_id = fields.Many2one(
        'res.company', compute='_compute_nx_workshop_rates', groups=GROUP)
    nx_garment_rate_ids = fields.One2many(
        'nx.commission.rate.rule', string='Garment Rates', compute='_compute_nx_workshop_rates',
        readonly=False, groups=GROUP)
    nx_can_manage_garment_rates = fields.Boolean(compute='_compute_nx_workshop_rates', groups=GROUP)

    def _nx_garment_rate_domain(self, company):
        return [('company_id', '=', company.id),
                ('operation', '=', self._nx_rate_operation), ('garment_type_id', '!=', False),
                ('method', '=', 'fixed'), ('basis', '=', 'unit'),
                ('currency_id', '=', self.env.ref('base.PKR').id)]

    def _nx_profile_rate_domain(self, company):
        self.ensure_one()
        return self._nx_garment_rate_domain(company) + [(self._nx_rate_scope_field, '=', self.id)]

    def _nx_legacy_rate_domain(self, company, worker):
        return self._nx_garment_rate_domain(company) + [
            ('worker_id', '=', worker.id),
            ('workshop_cutter_id', '=', False), ('workshop_tailor_id', '=', False),
        ]

    @api.depends_context('company', 'uid')
    @api.depends('active', 'name', 'phone')
    def _compute_nx_workshop_rates(self):
        Rate = self.env['nx.commission.rate.rule']
        Link = self.env['nx.tailoring.worker.link'].with_context(active_test=False)
        profile_field = self._nx_rate_profile_field
        company = self.env.company
        links = Link.search([('company_id', '=', company.id), (profile_field, 'in', self.ids)])
        by_profile = {link[profile_field].id: link for link in links}
        can_manage = Rate._may_manage_garment_rates(company)
        for profile in self:
            link = by_profile.get(profile._origin.id, Link)
            worker = link.worker_id
            mapped = profile.active and link.active and worker.active and worker[profile._nx_worker_role]
            can_edit = bool(can_manage and profile.active and profile._origin and profile._origin.has_access('write'))
            candidate = worker if link else (
                Link._matching_workshop_worker(profile._origin) if can_edit else worker)
            profile.nx_rate_worker_id = worker if mapped else False
            profile.nx_rate_contact_id = candidate.partner_id
            profile.nx_rate_company_id = company
            rates = Rate.search(profile._origin._nx_profile_rate_domain(company)) if profile._origin else Rate
            if mapped:
                rates |= Rate.search(profile._nx_legacy_rate_domain(company, worker))
            profile.nx_garment_rate_ids = rates
            profile.nx_can_manage_garment_rates = can_edit

    def _nx_link_rate_worker(self, contact_id=False):
        self.ensure_one()
        require_integration(self, 'write')
        if not self.active:
            raise UserError(_('Activate the workshop profile before managing its rates.'))
        Rate = self.env['nx.commission.rate.rule']
        Link = self.env['nx.tailoring.worker.link'].with_context(active_test=False)
        Worker = self.env['nx.commission.worker'].with_context(active_test=False)
        company = self.env.company
        Rate._require_garment_rate_editor(company)
        Link._lock_mapping_company(company)
        profile_field = self._nx_rate_profile_field
        role = self._nx_worker_role
        link = Link.search([('company_id', '=', company.id), (profile_field, '=', self.id)])
        worker = link.worker_id
        if link:
            if contact_id and worker.partner_id.id != contact_id:
                raise UserError(_('This profile already has a central worker in this company.'))
            if not worker.active or not worker[role]:
                raise UserError(_('The linked central worker must be active and have the matching workshop role.'))
            if not link.active:
                if not contact_id:
                    raise UserError(_('Reactivate this profile’s worker mapping for the current company in Tailoring Worker Mappings before saving garment rates.'))
                link.active = True
            return worker

        if contact_id:
            contact = self.env['res.partner'].browse(contact_id).exists()
            if not contact or not contact.active or (contact.company_id and contact.company_id != company):
                raise ValidationError(_('Select an active contact available to the current company.'))
            contact.check_access('read')
            worker = Worker.search([('company_id', '=', company.id), ('partner_id', '=', contact.id)])
            if not worker:
                name = Link._workshop_identity_name(contact)
                identity = Link._workshop_identity_key(contact)
                namesakes = Worker.search([('company_id', '=', company.id)]).filtered(
                    lambda existing: Link._workshop_identity_name(existing) == name)
                if any(not identity or other in (None, identity)
                       for other in map(Link._workshop_identity_key, namesakes)):
                    raise ValidationError(_('A central worker may already match this contact. Select the existing worker’s contact.'))
                worker = Worker.create({'partner_id': contact.id, 'company_id': company.id, role: True})
        else:
            worker = Link._matching_workshop_worker(self)
            if not worker:
                raise UserError(_('Link this profile to an active central worker for the current company in Tailoring Worker Mappings before saving garment rates.'))
        if not worker.active or not worker[role]:
            raise ValidationError(_('Select a contact whose central worker is active and has the matching workshop role.'))

        link = Link.search([('company_id', '=', company.id), ('worker_id', '=', worker.id)])
        if link:
            if not link.active or link[profile_field]:
                raise UserError(_('This worker already has an archived mapping or is linked to another profile for this role.'))
            link.write({profile_field: self.id})
        else:
            Link.create({'company_id': company.id, 'worker_id': worker.id, profile_field: self.id})
        return worker

    def action_nx_link_rate_worker(self):
        self.ensure_one()
        self._nx_link_rate_worker(self.nx_rate_contact_id.id)
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def _nx_workshop_price(self, company, garment):
        self.ensure_one()
        require_integration(self, 'read')
        Rate = self.env['nx.commission.rate.rule']
        if not self.active or company not in self.env.companies or not self.env.ref('base.PKR').active:
            return None
        today = fields.Date.context_today(self)
        rates = Rate.search(self._nx_profile_rate_domain(company) + [
            ('garment_type_id', '=', garment.id), ('date_start', '<=', today),
        ])
        for rate in rates:
            if not rate.effective_date_end or rate.effective_date_end >= today:
                return rate.value

        # Older workshop rates were linked to central workers. Keep them usable
        # until a price is configured directly on the workshop profile.
        link = self.env['nx.tailoring.worker.link'].search([
            ('company_id', '=', company.id), ('active', '=', True),
            (self._nx_rate_profile_field, '=', self.id),
        ], limit=1)
        if not link.worker_id.active:
            return None
        result = Rate._resolve_workshop_rate(company.id, self._nx_rate_operation, link.worker_id.id, garment)
        if (result['status'] == 'found' and result['method'] == 'fixed' and result['basis'] == 'unit'
                and result['currency_id'] == self.env.ref('base.PKR').id):
            return result['value']
        return None

    def action_nx_add_garment_rate(self, rate_values=None):
        """Save an entered row or refresh a profile opened with the old button."""
        self.ensure_one()
        require_integration(self, 'read')
        if rate_values is not None:
            if not isinstance(rate_values, dict) or not rate_values.get('garment_type_id') or 'value' not in rate_values:
                raise ValidationError(_('Select a garment type and enter a price before adding the rate.'))
            self.write({'nx_garment_rate_ids': [Command.create(rate_values)]})
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    @api.model_create_multi
    def create(self, vals_list):
        if any(vals.get('nx_garment_rate_ids') or vals.get('nx_rate_contact_id') for vals in vals_list):
            raise UserError(_('Save the workshop profile before adding its garment rates.'))
        return super().create(vals_list)

    def write(self, vals):
        if 'nx_garment_rate_ids' not in vals and 'nx_rate_contact_id' not in vals:
            return super().write(vals)
        vals = dict(vals)
        commands = vals.pop('nx_garment_rate_ids', [])
        contact_id = vals.pop('nx_rate_contact_id', False)
        require_integration(self, 'write')
        result = super().write(vals) if vals else True
        if commands or contact_id:
            self.ensure_one()
            if contact_id:
                self._nx_link_rate_worker(contact_id)
            if commands:
                self._nx_save_garment_rates(commands)
        self.invalidate_recordset(['nx_rate_contact_id', 'nx_rate_worker_id', 'nx_garment_rate_ids'])
        return result

    def _nx_save_garment_rates(self, commands):
        Rate = self.env['nx.commission.rate.rule']
        company = self.env.company
        Rate._require_garment_rate_editor(company)
        if not self.active:
            raise UserError(_('Activate the workshop profile before managing its rates.'))
        scoped_ids = set(Rate.search(self._nx_profile_rate_domain(company)).ids)
        updates = {rate_id for command, rate_id, _ in commands if command == Command.UPDATE}
        if updates - scoped_ids and self.nx_rate_worker_id:
            scoped_ids.update(Rate.search(self._nx_legacy_rate_domain(company, self.nx_rate_worker_id)).ids)
        for operation, rate_id, values in commands:
            if operation not in (Command.CREATE, Command.UPDATE):
                raise AccessError(_('Use the inline draft deletion action to remove a garment rate.'))
            if not isinstance(values, dict) or values.keys() - {'garment_type_id', 'value', 'date_start', 'date_end'}:
                raise AccessError(_('Only the garment, price and effective dates can be edited here.'))
            values = dict(values)
            if operation == Command.UPDATE and rate_id not in scoped_ids:
                raise AccessError(_('This garment rate does not belong to this profile in the current company.'))
            if operation == Command.CREATE or 'garment_type_id' in values:
                garment = self.env['tailoring.garment.type'].browse(values.get('garment_type_id')).exists()
                if (not garment or not garment.active
                        or (self.specialization in ('gents', 'ladies')
                            and garment.gender not in (self.specialization, 'both'))):
                    raise ValidationError(_('Select an active garment type that matches the workshop specialization.'))
                garment.check_access('read')
                values['workshop_garment_category'] = self.specialization
            if operation == Command.CREATE:
                Rate.create({
                    'name': garment.name, 'company_id': company.id, 'worker_id': False,
                    'workshop_cutter_id': False, 'workshop_tailor_id': False, self._nx_rate_scope_field: self.id,
                    'operation': self._nx_rate_operation, 'currency_id': self.env.ref('base.PKR').id,
                    'method': 'fixed', 'basis': 'unit', 'category_id': False, 'product_id': False,
                    'date_start': fields.Date.context_today(self), 'date_end': False, **values,
                })
            else:
                Rate.browse(rate_id).write(values)


class CutterGarmentRates(models.Model):
    _name = 'tailoring.cutter'
    _inherit = ['tailoring.cutter', 'nx.workshop.garment.rates']

    _nx_rate_operation = 'cutting'
    _nx_rate_profile_field = 'cutter_id'
    _nx_rate_scope_field = 'workshop_cutter_id'
    _nx_worker_role = 'is_cutter'


class TailorGarmentRates(models.Model):
    _name = 'tailoring.tailor'
    _inherit = ['tailoring.tailor', 'nx.workshop.garment.rates']

    _nx_rate_operation = 'stitching'
    _nx_rate_profile_field = 'tailor_id'
    _nx_rate_scope_field = 'workshop_tailor_id'
    _nx_worker_role = 'is_tailor'
