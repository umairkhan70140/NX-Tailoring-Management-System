from collections import defaultdict
from datetime import date

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.fields import Domain

from .common import create_profile_document, list_profile_documents, lock_workshop_company, require_manager, require_owner
from .owner_reporting import POSTED_EARNINGS, require_reporting


class WorkshopWorkspace(models.Model):
    _inherit = 'nx.commission.company.policy'

    def _workshop_company(self, company_id):
        require_reporting(self)
        company = self.env.companies.filtered(lambda item: item.id == company_id)
        if not company:
            raise AccessError(_('Select an authorized company.'))
        return company

    def _workshop_period(self, period, date_from=None, date_to=None):
        start, end = self._reporting_dates(period, date_from, date_to)
        return start, end

    @staticmethod
    def _workshop_amount(currency, value):
        return {'currency': currency.name, 'decimals': currency.decimal_places, 'value': value}

    @api.model
    def get_workshop_workers_workspace(self, company_id, role='all', period='month', query='', offset=0):
        company = self._workshop_company(company_id)
        if role not in ('all', 'cutter', 'tailor') or not isinstance(offset, int) or offset < 0:
            raise ValidationError(_('Select a valid worker filter and page.'))
        start, end = self._workshop_period(period)
        # Tailoring's legacy profiles have no partner/worker foreign key. Reuse
        # the existing conservative matcher when an Owner opens the directory:
        # it links only exact, unique name+phone identities with matching roles;
        # it never creates workers or merges central identities.
        can_sync = (self.env.user.has_group('nx_sales_commission_management.group_owner')
                    and self.env.user.has_group('nx_sales_commission_management.group_integration_manager'))
        if can_sync:
            self.env['nx.tailoring.worker.link'].with_company(company).action_match_existing_workers()
        return self._workshop_worker_rows(company, start, end, role, query, offset)

    def _workshop_worker_rows(self, company, start, end, role, query, offset):
        domain = [('company_id', '=', company.id), ('is_cutter' if role == 'cutter' else 'is_tailor', '=', True)] if role != 'all' else [
            ('company_id', '=', company.id), '|', ('is_cutter', '=', True), ('is_tailor', '=', True)]
        if query:
            choices = [Domain(field, 'ilike', query) for field in ('reference', 'name', 'partner_id.phone')]
            if self.env['tailoring.cutter'].has_access('read'):
                cutters = self.env['tailoring.cutter'].search([('code', 'ilike', query)])
                links = self.env['nx.tailoring.worker.link'].sudo().search([
                    ('company_id', '=', company.id), ('cutter_id', 'in', cutters.ids),
                ])
                choices.append(Domain('id', 'in', links.worker_id.ids))
            domain = Domain(domain) & Domain.OR(choices)
        Worker = self.env['nx.commission.worker']
        workers = Worker.search(domain, order='name, id')
        sources = [
            (worker.name.casefold(), (worker.reference or '').casefold(), 0, worker.id, 'central', worker)
            for worker in workers
        ]
        Link = self.env['nx.tailoring.worker.link'].with_context(active_test=False)
        legacy_models = []
        if role in ('all', 'cutter') and self.env['tailoring.cutter'].has_access('read'):
            legacy_models.append(('cutter', 'tailoring.cutter', 'cutter_id'))
        if role in ('all', 'tailor') and self.env['tailoring.tailor'].has_access('read'):
            legacy_models.append(('tailor', 'tailoring.tailor', 'tailor_id'))
        inactive_profiles = set()
        for kind, model, link_field in legacy_models:
            profiles = self.env[model].search([('active', '=', True)])
            # A legacy Tailoring profile is shared across companies, while
            # central identities and their mappings are company-scoped. Only
            # suppress the legacy row when it is linked in this company.
            links = Link.sudo().search([('company_id', '=', company.id), (link_field, 'in', profiles.ids)])
            visible_workers = links.filtered('worker_id.active')
            linked_ids = set(visible_workers.mapped(link_field).ids)
            inactive_profiles.update((kind, profile_id) for profile_id in (links - visible_workers).mapped(link_field).ids)
            for profile in profiles:
                if profile.id in linked_ids:
                    continue
                reference = (profile.code or '') if kind == 'cutter' else ''
                searchable = ' '.join((str(profile.id), reference, profile.name or '', profile.phone or '')).casefold()
                if query and query.casefold() not in searchable:
                    continue
                sources.append((
                    (profile.name or '').casefold(), reference.casefold(), 1 if kind == 'cutter' else 2,
                    profile.id, kind, profile,
                ))
        sources.sort(key=lambda source: source[:4])
        page_sources = sources[offset:offset + 5]
        page = Worker.browse([source[5].id for source in page_sources if source[4] == 'central'])
        can_manage = self.env.user.has_group('nx_sales_commission_management.group_owner')
        earning_access = self.env['nx.commission.earning'].has_access('read')
        settlement_access = self.env['nx.commission.settlement'].has_access('read')
        salaries = defaultdict(list)
        if can_manage and page and self.env['nx.commission.worker.salary'].has_access('read'):
            month = end.replace(day=1)
            schedules = self.env['nx.commission.worker.salary'].search([
                ('company_id', '=', company.id), ('worker_id', 'in', page.ids), ('first_month', '<=', month),
                '|', ('last_month', '=', False), ('last_month', '>=', month),
            ])
            for schedule in schedules:
                salaries[schedule.worker_id.id].append(self._workshop_amount(schedule.currency_id, schedule.amount))
        settlements = defaultdict(list)
        period_months = set()
        month = start.replace(day=1)
        while month <= end:
            period_months.add(month)
            month = date(month.year + (month.month == 12), month.month % 12 + 1, 1)
        Settlement = self.env['nx.commission.settlement']
        settlements_found = Settlement.search([
            ('company_id', '=', company.id), ('worker_id', 'in', page.ids), ('month', 'in', list(period_months)),
            ('state', 'in', ['approved', 'partial', 'paid']),
        ]) if settlement_access else Settlement.browse()
        for settlement in settlements_found:
            settlements[settlement.worker_id.id].append(self._workshop_amount(settlement.currency_id, settlement.total_earned))
        completed_orders = defaultdict(set)
        operation_orders = defaultdict(lambda: defaultdict(set))
        suits = defaultdict(lambda: defaultdict(float))
        production_earnings = defaultdict(lambda: defaultdict(list))
        earning_domain = [
            ('company_id', '=', company.id), ('worker_id', 'in', page.ids), ('state', '=', 'posted'),
            ('earning_date', '>=', start), ('earning_date', '<=', end), ('operation', 'in', ['cutting', 'stitching']),
            ('kind', '=', 'work'),
        ]
        if earning_access:
            for worker, order_key, operation in self.env['nx.commission.earning']._read_group(
                    earning_domain, ['worker_id', 'source_order_key', 'operation']):
                completed_orders[worker.id].add(order_key)
                operation_orders[worker.id][operation].add(order_key)
            # Quantities are separated by operation. Summing the two ledger
            # rows together would count a suit twice for a Both-role worker.
            for worker, operation, currency, quantity in self.env['nx.commission.earning']._read_group(
                    earning_domain, ['worker_id', 'operation', 'currency_id'], ['quantity:sum']):
                suits[worker.id][operation] += quantity or 0.0
            # Include approved adjustments in earnings, but never in production
            # quantities or completed-order counts.
            payable_domain = [
                ('company_id', '=', company.id), ('worker_id', 'in', page.ids),
                ('earning_date', '>=', start), ('earning_date', '<=', end),
                ('operation', 'in', ['cutting', 'stitching']), *POSTED_EARNINGS,
            ]
            for worker, operation, currency, total in self.env['nx.commission.earning']._read_group(
                    payable_domain, ['worker_id', 'operation', 'currency_id'], ['amount:sum']):
                production_earnings[worker.id][operation].append(self._workshop_amount(currency, total or 0.0))
        central_rows = {}
        unmapped_profiles = 0
        if self.env.user.has_group('nx_sales_commission_management.group_integration_manager'):
            Link = self.env['nx.tailoring.worker.link'].with_context(active_test=False)
            profiles_to_check = []
            if role in ('all', 'cutter') and self.env['tailoring.cutter'].has_access('read'):
                profiles_to_check.append(('tailoring.cutter', 'cutter_id'))
            if role in ('all', 'tailor') and self.env['tailoring.tailor'].has_access('read'):
                profiles_to_check.append(('tailoring.tailor', 'tailor_id'))
            for model, field in profiles_to_check:
                profiles = self.env[model].search([('active', '=', True)])
                linked_ids = set(Link.search([('company_id', '=', company.id), (field, 'in', profiles.ids)]).mapped(field).ids)
                unmapped_profiles += len(profiles) - len(linked_ids)
        for worker in page:
            mapping = self.env['nx.tailoring.worker.link'].browse()
            if self.env.user.has_group('nx_sales_commission_management.group_integration_manager'):
                mapping = Link.search([('company_id', '=', company.id), ('worker_id', '=', worker.id)], limit=1)
            operation_earnings = production_earnings[worker.id]
            if earning_access:
                for operation, enabled in (('cutting', worker.is_cutter), ('stitching', worker.is_tailor)):
                    if enabled and not operation_earnings[operation]:
                        operation_earnings[operation].append(self._workshop_amount(company.currency_id, 0.0))
            central_rows[worker.id] = {
                'id': worker.id, 'reference': worker.reference, 'name': worker.name, 'phone': worker.phone or '',
                'central': True, 'profile_kind': '', 'profile_id': False,
                'mapping_inactive': bool(mapping and not mapping.active),
                'cutter': worker.is_cutter, 'tailor': worker.is_tailor,
                'salary': salaries[worker.id],
                'completed_orders': len(completed_orders[worker.id]) if earning_access else False,
                'cutting_orders': len(operation_orders[worker.id]['cutting']) if earning_access else False,
                'stitching_orders': len(operation_orders[worker.id]['stitching']) if earning_access else False,
                'cutting_suits': suits[worker.id]['cutting'] if earning_access else False,
                'stitching_suits': suits[worker.id]['stitching'] if earning_access else False,
                'cutting_earnings': operation_earnings['cutting'] if earning_access else [],
                'stitching_earnings': operation_earnings['stitching'] if earning_access else [],
                'total_pay': settlements[worker.id] if settlement_access else [],
                'cutter_profile': mapping.cutter_id.id if mapping.active else False,
                'tailor_profile': mapping.tailor_id.id if mapping.active else False,
            }
        rows = []
        for source in page_sources:
            kind, profile = source[4], source[5]
            if kind == 'central':
                rows.append(central_rows[profile.id])
                continue
            rows.append({
                'id': 'legacy-%s-%s' % (kind, profile.id),
                'reference': profile.code if kind == 'cutter' else _('Legacy #%s') % profile.id,
                'name': profile.name, 'phone': profile.phone or '', 'central': False,
                'profile_kind': kind, 'profile_id': profile.id,
                'mapping_inactive': (kind, profile.id) in inactive_profiles,
                'cutter': kind == 'cutter', 'tailor': kind == 'tailor',
                'salary': [], 'completed_orders': False, 'cutting_suits': False,
                'stitching_suits': False, 'cutting_earnings': [], 'stitching_earnings': [],
                'total_pay': [], 'cutter_profile': profile.id if kind == 'cutter' else False,
                'tailor_profile': profile.id if kind == 'tailor' else False,
            })
        return {'rows': rows, 'has_more': len(sources) > offset + 5,
                'can_add': self.env.user.has_group('nx_sales_commission_management.group_manager') and self.env.user.has_group('nx_sales_commission_management.group_integration_manager'),
                'currency': company.currency_id.name, 'unmapped_profiles': unmapped_profiles}

    @api.model
    def get_workshop_worker_profile(self, company_id, worker_id, period='month', date_from=None, date_to=None):
        company = self._workshop_company(company_id)
        worker = self.env['nx.commission.worker'].search([
            ('id', '=', worker_id), ('company_id', '=', company.id), '|', ('is_cutter', '=', True), ('is_tailor', '=', True),
        ], limit=1)
        if not worker:
            raise AccessError(_('Select an accessible Cutter or Tailor in this company.'))
        start, end = self._workshop_period(period, date_from, date_to)
        mapping = self.env['nx.tailoring.worker.link'].browse()
        if self.env.user.has_group('nx_sales_commission_management.group_integration_manager'):
            mapping = self.env['nx.tailoring.worker.link'].with_context(active_test=False).search([
                ('company_id', '=', company.id), ('worker_id', '=', worker.id),
            ], limit=1)
        mapping_inactive = bool(mapping and not mapping.active)
        if mapping_inactive:
            mapping = mapping.browse()
        partner = worker.partner_id
        partner.check_access('read')
        address = ', '.join(filter(None, (partner.street, partner.street2, partner.city, partner.zip,
                                             partner.state_id.name, partner.country_id.name)))
        if not address and mapping.cutter_id and mapping.cutter_id.has_access('read'):
            cutter = mapping.cutter_id
            address = ', '.join(filter(None, (cutter.street, cutter.street2, cutter.city)))
        as_of = fields.Date.context_today(self)
        amount = self._workshop_amount
        operations = []
        earning_access = self.env['nx.commission.earning'].has_access('read')
        rate_access = self.env['nx.commission.rate.rule'].has_access('read')
        for operation, profile in (('cutting', mapping.cutter_id), ('stitching', mapping.tailor_id)):
            flag = 'is_cutter' if operation == 'cutting' else 'is_tailor'
            if not getattr(worker, flag):
                continue
            earn_domain = [
                ('company_id', '=', company.id), ('worker_id', '=', worker.id), ('operation', '=', operation),
                ('state', '=', 'posted'), ('earning_date', '>=', start), ('earning_date', '<=', end),
                '|', ('kind', '=', 'work'), ('request_id.state', '=', 'approved'),
            ]
            Earning = self.env['nx.commission.earning']
            rows = Earning._read_group(earn_domain, ['currency_id'], ['amount:sum']) if earning_access else []
            currencies = {currency.id: {'earnings': total or 0, 'quantity': 0.0} for currency, total in rows}
            for currency, quantity in (Earning._read_group(earn_domain + [('kind', '=', 'work')],
                                                           ['currency_id'], ['quantity:sum']) if earning_access else []):
                currencies.setdefault(currency.id, {'earnings': 0.0, 'quantity': 0.0})['quantity'] = quantity or 0
            if earning_access and not currencies:
                currencies[company.currency_id.id] = {'earnings': 0.0, 'quantity': 0.0}
            entries = Earning.search(earn_domain, order='earning_date desc, id desc', limit=30) if earning_access else Earning.browse()
            Allocation = self.env['nx.commission.settlement.line']
            allocations = Allocation.search([
                ('company_id', '=', company.id), ('earning_id', 'in', entries.ids),
                ('active_allocation', '=', True),
            ]) if entries and Allocation.has_access('read') and self.env['nx.commission.settlement'].has_access('read') else Allocation.browse()
            statuses = dict(self.env['nx.commission.settlement']._fields['state']._description_selection(self.env))
            settlement_by_earning = {
                allocation.earning_id.id: statuses[allocation.settlement_id.state] for allocation in allocations
            }
            rules = self.env['nx.commission.rate.rule'].browse()
            if profile and rate_access:
                rules |= self.env['nx.commission.rate.rule'].search([
                    ('company_id', '=', company.id), ('workshop_cutter_id' if operation == 'cutting' else 'workshop_tailor_id', '=', profile.id),
                    ('state', '=', 'approved'), ('operation', '=', operation), ('date_start', '<=', as_of),
                    '|', ('date_end', '=', False), ('date_end', '>=', as_of),
                ])
            if worker and rate_access:
                rules |= self.env['nx.commission.rate.rule'].search([
                    ('company_id', '=', company.id), ('worker_id', 'in', [worker.id, False] if profile else [worker.id]),
                    ('workshop_cutter_id', '=', False), ('workshop_tailor_id', '=', False),
                    ('operation', '=', operation), ('garment_type_id', '!=', False),
                    ('state', '=', 'approved'), ('date_start', '<=', as_of),
                    '|', ('date_end', '=', False), ('date_end', '>=', as_of),
                ])
            rates = []
            if rules:
                now = fields.Datetime.now()
                rules = rules.filtered(lambda rule: rule.approved_at and rule.approved_at <= now
                                       and (not rule.effective_date_end or rule.effective_date_end >= as_of))
                by_garment = {}
                for rule in rules.sorted(lambda rule: (bool(rule.workshop_cutter_id or rule.workshop_tailor_id),
                                                      bool(rule.worker_id)), reverse=True):
                    by_garment.setdefault(rule.garment_type_id.id, rule)
                rates = [{'id': rule.id, 'garment': rule.garment_type_id.display_name,
                          'value': amount(rule.currency_id, rule.value)} for rule in by_garment.values()]
            work_totals = defaultdict(lambda: [0.0, 0.0])
            for currency, earnings, quantity in (Earning._read_group(
                    earn_domain + [('kind', '=', 'work')], ['currency_id'], ['amount:sum', 'quantity:sum']) if earning_access else []):
                work_totals[currency.id] = [earnings or 0.0, quantity or 0.0]
            avg = []
            for currency_id, (earned, quantity) in work_totals.items():
                currency = self.env['res.currency'].browse(currency_id)
                avg.append(amount(currency, earned / quantity if quantity else 0))
            histories = [{
                'id': entry.id, 'date': str(entry.earning_date), 'order': entry.source_order,
                'garment': entry.garment_name or '—', 'quantity': entry.quantity if entry.kind == 'work' else '—',
                'rate': amount(entry.currency_id, entry.unit_rate) if entry.kind == 'work' else [],
                'earnings': amount(entry.currency_id, entry.amount), 'kind': entry.kind,
                'settlement_status': (settlement_by_earning.get(entry.id, _('Unsettled'))
                                      if Allocation.has_access('read') and self.env['nx.commission.settlement'].has_access('read')
                                      else _('Unavailable')),
            } for entry in entries]
            operations.append({
                'operation': operation, 'label': _('Cutting') if operation == 'cutting' else _('Stitching'),
                'units': sum(bucket['quantity'] for bucket in currencies.values()),
                'earnings': [amount(self.env['res.currency'].browse(currency_id), bucket['earnings']) for currency_id, bucket in currencies.items()],
                'average_rate': avg, 'rates': rates, 'history': histories, 'available': earning_access,
            })

        current_month = as_of.replace(day=1)
        Settlement = self.env['nx.commission.settlement']
        settlement_access = Settlement.has_access('read')
        settlements = Settlement.search([
            ('company_id', '=', company.id), ('worker_id', '=', worker.id), ('month', '=', current_month),
            ('state', 'in', ['approved', 'partial', 'paid']),
        ], order='currency_id, id') if settlement_access else Settlement.browse()
        Payment = self.env['nx.commission.worker.payment']
        payments = Payment.search([
            ('company_id', '=', company.id), ('worker_id', '=', worker.id), ('state', '=', 'confirmed'),
        ], order='payment_date desc, id desc', limit=50) if Payment.has_access('read') else Payment.browse()
        return {
            'id': worker.id, 'reference': worker.reference, 'name': worker.name,
            'identity_mapped': True, 'source_kind': False, 'source_id': False,
            'mapping_inactive': mapping_inactive,
            'rate_profiles': self._workshop_rate_profiles(company, cutter=mapping.cutter_id, tailor=mapping.tailor_id),
            'cutter': worker.is_cutter, 'tailor': worker.is_tailor, 'active': worker.active,
            'phone': partner.phone or '', 'address': address,
            'avatar': '/web/image/res.partner/%d/image_128' % partner.id if partner.with_context(bin_size=True).image_128 else False,
            'can_edit': self.env.user.has_group('nx_sales_commission_management.group_owner'),
            'street': partner.street or '', 'city': partner.city or '',
            'active': worker.active and all(profile.active for profile in (mapping.cutter_id, mapping.tailor_id) if profile),
            'cutter_id': mapping.cutter_id.code if mapping.cutter_id else False,
            # The existing Tailor model has no public code/reference field or join-date field.
            'tailor_id': False,
            'join_date': False,
            'period': period, 'start': str(start), 'end': str(end), 'operations': operations,
            'settled': [amount(item.currency_id, item.total_earned) for item in settlements],
            'paid': [amount(item.currency_id, item.total_paid) for item in settlements],
            'remaining': [amount(item.currency_id, item.remaining_payable) for item in settlements],
            'payment_month': str(current_month),
            'payment_history': [{
                'id': item.id, 'date': str(item.payment_date), 'reference': item.reference,
                'settlement': item.settlement_id.reference, 'method': item.method_id.display_name,
                'external_reference': item.external_reference or '',
                'amount': amount(item.currency_id, item.amount),
            } for item in payments],
            'documents': list_profile_documents(self, worker),
        }

    @api.model
    def get_unmapped_workshop_worker_profile(self, company_id, kind, profile_id, period='month', date_from=None, date_to=None):
        """Read an existing legacy Tailoring profile without inventing a worker identity."""
        company = self._workshop_company(company_id)
        if kind not in ('cutter', 'tailor') or not isinstance(profile_id, int):
            raise ValidationError(_('Select an existing Cutter or Tailor profile.'))
        model = 'tailoring.' + kind
        Profile = self.env[model]
        if not Profile.has_access('read'):
            raise AccessError(_('You do not have permission to read this Tailoring profile.'))
        profile = Profile.search([('id', '=', profile_id), ('active', '=', True)], limit=1)
        if not profile:
            raise AccessError(_('This Tailoring profile is unavailable or archived.'))
        link_field = 'cutter_id' if kind == 'cutter' else 'tailor_id'
        link = self.env['nx.tailoring.worker.link'].sudo().with_context(active_test=False).search([
            ('company_id', '=', company.id), (link_field, '=', profile.id),
        ], limit=1)
        if link.worker_id.active:
            raise AccessError(_('This profile now has a central mapping. Reload the worker directory.'))

        start, end = self._workshop_period(period, date_from, date_to)
        today = fields.Date.context_today(self)
        operation = 'cutting' if kind == 'cutter' else 'stitching'
        rules = self.env['nx.commission.rate.rule'].search([
            ('company_id', '=', company.id), ('operation', '=', operation),
            ('workshop_cutter_id' if kind == 'cutter' else 'workshop_tailor_id', '=', profile.id),
            ('state', '=', 'approved'), ('date_start', '<=', today),
            '|', ('date_end', '=', False), ('date_end', '>=', today),
        ]) if self.env['nx.commission.rate.rule'].has_access('read') else self.env['nx.commission.rate.rule'].browse()
        rules = rules.filtered(lambda rule: not rule.effective_date_end or rule.effective_date_end >= today)
        rates = [{'id': rule.id, 'garment': rule.garment_type_id.display_name,
                  'value': self._workshop_amount(rule.currency_id, rule.value)} for rule in rules]
        partner_address = []
        if kind == 'cutter':
            partner_address = [profile.street, profile.street2, profile.city]
        return {
            'id': 'legacy-%s-%s' % (kind, profile.id), 'source_kind': kind, 'source_id': profile.id,
            'rate_profiles': self._workshop_rate_profiles(company, **{kind: profile}),
            'reference': profile.code if kind == 'cutter' else _('Legacy #%s') % profile.id,
            'name': profile.name, 'cutter': kind == 'cutter', 'tailor': kind == 'tailor',
            'active': profile.active, 'phone': profile.phone or '',
            'address': ', '.join(filter(None, partner_address)), 'avatar': False,
            'can_edit': False, 'identity_mapped': False,
            'mapping_inactive': bool(link),
            'can_link': (not link and self.env.user.has_group('nx_sales_commission_management.group_manager')
                         and self.env.user.has_group('nx_sales_commission_management.group_integration_manager')),
            'street': profile.street if kind == 'cutter' else '',
            'city': profile.city if kind == 'cutter' else '',
            'cutter_id': profile.code if kind == 'cutter' else False,
            'tailor_id': False, 'join_date': False, 'period': period,
            'start': str(start), 'end': str(end),
            'operations': [{
                'operation': operation, 'label': _('Cutting') if kind == 'cutter' else _('Stitching'),
                'units': False, 'earnings': [], 'average_rate': [], 'rates': rates,
                'history': [], 'available': False,
            }],
            'settled': [], 'paid': [], 'remaining': [], 'payment_month': str(today.replace(day=1)),
            'payment_history': [], 'documents': [],
        }

    @api.model
    def get_workshop_worker_history_export(self, company_id, worker_id, operation, period='month', date_from=None, date_to=None):
        company = self._workshop_company(company_id)
        if operation not in ('cutting', 'stitching'):
            raise ValidationError(_('Select a valid production operation.'))
        worker = self.env['nx.commission.worker'].search([
            ('id', '=', worker_id), ('company_id', '=', company.id),
            ('is_cutter' if operation == 'cutting' else 'is_tailor', '=', True),
        ], limit=1)
        if not worker:
            raise AccessError(_('Select an accessible worker for this production operation.'))
        if not self.env['nx.commission.earning'].has_access('read'):
            raise AccessError(_('You do not have permission to export worker earnings.'))
        start, end = self._workshop_period(period, date_from, date_to)
        entries = self.env['nx.commission.earning'].search([
            ('company_id', '=', company.id), ('worker_id', '=', worker.id), ('operation', '=', operation),
            ('state', '=', 'posted'), ('earning_date', '>=', start), ('earning_date', '<=', end),
            '|', ('kind', '=', 'work'), ('request_id.state', '=', 'approved'),
        ], order='earning_date desc, id desc')
        return [{
            'id': entry.id, 'date': str(entry.earning_date), 'order': entry.source_order,
            'garment': entry.garment_name or '—', 'quantity': entry.quantity if entry.kind == 'work' else '—',
            'rate': self._workshop_amount(entry.currency_id, entry.unit_rate) if entry.kind == 'work' else [],
            'earnings': self._workshop_amount(entry.currency_id, entry.amount),
        } for entry in entries]

    @api.model
    def upload_workshop_profile_document(self, company_id, worker_id, values):
        company = self._workshop_company(company_id)
        require_owner(self)
        worker = self.env['nx.commission.worker'].search([
            ('id', '=', worker_id), ('company_id', '=', company.id),
            '|', ('is_cutter', '=', True), ('is_tailor', '=', True),
        ], limit=1)
        if not worker:
            raise AccessError(_('Select an accessible workshop worker in this company.'))
        return create_profile_document(self, worker, values)

    def _workshop_rate_profiles(self, company, **profiles):
        if not self.env.user.has_group('nx_sales_commission_management.group_integration_manager'):
            return {}
        if not self.env['nx.commission.rate.rule']._may_manage_garment_rates(company):
            return {}
        return {kind: profile.id for kind, profile in profiles.items()
                if profile and profile.active and profile.has_access('write')}

    @api.model
    def open_workshop_profile_rates(self, company_id, kind, profile_id):
        company = self._workshop_company(company_id)
        if kind not in ('cutter', 'tailor') or not self.env.user.has_group('nx_sales_commission_management.group_integration_manager'):
            raise AccessError(_('Authorized workshop access is required to manage garment rates.'))
        self.env['nx.commission.rate.rule']._require_garment_rate_editor(company)
        profile = self.env['tailoring.' + kind].search([('id', '=', profile_id), ('active', '=', True)], limit=1)
        if not profile:
            raise AccessError(_('Select an accessible active Tailoring profile.'))
        profile.check_access('write')
        return {'type': 'ir.actions.act_window', 'name': _('Manage Garment Rates'),
                'res_model': profile._name, 'res_id': profile.id, 'views': [(False, 'form')],
                'target': 'new', 'context': {'allowed_company_ids': [company.id]}}

    @api.model
    def search_workshop_worker_options(self, company_id, kind, query):
        company = self._workshop_company(company_id)
        require_manager(self)
        if not self.env.user.has_group('nx_sales_commission_management.group_integration_manager'):
            raise AccessError(_('Tailoring integration access is required to manage worker mappings.'))
        if not isinstance(query, str) or len(query.strip()) < 2:
            return []
        if kind == 'contact':
            records = self.env['res.partner'].search([
                ('company_id', 'in', [False, company.id]), '|', ('name', 'ilike', query), ('phone', 'ilike', query),
            ], limit=8)
        elif kind in ('cutter', 'tailor'):
            model = 'tailoring.cutter' if kind == 'cutter' else 'tailoring.tailor'
            records = self.env[model].search(['|', ('name', 'ilike', query), ('phone', 'ilike', query)], limit=8)
        else:
            raise ValidationError(_('Select a valid worker profile type.'))
        return records.read(['display_name', 'name', 'phone'])

    @api.model
    def save_workshop_worker_workspace(self, company_id, values):
        company = self._workshop_company(company_id)
        require_manager(self)
        if not self.env.user.has_group('nx_sales_commission_management.group_integration_manager'):
            raise AccessError(_('Tailoring integration access is required to create worker mappings.'))
        if not isinstance(values, dict) or values.get('role') not in ('cutter', 'tailor', 'both'):
            raise ValidationError(_('Select Cutter, Tailor, or Both.'))
        lock_workshop_company(self, company)
        roles = ['cutter', 'tailor'] if values['role'] == 'both' else [values['role']]
        profiles = {}
        for role in roles:
            profile_id = values.get(role + '_id')
            if not profile_id:
                raise ValidationError(_('Select the existing %s profile before linking its central worker identity.', role.title()))
            profile = self.env['tailoring.' + role].browse(profile_id).exists()
            if not profile:
                raise AccessError(_('Select an accessible existing %s profile.', role.title()))
            profiles[role] = profile
        name = (values.get('name') or '').strip()
        if not name and not values.get('contact_id'):
            raise ValidationError(_('Enter a worker name or select an existing contact.'))
        Partner = self.env['res.partner']
        worker = self.env['nx.commission.worker'].browse()
        if values.get('contact_id'):
            partner = Partner.search([('id', '=', values['contact_id']), ('company_id', 'in', [False, company.id])], limit=1)
            if not partner:
                raise AccessError(_('Select an accessible existing contact.'))
        else:
            phone = (values.get('phone') or '').strip()
            worker_candidates = self.env['nx.commission.worker'].search([('company_id', '=', company.id)]).filtered(
                lambda item: item.name.casefold() == name.casefold() and (item.phone or '').strip() == phone)
            if not phone and worker_candidates:
                raise ValidationError(_('Select the existing contact explicitly when no phone is available.'))
            if len(worker_candidates) > 1:
                raise ValidationError(_('Multiple central workers match. Select the correct existing contact for review.'))
            worker = worker_candidates[:1]
            partner = worker.partner_id if worker else Partner.browse()
            if not partner:
                contacts = Partner.with_context(active_test=False).search([
                    ('company_id', 'in', [False, company.id]), ('name', '=ilike', name),
                ]).filtered(lambda item: (item.phone or '').strip() == phone)
                if not phone and contacts:
                    raise ValidationError(_('Select the existing contact explicitly when no phone is available.'))
                if len(contacts) > 1:
                    raise ValidationError(_('Multiple contacts match. Select the correct existing contact for review.'))
                partner = contacts[:1]
            if not partner:
                conflicts = Partner.with_context(active_test=False).search([
                    ('company_id', 'in', [False, company.id]), '|', ('name', '=ilike', name), ('phone', '=', phone),
                ]) if phone else Partner.with_context(active_test=False).search([
                    ('company_id', 'in', [False, company.id]), ('name', '=ilike', name),
                ])
                if conflicts:
                    raise ValidationError(_('A similar contact already exists. Search and select it to avoid a duplicate identity.'))
                partner = Partner.create({'name': name, 'phone': values.get('phone') or False,
                                          'street': values.get('street') or False, 'company_id': company.id})
        for role, profile in profiles.items():
            if (profile.name.casefold(), (profile.phone or '').strip()) != (partner.name.casefold(), (partner.phone or '').strip()):
                raise ValidationError(_('The selected %s profile must match the contact name and phone.', role.title()))
        worker = self.env['nx.commission.worker'].search([
            ('company_id', '=', company.id), ('partner_id', '=', partner.id),
        ], limit=1) or worker
        if worker:
            flags = {field: True for field, enabled in (('is_cutter', 'cutter' in roles), ('is_tailor', 'tailor' in roles)) if enabled}
            if flags:
                worker.write(flags)
        else:
            flags = {'is_cutter': 'cutter' in roles, 'is_tailor': 'tailor' in roles}
            worker = self.env['nx.commission.worker'].create(dict(flags, partner_id=partner.id, company_id=company.id))
        Link = self.env['nx.tailoring.worker.link'].with_context(active_test=False)
        link = Link.search([('company_id', '=', company.id), ('worker_id', '=', worker.id)], limit=1)
        if link and not link.active:
            raise ValidationError(_('An archived worker mapping exists. Have an authorized manager review it before reuse.'))
        link_values = {role + '_id': profile.id for role, profile in profiles.items()}
        if link:
            if any(link[field] and link[field].id != profile_id for field, profile_id in link_values.items()):
                raise ValidationError(_('This central worker already has a different workshop mapping. Review it before adding another profile.'))
            link.write(link_values)
        else:
            Link.create(dict(link_values, worker_id=worker.id, company_id=company.id))
        return worker.id

    @api.model
    def update_workshop_worker_workspace(self, company_id, worker_id, values):
        company = self._workshop_company(company_id)
        require_owner(self)
        if not isinstance(values, dict) or set(values) - {'name', 'phone', 'street', 'city'}:
            raise ValidationError(_('Only supported personal information can be changed here.'))
        worker = self.env['nx.commission.worker'].search([
            ('id', '=', worker_id), ('company_id', '=', company.id), '|', ('is_cutter', '=', True), ('is_tailor', '=', True),
        ], limit=1)
        if not worker:
            raise AccessError(_('Select an accessible worker in this company.'))
        partner_values = {key: values[key] for key in ('name', 'phone', 'street', 'city') if key in values}
        if not partner_values.get('name', worker.name).strip():
            raise ValidationError(_('Worker name is required.'))
        worker.partner_id.write(partner_values)
        if self.env.user.has_group('nx_sales_commission_management.group_integration_manager'):
            link = self.env['nx.tailoring.worker.link'].search([
                ('company_id', '=', company.id), ('worker_id', '=', worker.id), ('active', '=', True),
            ], limit=1)
            for profile in (link.cutter_id, link.tailor_id):
                if not profile:
                    continue
                profile_values = {key: values[key] for key in ('name', 'phone') if key in values}
                profile.write(profile_values)
        return True
