"""Native garment selection contracts, executed by Odoo's test runner."""
from .phone_fixture import fixture_phone
from lxml import etree
from types import SimpleNamespace

from odoo import fields
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase, new_test_user
from odoo.tools.safe_eval import safe_eval


@tagged('post_install', '-at_install', 'garment_dropdown')
class TestGarmentDropdown(TransactionCase):
    def selectors(self):
        for xmlid in ('view_tailoring_order_form', 'view_tailoring_order_line_form',
                      'view_customer_measurement_form'):
            view = self.env.ref('nx_tailoring_management.' + xmlid)
            arch = self.env[view.model].get_view(view.id, 'form')['arch']
            for node in etree.fromstring(arch).xpath("//field[@name='garment_type_id'][@domain]"):
                yield node

    def domain(self, node, department):
        return safe_eval(node.get('domain'), {
            'parent': SimpleNamespace(gender=department), 'order_gender': department,
        })

    def context(self, node, department='gents'):
        return safe_eval(node.get('context'), {
            'parent': SimpleNamespace(gender=department), 'order_gender': department,
        })

    def test_all_compiled_selectors_respect_department(self):
        selectors = list(self.selectors())
        self.assertEqual(len(selectors), 4)
        Garment = self.env['tailoring.garment.type']
        for node in selectors:
            for department in ('gents', 'ladies', 'both'):
                domain = self.domain(node, department)
                expected = Garment.search([('active', '=', True)] + (
                    [('gender', 'in', (department, 'both'))] if department != 'both' else []))
                self.assertEqual(Garment.search(domain), expected)

    def test_search_more_uses_the_configuration_list_and_search_views(self):
        for node in self.selectors():
            context = self.context(node, 'gents')
            expected_context = {
                'list_view_ref': 'nx_tailoring_management.view_garment_type_list',
                'search_view_ref': 'nx_tailoring_management.view_garment_type_search',
            }
            if 'nx_order_department' in context:
                expected_context['nx_order_department'] = 'gents'
            options = safe_eval(node.get('options'))
            if options.get('no_quick_create'):
                expected_context['form_view_ref'] = 'nx_tailoring_management.view_garment_type_form'
            self.assertEqual(context, expected_context)
            Garment = self.env['tailoring.garment.type'].with_context(**context)
            view = Garment.get_view(view_type='list')
            self.assertEqual(view['id'], self.env.ref(context['list_view_ref']).id)
            columns = etree.fromstring(view['arch']).xpath('/list/field/@name')
            self.assertEqual(columns[:4], ['measurement_diagram', 'name', 'gender', 'has_configured_guide_image'])
            self.assertEqual(Garment.get_view(view_type='search')['id'],
                             self.env.ref(context['search_view_ref']).id)
            self.assertEqual(bool(options.get('no_create')), not bool(options.get('no_quick_create')))
            self.assertEqual(node.get('widget'), 'tailoring_garment_many2one')

    def test_autocomplete_and_dialog_search_share_active_records_for_staff(self):
        user = new_test_user(self.env, login='nx_unfiltered_garment_staff', groups='base.group_user,nx_tailoring_management.group_tailoring_user')
        Garment = self.env['tailoring.garment.type'].with_user(user)
        for node in self.selectors():
            domain = self.domain(node, 'gents')
            context = self.context(node, 'gents')
            expected = set(Garment.search(domain).ids)
            autocomplete = Garment.with_context(**context).web_name_search(
                name='', domain=domain, operator='ilike', limit=100,
                specification={'display_name': {}},
            )
            dialog = Garment.with_context(**context).web_search_read(
                domain, specification={'name': {}, 'gender': {}, 'active': {}}, limit=100,
            )
            self.assertEqual({row['id'] for row in autocomplete}, expected)
            self.assertEqual({row['id'] for row in dialog['records']}, expected)

    def test_new_archived_and_historical_garments(self):
        Garment = self.env['tailoring.garment.type']
        garment = Garment.create({'name': 'Dropdown Sherwani', 'gender': 'gents'})
        order = self.env['tailoring.order'].create({
            'customer_name': 'Dropdown history', 'customer_phone': fixture_phone('Dropdown history'), 'gender': 'gents',
            'garment_type_id': garment.id, 'delivery_date': fields.Date.today(),
        })
        line = self.env['tailoring.order.line'].create({
            'order_id': order.id, 'garment_type_id': garment.id, 'price_unit': 125,
        })
        order.gender = 'ladies'  # Preserve the already saved historical selection.
        domain = [('active', '=', True)]
        self.assertIn(garment.id, dict(Garment.name_search('Dropdown Sherwani', domain=domain)))
        garment.active = False
        self.assertNotIn(garment.id, dict(Garment.with_context(active_test=False).name_search(
            'Dropdown Sherwani', domain=domain)))
        self.assertEqual(line.garment_type_id, garment)
        self.assertEqual(order.garment_type_id, garment)
        self.assertEqual(line.price_unit, 125)

    def test_unsaved_line_selection_preserves_order_data(self):
        ladies = self.env.ref('nx_tailoring_management.garment_shalwar_kameez_ladies')
        gents = self.env.ref('nx_tailoring_management.garment_coat')
        order = self.env['tailoring.order'].create({
            'customer_name': 'Unsaved dropdown', 'customer_phone': fixture_phone('Unsaved dropdown'), 'gender': 'both',
            'garment_type_id': gents.id, 'delivery_date': fields.Date.today(),
        })
        # Do not save this Form: native selection only changes the draft line.
        form = Form(order)
        with form.order_line_ids.new() as line:
            line.quantity = 2
            line.price_unit = 875
            line.garment_type_id = ladies
            self.assertEqual(line.quantity, 2)
            self.assertEqual(line.price_unit, 875)
        self.assertEqual(form.customer_name, 'Unsaved dropdown')
        self.assertFalse(order.order_line_ids)
        self.assertFalse(order.invoice_id)

    def test_order_dropdown_creation_uses_full_form_and_requires_department(self):
        user = new_test_user(self.env, login='nx_garment_dialog_creator', groups='base.group_user,nx_tailoring_management.group_tailoring_manager')
        Garment = self.env['tailoring.garment.type'].with_user(user)
        self.assertTrue(Garment.has_access('create'))
        for node in self.selectors():
            options = safe_eval(node.get('options'))
            if not options.get('no_quick_create'):
                continue  # The unrelated customer-history selector remains unchanged.
            self.assertFalse(options.get('no_create'))
            self.assertFalse(options.get('no_create_edit'))
            context = self.context(node, 'gents')
            model = Garment.with_context(**context)
            arch = etree.fromstring(model.get_view(view_type='form')['arch'])
            self.assertTrue(arch.xpath("//field[@name='gender']"))
            form = Form(model)
            form.name = 'Order dialog test garment'
            self.assertFalse(form.gender)
            with self.assertRaises(AssertionError):
                form.save()
            form.gender = 'gents'
            created = form.save()
            self.assertEqual(created.gender, 'gents')
            self.assertIn(created, Garment.search(self.domain(node, 'gents')))
            self.assertNotIn(created, Garment.search(self.domain(node, 'ladies')))
            self.assertIn(created, Garment.search(self.domain(node, 'both')))
            self.assertTrue(created.product_id)
            ladies_form = Form(model)
            ladies_form.name = 'Order dialog Ladies garment'
            ladies_form.gender = 'ladies'
            ladies = ladies_form.save()
            self.assertIn(ladies, Garment.search(self.domain(node, 'ladies')))
            self.assertNotIn(ladies, Garment.search(self.domain(node, 'gents')))
