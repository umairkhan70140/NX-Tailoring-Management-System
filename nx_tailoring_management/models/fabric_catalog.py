import re
import unicodedata

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from .fabric_catalog_data import (
    BRANDS_MALE, BRANDS_FEMALE, BRANDS_GENERAL, BRAND_ALIASES,
    TYPES_MALE, TYPES_FEMALE, TYPES_GENERAL, TYPE_ALIASES, starter_records,
)


def catalog_key(value):
    return re.sub(r'[\W_]+', ' ', unicodedata.normalize('NFKC', value or '').casefold()).strip()


class FabricCatalogMixin(models.AbstractModel):
    _name = 'tailoring.fabric.catalog.mixin'
    _description = 'Fabric Catalog Normalization'

    name = fields.Char(required=True)
    gender_suitability = fields.Selection(
        [('male', 'Gents'), ('female', 'Ladies'), ('both', 'Both')],
        string='Gender Suitability',
        default='both',
        required=True,
    )
    aliases = fields.Text(help='Alternative names, separated by newlines or commas.')
    active = fields.Boolean(default=True)
    normalized_catalog_name = fields.Char(readonly=True, copy=False, index=True)
    _catalog_name_unique = models.Constraint(
        'UNIQUE(normalized_catalog_name)',
        'An equivalent catalog name already exists. Refresh and select the existing entry.')

    def _catalog_keys(self):
        self.ensure_one()
        return {catalog_key(v) for v in [self.name] + re.split(r'[\n,]', self.aliases or '') if catalog_key(v)}

    @api.model
    def _catalog_lock(self):
        # One short transaction lock per catalog also covers alias/name races.
        self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', ['nx.fabric.catalog:' + self._name])

    @api.model
    def _equivalent(self, values, excluding=None):
        keys = {catalog_key(v) for v in [values.get('name', '')] + re.split(r'[\n,]', values.get('aliases') or '') if catalog_key(v)}
        return self.with_context(active_test=False).search([]).filtered(
            lambda r: r != excluding and bool(keys & r._catalog_keys()))[:1]

    @api.model_create_multi
    def create(self, vals_list):
        self.check_access('create')
        self._catalog_lock()
        result = self.browse()
        for original in vals_list:
            vals = dict(original, name=' '.join((original.get('name') or '').split()))
            if not catalog_key(vals['name']):
                raise ValidationError('Enter a non-empty fabric catalog name.')
            vals['normalized_catalog_name'] = catalog_key(vals['name'])
            record = self._equivalent(vals)
            if record and not record.active:
                raise ValidationError('An equivalent archived entry exists. Ask an administrator to reactivate it.')
            result = self.concat(result, record or super().create([vals]))
        return result

    def write(self, vals):
        if {'name', 'aliases'} & vals.keys():
            self.check_access('write')
            self._catalog_lock()
            vals = dict(vals)
            if 'name' in vals:
                vals['name'] = ' '.join((vals['name'] or '').split())
                if not catalog_key(vals['name']):
                    raise ValidationError('Enter a non-empty fabric catalog name.')
                vals['normalized_catalog_name'] = catalog_key(vals['name'])
            for record in self:
                if self._equivalent({'name': vals.get('name', record.name), 'aliases': vals.get('aliases', record.aliases)}, excluding=record):
                    raise ValidationError('An equivalent name or alias already exists. Reuse that entry.')
        return super().write(vals)

    @api.model
    def name_search(self, name='', domain=None, operator='ilike', limit=100):
        name = ' '.join((name or '').split())
        domain = list(domain or [])
        if name:
            domain += ['|', ('name', operator, name), ('aliases', operator, name)]
        return [(r.id, r.display_name) for r in self.search(domain, limit=limit, order='name')]

    @api.model
    def _initialize_catalog(self, records):
        self.check_access('create')
        self._catalog_lock()
        for values in records:
            existing = self._equivalent(values)
            if not existing:
                self.create(values)
                continue
            # Enrich aliases only; never rename, reactivate or reclassify existing entries.
            additions = []
            for alias in [values['name']] + re.split(r'[\n,]', values.get('aliases') or ''):
                if alias and catalog_key(alias) not in existing._catalog_keys() and not self._equivalent({'name': alias}, excluding=existing):
                    additions.append(alias)
            if additions and not self._equivalent({'name': existing.name, 'aliases': existing.aliases}, excluding=existing):
                existing.write({'aliases': '\n'.join(filter(None, [existing.aliases] + additions))})


class TailoringFabricBrand(models.Model):
    _name = 'tailoring.fabric.brand'
    _inherit = 'tailoring.fabric.catalog.mixin'
    _description = 'Fabric Brand'
    _order = 'name'

    @api.model
    def _seed_fabric_catalog(self):
        self._initialize_catalog(starter_records(BRANDS_MALE, BRANDS_FEMALE, BRANDS_GENERAL, BRAND_ALIASES))

    @api.model
    def _seed_pakistani_catalog(self):
        return self._seed_fabric_catalog()


class TailoringFabricTypeCatalog(models.Model):
    _name = 'tailoring.fabric.type'
    _inherit = ['tailoring.fabric.type', 'tailoring.fabric.catalog.mixin']
    _order = 'name'

    @api.model
    def _seed_fabric_catalog(self):
        self._initialize_catalog(starter_records(TYPES_MALE, TYPES_FEMALE, TYPES_GENERAL, TYPE_ALIASES))

    @api.model
    def _seed_pakistani_catalog(self):
        return self._seed_fabric_catalog()


class TailoringFabricBrandSelection(models.Model):
    _inherit = 'tailoring.order.line.fabric'

    brand_id = fields.Many2one('tailoring.fabric.brand', string='Fabric Brand', ondelete='restrict')
    listing_fabric_name = fields.Char(string='Displayed Fabric Name', compute='_compute_listing_fabric_name')

    @api.depends('brand_id.name', 'fabric_name', 'product_id.display_name')
    def _compute_listing_fabric_name(self):
        for record in self:
            record.listing_fabric_name = record.brand_id.name or record.fabric_name or record.product_id.display_name or ''

    @api.onchange('brand_id')
    def _onchange_brand_id(self):
        if self.brand_id:
            self.fabric_name = self.brand_id.name
