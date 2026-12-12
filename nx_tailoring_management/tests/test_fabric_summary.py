"""Pure calculation tests, runnable without an Odoo database."""
from pathlib import Path
import runpy
import unittest
import ast
import xml.etree.ElementTree as ET


class TestFabricSummary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.calculate = staticmethod(runpy.run_path(str(
            Path(__file__).resolve().parents[1] / 'models/fabric_summary.py'
        ))['summarize_fabric'])

    def component(self, **values):
        return dict(dict(suggested_length=4.5, length_received=4.5,
                         length_unit='meter', width=56, width_unit='inch',
                         status='received', cutting_confirmed=True,
                         width_valid=True, cutting_suitability='sufficient'), **values)

    def test_empty_is_pending(self):
        self.assertEqual(self.calculate([])['state'], 'pending')

    def test_receipt_alone_is_not_ready(self):
        self.assertEqual(self.calculate([self.component(cutting_confirmed=False)])['state'], 'review')

    def test_confirmed_receipt_ready(self):
        self.assertEqual(self.calculate([self.component()])['state'], 'ready')

    def test_short_component_cannot_be_offset_by_another(self):
        summary = self.calculate([self.component(length_received=4), self.component(length_received=5)])
        self.assertEqual(summary['state'], 'short')
        self.assertAlmostEqual(summary['shortage_m'], .5)
        self.assertAlmostEqual(summary['required_m'], summary['received_m'])

    def test_yards_converted_to_meters(self):
        summary = self.calculate([self.component(length_unit='yard', suggested_length=5, length_received=5)])
        self.assertAlmostEqual(summary['required_m'], 4.572)

    def test_different_width_requires_review(self):
        self.assertEqual(self.calculate([self.component(width_valid=False)])['state'], 'review')

    def test_missing_receipt_even_when_confirmed(self):
        self.assertEqual(self.calculate([self.component(length_received=0)])['state'], 'pending')

    def test_pending_status_is_not_receipt(self):
        self.assertEqual(self.calculate([self.component(status='pending')])['state'], 'pending')

    def test_missing_profile_components_prevents_ready(self):
        self.assertEqual(self.calculate([self.component()], missing_components=True)['state'], 'pending')

    def test_unknown_requirement_needs_review(self):
        self.assertEqual(self.calculate([self.component(suggested_length=0)])['state'], 'review')

    def test_manual_review_not_overridden(self):
        self.assertEqual(self.calculate([self.component(cutting_suitability='needs_review')])['state'], 'review')

    def test_returned_fabric_not_available_for_cutting(self):
        self.assertEqual(self.calculate([self.component(status='returned')])['state'], 'pending')

    def test_table_dialogs_and_summary_registration(self):
        root = Path(__file__).resolve().parents[1]
        tree = ET.parse(root / 'views/fabric_management_views.xml')
        record = tree.find(".//record[@id='view_tailoring_order_form_fabric_inherit']")
        table = record.find(".//field[@name='registered_fabric_ids']/list")
        self.assertEqual(table.get('delete'), '0')
        self.assertEqual(table.get('edit'), '0')
        self.assertIsNotNone(table.find("button[@name='action_edit_fabric']"))
        self.assertIsNotNone(record.find(".//button[@name='action_add_fabric']"))
        manifest = ast.literal_eval((root / '__manifest__.py').read_text())
        self.assertIn('nx_tailoring_management/static/src/scss/fabric_management.scss',
                      manifest['assets']['web.assets_backend'])

    def test_upgrade_does_not_backfill_historical_orders(self):
        root = Path(__file__).resolve().parents[1]
        tree = ET.parse(root / 'data/fabric_data.xml')
        self.assertFalse(tree.findall(".//function[@name='_backfill_existing_order_line_fabrics']"))

    def test_missing_configuration_is_distinct_from_missing_components(self):
        summary = self.calculate(
            [self.component(suggested_length=0, length_received=4.5, status='pending')],
            requirements_configured=False)
        self.assertEqual(summary['state'], 'unconfigured')
        self.assertEqual(summary['received_m'], 4.5)
        self.assertEqual(summary['required_m'], 0)
        self.assertEqual(self.calculate([self.component()], missing_components=True)['state'], 'pending')

    def test_empty_state_and_clear_filters_registered(self):
        root = Path(__file__).resolve().parents[1]
        tree = ET.parse(root / 'views/fabric_management_views.xml')
        page = tree.find(".//page[@name='fabric_details_page']")
        text = ''.join(page.itertext())
        self.assertIn('No Fabrics Added Yet', text)


if __name__ == '__main__':
    unittest.main()
