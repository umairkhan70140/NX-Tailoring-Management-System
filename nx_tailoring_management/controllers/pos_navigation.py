from odoo import http
from odoo.http import request


class TailoringPosNavigation(http.Controller):
    @http.route('/nx_tailoring_pos_integration/pos', type='http',
                auth='user', methods=['GET'], sitemap=False)
    def pos(self, **kwargs):
        action = request.env['tailoring.order'].action_open_pos()
        return request.redirect(action['url'], code=303, local=True)

    @http.route('/nx_tailoring_pos_integration/stitching', type='http',
                auth='user', methods=['GET'], sitemap=False)
    def stitching(self, **kwargs):
        # Resolve the action server-side under the authenticated user's ACLs.
        action = request.env['tailoring.order'].action_open_stitching()
        return request.redirect(action['url'], code=303, local=True)
