"""POS asset contracts discovered by Odoo's integration test runner."""
import ast
from pathlib import Path
import xml.etree.ElementTree as ET
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


ADDON = Path(__file__).resolve().parents[1]


@tagged('post_install', '-at_install', 'tailoring_pos_assets')
class TestPosAssets(TransactionCase):
    def setUp(self):
        super().setUp()
        self.templates = ET.parse(
            ADDON / 'static/src/xml/pos_stitching_button.xml')

    def test_stitching_registered_in_main_and_overflow_controls(self):
        extension = self.templates.find(".//t[@t-inherit='point_of_sale.ControlButtons']")
        self.assertIsNotNone(extension)
        placements = extension.findall('xpath')
        self.assertEqual(len(placements), 2)
        self.assertEqual(placements[0].get('expr'), '//SelectPartnerButton')
        self.assertIn('control-buttons-modal', placements[1].get('expr'))
        for placement in placements:
            self.assertIsNotNone(placement.find(
                ".//t[@t-call='nx_tailoring_pos_integration.StitchingLink']"))

    def test_shared_link_keeps_current_pos_tab_and_cart(self):
        link_template = self.templates.find(
            ".//t[@t-name='nx_tailoring_pos_integration.StitchingLink']")
        self.assertIsNotNone(link_template)
        link = link_template.find('a')
        self.assertEqual(link.get('href'), '/nx_tailoring_pos_integration/stitching')
        self.assertEqual(link.get('target'), '_blank')
        self.assertIn('noopener', link.get('rel').split())
        self.assertIsNone(link.get('t-if'))
        self.assertIsNone(link.get('t-on-click'))

    def test_mobile_actionpad_reuses_stitching_link_with_empty_cart(self):
        extension = self.templates.find(
            ".//t[@t-inherit='point_of_sale.ActionpadWidget']")
        self.assertIsNotNone(extension)
        placement = extension.find('xpath')
        self.assertEqual(placement.get('expr'), '//SelectPartnerButton')
        call = placement.find(
            "t[@t-call='nx_tailoring_pos_integration.StitchingLink']")
        self.assertIsNotNone(call)
        self.assertIsNone(call.get('t-if'))

    def test_hamburger_menu_available_without_cart_or_width_condition(self):
        extension = self.templates.find(".//t[@t-inherit='point_of_sale.Navbar']")
        self.assertIsNotNone(extension)
        placement = extension.find('xpath')
        self.assertIn('pos-burger-menu-items', placement.get('expr'))
        call = placement.find(
            "t[@t-call='nx_tailoring_pos_integration.StitchingLink']")
        self.assertIsNotNone(call)
        for node in extension.iter():
            self.assertIsNone(node.get('t-if'))

    def test_native_pos_bundle_and_dependencies(self):
        manifest = ast.literal_eval((ADDON / '__manifest__.py').read_text())
        self.assertIn('point_of_sale', manifest['depends'])
        self.assertNotIn('nx_tailoring_pos_integration', manifest['depends'])
        files = manifest['assets']['point_of_sale._assets_pos']
        self.assertIn('nx_tailoring_management/static/src/xml/pos_stitching_button.xml', files)
        for filename in files:
            self.assertTrue((ADDON.parent / filename).is_file())

    def test_backend_menu_and_form_registration(self):
        tree = ET.parse(ADDON / 'views/tailoring_pos_views.xml')
        menu = tree.find(".//menuitem[@id='menu_open_pos']")
        self.assertEqual(menu.get('parent'), 'nx_tailoring_management.menu_tailoring_orders')
        self.assertEqual(menu.get('groups'), 'point_of_sale.group_pos_user')
        link = tree.find(".//a[@href='/nx_tailoring_pos_integration/pos']")
        self.assertEqual(link.get('target'), '_blank')
