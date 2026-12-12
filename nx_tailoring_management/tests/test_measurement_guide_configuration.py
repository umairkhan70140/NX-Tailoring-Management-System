# -*- coding: utf-8 -*-
"""Unit tests for Configurable Measurement Guide Images in Odoo 19 Tailoring Management."""

import ast
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

try:
    from odoo.tests.common import TransactionCase, tagged
except ImportError:
    TransactionCase = unittest.TestCase
    tagged = lambda *args: lambda cls: cls

ROOT = Path(__file__).resolve().parents[1]


@tagged('post_install', '-at_install', 'measurement_guide')
class TestMeasurementGuideConfiguration(TransactionCase):
    """Test model declarations, view structures, and default mappings."""

    def test_garment_type_fields_exist(self):
        garment_py = (ROOT / 'models/garment_type.py').read_text()
        tree = ast.parse(garment_py)
        fields_found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        fields_found.add(target.id)

        self.assertIn('measurement_guide_image', fields_found)
        self.assertIn('measurement_guide_image_filename', fields_found)
        self.assertIn('has_configured_guide_image', fields_found)
        self.assertIn('guide_image_filename', fields_found)

    def test_order_line_fields_exist(self):
        line_py = (ROOT / 'models/measurement_value.py').read_text()
        tree = ast.parse(line_py)
        fields_found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        fields_found.add(target.id)

        self.assertIn('has_configured_guide_image', fields_found)
        self.assertIn('garment_guide_image', fields_found)
        self.assertIn('garment_write_date', fields_found)

    def test_static_guide_images_all_exist(self):
        expected_images = [
            'shalwar_kameez_measurement_guide.png',
            'ladies_shalwar_kameez_measurement_guide.png',
            'coat_measurement_guide.png',
            'waistcoat_measurement_guide.png',
            'pant_measurement_guide.png',
            'shirt_measurement_guide.png',
            'ladies_trouser_guide.png',
            'ladies_plain_shirt_measurement_guide.png',
            'ladies_ghagra_guide.png',
        ]
        img_dir = ROOT / 'static/src/img'
        for img in expected_images:
            path = img_dir / img
            self.assertTrue(path.exists(), f"Image {img} must exist in static/src/img/")
            self.assertGreater(path.stat().st_size, 0, f"Image {img} must not be empty")

    def test_garment_type_views_configuration_page(self):
        view_path = ROOT / 'views/garment_type_views.xml'
        tree = ET.parse(view_path)
        root = tree.getroot()

        # Check page exists
        page = root.find(".//page[@name='page_measurement_guide_configuration']")
        self.assertIsNotNone(page, "Notebook page 'page_measurement_guide_configuration' must exist")
        self.assertEqual(page.get('string'), 'Measurement Guide Configuration')

        # Check fields displayed
        page_fields = {f.get('name') for f in page.iter('field')}
        self.assertIn('name', page_fields)
        self.assertIn('gender', page_fields)
        self.assertIn('guide_image_filename', page_fields)
        self.assertIn('has_configured_guide_image', page_fields)
        self.assertIn('measurement_guide_image', page_fields)

        # Check image widget
        img_field = page.find(".//field[@name='measurement_guide_image']")
        self.assertIsNotNone(img_field)
        self.assertEqual(img_field.get('widget'), 'image')

    def test_tailoring_order_views_contain_related_guide_fields(self):
        view_path = ROOT / 'views/tailoring_order_views.xml'
        tree = ET.parse(view_path)
        root = tree.getroot()

        fields = {f.get('name') for f in root.iter('field')}
        self.assertIn('has_configured_guide_image', fields)
        self.assertIn('garment_guide_image', fields)
        self.assertIn('garment_write_date', fields)

    def test_database_garment_guide_defaults(self):
        """Verify that in the database, garment types have configured guide image False by default and correct filename."""
        if hasattr(self, 'env') and 'tailoring.garment.type' in self.env:
            garments = self.env['tailoring.garment.type'].search([])
            self.assertGreaterEqual(len(garments), 9, "Should have at least 9 standard garment types")
            waistcoat = garments.filtered(lambda g: g.name == 'Waistcoat')
            self.assertTrue(waistcoat, "Waistcoat garment type must exist")
            self.assertFalse(waistcoat.has_configured_guide_image)
            self.assertEqual(waistcoat.guide_image_filename, 'waistcoat_measurement_guide.png')


if __name__ == '__main__':
    unittest.main()
