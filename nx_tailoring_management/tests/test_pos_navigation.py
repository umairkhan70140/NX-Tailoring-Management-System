from contextlib import ExitStack
from unittest.mock import Mock, patch
from pathlib import Path

from lxml import etree

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase, new_test_user
from odoo.http import Response


@tagged('post_install', '-at_install', 'tailoring_pos_navigation')
class TestTailoringPosNavigation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.cashier = new_test_user(
            cls.env, login='nx_navigation_cashier',
            groups='base.group_user,point_of_sale.group_pos_user,nx_tailoring_management.group_tailoring_user',
        )
        cls.staff = new_test_user(
            cls.env, login='nx_navigation_staff', groups='base.group_user,nx_tailoring_management.group_tailoring_user',
        )
        cls.portal = new_test_user(
            cls.env, login='nx_navigation_portal', groups='base.group_portal',
        )

    def test_navigation_destinations_without_business_writes(self):
        orders = self.env['tailoring.order'].with_user(self.cashier)
        with ExitStack() as stack:
            for model in ('tailoring.order', 'pos.order', 'pos.session', 'account.move'):
                for method in ('create', 'write', 'unlink'):
                    stack.enter_context(patch.object(
                        type(self.env[model]), method,
                        side_effect=AssertionError('Navigation must not change business records'),
                    ))
            pos = orders.action_open_pos()
            stitching = orders.action_open_stitching()
        self.assertEqual(pos['target'], 'new')
        self.assertEqual(stitching['target'], 'new')
        self.assertEqual(pos['url'], '/odoo/action-%s' % self.env.ref(
            'point_of_sale.action_pos_config_kanban').id)
        self.assertEqual(stitching['url'], '/odoo/action-%s' % self.env.ref(
            'nx_tailoring_management.action_tailoring_order').id)

    def test_non_pos_user_denied_both_directions(self):
        orders = self.env['tailoring.order'].with_user(self.staff)
        for method in ('action_open_pos', 'action_open_stitching'):
            with self.assertRaises(AccessError):
                getattr(orders, method)()

    def test_portal_user_cannot_navigate_to_tailoring(self):
        with self.assertRaises(AccessError):
            self.env['tailoring.order'].with_user(self.portal).action_open_stitching()

    def test_navigation_menu_restricted_to_pos_users(self):
        menu = self.env.ref('nx_tailoring_management.menu_open_pos')
        self.assertIn(self.env.ref('point_of_sale.group_pos_user'), menu.group_ids)

    def test_tailoring_acl_checked_even_for_pos_user(self):
        orders = self.env['tailoring.order'].with_user(self.cashier)
        with patch.object(type(orders), 'check_access', side_effect=AccessError('Denied')):
            with self.assertRaises(AccessError):
                orders.action_open_stitching()

    def test_links_preserve_current_tab_and_do_not_submit_forms(self):
        addon = Path(__file__).resolve().parents[1]
        for filename, href in (
            ('static/src/xml/pos_stitching_button.xml',
             '/nx_tailoring_pos_integration/stitching'),
            ('views/tailoring_pos_views.xml', '/nx_tailoring_pos_integration/pos'),
        ):
            tree = etree.parse(str(addon / filename))
            links = tree.xpath('//a[@href=$href]', href=href)
            self.assertEqual(len(links), 1)
            self.assertEqual(links[0].get('target'), '_blank')
            self.assertIn('noopener', links[0].get('rel').split())
            self.assertNotIn('t-on-click', links[0].attrib)

    def test_authenticated_routes_redirect_to_checked_actions(self):
        from ..controllers import pos_navigation as navigation

        controller = navigation.TailoringPosNavigation()
        # Supplying the replacement avoids introspecting an unbound LocalProxy.
        with patch.object(navigation, 'request', new=Mock()) as request:
            request.env = self.env(user=self.cashier)
            for route, method in (
                ('pos', 'action_open_pos'), ('stitching', 'action_open_stitching'),
            ):
                action = getattr(request.env['tailoring.order'], method)()
                request.redirect.return_value = Response(status=303, headers={'Location': action['url']})
                response = getattr(controller, route)()
                request.redirect.assert_called_with(action['url'], code=303, local=True)
                self.assertEqual(response.status_code, 303)
                self.assertEqual(response.headers['Location'], action['url'])
