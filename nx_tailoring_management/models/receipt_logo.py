"""Embed company logos or the bundled tailoring logo in receipt PDFs."""
import base64
from odoo import models
from odoo.tools import file_open

class ReceiptCompanyLogo(models.Model):
    _inherit = 'res.company'

    def _tailoring_receipt_logo(self):
        self.ensure_one()
        if self.logo and not self.uses_default_logo:
            return self.logo
        with file_open('nx_tailoring_management/static/src/img/jinah_fabrics_logo.png', 'rb') as image:
            return base64.b64encode(image.read())
