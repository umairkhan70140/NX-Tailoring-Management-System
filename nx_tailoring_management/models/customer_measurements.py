"""Immutable reusable revisions, separate from an order's measurement snapshot."""
from math import isfinite

from odoo import _, api, fields, models
from odoo.addons.base.models.ir_model import MODULE_UNINSTALL_FLAG
from odoo.exceptions import UserError
from .measurement_value import convert_measurement, format_measurement_value
from .customer_history import HISTORY_CONTEXT


class CustomerMeasurementProfile(models.Model):
    _name = 'tailoring.customer.measurement.profile'
    _description = 'Customer Measurement Revision'
    _order = 'id desc'
    _rec_name = 'name'

    name = fields.Char(required=True, readonly=True)
    partner_id = fields.Many2one('res.partner', required=True, ondelete='restrict', index=True, readonly=True)
    garment_type_id = fields.Many2one('tailoring.garment.type', required=True, ondelete='restrict', index=True, readonly=True)
    gender = fields.Selection([('gents', 'Gents'), ('ladies', 'Ladies'), ('both', 'Both')], required=True, readonly=True)
    measurement_profile_id = fields.Many2one('tailoring.measurement.template', ondelete='restrict', readonly=True)
    source_line_id = fields.Many2one('tailoring.order.line', required=False, ondelete='set null', readonly=True)
    company_id = fields.Many2one('res.company', required=True, readonly=True,
                                 default=lambda self: self.env.company, index=True)
    source_order_reference = fields.Char(readonly=True)
    values_snapshot = fields.Json(required=True, readonly=True)
    measurement_summary = fields.Text(compute='_compute_summary')
    active = fields.Boolean(string='Active', default=True)
    row_number = fields.Integer(string='#', compute='_compute_row_number')
    style_name = fields.Char(string='Style', compute='_compute_table_fields')
    chest_val = fields.Char(string='Chest', compute='_compute_table_fields')
    length_val = fields.Char(string='Length', compute='_compute_table_fields')
    waist_val = fields.Char(string='Waist', compute='_compute_table_fields')
    last_updated = fields.Char(string='Last Updated', compute='_compute_table_fields')
    created_by_name = fields.Char(string='Created By', compute='_compute_table_fields')
    status_label = fields.Char(string='Status', compute='_compute_table_fields')

    @api.depends('create_date')
    def _compute_row_number(self):
        for partner in self.mapped('partner_id'):
            profiles = self.filtered(lambda p: p.partner_id == partner).sorted('id')
            for idx, p in enumerate(profiles, start=1):
                p.row_number = idx
        for rec in self.filtered(lambda r: not r.row_number):
            rec.row_number = 1

    @api.depends('values_snapshot', 'measurement_profile_id', 'create_date', 'create_uid', 'active')
    def _compute_table_fields(self):
        for rec in self:
            rec.style_name = rec.measurement_profile_id.name if rec.measurement_profile_id else 'Regular'
            rec.created_by_name = rec.create_uid.name if rec.create_uid else 'Admin'
            if rec.create_date:
                rec.last_updated = rec.create_date.strftime('%b %-d, %Y')
            else:
                rec.last_updated = fields.Date.context_today(rec).strftime('%b %-d, %Y')
            rec.status_label = 'Active' if rec.active else 'Archived'

            chest = '-'
            length = '-'
            waist = '-'

            snapshot = rec.values_snapshot or []
            for item in snapshot:
                lbl = (item.get('label') or '').lower().strip()
                v = item.get('value')
                val_disp = item.get('value_display') or ''
                if not val_disp and v is not None:
                    if isinstance(v, (int, float)):
                        val_disp = str(int(v)) if v == int(v) else str(round(v, 2))
                    else:
                        val_disp = str(v)
                elif isinstance(v, (int, float)) and v == int(v):
                    val_disp = str(int(v))

                if not val_disp or val_disp == '-':
                    continue

                if chest == '-' and any(c in lbl for c in ['chest', 'bust', 'chaati', 'chati']):
                    chest = val_disp
                if length == '-' and any(l in lbl for l in ['length', 'lamba', 'kameez length', 'shirt length', 'outseam', 'inseam', 'pant length', 'trouser length', 'shalwar length', 'skirt length']):
                    length = val_disp
                if waist == '-' and any(w in lbl for w in ['waist', 'kamar', 'trouser waist', 'pant waist', 'shalwar waist', 'skirt waist']):
                    waist = val_disp

            if (chest == '-' or length == '-' or waist == '-') and rec.source_line_id:
                for mline in rec.source_line_id.measurement_line_ids:
                    lbl = (mline.measurement_label or mline.measurement_type_id.name or '').lower()
                    if mline.value > 0:
                        v = mline.value
                        val_str = str(int(v)) if v == int(v) else str(round(v, 2))
                        if chest == '-' and any(c in lbl for c in ['chest', 'bust', 'chaati', 'chati']):
                            chest = val_str
                        if length == '-' and any(l in lbl for l in ['length', 'lamba', 'kameez length', 'shirt length', 'outseam', 'inseam', 'pant length', 'trouser length', 'shalwar length', 'skirt length']):
                            length = val_str
                        if waist == '-' and any(w in lbl for w in ['waist', 'kamar', 'trouser waist', 'pant waist', 'shalwar waist', 'skirt waist']):
                            waist = val_str

            rec.chest_val = chest
            rec.length_val = length
            rec.waist_val = waist

    def action_open_profile(self):
        self.ensure_one()
        self.check_access('read')
        return {
            'type': 'ir.actions.act_window',
            'name': _('Customer Measurement Profile'),
            'res_model': 'tailoring.customer.measurement.profile',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def action_delete_profile(self):
        self.ensure_one()
        self.check_access('unlink')
        self.write({'active': False})
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    @api.depends('values_snapshot')
    def _compute_summary(self):
        for profile in self:
            profile.measurement_summary = '\n'.join(
                '%s / %s: %s %s%s' % (v['group'], v['label'], v.get('value_display') or format_measurement_value(v.get('value')), v['unit'], '' if v['selected'] else ' (not selected)')
                for v in (profile.values_snapshot or []))

    def _tailor_print_snapshot_label(self, measurement, language):
        """Use saved labels where available, with configured Urdu for old revisions."""
        self.ensure_one()
        if language == 'ur':
            definition = self.env['tailoring.measurement.type'].browse(measurement.get('type_id')).exists()
            return measurement.get('classic_urdu') or (definition.urdu_label if definition else False) or measurement.get('label') or ''
        return measurement.get('classic_label') or measurement.get('label') or ''

    def format_measurement(self, value):
        return format_measurement_value(value)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            source = self.env['tailoring.order.line'].browse(vals.get('source_line_id'))
            if source:
                source.check_access('read')
                vals['company_id'] = source.order_id.company_id.id
                vals['source_order_reference'] = source.order_id.name
        return super().create(vals_list)

    def write(self, vals):
        if set(vals.keys()) <= {'active'}:
            return super().write(vals)
        raise UserError(_('Measurement revisions are immutable. Save a new revision from the current order instead.'))

    def unlink(self):
        if not self.env.context.get(MODULE_UNINSTALL_FLAG) and not self.env.context.get('allow_profile_delete'):
            raise UserError(_('Measurement history must be retained.'))
        return super().unlink()


class CustomerOrderLine(models.Model):
    _inherit = 'tailoring.order.line'

    customer_measurement_revision_id = fields.Many2one(
        'tailoring.customer.measurement.profile', string='Reusable Measurement Source', readonly=True, copy=False, ondelete='restrict')

    def _customer_measurement_profile(self):
        self.ensure_one()
        if not self.partner_id or not self.garment_type_id:
            return self.env['tailoring.customer.measurement.profile']
        return self.env['tailoring.customer.measurement.profile'].search([
            ('partner_id', '=', self.partner_id.id), ('garment_type_id', '=', self.garment_type_id.id),
            ('gender', '=', self.measurement_effective_gender or 'both'),
            ('measurement_profile_id', '=', self.measurement_profile_id.id or False),
        ], limit=1)

    def _previous_measurement_line(self):
        self.ensure_one()
        if not self.partner_id or not self.garment_type_id:
            return self.browse()
        domain = [('order_id.partner_id', '=', self.partner_id.id),
                  ('garment_type_id', '=', self.garment_type_id.id), ('order_id', '!=', self.order_id._origin.id or False),
                  ('order_id.state', '!=', 'cancelled'), ('measurement_line_ids.value', '>', 0),
                  ('order_id.order_date', '<=', self.order_id.order_date or fields.Date.context_today(self))]
        if isinstance(self.id, int):
            domain.append(('id', '<', self.id))
        for source in self.with_context(**HISTORY_CONTEXT).search(domain, order='id desc'):
            if source.measurement_effective_gender == self.measurement_effective_gender and self._history_values(source):
                return source
        return self.browse()

    def _reuse_customer_measurements(self):
        """Fill empty applicable values only. Never writes to a previous order."""
        gents = self.env.ref('nx_tailoring_management.garment_shalwar_kameez_gents', raise_if_not_found=False)
        for line in self.filtered(lambda l: l.order_id.state != 'delivered'):
            keep_defaults = line.garment_type_id == gents and (
                self.env.context.get('nx_new_gents_measurement_defaults') or not line._origin.id)
            profile = line._customer_measurement_profile()
            source = line._previous_measurement_line() if not profile else self.browse()
            entries = {(v['type_id'], v['group_id']): v for v in profile.values_snapshot} if profile else {}
            history = line._history_values(source) if source else {}
            changed = False
            for measurement in line.measurement_line_ids.filtered('measurement_applicable'):
                key = measurement._identity_key()
                extra_source = entries.get(key)
                if extra_source and extra_source.get('template_line_id') != measurement.template_line_id.id:
                    extra_source = None
                previous = history.get(key)
                if measurement.classic_row or (extra_source and extra_source.get('measurement_2')) or (previous and previous.measurement_2):
                    extra_values = {}
                    for name in ('measurement_2', 'measurement_3'):
                        extra = extra_source.get(name) if extra_source else (previous[name] if previous else False)
                        if extra and not measurement[name]:
                            extra_values[name] = extra
                    if extra_values:
                        measurement.update(extra_values)
                        changed = True
                if measurement.value:
                    continue
                # Unsaved manual-definition rows have not run create() yet.
                # Resolve their configured unit before conversion, rather than
                # assuming inches or reinterpreting a stored historical value.
                unit = measurement.unit or measurement.template_line_id.unit or measurement.measurement_type_id.unit
                if not measurement.unit:
                    measurement.update({'unit': unit})
                key = measurement._identity_key()
                value = entries.get(key)
                if value:
                    # A component/definition may belong to different gender templates.
                    if value['template_line_id'] != measurement.template_line_id.id:
                        continue
                    measurement._update_measurement_values({'value': convert_measurement(value['value'], value['unit'], unit),
                                        'selected': measurement.selected if keep_defaults else value['selected'], 'input_text': value.get('input_text'), 'input_unit': value.get('input_unit')})
                    changed = True
                elif previous := history.get(key):
                    measurement._update_measurement_values({'value': convert_measurement(previous.value, previous.unit, unit),
                                        'selected': measurement.selected if keep_defaults else previous.selected, 'input_text': previous.input_text, 'input_unit': previous.input_unit})
                    changed = True
            if changed:
                if profile:
                    line.customer_measurement_revision_id = profile
                elif source:
                    line.measurement_source_line_id = source

    @api.model_create_multi
    def create(self, vals_list):
        # Reuse customer values while retaining explicit/default checkbox choices
        # on newly created Gents lines. No effect on existing order lines.
        lines = super(CustomerOrderLine, self.with_context(
            nx_new_gents_measurement_defaults=True,
        )).create(vals_list)
        return lines.with_env(self.env)

    def _initialize_configuration(self):
        editable = self.filtered(lambda line: line.order_id.state != 'delivered')
        result = super(CustomerOrderLine, editable)._initialize_configuration()
        editable._reuse_customer_measurements()
        return result

    @api.onchange('garment_type_id', 'measurement_profile_id')
    def _onchange_customer_measurements(self):
        self._reuse_customer_measurements()

    def action_save_customer_measurements(self):
        """Explicit UI confirmation creates a revision; no mutable shared values."""
        self.ensure_one()
        self.order_id._check_delivered_edit()
        self.check_access('read')
        self.order_id.check_access('read')
        if not self.partner_id:
            raise UserError(_('Save the order with a customer first.'))
        if self.measurement_configuration_warning and not self._measurement_specs():
            raise UserError(self.measurement_configuration_warning)
        measurements = self.measurement_line_ids.filtered('measurement_applicable')
        if any(not isfinite(m.value) or m.value < 0 for m in measurements):
            raise UserError(_('Measurements must be finite and non-negative.'))
        errors = self._category_validation_errors()
        if errors:
            raise UserError('\n'.join(errors))

        if not self._category_measurements().filtered(lambda m: m.value > 0):
            raise UserError(_('Enter and save customer measurements before publishing a profile.'))

        values = [{'type_id': m.measurement_type_id.id, 'group_id': m.group_id.id or False,
                   'template_line_id': m.template_line_id.id or False, 'label': m.measurement_label,
                   'group': m.measurement_group, 'value': m.value, 'value_display': m.value_display or format_measurement_value(m.value),
                   'unit': m.unit, 'selected': m.selected, 'input_text': m.input_text, 'input_unit': m.input_unit,
                   **({'measurement_2': m.measurement_2, 'measurement_3': m.measurement_3} if m.classic_row or m.measurement_2 else {})}
                  for m in measurements]
        if values and self._is_pant_classic():
            values[0]['pant_classic'] = self._pant_classic_snapshot(include_notes=True)
        if values and self._is_shirt_classic():
            classic_rows = self._classic_measurement_rows()
            positions = {row['key']: index for index, row in enumerate(classic_rows)}
            values.sort(key=lambda item: positions.get(f"{item['type_id']}:{item['group_id'] or 0}", len(positions)))
            values[0]['shirt_classic'] = self._shirt_classic_snapshot(include_details=True)
            rows = {row['key']: row for row in classic_rows}
            for item in values:
                row = rows.get(f"{item['type_id']}:{item['group_id'] or 0}", {})
                item['classic_label'] = row.get('en') or item['label']
                item['classic_urdu'] = row.get('ur') or item['label']
        # Scoped elevation only creates a snapshot from an access-checked source.
        # Users cannot write JSON or alter existing revisions via RPC/import.
        self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', ['nx.measurement.profile:' + str(self.partner_id.id)])
        latest = self._customer_measurement_profile()
        if not latest or latest.values_snapshot != values:
            self.env['tailoring.customer.measurement.profile'].sudo().create({
                'name': '%s — %s — %s' % (self.partner_id.name, self.garment_type_id.name, self.order_id.name),
                'partner_id': self.partner_id.id, 'garment_type_id': self.garment_type_id.id,
                'gender': self.measurement_effective_gender or 'both', 'measurement_profile_id': self.measurement_profile_id.id,
                'source_line_id': self.id, 'values_snapshot': values,
            })
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {
            'message': _('Reusable customer measurements saved. Historical orders are unchanged.'), 'type': 'success'}}

    def _sync_to_customer_measurement_profile(self):
        """Create or update a customer measurement profile revision from this order line."""
        self.ensure_one()
        self.check_access('read')
        if not self.partner_id or not self.garment_type_id:
            return False
        measurements = self.measurement_line_ids.filtered('measurement_applicable')
        valid = measurements.filtered(lambda m: m.value and isfinite(m.value) and m.value > 0)
        if not valid:
            return False
        values = [{'type_id': m.measurement_type_id.id, 'group_id': m.group_id.id or False,
                   'template_line_id': m.template_line_id.id or False, 'label': m.measurement_label,
                   'group': m.measurement_group, 'value': m.value, 'value_display': m.value_display or format_measurement_value(m.value),
                   'unit': m.unit, 'selected': m.selected, 'input_text': m.input_text, 'input_unit': m.input_unit,
                   **({'measurement_2': m.measurement_2, 'measurement_3': m.measurement_3} if m.classic_row or m.measurement_2 else {})}
                  for m in measurements]
        if values and self._is_pant_classic():
            values[0]['pant_classic'] = self._pant_classic_snapshot(include_notes=True)
        if values and self._is_shirt_classic():
            classic_rows = self._classic_measurement_rows()
            positions = {row['key']: index for index, row in enumerate(classic_rows)}
            values.sort(key=lambda item: positions.get(f"{item['type_id']}:{item['group_id'] or 0}", len(positions)))
            values[0]['shirt_classic'] = self._shirt_classic_snapshot(include_details=True)
            rows = {row['key']: row for row in classic_rows}
            for item in values:
                row = rows.get(f"{item['type_id']}:{item['group_id'] or 0}", {})
                item['classic_label'] = row.get('en') or item['label']
                item['classic_urdu'] = row.get('ur') or item['label']
        Profile = self.env['tailoring.customer.measurement.profile'].sudo()
        existing = Profile.search([
            ('partner_id', '=', self.partner_id.id),
            ('source_line_id', '=', self.id),
        ], limit=1)
        if existing and existing.values_snapshot == values:
            return existing
        # Changed values or display intent create a revision; never mutate history.

        latest = self._customer_measurement_profile()
        if latest and latest.values_snapshot == values:
            return latest

        order_name = self.order_id.name or 'Order'
        name = '%s — %s — %s' % (self.partner_id.name, self.garment_type_id.name, order_name)
        return Profile.create({
            'name': name,
            'partner_id': self.partner_id.id,
            'garment_type_id': self.garment_type_id.id,
            'gender': self.measurement_effective_gender or 'both',
            'measurement_profile_id': self.measurement_profile_id.id or False,
            'source_line_id': self.id,
            'values_snapshot': values,
            'active': True,
        })
