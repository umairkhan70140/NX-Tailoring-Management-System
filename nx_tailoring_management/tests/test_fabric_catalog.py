from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user


@tagged('post_install', '-at_install', 'fabric_catalog')
class TestFabricCatalog(TransactionCase):
    def test_starters_and_aliases(self):
        brands = self.env['tailoring.fabric.brand']
        # Seeded catalogs have no XML IDs; preserve client-added entries too.
        from ..models.fabric_catalog_data import BRANDS_MALE, BRANDS_FEMALE, BRANDS_GENERAL, BRAND_ALIASES, starter_records
        for values in starter_records(BRANDS_MALE, BRANDS_FEMALE, BRANDS_GENERAL, BRAND_ALIASES):
            self.assertTrue(brands._equivalent(values), values)
        self.assertGreaterEqual(brands.search_count([]), 41)
        self.assertEqual(brands.name_search('Ideas')[0][1], 'Gul Ahmed')
        original = brands.name_create('  gul   ahmed  ')[0]
        self.assertEqual(original, brands.name_create('Ideas')[0])
        types = self.env['tailoring.fabric.type']
        wash = types.name_search('Wash')
        self.assertGreaterEqual(len(wash), 4)
        self.assertEqual(types.name_create('Wash and Wear')[0], types.name_create('Wash & Wear')[0])

    def test_explicit_creation_permissions_and_reuse(self):
        manager = new_test_user(self.env, login='fabric_catalog_manager', groups='base.group_user,nx_tailoring_management.group_tailoring_manager')
        staff = new_test_user(self.env, login='fabric_catalog_staff', groups='base.group_user,nx_tailoring_management.group_tailoring_user')
        for model, name in [('tailoring.fabric.brand', 'ABC Fabrics'), ('tailoring.fabric.type', 'Imported Korean Blend')]:
            catalog = self.env[model].with_user(manager)
            before = catalog.search_count([])
            self.assertFalse(catalog.name_search(name))
            self.assertEqual(catalog.search_count([]), before)
            first = catalog.name_create(name)[0]
            self.assertEqual(first, catalog.name_create(name.upper())[0])
            self.assertEqual(catalog.search_count([]), before + 1)
            self.assertIn(first, [r[0] for r in catalog.name_search(name[:3])])
            with self.assertRaises(AccessError):
                self.env[model].with_user(staff).browse(first).write({'name': 'Unauthorized rename'})

    def test_alias_conflicts_and_archives(self):
        catalog = self.env['tailoring.fabric.brand']
        record = catalog.create({'name': 'Catalog test brand', 'aliases': 'Catalog alias'})
        self.assertEqual(catalog.name_create('CATALOG ALIAS')[0], record.id)
        other = catalog.create({'name': 'Separate brand'})
        with self.assertRaises(ValidationError):
            other.write({'aliases': 'Catalog alias'})
        record.active = False
        self.assertFalse(catalog.name_search('Catalog alias'))
        with self.assertRaises(ValidationError):
            catalog.name_create('Catalog alias')

    def test_initialization_preserves_user_data(self):
        for model in ['tailoring.fabric.brand', 'tailoring.fabric.type']:
            catalog = self.env[model]
            record = catalog.create({'name': 'User preserved catalog entry', 'gender_suitability': 'female', 'active': False})
            before = catalog.with_context(active_test=False).search_count([])
            catalog._seed_fabric_catalog()
            catalog._seed_pakistani_catalog()
            self.assertEqual(before, catalog.with_context(active_test=False).search_count([]))
            self.assertEqual(record.gender_suitability, 'female')
            self.assertFalse(record.active)

    def test_brand_selection_keeps_independent_type_and_product(self):
        piece = self.env['tailoring.order.line.fabric'].new({
            'fabric_type_id': self.env['tailoring.fabric.type'].search([], limit=1).id,
            'brand_id': self.env['tailoring.fabric.brand'].search([], limit=1).id,
            'product_id': self.env['product.product'].search([], limit=1).id,
        })
        original_type, original_product = piece.fabric_type_id, piece.product_id
        piece._onchange_brand_id()
        self.assertEqual(piece.fabric_name, piece.brand_id.name)
        self.assertEqual(piece.fabric_type_id, original_type)
        self.assertEqual(piece.product_id, original_product)

    def test_gender_suitability_labels_and_values(self):
        types = self.env['tailoring.fabric.type']
        selection = dict(types._fields['gender_suitability'].selection)
        self.assertEqual(selection.get('male'), 'Gents')
        self.assertEqual(selection.get('female'), 'Ladies')
        self.assertEqual(selection.get('both'), 'Both')

        gents_rec = types.create({'name': 'Test Gents Fabric', 'gender_suitability': 'male'})
        self.assertEqual(gents_rec.gender_suitability, 'male')
        ladies_rec = types.create({'name': 'Test Ladies Fabric', 'gender_suitability': 'female'})
        self.assertEqual(ladies_rec.gender_suitability, 'female')
        both_rec = types.create({'name': 'Test Both Fabric', 'gender_suitability': 'both'})
        self.assertEqual(both_rec.gender_suitability, 'both')

