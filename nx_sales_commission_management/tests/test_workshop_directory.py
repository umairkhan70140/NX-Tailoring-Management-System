from odoo import Command, fields
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestWorkshopDirectory(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.company'].create({'name': 'NX Workshop Directory Test'})
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=[cls.company.id]))
        cls.owner = new_test_user(
            cls.env, login='nx_workshop_directory_owner',
            groups='nx_sales_commission_management.group_owner', company_id=cls.company.id,
            company_ids=[Command.set([cls.company.id])],
        )
        cls.Policy = cls.env['nx.commission.company.policy'].with_user(cls.owner)
        cls.Policy.create({'company_id': cls.company.id})
        cls.Worker = cls.env['nx.commission.worker']
        cls.Link = cls.env['nx.tailoring.worker.link']

    def workspace(self, role='all', period='month', query=''):
        return self.Policy.get_workshop_workers_workspace(self.company.id, role, period, query)

    def test_existing_tailoring_profiles_are_safely_linked_and_visible_in_all_periods(self):
        # Existing unlinked profiles are still visible as legacy records. A
        # later-created, safely matchable profile must also appear without a
        # second worker being manually created.
        baseline = self.workspace()['rows']
        self.assertTrue(any(not row['central'] for row in baseline))
        name, phone = 'Legacy matched craftsman', '03001234567'
        partner = self.env['res.partner'].create({'name': name, 'phone': phone})
        worker = self.Worker.create({'partner_id': partner.id, 'is_cutter': True, 'is_tailor': True})
        cutter = self.env['tailoring.cutter'].create({'name': name, 'phone': phone})
        tailor = self.env['tailoring.tailor'].create({'name': name, 'phone': phone})

        for period in ('today', 'week', 'month', 'year'):
            rows = self.workspace(period=period, query=name)['rows']
            match = next((row for row in rows if row['id'] == worker.id), None)
            self.assertIsNotNone(match, f'zero-earning worker absent for {period}')
            self.assertTrue(match['cutter'] and match['tailor'])
            self.assertEqual(match['completed_orders'], 0)
        link = self.Link.search([('company_id', '=', self.company.id), ('worker_id', '=', worker.id)])
        self.assertEqual(link.cutter_id, cutter)
        self.assertEqual(link.tailor_id, tailor)
        self.assertEqual(len(self.Link.search([('cutter_id', '=', cutter.id), ('tailor_id', '=', tailor.id)])), 1)

        for role in ('cutter', 'tailor'):
            rows = self.workspace(role=role)['rows']
            self.assertEqual(len([row for row in rows if row['id'] == worker.id]), 1)

    def test_name_only_phone_only_and_ambiguous_identities_are_not_linked(self):
        name_profile = self.env['tailoring.cutter'].create({'name': 'Name only match'})
        name_worker = self.Worker.create({'partner_id': self.env['res.partner'].create({'name': 'Name only match'}).id,
                                          'is_cutter': True})
        phone_profile = self.env['tailoring.tailor'].create({'name': 'Phone profile', 'phone': '03007654321'})
        phone_worker = self.Worker.create({'partner_id': self.env['res.partner'].create({
            'name': 'Different name', 'phone': '03007654321'}).id, 'is_tailor': True})
        for _index in range(2):
            self.Worker.create({'partner_id': self.env['res.partner'].create({
                'name': 'Ambiguous identity', 'phone': '03001112222'}).id, 'is_cutter': True})
        ambiguous = self.env['tailoring.cutter'].create({'name': 'Ambiguous identity', 'phone': '03001112222'})

        result = self.workspace(query=name_profile.name)
        legacy_row = next(row for row in result['rows'] if row['profile_id'] == name_profile.id)
        self.assertFalse(legacy_row['central'])
        self.assertEqual(legacy_row['name'], name_profile.name)
        today = str(fields.Date.context_today(self.Policy))
        dashboard = self.Policy.get_owner_dashboard_rows(self.company.id, today, today, 'workers', name_profile.code)
        self.assertEqual([row['profile_id'] for row in dashboard['rows']], [name_profile.id])
        legacy_profile = self.Policy.get_unmapped_workshop_worker_profile(
            self.company.id, 'cutter', name_profile.id, 'month')
        self.assertFalse(legacy_profile['identity_mapped'])
        self.assertEqual(legacy_profile['name'], name_profile.name)
        self.assertFalse(legacy_profile['operations'][0]['available'])
        self.assertFalse(self.Link.search([('company_id', '=', self.company.id), ('cutter_id', '=', name_profile.id)]))
        self.assertFalse(self.Link.search([('company_id', '=', self.company.id), ('worker_id', '=', name_worker.id)]))
        self.assertFalse(self.Link.search([('company_id', '=', self.company.id), ('tailor_id', '=', phone_profile.id)]))
        self.assertFalse(self.Link.search([('company_id', '=', self.company.id), ('worker_id', '=', phone_worker.id)]))
        self.assertFalse(self.Link.search([('company_id', '=', self.company.id), ('cutter_id', '=', ambiguous.id)]))

        # An Owner can explicitly link the selected profile to an existing
        # central identity inside this application without creating a duplicate.
        values = {'role': 'cutter', 'name': name_profile.name, 'phone': '', 'cutter_id': name_profile.id}
        with self.assertRaises(ValidationError):
            self.Policy.save_workshop_worker_workspace(self.company.id, values)
        linked_id = self.Policy.save_workshop_worker_workspace(
            self.company.id, dict(values, contact_id=name_worker.partner_id.id))
        self.assertEqual(linked_id, name_worker.id)
        self.assertEqual(self.Link.search_count([('company_id', '=', self.company.id), ('worker_id', '=', name_worker.id)]), 1)

    def test_profile_mapped_in_another_company_remains_available_in_this_company(self):
        profile = self.env['tailoring.cutter'].create({'name': 'Shared legacy cutter', 'phone': '03002223333'})
        other_company = self.env['res.company'].create({'name': 'NX Other Workshop Company'})
        other_env = self.env(context=dict(
            self.env.context, allowed_company_ids=[self.company.id, other_company.id]))
        partner = other_env['res.partner'].create({
            'name': profile.name, 'phone': profile.phone, 'company_id': other_company.id,
        })
        worker = other_env['nx.commission.worker'].create({
            'partner_id': partner.id, 'company_id': other_company.id, 'is_cutter': True,
        })
        other_env['nx.tailoring.worker.link'].create({
            'company_id': other_company.id, 'worker_id': worker.id, 'cutter_id': profile.id,
        })

        rows = self.workspace(query=profile.name)['rows']
        legacy_row = next(row for row in rows if row['profile_id'] == profile.id)
        self.assertFalse(legacy_row['central'])
        profile_data = self.Policy.get_unmapped_workshop_worker_profile(
            self.company.id, 'cutter', profile.id, 'month')
        self.assertFalse(profile_data['identity_mapped'])

    def test_directory_aggregates_completed_orders_units_and_operation_earnings(self):
        partner = self.env['res.partner'].create({'name': 'Earned dual worker', 'phone': '03009998888'})
        worker = self.Worker.create({'partner_id': partner.id, 'is_cutter': True, 'is_tailor': True})
        self.Link.create({
            'company_id': self.company.id, 'worker_id': worker.id,
            'cutter_id': self.env['tailoring.cutter'].create({'name': 'Earned dual worker', 'phone': '03009998888'}).id,
            'tailor_id': self.env['tailoring.tailor'].create({'name': 'Earned dual worker', 'phone': '03009998888'}).id,
        })
        currency = self.company.currency_id
        now = fields.Datetime.now()
        today = fields.Date.context_today(self)
        for operation, unit_rate in (('cutting', 100.125), ('stitching', 300.0)):
            amount = currency.round(4 * unit_rate)
            self.env['nx.commission.earning']._post_work({
                'worker_id': worker.id, 'company_id': self.company.id, 'currency_id': currency.id,
                'source_module': 'nx_tailoring_commission', 'source_order': 'NX-DIR-ORDER-1',
                'source_order_key': 'directory-order-1', 'source_line_key': 'directory-line-1',
                'source_assignment_key': f'directory-assignment-{operation}',
                'source_reference': f'NX-DIR-ORDER-1 / {operation}', 'garment_name': 'Directory test garment',
                'operation': operation, 'quantity': 4, 'unit_rate': unit_rate, 'amount': amount,
                'work_cycle': 1, 'earning_date': today, 'occurred_at': now,
            })

        row = next(item for item in self.workspace()['rows'] if item['id'] == worker.id)
        self.assertEqual(row['completed_orders'], 1)
        self.assertEqual(row['cutting_orders'], 1)
        self.assertEqual(row['stitching_orders'], 1)
        self.assertEqual(row['cutting_suits'], 4)
        self.assertEqual(row['stitching_suits'], 4)
        self.assertEqual(row['cutting_earnings'][0]['value'], currency.round(4 * 100.125))
        self.assertEqual(row['stitching_earnings'][0]['value'], currency.round(4 * 300.0))
        profile = self.Policy.get_workshop_worker_profile(self.company.id, worker.id, 'month')
        operations = {item['operation']: item for item in profile['operations']}
        self.assertEqual(operations['cutting']['units'], 4)
        self.assertEqual(operations['stitching']['units'], 4)
        self.assertEqual(operations['cutting']['earnings'][0]['value'], currency.round(4 * 100.125))
        self.assertEqual(operations['stitching']['earnings'][0]['value'], currency.round(4 * 300.0))
