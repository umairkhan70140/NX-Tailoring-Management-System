"""Focused, database-free checks for the reported Odoo view warnings."""
import ast
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]


class TestViewAccessibility(unittest.TestCase):
    def test_consolidated_addon_identifies_the_author(self):
        manifest = ast.literal_eval((ROOT / '__manifest__.py').read_text())
        self.assertEqual(manifest.get('author'), 'NerithonX Technologies')

    def test_alerts_have_appropriate_roles(self):
        for filename in ROOT.rglob('*.xml'):
            for node in ET.parse(filename).iter():
                classes = node.get('class', '').split()
                if any(value.startswith('alert-') for value in classes) and 'alert-link' not in classes:
                    self.assertIn(node.get('role'), ('status', 'alert', 'alertdialog'),
                                  (filename, node.attrib))

    def test_fabric_region_provides_an_accessible_icon_description(self):
        tree = ET.parse(ROOT / 'views/fabric_management_views.xml')
        panel = next(node for node in tree.iter('div') if 'nx-fabric-panel' in node.get('class', '').split())
        self.assertEqual(panel.get('role'), 'region')
        self.assertTrue(panel.get('aria-label'))

    def test_pos_button_link_has_button_role_and_preserves_new_tab(self):
        path = ROOT / 'views/tailoring_pos_views.xml'
        link = ET.parse(path).find(".//a[@href='/nx_tailoring_pos_integration/pos']")
        self.assertEqual(link.get('role'), 'button')
        self.assertEqual(link.get('target'), '_blank')
        self.assertIn('noopener', link.get('rel').split())

    def test_reported_related_fields_have_distinct_explicit_labels(self):
        expected = {
            'tailoring_order.py': {'kanban_invoice_state': 'Invoice Posting State'},
            'fabric_management.py': {'active_fabric_type_id': 'Selected Component Fabric Type',
                                     'visible_fabric_line_ids': 'Filtered Fabric Components'},
        }
        for filename, labels in expected.items():
            module = ast.parse((ROOT / 'models' / filename).read_text())
            declarations = {target.id: node.value for node in ast.walk(module)
                            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)
                            for target in node.targets if isinstance(target, ast.Name)}
            for field, label in labels.items():
                strings = [keyword.value.value for keyword in declarations[field].keywords
                           if keyword.arg == 'string' and isinstance(keyword.value, ast.Constant)]
                self.assertEqual(strings, [label], field)


if __name__ == '__main__':
    unittest.main()
