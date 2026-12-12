# -*- coding: utf-8 -*-
"""Unit tests for garment measurement guide image mapping in NX Tailoring Management."""

from pathlib import Path
import unittest

try:
    from odoo.tests.common import TransactionCase, tagged
except ImportError:
    TransactionCase = unittest.TestCase
    tagged = lambda *args: lambda cls: cls

ROOT = Path(__file__).resolve().parents[1]
STATIC_IMG_DIR = ROOT / 'static' / 'src' / 'img'


@tagged('post_install', '-at_install', 'measurement_guide')
class TestGarmentGuideMapping(TransactionCase):
    """Test suite verifying accurate 1-to-1 mapping between garments and measurement guide images."""

    MAPPING_TABLE = {
        'Shalwar Kameez (Gents)': ('gents', 'shalwar_kameez_measurement_guide.png'),
        'Shalwar Kameez (Ladies)': ('ladies', 'ladies_shalwar_kameez_measurement_guide.png'),
        'Coat': ('gents', 'coat_measurement_guide.png'),
        'Waistcoat': ('gents', 'waistcoat_measurement_guide.png'),
        'Pant': ('gents', 'pant_measurement_guide.png'),
        'Shirt': ('gents', 'shirt_measurement_guide.png'),
        'Ladies Trouser': ('ladies', 'ladies_trouser_guide.png'),
        'Plain Ladies Shirt': ('ladies', 'ladies_plain_shirt_measurement_guide.png'),
        'Ghagra': ('ladies', 'ladies_ghagra_guide.png'),
    }

    NON_GARMENT_IMAGES = {
        'jinah_fabrics_logo.png',
        'order_header_measuring_tape.png',
    }

    def _get_model(self):
        if hasattr(self, 'env') and 'tailoring.garment.type' in self.env:
            return self.env['tailoring.garment.type']
        from odoo.addons.nx_tailoring_management.models.garment_type import GarmentType
        from unittest.mock import MagicMock
        mock = MagicMock()
        mock.GARMENT_GUIDE_IMAGE_MAP = GarmentType.GARMENT_GUIDE_IMAGE_MAP
        mock._default_diagram_filename_for_garment = lambda *args, **kwargs: GarmentType._default_diagram_filename_for_garment(mock, *args, **kwargs)
        return mock

    def test_all_guide_image_files_exist_and_non_empty(self):
        """Verify that all 9 measurement guide PNG files physically exist in static/src/img and are non-empty."""
        for garment_name, (gender, filename) in self.MAPPING_TABLE.items():
            img_path = STATIC_IMG_DIR / filename
            self.assertTrue(img_path.is_file(), f"Image file missing for {garment_name}: {filename}")
            size = img_path.stat().st_size
            self.assertGreater(size, 1000, f"Image file too small or empty for {garment_name}: {filename} ({size} bytes)")

    def test_backend_resolver_function_exact_matches(self):
        """Verify that _default_diagram_filename_for_garment maps each standard garment name correctly."""
        model = self._get_model()
        for garment_name, (gender, expected_img) in self.MAPPING_TABLE.items():
            result = model._default_diagram_filename_for_garment(
                name=garment_name, gender=gender
            )
            self.assertEqual(
                result,
                expected_img,
                f"Garment '{garment_name}' ({gender}) mapped to '{result}', expected '{expected_img}'"
            )

    def test_xml_id_resolver_matches_data_file(self):
        """Verify that canonical XML IDs map to their corresponding diagram filename."""
        model = self._get_model()
        xml_id_map = {
            'garment_shalwar_kameez_gents': 'shalwar_kameez_measurement_guide.png',
            'garment_shalwar_kameez_ladies': 'ladies_shalwar_kameez_measurement_guide.png',
            'garment_coat': 'coat_measurement_guide.png',
            'garment_waistcoat': 'waistcoat_measurement_guide.png',
            'garment_pant': 'pant_measurement_guide.png',
            'garment_shirt': 'shirt_measurement_guide.png',
            'garment_ladies_trouser': 'ladies_trouser_guide.png',
            'garment_plain_ladies_shirt': 'ladies_plain_shirt_measurement_guide.png',
            'garment_ghagra': 'ladies_ghagra_guide.png',
        }
        for xml_id, expected_img in xml_id_map.items():
            result = model._default_diagram_filename_for_garment(xml_name=xml_id)
            self.assertEqual(result, expected_img, f"XML ID '{xml_id}' must resolve to '{expected_img}'")

    def test_waistcoat_not_misidentified_as_coat(self):
        """Ensure Waistcoat is never resolved as coat_measurement_guide.png despite containing 'coat'."""
        model = self._get_model()
        for name in ('Waistcoat', 'waistcoat', 'Waist Coat', 'Wiscoat', 'ویسٹ کوٹ'):
            result = model._default_diagram_filename_for_garment(name=name, gender='gents')
            self.assertEqual(result, 'waistcoat_measurement_guide.png', f"'{name}' must resolve to waistcoat, not coat")

    def test_ladies_trouser_not_misidentified_as_pant(self):
        """Ensure Ladies Trouser is never resolved as pant_measurement_guide.png."""
        model = self._get_model()
        for name in ('Ladies Trouser', 'ladies trouser', 'Ladies Pant', 'ladies pant', 'ٹراؤزر'):
            result = model._default_diagram_filename_for_garment(name=name, gender='ladies')
            self.assertEqual(result, 'ladies_trouser_guide.png', f"'{name}' must resolve to ladies trouser, not gents pant")

    def test_unknown_garment_returns_false_no_misleading_fallback(self):
        """Unknown or custom garments must return False instead of showing Shalwar Kameez or other diagrams."""
        model = self._get_model()
        unknown_garments = [
            'Safari Suit',
            'Apron',
            'Leather Jacket',
            'Custom Robe',
            'Abaya',
            '',
            None,
        ]
        for name in unknown_garments:
            result = model._default_diagram_filename_for_garment(name=name, gender='both')
            self.assertFalse(result, f"Unknown garment '{name}' must return False, got '{result}'")

    def test_non_garment_images_never_assigned(self):
        """Verify that jinah_fabrics_logo.png and order_header_measuring_tape.png are never assigned as guide images."""
        model = self._get_model()
        garment_map = getattr(model, 'GARMENT_GUIDE_IMAGE_MAP', {})
        for non_garment in self.NON_GARMENT_IMAGES:
            self.assertNotIn(non_garment, garment_map.values())


if __name__ == '__main__':
    unittest.main()
