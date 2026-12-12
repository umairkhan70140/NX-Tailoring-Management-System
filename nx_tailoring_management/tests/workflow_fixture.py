"""Prepare real cutting confirmations; never bypass the production guard."""

def confirm_cutting(order):
    pending = order.fabric_line_ids.filtered(lambda fabric: fabric.cutting_status != 'completed' or not fabric.cutting_confirmed or not fabric.cutter_id)
    if not pending:
        return
    Cutter = order.env['tailoring.cutter']
    cutter = Cutter.search([('active', '=', True)], limit=1) or Cutter.create({'name': 'Workflow fixture cutter'})
    pending.filtered(lambda fabric: not fabric.cutter_id).write({'cutter_id': cutter.id})
    pending.action_confirm_cutting_completed()
