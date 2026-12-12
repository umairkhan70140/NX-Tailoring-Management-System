from .phone_fixture import fixture_phone
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user
from odoo.tools.convert import convert_file


@tagged('post_install', '-at_install', 'garment_configuration')
class TestGarmentConfiguration(TransactionCase):
    def _suspected_duplicate(self, alias, canonical):
        return self.env['tailoring.garment.type'].create({
            'name': alias, 'gender': canonical.gender, 'product_id': canonical.product_id.id,
            'measurement_type_ids': [Command.set(canonical.measurement_type_ids.ids)],
            'measurement_template_ids': [Command.set(canonical.measurement_template_ids.ids)],
            'style_option_ids': [Command.set(canonical.style_option_ids.ids)],
            'description': canonical.description,
        })

    def test_duplicate_archiving_preserves_historical_references(self):
        canonical = self.env.ref('nx_tailoring_management.garment_ghagra')
        duplicate = self._suspected_duplicate('  GAGGRA  ', canonical)
        order = self.env['tailoring.order'].create({
            'customer_name': 'Duplicate Safety Test', 'customer_phone': fixture_phone('Duplicate Safety Test'), 'gender': 'ladies',
            'garment_type_id': duplicate.id, 'delivery_date': fields.Date.today(),
        })
        line = self.env['tailoring.order.line'].create({
            'order_id': order.id, 'garment_type_id': duplicate.id, 'price_unit': 100,
        })
        measurements = line.measurement_line_ids
        if measurements:
            measurements[0].value = 32.5
        before = measurements.read(['value', 'unit', 'write_date'])
        self.assertFalse(duplicate._duplicate_assessment()['blocked'])
        duplicate.action_archive_confirmed_duplicate()
        self.assertFalse(duplicate.active)
        self.assertTrue(canonical.active)
        self.assertEqual(order.garment_type_id, duplicate)
        self.assertEqual(line.garment_type_id, duplicate)
        self.assertEqual(measurements.read(['value', 'unit', 'write_date']), before)
        self.assertEqual(duplicate.product_id, canonical.product_id)

    def test_selected_cleanup_archives_safe_records_and_reports_conflicts(self):
        canonical = self.env.ref('nx_tailoring_management.garment_ghagra')
        safe = self._suspected_duplicate('Gaggra', canonical)
        conflict = self._suspected_duplicate('Gaggra', canonical)
        conflict.description = 'Different garment construction'
        unrelated = self.env['tailoring.garment.type'].create({'name': 'Pant coat', 'gender': 'gents'})
        result = (safe | conflict | unrelated).action_archive_selected_safe_duplicates()
        self.assertFalse(safe.active)
        self.assertTrue(conflict.active)
        self.assertTrue(unrelated.active)
        self.assertIn('Archived 1', result['params']['message'])
        self.assertIn('Skipped 2', result['params']['message'])
        self.assertIn(str(conflict.id), result['params']['message'])

    def test_selected_cleanup_is_idempotent_and_rechecks_latest_configuration(self):
        canonical = self.env.ref('nx_tailoring_management.garment_ghagra')
        safe = self._suspected_duplicate('Gaggra', canonical)
        self.assertFalse(safe._duplicate_assessment()['blocked'])
        safe.description = 'Changed since the review was opened'
        blocked = safe.action_archive_selected_safe_duplicates()
        self.assertTrue(safe.active)
        self.assertIn('Archived 0', blocked['params']['message'])
        safe.description = canonical.description
        safe.action_archive_selected_safe_duplicates()
        before = safe.read(['active', 'write_date', 'product_id'])
        repeated = safe.action_archive_selected_safe_duplicates()
        self.assertIn('already archived', repeated['params']['message'])
        self.assertEqual(safe.read(['active', 'write_date', 'product_id']), before)

    def test_selected_cleanup_requires_administrator(self):
        user = new_test_user(self.env(context={**self.env.context, 'no_reset_password': True}),
                             login='nx_batch_duplicate_staff', groups='base.group_user,nx_tailoring_management.group_tailoring_user')
        garment = self.env.ref('nx_tailoring_management.garment_ghagra')
        with self.assertRaises(AccessError):
            garment.with_user(user).action_archive_selected_safe_duplicates()
        self.assertTrue(garment.active)

    def test_separate_equivalent_service_products_are_preserved(self):
        canonical = self.env.ref('nx_tailoring_management.garment_ghagra')
        duplicate = self._suspected_duplicate('Gaggra', canonical)
        separate = canonical.product_id.copy({'name': 'Gaggra Stitching'})
        for company in self.env.companies:
            for field in ('property_account_income_id', 'property_account_expense_id'):
                separate.with_company(company)[field] = canonical.product_id.with_company(company)[field]
        duplicate.product_id = separate
        before = separate.read(['name', 'list_price', 'taxes_id', 'active', 'write_date'])
        self.assertFalse(duplicate._duplicate_assessment()['blocked'])
        duplicate.action_archive_selected_safe_duplicates()
        self.assertFalse(duplicate.active)
        self.assertEqual(duplicate.product_id, separate)
        self.assertNotEqual(canonical.product_id, separate)
        self.assertEqual(separate.read(['name', 'list_price', 'taxes_id', 'active', 'write_date']), before)

    def test_different_product_prices_remain_blocked(self):
        canonical = self.env.ref('nx_tailoring_management.garment_ghagra')
        duplicate = self._suspected_duplicate('Gaggra', canonical)
        separate = canonical.product_id.copy({'name': 'Special Gaggra Stitching', 'list_price': canonical.product_id.list_price + 100})
        duplicate.product_id = separate
        self.assertTrue(duplicate._duplicate_assessment()['blocked'])
        duplicate.action_archive_selected_safe_duplicates()
        self.assertTrue(duplicate.active)

    def test_different_configuration_and_both_gender_are_not_merged(self):
        canonical = self.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents')
        duplicate = self._suspected_duplicate('Shalwar Kameez', canonical)
        duplicate.gender = 'both'
        self.assertTrue(duplicate._duplicate_assessment()['blocked'])
        with self.assertRaises(UserError):
            duplicate.action_archive_confirmed_duplicate()
        duplicate.gender = 'gents'
        duplicate.description = 'Different construction'
        self.assertTrue(duplicate._duplicate_assessment()['blocked'])
        self.assertTrue(duplicate.active)

    def test_missing_products_are_reported_without_creating_products(self):
        canonical = self.env.ref('nx_tailoring_management.garment_ghagra')
        duplicate = self._suspected_duplicate('Gaggra', canonical)
        duplicate.product_id = False
        before = self.env['product.product'].search_count([])
        report = duplicate._duplicate_assessment()
        self.assertTrue(report['blocked'])
        self.assertIn('Missing service product', report['report'])
        self.assertEqual(self.env['product.product'].search_count([]), before)
        self.assertFalse(duplicate.product_id)

    def test_archived_duplicate_stays_archived_across_default_reloads(self):
        canonical = self.env.ref('nx_tailoring_management.garment_ghagra')
        duplicate = self._suspected_duplicate('Gaggra', canonical)
        duplicate.action_archive_confirmed_duplicate()
        before = self.env['tailoring.garment.type'].with_context(active_test=False).search_count([])
        for unused in range(2):
            self._reload_defaults()
        self.assertFalse(duplicate.active)
        self.assertEqual(self.env.ref('nx_tailoring_management.garment_ghagra'), canonical)
        self.assertEqual(self.env['tailoring.garment.type'].with_context(active_test=False).search_count([]), before)

    def test_duplicate_cleanup_is_restricted_and_ignores_other_garments(self):
        canonical = self.env.ref('nx_tailoring_management.garment_ghagra')
        duplicate = self._suspected_duplicate('Gaggra', canonical)
        user = new_test_user(self.env(context={**self.env.context, 'no_reset_password': True}),
                             login='nx_duplicate_staff', groups='base.group_user,nx_tailoring_management.group_tailoring_user')
        with self.assertRaises(AccessError):
            duplicate.with_user(user).action_archive_confirmed_duplicate()
        self.assertTrue(duplicate.active)
        unrelated = self.env['tailoring.garment.type'].create({'name': 'Client Gaggra Package'})
        self.assertTrue(unrelated._duplicate_assessment()['blocked'])
        self.assertTrue(unrelated.active)

    def test_alias_initialization_normalizes_names_and_reuses_archives(self):
        garment = self.env['tailoring.garment.type'].create({'name': '  NX   MANUAL Alias ', 'gender': 'gents'})
        garment.active = False
        before = garment.read(['name', 'gender', 'active', 'product_id', 'write_date'])
        definitions = [('garment_test_normalized_alias', 'NX Canonical Alias Test', 'gents', ('NX manual alias',))]
        count = self.env['tailoring.garment.type'].with_context(active_test=False).search_count([])
        for unused in range(2):
            self.env['tailoring.garment.type']._ensure_default_garment_types(definitions)
        self.assertEqual(self.env.ref('nx_tailoring_management.garment_test_normalized_alias'), garment)
        self.assertEqual(garment.read(['name', 'gender', 'active', 'product_id', 'write_date']), before)
        self.assertEqual(self.env['tailoring.garment.type'].with_context(active_test=False).search_count([]), count)

    DEFAULTS = {
        'garment_shalwar_kameez_gents': ('Shalwar Kameez (Gents)', 'gents'),
        'garment_shalwar_kameez_ladies': ('Shalwar Kameez (Ladies)', 'ladies'),
        'garment_coat': ('Coat', 'gents'),
        'garment_waistcoat': ('Waistcoat', 'gents'),
        'garment_pant': ('Pant', 'gents'),
        'garment_shirt': ('Shirt', 'gents'),
        'garment_ladies_trouser': ('Ladies Trouser', 'ladies'),
        'garment_plain_ladies_shirt': ('Plain Ladies Shirt', 'ladies'),
        'garment_ghagra': ('Ghagra', 'ladies'),
    }

    def _reload_defaults(self):
        convert_file(
            self.env, 'nx_tailoring_management', 'data/garment_type_data.xml',
            {}, mode='update', noupdate=False,
        )

    def test_defaults_and_repeated_xml_loading(self):
        Garment = self.env['tailoring.garment.type']
        expected_ids = []
        for xml_name, (name, gender) in self.DEFAULTS.items():
            garment = self.env.ref(f'nx_tailoring_management.{xml_name}')
            self.assertEqual((garment.name, garment.gender), (name, gender))
            expected_ids.append(garment.id)
        before = Garment.with_context(active_test=False).search([]).ids
        self._reload_defaults()
        self._reload_defaults()
        self.assertEqual(Garment.with_context(active_test=False).search([]).ids, before)
        self.assertEqual(len(set(expected_ids)), 9)
        self.assertEqual([
            self.env.ref(f'nx_tailoring_management.{name}').id for name in self.DEFAULTS
        ], expected_ids)

    def test_upgrade_preserves_customized_defaults_and_custom_garments(self):
        garment = self.env.ref('nx_tailoring_management.garment_coat')
        measurement = self.env['tailoring.measurement.type'].create({'name': 'Client Coat Size'})
        product = self.env['product.product'].create({
            'name': 'Client Coat Service', 'type': 'service', 'list_price': 987.65,
        })
        garment.write({
            'name': 'Client Coat', 'gender': 'both', 'active': False,
            'description': 'Keep this configuration', 'product_id': product.id,
            'measurement_type_ids': [Command.set(measurement.ids)],
        })
        custom = self.env['tailoring.garment.type'].create({'name': 'Client Custom Garment'})
        fields_to_check = ['name', 'gender', 'active', 'description', 'product_id', 'measurement_type_ids', 'write_date']
        before = (garment | custom).read(fields_to_check)
        self._reload_defaults()
        self.assertEqual((garment | custom).read(fields_to_check), before)
        self.assertEqual(product.list_price, 987.65)

    def test_adopts_exact_department_alias_without_writing_legacy_data(self):
        Garment = self.env['tailoring.garment.type']
        measurement = self.env['tailoring.measurement.type'].create({'name': 'Legacy Size'})
        legacy = Garment.create({
            'name': '  Legacy   Trouser ', 'gender': 'ladies', 'active': False,
            'measurement_type_ids': [Command.set(measurement.ids)],
        })
        before = legacy.read(['name', 'gender', 'active', 'measurement_type_ids', 'write_date'])
        definitions = [('garment_test_legacy', 'Legacy Ladies Trouser', 'ladies', ('Legacy Trouser',))]
        for unused in range(2):
            result = Garment._ensure_default_garment_types(definitions)
            self.assertEqual(result, legacy)
        self.assertEqual(legacy.read(['name', 'gender', 'active', 'measurement_type_ids', 'write_date']), before)

    def test_unique_both_legacy_record_is_reused_without_changes(self):
        Garment = self.env['tailoring.garment.type']
        legacy = Garment.create({'name': 'Legacy Shared Pant', 'gender': 'both'})
        before = legacy.read(['name', 'gender', 'product_id', 'measurement_type_ids', 'write_date'])
        definitions = [
            ('garment_test_shared_pant', 'Legacy Shared Pant', 'gents', ()),
            ('garment_test_ladies_pant', 'Legacy Ladies Pant', 'ladies', ('Legacy Shared Pant',)),
        ]
        for unused in range(2):
            result = Garment._ensure_default_garment_types(definitions)
            self.assertEqual(result[0], legacy)
            self.assertNotEqual(result[1], legacy)
            self.assertEqual(result[1].gender, 'ladies')
        self.assertEqual(legacy.read(['name', 'gender', 'product_id', 'measurement_type_ids', 'write_date']), before)

    def test_ambiguous_legacy_records_require_review(self):
        Garment = self.env['tailoring.garment.type']
        Garment.create([
            {'name': 'Duplicate Legacy', 'gender': 'gents'},
            {'name': 'Duplicate Legacy', 'gender': 'gents'},
        ])
        with self.assertRaisesRegex(UserError, 'are ambiguous'), self.cr.savepoint():
            Garment._ensure_default_garment_types([
                ('garment_test_duplicate', 'Duplicate Legacy', 'gents', ()),
            ])

    def test_xml_upgrade_adopts_legacy_both_pant(self):
        pant = self.env.ref('nx_tailoring_management.garment_pant')
        pant.gender = 'both'
        # Simulate the deployed database: manually created Pant, no module XML ID.
        self.env['ir.model.data'].search([
            ('module', '=', 'nx_tailoring_management'), ('name', '=', 'garment_pant'),
        ]).unlink()
        checked = ['name', 'gender', 'product_id', 'measurement_type_ids', 'write_date']
        before = pant.read(checked)
        count = self.env['tailoring.garment.type'].with_context(active_test=False).search_count([])
        self._reload_defaults()
        self._reload_defaults()
        self.assertEqual(self.env.ref('nx_tailoring_management.garment_pant'), pant)
        self.assertEqual(pant.read(checked), before)
        self.assertEqual(self.env['tailoring.garment.type'].with_context(active_test=False).search_count([]), count)

    def test_all_default_measurement_templates(self):
        for xml_name in self.DEFAULTS:
            garment = self.env.ref(f'nx_tailoring_management.{xml_name}')
            garment.action_load_default_measurements()
            self.assertTrue(garment.measurement_type_ids, garment.name)
        waistcoat = self.env.ref('nx_tailoring_management.garment_waistcoat')
        self.assertIn('Waistcoat Length', waistcoat.measurement_type_ids.mapped('name'))
        self.assertNotIn('Coat Length', waistcoat.measurement_type_ids.mapped('name'))
        ghagra = self.env.ref('nx_tailoring_management.garment_ghagra')
        # Fresh databases use the requested bilingual Flare definition; upgraded
        # databases may retain the legacy Ghera parameter under that entry.
        self.assertIn('Bottom Width / Flare', ghagra._active_measurement_entries().mapped('english_label'))
        self.assertNotIn('Joint Circumference', ghagra.measurement_type_ids.mapped('name'))
        trouser = self.env.ref('nx_tailoring_management.garment_ladies_trouser')
        self.assertIn('Inseam', trouser.measurement_type_ids.mapped('name'))

    def test_unknown_names_do_not_receive_substring_template(self):
        garment = self.env['tailoring.garment.type'].create({'name': 'Custom Coat Dress'})
        with self.assertRaisesRegex(UserError, 'No predefined measurement template'):
            garment.action_load_default_measurements()
        measurement = self.env['tailoring.measurement.type'].create({'name': 'Custom Dress Size'})
        garment.measurement_type_ids = [Command.set(measurement.ids)]
        self.assertEqual(garment.measurement_type_ids, measurement)

    def test_manual_creation_order_lines_and_existing_data(self):
        Garment = self.env['tailoring.garment.type']
        custom = Garment.create({'name': 'Custom Ladies Garment', 'gender': 'ladies'})
        measurement = self.env['tailoring.measurement.type'].create({'name': 'Custom Length'})
        custom.measurement_type_ids = [Command.set(measurement.ids)]
        both = Garment.create({'name': 'Unisex Custom Garment', 'gender': 'both'})
        order = self.env['tailoring.order'].create({
            'customer_name': 'Garment Configuration Test', 'customer_phone': fixture_phone('Garment Configuration Test'), 'gender': 'ladies',
            'garment_type_id': custom.id, 'delivery_date': fields.Date.today(),
        })
        # Direct line entry tests garments without exercising unrelated invoicing.
        line = self.env['tailoring.order.line'].create({
            'order_id': order.id, 'garment_type_id': custom.id,
            'quantity': 2, 'price_unit': 125.0,
        })
        self.assertEqual(line.order_gender, 'ladies')
        self.assertEqual(line.price_subtotal, 250.0)
        self.assertEqual(line.measurement_line_ids.measurement_type_id, measurement)
        selectable = Garment.search([('gender', 'in', [order.gender, 'both'])])
        self.assertIn(custom, selectable)
        self.assertIn(both, selectable)
        self.assertIn(self.env.ref('nx_tailoring_management.garment_ladies_trouser'), selectable)
        self.assertNotIn(self.env.ref('nx_tailoring_management.garment_coat'), selectable)
        before = line.read(['garment_type_id', 'quantity', 'price_unit', 'measurement_line_ids', 'write_date'])
        self._reload_defaults()
        self.assertEqual(line.read(['garment_type_id', 'quantity', 'price_unit', 'measurement_line_ids', 'write_date']), before)

    def test_existing_internal_access_and_configuration_menu(self):
        user = new_test_user(
            self.env(context={**self.env.context, 'no_reset_password': True}),
            login='nx_garment_configuration_user', groups='base.group_user,nx_tailoring_management.group_tailoring_manager',
        )
        Garment = self.env['tailoring.garment.type'].with_user(user)
        garment = Garment.create({'name': 'Authorized Custom Garment', 'gender': 'both'})
        garment.write({'name': 'Edited Custom Garment'})
        self.assertEqual(garment.name, 'Edited Custom Garment')
        with self.assertRaises(AccessError):
            self.env['tailoring.garment.type'].with_user(self.env.ref('base.public_user')).create({'name': 'Unauthorized'})
        menu = self.env.ref('nx_tailoring_management.menu_garment_types')
        self.assertEqual(menu.parent_id, self.env.ref('nx_tailoring_management.menu_tailoring_config'))
        self.assertEqual(menu.action, self.env.ref('nx_tailoring_management.action_garment_type'))
        self.assertEqual(menu.action.res_model, 'tailoring.garment.type')

    def test_automatic_service_creation_and_batch_reuse(self):
        Garment = self.env['tailoring.garment.type']
        garments = Garment.create([
            {'name': 'Automation Bespoke Jacket', 'gender': 'gents'},
            {'name': 'Automation Bespoke Jacket', 'gender': 'gents'},
        ])
        product = garments.product_id
        self.assertEqual(len(product), 1)
        self.assertEqual(product.name, 'Automation Bespoke Jacket Stitching')
        self.assertEqual(product.type, 'service')
        repeated = Garment.create({'name': 'Automation Bespoke Jacket'})
        self.assertEqual(repeated.product_id, product)
        self.assertEqual(self.env['product.product'].search_count([
            ('name', '=', product.name), ('type', '=', 'service'),
        ]), 1)

    def test_reused_service_configuration_and_rename_are_preserved(self):
        tax_group = self.env['account.tax.group'].create({'name': 'Automation Tax Group'})
        tax = self.env['account.tax'].create({
            'name': 'Automation Tax', 'amount': 7.5, 'type_tax_use': 'sale',
            'tax_group_id': tax_group.id,
        })
        income = self.env['account.account'].create({
            'name': 'Automation Revenue', 'code': 'NXAUTO700', 'account_type': 'income',
        })
        product = self.env['product.product'].create({
            'name': 'Automation Existing Stitching', 'type': 'service',
            'list_price': 4321.0, 'taxes_id': [Command.set(tax.ids)],
            'property_account_income_id': income.id,
        })
        checked_fields = ['name', 'type', 'list_price', 'taxes_id', 'property_account_income_id', 'write_date']
        before = product.read(checked_fields)
        garment = self.env['tailoring.garment.type'].create({'name': 'Automation Existing'})
        self.assertEqual(garment.product_id, product)
        garment.write({'name': 'Renamed Automation Garment'})
        self.assertEqual(garment._get_or_create_service_product(), product)
        self.assertEqual(product.read(checked_fields), before)

    def test_explicit_product_and_archived_legacy_service_reuse(self):
        Product = self.env['product.product']
        supplied = Product.create({'name': 'Client Chosen Service', 'type': 'service', 'list_price': 765.0})
        garment = self.env['tailoring.garment.type'].create({
            'name': 'Automation Explicit', 'product_id': supplied.id,
        })
        self.assertEqual(garment.product_id, supplied)
        legacy = Product.create({'name': 'Automation Legacy', 'type': 'service', 'active': False})
        garment = self.env['tailoring.garment.type'].create({'name': 'Automation Legacy'})
        self.assertEqual(garment.product_id, legacy)
        self.assertFalse(legacy.active)

    def test_unrelated_products_and_literal_names(self):
        Product = self.env['product.product']
        unrelated = Product.create({'name': 'Automation Any Stitching', 'type': 'service'})
        garment = self.env['tailoring.garment.type'].create({'name': 'Automation %'})
        self.assertNotEqual(garment.product_id, unrelated)
        self.assertEqual(garment.product_id.name, 'Automation % Stitching')
        goods = Product.create({'name': 'Automation Goods Stitching', 'type': 'consu', 'list_price': 123.0})
        garment = self.env['tailoring.garment.type'].create({'name': 'Automation Goods'})
        self.assertNotEqual(garment.product_id, goods)
        self.assertEqual((goods.type, goods.list_price), ('consu', 123.0))
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.env['tailoring.garment.type'].create({'name': 'Invalid Service', 'product_id': goods.id})

    def test_automatic_templates_for_all_nine_names(self):
        for name, gender in self.DEFAULTS.values():
            garment = self.env['tailoring.garment.type'].create({'name': name, 'gender': gender})
            self.assertTrue(garment.measurement_type_ids, name)
            self.assertEqual(
                set(garment.measurement_type_ids.mapped('name')),
                set(garment._get_default_measurement_names()),
            )
        ladies = self.env['tailoring.garment.type'].create({'name': 'Plain Ladies Shirt', 'gender': 'ladies'})
        self.assertIn('Front Neck Depth', ladies.measurement_type_ids.mapped('name'))
        self.assertNotIn('Collar', ladies.measurement_type_ids.mapped('name'))

    def test_manual_measurements_are_never_overwritten(self):
        size = self.env['tailoring.measurement.type'].create({'name': 'Client Specific Size'})
        garment = self.env['tailoring.garment.type'].create({
            'name': 'Coat', 'measurement_type_ids': [Command.set(size.ids)],
        })
        garment.action_load_default_measurements()
        self.assertEqual(garment.measurement_type_ids, size)
        custom = self.env['tailoring.garment.type'].create({'name': 'Automation Unknown Garment'})
        self.assertFalse(custom.measurement_type_ids)
        custom.write({'measurement_type_ids': [Command.set(size.ids)]})
        custom.write({'name': 'Shirt'})
        self.assertEqual(custom.measurement_type_ids, size)

    def test_failed_creation_rolls_back_garment_and_service(self):
        Garment = self.env['tailoring.garment.type']
        with self.assertRaisesRegex(UserError, 'Simulated measurement failure'), self.cr.savepoint():
            with patch.object(type(Garment), '_load_default_measurements', side_effect=UserError('Simulated measurement failure')):
                Garment.create({'name': 'Automation Rollback'})
        self.assertFalse(Garment.search([('name', '=', 'Automation Rollback')]))
        self.assertFalse(self.env['product.product'].search([('name', '=', 'Automation Rollback Stitching')]))

    def test_internal_user_automation_does_not_grant_product_write_access(self):
        user = new_test_user(
            self.env(context={**self.env.context, 'no_reset_password': True}),
            login='nx_garment_automation_user', groups='base.group_user,nx_tailoring_management.group_tailoring_manager',
        )
        self.assertFalse(self.env['product.product'].with_user(user).has_access('create'))
        garment = self.env['tailoring.garment.type'].with_user(user).create({'name': 'Waistcoat', 'gender': 'gents'})
        self.assertTrue(garment.product_id)
        self.assertTrue(garment.measurement_type_ids)
        with self.assertRaises(AccessError), self.cr.savepoint():
            garment.product_id.write({'list_price': 999.0})

    def test_automated_garment_order_invoice_uses_order_price(self):
        # Accounting configuration exists only in this rolled-back test fixture.
        income = self.env['account.account'].create({
            'name': 'NX Automation Sales', 'code': 'NXAUTO701', 'account_type': 'income',
        })
        receivable = self.env['account.account'].create({
            'name': 'NX Automation Receivable', 'code': 'NXAUTO110',
            'account_type': 'asset_receivable', 'reconcile': True,
        })
        journal = self.env['account.journal'].create({
            'name': 'NX Automation Sales', 'code': 'NXAT', 'type': 'sale',
            'default_account_id': income.id,
        })
        garment = self.env['tailoring.garment.type'].create({'name': 'Shalwar Kameez (Gents)', 'gender': 'gents'})
        product = garment.product_id
        product.write({
            'list_price': 9000.0, 'property_account_income_id': income.id,
            'taxes_id': [Command.clear()],
        })
        order = self.env['tailoring.order'].with_context(default_journal_id=journal.id).create({
            'customer_name': 'Automation Invoice Customer', 'customer_phone': fixture_phone('Automation Invoice Customer'), 'gender': 'gents',
            'garment_type_id': garment.id, 'price': 2500.0,
            'delivery_date': fields.Date.today(),
        })
        order.partner_id.property_account_receivable_id = receivable
        order.write({'order_line_ids': [Command.create({
            'garment_type_id': garment.id, 'quantity': 2, 'price_unit': 2500.0,
        })]})
        invoice = order.invoice_id
        self.assertTrue(invoice)
        self.assertEqual(invoice.tailoring_order_id, order)
        self.assertEqual(invoice.invoice_line_ids.product_id, product)
        self.assertEqual(invoice.invoice_line_ids.price_unit, 2500.0)
        self.assertEqual(invoice.invoice_line_ids.quantity, 2.0)
        self.assertEqual(order.amount_total, 5000.0)
        self.assertEqual(invoice.amount_total, 5000.0)
        self.assertTrue(order.order_line_ids.measurement_line_ids)
        invoice.action_post()
        self.assertEqual(invoice.state, 'posted')
        self.assertEqual(product.list_price, 9000.0)
