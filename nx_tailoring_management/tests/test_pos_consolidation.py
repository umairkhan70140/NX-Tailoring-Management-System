from lxml import etree

from odoo.tests import tagged
from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError

from ..pos_integration.migration import adopt_legacy_pos_records, NAVIGATION_XMLIDS


@tagged('post_install', '-at_install', 'tailoring_pos_consolidation')
class TestPosConsolidation(TransactionCase):
    def test_one_navigation_view_action_and_menu(self):
        view = self.env.ref('nx_tailoring_management.view_tailoring_order_form_pos')
        self.assertEqual(self.env['ir.ui.view'].search_count([
            ('name', '=', 'tailoring.order.form.pos.navigation'), ('active', '=', True),
        ]), 1)
        self.assertEqual(view.inherit_id, self.env.ref('nx_tailoring_management.view_tailoring_order_form'))
        arch = self.env['tailoring.order'].get_view(view.inherit_id.id, 'form')['arch']
        self.assertEqual(len(etree.fromstring(arch).xpath(
            "//a[@href='/nx_tailoring_pos_integration/pos']")), 1)
        menu = self.env.ref('nx_tailoring_management.menu_open_pos')
        self.assertEqual(menu.action, self.env.ref('nx_tailoring_management.action_open_pos'))

    def test_legacy_transfer_is_idempotent_and_preserves_record_ids(self):
        Data = self.env['ir.model.data']
        records = {name: self.env.ref('nx_tailoring_management.' + name) for name in NAVIGATION_XMLIDS}
        existing_aliases = Data.search([('module', '=', 'nx_tailoring_pos_integration')])
        if not existing_aliases:
            # Simulate the pre-merge ownership layout without deleting records.
            Data.search([('module', '=', 'nx_tailoring_management'),
                         ('name', 'in', list(NAVIGATION_XMLIDS))]).write({
                             'module': 'nx_tailoring_pos_integration',
                         })
        adopt_legacy_pos_records(self.env)
        count = Data.search_count([])
        for unused in range(2):
            adopt_legacy_pos_records(self.env)
        self.assertEqual(Data.search_count([]), count)
        for name, original in records.items():
            self.assertEqual(self.env.ref('nx_tailoring_management.' + name), original)
            self.assertEqual(self.env.ref('nx_tailoring_pos_integration.' + name), original)
            alias = Data.search([('module', '=', 'nx_tailoring_pos_integration'), ('name', '=', name)])
            self.assertTrue(alias.noupdate)

    def test_conflicting_external_id_aborts_without_merging_records(self):
        Data = self.env['ir.model.data']
        original = self.env.ref('nx_tailoring_management.action_open_pos')
        conflicting = original.copy({'name': 'Migration conflict fixture'})
        alias = Data.search([('module', '=', 'nx_tailoring_pos_integration'),
                             ('name', '=', 'action_open_pos')])
        values = {'model': 'ir.actions.server', 'res_id': conflicting.id}
        if alias:
            alias.write(values)
        else:
            Data.create(dict(values, module='nx_tailoring_pos_integration', name='action_open_pos'))
        with self.assertRaises(UserError):
            adopt_legacy_pos_records(self.env)
        self.assertEqual(self.env.ref('nx_tailoring_management.action_open_pos'), original)
        self.assertTrue(conflicting.exists())

    def test_custom_legacy_asset_override_requires_review(self):
        asset = self.env['ir.asset'].create({
            'name': 'Legacy POS asset override fixture',
            'bundle': 'point_of_sale._assets_pos', 'directive': 'append',
            'path': 'nx_tailoring_pos_integration/static/src/xml/pos_stitching_button.xml',
        })
        original = self.env.ref('nx_tailoring_management.action_open_pos')
        with self.assertRaises(UserError):
            adopt_legacy_pos_records(self.env)
        self.assertTrue(asset.exists())
        self.assertEqual(self.env.ref('nx_tailoring_management.action_open_pos'), original)
