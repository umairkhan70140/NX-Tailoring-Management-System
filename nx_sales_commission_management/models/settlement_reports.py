from odoo import _, api, models
from odoo.exceptions import UserError


class Statement(models.AbstractModel):
    _name='report.nx_sales_commission_management.settlement_statement'
    _description='Authorized Monthly Worker Statement'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs=self.env['nx.commission.settlement'].browse(docids).exists()
        docs.check_access('read')
        if any(o.state not in ('approved','partial','paid') for o in docs):
            raise UserError(_('Only approved settlements may be printed as monthly statements.'))
        return {'doc_ids':docs.ids,'doc_model':docs._name,'docs':docs}


class Receipt(models.AbstractModel):
    _name='report.nx_sales_commission_management.worker_payment_receipt'
    _description='Confirmed Internal Worker Payout Receipt'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs=self.env['nx.commission.worker.payment'].browse(docids).exists()
        docs.check_access('read')
        if any(o.state!='confirmed' for o in docs):
            raise UserError(_('A payment receipt requires a confirmed internal payout.'))
        return {'doc_ids':docs.ids,'doc_model':docs._name,'docs':docs}
