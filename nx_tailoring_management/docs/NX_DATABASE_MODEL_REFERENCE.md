# Database model reference

Audit date: 2026-11-15. Candidate `19.0.2.0.42`, uncommitted approved repairs over `a7c376d`. Documentation audit only: no business logic/test expectations changed. Source locations are relative to module root. Source inspection is not runtime proof; test evidence and limits are stated separately.

29 distinct model names declared with `_name` (including abstract/transient declarations), 7 additional inherited model targets. This is not a count of SQL tables: abstract models have no table, inherited classes share models, and Odoo supplies inherited fields.

Core ownership: customer → order → garment line → measurement/style/fabric → cutting history. Reusable master definitions/profiles are distinct from order data. Orders reference standard invoices; payments/reconciliations use standard Accounting. See every field declaration below for actual inverse names and deletion policies. Omitted ORM options retain Odoo defaults/inherited attributes; these are declaration excerpts, not a claimed live-registry schema.

## account.move

`models/account_move.py:5` — `AccountMove`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| tailoring_order_id | fields.Many2one('tailoring.order', string='Tailoring Order', readonly=True, copy=False, ondelete='restrict', check_company=True, help='Linked tailoring order reference.') | 8 |
| _active_tailoring_invoice_unique | models.UniqueIndex("(tailoring_order_id) WHERE tailoring_order_id IS NOT NULL AND state != 'cancel'", 'Only one active accounting document may be linked to a tailoring order.') | 18 |

## account.move.line

`models/account_move.py:60` — `AccountMoveLine`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| tailoring_line_id | fields.Many2one('tailoring.order.line', string='Tailoring Order Line', copy=False, ondelete='set null', index=True, help='Linked tailoring garment order line.') | 63 |

## account.payment

`models/receive_payment.py:102` — `TailoringReceiptPayment`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| tailoring_receipt_token | fields.Char(copy=False, readonly=True, index=True) | 105 |
| _tailoring_receipt_token_unique | models.Constraint('UNIQUE(tailoring_receipt_token)', 'This receipt has already been registered.') | 106 |

## account.payment.register

`models/receive_payment.py:121` — `TailoringPaymentRegister`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| tailoring_created_payment_ids | fields.Many2many('account.payment', readonly=True, copy=False) | 124 |

## res.company

`models/receipt_logo.py:6` — `ReceiptCompanyLogo`, extends model.

`models/receive_payment.py:86` — `TailoringReceiptCompany`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| tailoring_receipt_journal_id | fields.Many2one('account.journal', string='Automatic Receipt Journal', check_company=True, domain="[('company_id', '=', id), ('type', 'in', ['cash', 'bank'])]") | 89 |

## res.config.settings

`models/receive_payment.py:94` — `TailoringReceiptSettings`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| tailoring_receipt_journal_id | fields.Many2one(related='company_id.tailoring_receipt_journal_id', readonly=False, domain="[('company_id', '=', company_id), ('type', 'in', ['cash', 'bank'])]") | 97 |

`models/res_config_settings.py:5` — `ResConfigSettings`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| default_tailor_id | fields.Many2one('tailoring.tailor', string='Default Assigned Tailor', default_model='tailoring.order.line', domain="[('active', '=', True)]", help='Default tailor automatically selected when creating garment order lines.') | 8 |
| tailoring_currency_id | fields.Many2one('res.currency', string='Tailoring Currency', domain="[('active', '=', True)]", help='Default currency for new orders in this company. Existing orders and accounting currencies are preserved.') | 16 |

## res.partner

`models/customer_history.py:25` — `Customer`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| is_tailoring_customer | fields.Boolean(string='Tailoring Customer', index=True, copy=False) | 28 |
| tailoring_customer_id | fields.Char(string='Customer ID', compute='_compute_tailoring_phone', store=True, index=True) | 29 |
| tailoring_phone_key | fields.Char(compute='_compute_tailoring_phone', store=True, index=True) | 30 |
| tailoring_department | fields.Selection([('gents', 'Gents'), ('ladies', 'Ladies'), ('both', 'Both')], string='Department Preference') | 31 |
| tailoring_order_ids | fields.One2many('tailoring.order', 'partner_id', string='Order History', context=HISTORY_CONTEXT) | 32 |
| tailoring_profile_ids | fields.One2many('tailoring.customer.measurement.profile', 'partner_id', string='Measurement Revisions') | 33 |
| tailoring_order_count | fields.Integer(string='Total Orders', compute='_compute_tailoring_history') | 34 |
| tailoring_suit_count | fields.Integer(string='Total Suit Sets', compute='_compute_tailoring_history') | 35 |
| tailoring_garment_count | fields.Integer(string='Total Individual Garments', compute='_compute_tailoring_history') | 36 |
| tailoring_active_count | fields.Integer(string='Active Orders', compute='_compute_tailoring_history') | 37 |
| tailoring_pending_count | fields.Integer(string='Pending Orders', compute='_compute_tailoring_history') | 38 |
| tailoring_stitching_count | fields.Integer(string='Currently Stitching', compute='_compute_tailoring_history') | 39 |
| tailoring_done_count | fields.Integer(string='Completed Orders', compute='_compute_tailoring_history') | 40 |
| tailoring_delivered_count | fields.Integer(string='Delivered Orders', compute='_compute_tailoring_history') | 41 |
| tailoring_cancelled_count | fields.Integer(string='Cancelled Orders', compute='_compute_tailoring_history') | 42 |
| tailoring_profile_count | fields.Integer(string='Measurement Profiles', compute='_compute_tailoring_history') | 43 |
| tailoring_latest_order_id | fields.Many2one('tailoring.order', string='Latest Order', compute='_compute_tailoring_history', search='_search_tailoring_latest_order_id') | 44 |
| tailoring_latest_order_state | fields.Selection(selection=lambda self: self.env['tailoring.order']._fields['state'].selection, string='Latest Order Status', compute='_compute_tailoring_history', search='_search_tailoring_latest_order_state', readonly=True) | 50 |
| tailoring_latest_profile_ids | fields.Many2many('tailoring.customer.measurement.profile', string='Latest Measurements', compute='_compute_tailoring_history') | 57 |
| tailoring_currency_id | fields.Many2one('res.currency', compute='_compute_tailoring_history') | 59 |
| tailoring_total_ordered | fields.Monetary(string='Total Amount Ordered', currency_field='tailoring_currency_id', compute='_compute_tailoring_history') | 60 |
| tailoring_total_paid | fields.Monetary(string='Total Settled (Accounting)', currency_field='tailoring_currency_id', compute='_compute_tailoring_history') | 61 |
| tailoring_cash_paid | fields.Monetary(string='Total Amount Paid', currency_field='tailoring_currency_id', compute='_compute_tailoring_history') | 62 |
| tailoring_outstanding | fields.Monetary(string='Outstanding Posted Invoices', currency_field='tailoring_currency_id', compute='_compute_tailoring_history') | 63 |
| tailoring_remaining_balance | fields.Monetary(string='Remaining Balance', currency_field='tailoring_currency_id', compute='_compute_tailoring_history') | 64 |
| tailoring_invoice_count | fields.Integer(string='Tailoring Invoices', compute='_compute_tailoring_history') | 65 |
| tailoring_payment_count | fields.Integer(string='Tailoring Payments', compute='_compute_tailoring_history') | 66 |

`models/customer_phone.py:29` — `TailoringPhoneContact`, extends model.

## tailoring.customer.measurement.profile

`models/customer_measurements.py:11` — `CustomerMeasurementProfile`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| name | fields.Char(required=True, readonly=True) | 17 |
| partner_id | fields.Many2one('res.partner', required=True, ondelete='restrict', index=True, readonly=True) | 18 |
| garment_type_id | fields.Many2one('tailoring.garment.type', required=True, ondelete='restrict', index=True, readonly=True) | 19 |
| gender | fields.Selection([('gents', 'Gents'), ('ladies', 'Ladies'), ('both', 'Both')], required=True, readonly=True) | 20 |
| measurement_profile_id | fields.Many2one('tailoring.measurement.template', ondelete='restrict', readonly=True) | 21 |
| source_line_id | fields.Many2one('tailoring.order.line', required=False, ondelete='set null', readonly=True) | 22 |
| company_id | fields.Many2one('res.company', required=True, readonly=True, default=lambda self: self.env.company, index=True) | 23 |
| source_order_reference | fields.Char(readonly=True) | 25 |
| values_snapshot | fields.Json(required=True, readonly=True) | 26 |
| measurement_summary | fields.Text(compute='_compute_summary') | 27 |
| active | fields.Boolean(string='Active', default=True) | 28 |
| row_number | fields.Integer(string='#', compute='_compute_row_number') | 29 |
| style_name | fields.Char(string='Style', compute='_compute_table_fields') | 30 |
| chest_val | fields.Char(string='Chest', compute='_compute_table_fields') | 31 |
| length_val | fields.Char(string='Length', compute='_compute_table_fields') | 32 |
| waist_val | fields.Char(string='Waist', compute='_compute_table_fields') | 33 |
| last_updated | fields.Char(string='Last Updated', compute='_compute_table_fields') | 34 |
| created_by_name | fields.Char(string='Created By', compute='_compute_table_fields') | 35 |
| status_label | fields.Char(string='Status', compute='_compute_table_fields') | 36 |

`models/shirt_classic.py:144` — `ShirtClassicCustomerProfile`, extends model.

## tailoring.cutter

`models/tailoring_cutter.py:4` — `TailoringCutter`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| name | fields.Char(string='Cutter Name', required=True, index=True) | 10 |
| code | fields.Char(string='Cutter Reference / ID', readonly=True, copy=False, default='New') | 16 |
| phone | fields.Char(string='Phone Number') | 23 |
| street | fields.Char(string='Street Address') | 27 |
| street2 | fields.Char(string='Street Address 2') | 31 |
| city | fields.Char(string='City') | 35 |
| specialization | fields.Selection([('gents', 'Gents Cutter'), ('ladies', 'Ladies Cutter'), ('both', 'Both (Gents & Ladies)')], string='Specialization', default='both', required=True) | 39 |
| active | fields.Boolean(string='Active', default=True) | 45 |
| notes | fields.Text(string='Notes', help='Workshop details, cutting table, knife/scissor preferences, availability...') | 50 |

## tailoring.delivered.protection

`models/delivered_protection.py:7` — `DeliveredRecordProtection`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| delivery_locked | fields.Boolean(compute='_compute_delivery_locked') | 11 |

## tailoring.fabric.brand

`models/fabric_catalog.py:106` — `TailoringFabricBrand`, declares model.

## tailoring.fabric.catalog.mixin

`models/fabric_catalog.py:16` — `FabricCatalogMixin`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| name | fields.Char(required=True) | 20 |
| gender_suitability | fields.Selection([('male', 'Gents'), ('female', 'Ladies'), ('both', 'Both')], string='Gender Suitability', default='both', required=True) | 21 |
| aliases | fields.Text(help='Alternative names, separated by newlines or commas.') | 27 |
| active | fields.Boolean(default=True) | 28 |
| normalized_catalog_name | fields.Char(readonly=True, copy=False, index=True) | 29 |
| _catalog_name_unique | models.Constraint('UNIQUE(normalized_catalog_name)', 'An equivalent catalog name already exists. Refresh and select the existing entry.') | 30 |

## tailoring.fabric.color

`models/fabric_management.py:65` — `TailoringFabricColor`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| name | fields.Char(string='Color Name', required=True, translate=True) | 70 |
| color_code | fields.Char(string='HEX Color Code', help='e.g. #FFFFFF for White') | 71 |
| sequence | fields.Integer(string='Sequence', default=10) | 72 |
| active | fields.Boolean(string='Active', default=True) | 73 |
| _name_uniq | models.Constraint('UNIQUE(name)', 'Color Name must be unique.') | 75 |

## tailoring.fabric.cutting.history

`models/fabric_management.py:579` — `TailoringFabricCuttingHistory`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| fabric_line_id | fields.Many2one('tailoring.order.line.fabric', string='Fabric Component', required=True, ondelete='cascade', index=True) | 584 |
| order_line_id | fields.Many2one('tailoring.order.line', related='fabric_line_id.order_line_id', string='Garment Order Line', store=True, readonly=True) | 591 |
| order_id | fields.Many2one('tailoring.order', related='fabric_line_id.order_id', string='Tailoring Order', store=True, readonly=True) | 598 |
| cutter_id | fields.Many2one('tailoring.cutter', string='Responsible Cutter', required=True, ondelete='restrict') | 605 |
| cutting_date | fields.Datetime(string='Cutting Date', default=fields.Datetime.now, required=True) | 611 |
| cutting_status | fields.Selection([('pending', 'Pending'), ('in_progress', 'In Progress'), ('completed', 'Completed')], string='Cutting Status', default='completed', required=True) | 616 |
| confirmed_by_id | fields.Many2one('res.users', string='Confirmed By', default=lambda self: self.env.user, readonly=True) | 622 |
| notes | fields.Text(string='Cutting Notes / Instructions', required=False, help='Optional cutting notes and instructions recorded during cutting confirmation.') | 628 |

## tailoring.fabric.length.preset

`models/fabric_management.py:174` — `TailoringFabricLengthPreset`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| length | fields.Float(string='Length', digits=(16, 2), required=True) | 179 |
| unit | fields.Selection([('meter', 'Meter'), ('yard', 'Yard')], string='Unit', default='meter', required=True) | 180 |
| name | fields.Char(string='Preset Name', compute='_compute_name', store=True) | 184 |
| sequence | fields.Integer(string='Sequence', default=10) | 185 |
| active | fields.Boolean(string='Active', default=True) | 186 |

## tailoring.fabric.pattern

`models/fabric_management.py:144` — `TailoringFabricPattern`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| name | fields.Char(string='Pattern Name', required=True, translate=True) | 149 |
| description | fields.Text(string='Description') | 150 |
| sequence | fields.Integer(string='Sequence', default=10) | 151 |
| active | fields.Boolean(string='Active', default=True) | 152 |
| _name_uniq | models.Constraint('UNIQUE(name)', 'Pattern Name must be unique.') | 154 |

## tailoring.fabric.type

`models/fabric_catalog.py:121` — `TailoringFabricTypeCatalog`, declares model.

`models/fabric_management.py:15` — `TailoringFabricType`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| name | fields.Char(string='Fabric Type', required=True, translate=True) | 20 |
| common_usage | fields.Char(string='Common Usage') | 21 |
| description | fields.Text(string='Description') | 22 |
| sequence | fields.Integer(string='Sequence', default=10) | 23 |
| active | fields.Boolean(string='Active', default=True) | 24 |
| _name_uniq | models.Constraint('UNIQUE(name)', 'Fabric Type name must be unique.') | 26 |

## tailoring.fabric.width.preset

`models/fabric_management.py:217` — `TailoringFabricWidthPreset`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| width | fields.Float(string='Width', digits=(16, 2), required=True) | 222 |
| unit | fields.Selection([('inch', 'Inches'), ('cm', 'Centimeters')], string='Unit', default='inch', required=True) | 223 |
| name | fields.Char(string='Preset Name', compute='_compute_name', store=True) | 227 |
| sequence | fields.Integer(string='Sequence', default=10) | 228 |
| active | fields.Boolean(string='Active', default=True) | 229 |

## tailoring.garment.fabric.requirement

`models/fabric_management.py:260` — `TailoringGarmentFabricRequirement`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| garment_type_id | fields.Many2one('tailoring.garment.type', string='Garment Type', required=True, ondelete='cascade') | 266 |
| gender | fields.Selection(related='garment_type_id.gender', string='Department / Gender', readonly=True) | 272 |
| component_name | fields.Char(string='Fabric Reference', required=True, help='e.g. Main Fabric, Shirt Fabric, Trouser / Shalwar Fabric, Dupatta Fabric, Outer Fabric, Lining Fabric') | 277 |
| suggested_length | fields.Float(string='Suggested Length', digits=(16, 2), required=True, default=4.0) | 282 |
| length_unit | fields.Selection([('meter', 'Meter'), ('yard', 'Yard')], string='Length Unit', default='meter', required=True) | 288 |
| calculation_basis | fields.Selection([('per_garment', 'Per Garment'), ('per_line', 'Total for Garment Order Line')], string='Calculation Basis', default='per_garment', required=True, help='Whether suggested fabric length multiplies with garment line quantity.') | 292 |
| width_preset_id | fields.Many2one('tailoring.fabric.width.preset', string='Width Preset', help='Nominal or typical width preset for this requirement.') | 297 |
| min_width | fields.Float(string='Minimum Width', digits=(16, 2), default=36.0, help='Acceptable width or minimum fabric width in inches.') | 302 |
| max_width | fields.Float(string='Maximum Width', digits=(16, 2), default=60.0, help='Maximum acceptable fabric width in inches.') | 308 |
| width_unit | fields.Selection([('inch', 'Inches'), ('cm', 'Centimeters')], string='Width Unit', default='inch', required=True) | 314 |
| compatible_fabric_type_ids | fields.Many2many('tailoring.fabric.type', string='Compatible Fabric Types', help='Fabric types commonly used for this component (e.g. Cotton, Wash & Wear, Silk, Suiting).') | 318 |
| size_category | fields.Selection([('all', 'All Sizes / Regular'), ('small', 'Small / Medium'), ('large', 'Large / Plus Size')], string='Size Category', default='all') | 323 |
| notes | fields.Text(string='Tailoring Notes', help='Notes on shrinkage, pattern matching, sleeve types, or extra fabric needed.') | 328 |
| sequence | fields.Integer(string='Sequence', default=10) | 332 |
| active | fields.Boolean(string='Active', default=True) | 333 |

## tailoring.garment.type

`models/customer_history.py:397` — `GarmentType`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| counts_as_suit | fields.Boolean(string='Counts as a Suit Set', help='Count each ordered quantity as one complete suit set. Independent of individual garment quantity.') | 399 |

`models/department_measurement.py:6` — `GarmentType`, extends model.

`models/garment_type.py:8` — `GarmentType`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| name | fields.Char(string='Garment Name', required=True) | 13 |
| gender | fields.Selection([('gents', 'Gents'), ('ladies', 'Ladies'), ('both', 'Both')], string='Gender / Department', required=True) | 18 |
| product_id | fields.Many2one('product.product', string='Stitching Service Product', domain="[('type', '=', 'service')]", help='Service product used for invoicing this garment.') | 25 |
| description | fields.Text(string='Description') | 32 |
| active | fields.Boolean(string='Active', default=True) | 36 |
| measurement_diagram | fields.Image(string='Measurement Diagram', max_width=1920, max_height=1920, help='Technical measurement diagram for this garment.') | 41 |
| measurement_guide_image | fields.Image(string='Measurement Guide Image', max_width=1920, max_height=1920, attachment=True, help='Upload an image that will be displayed in the Tailoring Order Measurement Guide. If empty, the system will use the default garment image.') | 48 |
| measurement_guide_image_filename | fields.Char(string='Measurement Guide Image Filename') | 56 |
| has_configured_guide_image | fields.Boolean(string='Custom Guide', default=False, store=True, help='Toggle to enable or disable custom measurement guide diagram for this garment.') | 74 |
| guide_image_filename | fields.Char(string='Default Guide', compute='_compute_guide_image_filename', store=True, readonly=False, help='Standard static measurement guide image filename inside static/src/img/.') | 81 |
| kanban_image_url | fields.Char(string='Kanban Image URL', compute='_compute_kanban_image_url', help='Resolved image URL for kanban cards.') | 89 |
| has_custom_diagram | fields.Boolean(string='Has Custom Diagram', default=False, help='True when an administrator explicitly uploaded a custom measurement diagram for this garment.') | 95 |
| style_option_ids | fields.Many2many('tailoring.style.option', 'tailoring_garment_type_tailoring_style_option_rel', 'tailoring_garment_type_id', 'tailoring_style_option_id', string='Style Options') | 101 |
| style_option_count | fields.Integer(string='Style Options Count', compute='_compute_style_option_count') | 108 |
| duplicate_canonical_id | fields.Many2one('tailoring.garment.type', compute='_compute_duplicate_review', groups='base.group_system,nx_tailoring_management.group_tailoring_manager') | 131 |
| duplicate_review | fields.Text(compute='_compute_duplicate_review', groups='base.group_system,nx_tailoring_management.group_tailoring_manager') | 132 |
| duplicate_archive_allowed | fields.Boolean(compute='_compute_duplicate_review', groups='base.group_system,nx_tailoring_management.group_tailoring_manager') | 133 |
| measurement_type_ids | fields.Many2many('tailoring.measurement.type', 'tailoring_garment_measurement_rel', 'garment_type_id', 'measurement_type_id', string='Required Measurements') | 334 |
| fabric_requirement_ids | fields.One2many('tailoring.garment.fabric.requirement', 'garment_type_id', string='Fabric Requirements') | 342 |

`models/measurement_template.py:838` — `GarmentType`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| measurement_template_ids | fields.Many2many('tailoring.measurement.template', 'tailoring_garment_template_rel', 'garment_type_id', 'template_id', string='Measurement Templates') | 841 |
| template_measurement_type_ids | fields.Many2many('tailoring.measurement.type', 'tailoring_garment_managed_measurement_rel', 'garment_type_id', 'measurement_type_id', copy=False) | 845 |
| measurement_templates_initialized | fields.Boolean(default=False, copy=False) | 847 |

## tailoring.measurement.group

`models/measurement_template.py:7` — `MeasurementGroup`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| name | fields.Char(required=True, string='English Heading') | 12 |
| urdu_label | fields.Char(string='Urdu Heading') | 13 |
| sequence | fields.Integer(default=10) | 14 |
| active | fields.Boolean(default=True) | 15 |

## tailoring.measurement.history.wizard

`wizard/measurement_history_wizard.py:5` — `MeasurementHistoryWizard`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| order_line_id | fields.Many2one('tailoring.order.line', required=True, ondelete='cascade') | 9 |
| source_line_id | fields.Many2one('tailoring.order.line', compute='_compute_source') | 10 |
| measurement_line_ids | fields.One2many(related='source_line_id.measurement_line_ids', readonly=True) | 11 |

## tailoring.measurement.line

`models/classic_interface.py:558` — `ClassicMeasurement`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| classic_row | fields.Char(compute='_compute_classic_row') | 561 |
| measurement_2 | fields.Char(string='Measurement 2', copy=True, trim=False) | 564 |
| measurement_3 | fields.Char(string='Measurement 3 (in)', copy=True) | 565 |

`models/delivered_protection.py:65` — `ProtectedMeasurement`, declares model.

`models/garment_measurement_line.py:5` — `GarmentMeasurementLine`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| order_line_id | fields.Many2one('tailoring.order.line', string='Garment Order Line', required=True, ondelete='cascade') | 10 |
| measurement_type_id | fields.Many2one('tailoring.measurement.type', string='Measurement', required=True, ondelete='restrict') | 17 |
| value | fields.Float(string='Measurement Value', required=True, digits=(10, 2), default=0.0) | 24 |
| unit | fields.Selection(related='measurement_type_id.unit', string='Unit', readonly=True) | 31 |

`models/measurement_value.py:75` — `GarmentMeasurementLine`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| value | fields.Float(string='Measurement Value', required=True, digits=(16, 4), default=0.0) | 78 |
| value_display | fields.Char(string='Measurement Display', compute='_compute_value_display', help='Formatted measurement value (e.g. 40 1/2 for 40.5, 40 for 40.00). Original numeric value is unchanged.') | 79 |
| inch_value | fields.Float(string='Measurement (in)', compute='_compute_inch_value', inverse='_inverse_inch_value', digits=(16, 2), help='Inches; edits round to two decimals. Recorded units and historical precision are preserved.') | 83 |
| input_text | fields.Char(copy=True, string='Entered Measurement') | 88 |
| input_unit | fields.Selection([('inch', 'Inches'), ('cm', 'Centimeters')], copy=True) | 89 |
| value_input | fields.Char(compute='_compute_measurement_inputs', inverse='_inverse_value_input', string='Measurement') | 90 |
| inch_input | fields.Char(compute='_compute_measurement_inputs', inverse='_inverse_inch_input', string='Measurement (in)') | 91 |
| unit | fields.Selection([('inch', 'Inches'), ('cm', 'Centimeters')], related=False, store=True, readonly=True, string='Recorded Unit') | 176 |
| template_line_id | fields.Many2one('tailoring.measurement.template.line', ondelete='set null', index=True) | 177 |
| group_id | fields.Many2one('tailoring.measurement.group', ondelete='restrict', readonly=True) | 178 |
| label_snapshot | fields.Char(readonly=True) | 179 |
| urdu_snapshot | fields.Char(readonly=True) | 180 |
| group_name_snapshot | fields.Char(readonly=True) | 181 |
| group_urdu_snapshot | fields.Char(readonly=True) | 182 |
| selected | fields.Boolean(string='Selected', default=True, help='Show this measurement for entry. Unchecking keeps its recorded value. Selection is saved with this garment line.') | 183 |
| measurement_label | fields.Char(compute='_compute_presentation') | 187 |
| measurement_urdu | fields.Char(compute='_compute_presentation') | 188 |
| measurement_group | fields.Char(compute='_compute_presentation') | 189 |
| measurement_group_urdu | fields.Char(compute='_compute_presentation') | 190 |
| measurement_required | fields.Boolean(compute='_compute_presentation') | 191 |
| measurement_help | fields.Text(compute='_compute_presentation') | 192 |
| measurement_sequence | fields.Integer(compute='_compute_presentation') | 193 |
| measurement_key | fields.Char(compute='_compute_presentation') | 194 |
| measurement_applicable | fields.Boolean(compute='_compute_presentation') | 195 |
| _template_entry_unique | models.Constraint('UNIQUE(order_line_id, template_line_id)', 'This component measurement already exists on this garment line.') | 197 |

`models/pant_classic.py:146` — `PantClassicMeasurement`, extends model.

`models/shirt_classic.py:99` — `ShirtClassicMeasurement`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| classic_english_label | fields.Char(related='template_line_id.classic_english_label') | 102 |
| classic_urdu_label | fields.Char(related='template_line_id.classic_urdu_label') | 103 |
| classic_sequence | fields.Integer(related='template_line_id.classic_sequence') | 104 |

`models/style_order.py:301` — `GarmentMeasurementLine`, extends model.

## tailoring.measurement.template

`models/measurement_template.py:18` — `MeasurementTemplate`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| name | fields.Char(required=True, copy=False) | 23 |
| gender | fields.Selection([('gents', 'Gents'), ('ladies', 'Ladies'), ('both', 'Both')], default='both', required=True) | 24 |
| default_unit | fields.Selection([('inch', 'Inches'), ('cm', 'Centimeters')], default='inch', required=True) | 25 |
| sequence | fields.Integer(default=10) | 26 |
| active | fields.Boolean(default=True) | 27 |
| alias_names | fields.Text(string='Automatic Garment Names', copy=False, help='One exact garment name per line. No substring matching.') | 28 |
| selection_profile | fields.Boolean(string='Use Checked Measurement Defaults', default=False, help='Use each definition’s Default Checked setting. Additional manually configured definitions start unchecked.') | 29 |
| line_ids | fields.One2many('tailoring.measurement.template.line', 'template_id', copy=True, string='Measurement Definitions') | 33 |
| garment_type_ids | fields.Many2many('tailoring.garment.type', 'tailoring_garment_template_rel', 'template_id', 'garment_type_id', string='Applicable Garments', copy=False) | 34 |

`models/pant_classic.py:114` — `PantClassicConfiguration`, extends model.

`models/shirt_classic.py:117` — `ShirtClassicConfiguration`, extends model.

## tailoring.measurement.template.line

`models/measurement_template.py:758` — `MeasurementTemplateLine`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| template_id | fields.Many2one('tailoring.measurement.template', required=True, ondelete='cascade', index=True) | 763 |
| group_id | fields.Many2one('tailoring.measurement.group', required=True, ondelete='restrict') | 764 |
| measurement_type_id | fields.Many2one('tailoring.measurement.type', required=True, ondelete='restrict') | 765 |
| english_label | fields.Char(required=True) | 766 |
| urdu_label | fields.Char() | 767 |
| help_text | fields.Text() | 768 |
| sequence | fields.Integer(default=10) | 769 |
| required | fields.Boolean(default=False) | 770 |
| default_checked | fields.Boolean(string='Default Checked', default=True, help='Initially show this measurement on new garment lines. Independent of Required. Existing selections are preserved.') | 771 |
| active | fields.Boolean(default=True) | 775 |
| unit | fields.Selection([('inch', 'Inches'), ('cm', 'Centimeters')], required=True, default='inch') | 776 |
| legacy_names | fields.Text(help='Exact historical labels that unambiguously belong to this component.') | 777 |
| _component_definition_unique | models.Constraint('UNIQUE(template_id, group_id, measurement_type_id)', 'This measurement already exists in this template component.') | 779 |

`models/shirt_classic.py:91` — `ShirtClassicTemplateLine`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| classic_english_label | fields.Char(string='Classic English Label') | 94 |
| classic_urdu_label | fields.Char(string='Classic Urdu Label') | 95 |
| classic_sequence | fields.Integer(string='Classic Sequence', default=0) | 96 |

## tailoring.measurement.type

`models/measurement_template.py:822` — `MeasurementType`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| urdu_label | fields.Char(string='Urdu Label') | 825 |
| help_text | fields.Text(string='Measurement Help') | 826 |

`models/measurement_type.py:4` — `MeasurementType`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| name | fields.Char(string='Measurement Name', required=True) | 9 |
| unit | fields.Selection([('inch', 'Inches'), ('cm', 'Centimeters')], string='Unit', required=True, default='inch') | 14 |
| active | fields.Boolean(string='Active', default=True) | 19 |

## tailoring.order

`models/classic_interface.py:529` — `ClassicOrderSave`, extends model.

`models/customer_history.py:409` — `TailoringOrder`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| partner_id | fields.Many2one(readonly=False) | 412 |
| company_id | fields.Many2one('res.company', default=lambda self: self.env.company, required=True, readonly=True, index=True) | 413 |
| customer_garment_count | fields.Integer(string='Garment Quantity', compute='_compute_customer_quantities', store=True) | 414 |
| customer_suit_count | fields.Integer(string='Suit Sets', compute='_compute_customer_quantities', store=True) | 415 |

`models/customer_phone.py:7` — `TailoringPhoneOrder`, extends model.

`models/department_measurement.py:46` — `TailoringOrder`, extends model.

`models/fabric_management.py:1661` — `TailoringOrder`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| selected_order_line_id | fields.Many2one('tailoring.order.line', string='Garment Line', domain="[('order_id', '=', id)]", compute='_compute_selected_order_line_id', store=True, readonly=False, copy=False, help='Select a garment order line to view and edit its fabric details.') | 1664 |
| selected_fabric_line_id | fields.Many2one('tailoring.order.line.fabric', string='Fabric Component', domain="[('order_line_id', '=', selected_order_line_id)]", compute='_compute_selected_fabric_line_id', store=True, readonly=False, help='Select the active fabric component to view and edit in the details panel.') | 1674 |
| selected_line_has_requirement | fields.Boolean(related='selected_order_line_id.has_fabric_requirement', readonly=True) | 1683 |
| selected_line_fabric_count | fields.Integer(related='selected_order_line_id.fabric_component_count', readonly=True) | 1687 |
| active_fabric_name | fields.Char(related='selected_fabric_line_id.name', readonly=False) | 1695 |
| active_fabric_source | fields.Selection(related='selected_fabric_line_id.fabric_source', readonly=False) | 1696 |
| active_fabric_type_id | fields.Many2one(string='Selected Component Fabric Type', related='selected_fabric_line_id.fabric_type_id', readonly=False) | 1697 |
| active_color_id | fields.Many2one(related='selected_fabric_line_id.color_id', readonly=False) | 1698 |
| active_custom_color | fields.Char(related='selected_fabric_line_id.custom_color', readonly=False) | 1699 |
| active_pattern_id | fields.Many2one(related='selected_fabric_line_id.pattern_id', readonly=False) | 1700 |
| active_custom_pattern | fields.Char(related='selected_fabric_line_id.custom_pattern', readonly=False) | 1701 |
| active_length_preset_id | fields.Many2one(related='selected_fabric_line_id.length_preset_id', readonly=False) | 1702 |
| active_length_received | fields.Float(related='selected_fabric_line_id.length_received', readonly=False) | 1703 |
| active_length_unit | fields.Selection(related='selected_fabric_line_id.length_unit', readonly=False) | 1704 |
| active_width_preset_id | fields.Many2one(related='selected_fabric_line_id.width_preset_id', readonly=False) | 1705 |
| active_width | fields.Float(related='selected_fabric_line_id.width', readonly=False) | 1706 |
| active_width_unit | fields.Selection(related='selected_fabric_line_id.width_unit', readonly=False) | 1707 |
| active_condition | fields.Selection(related='selected_fabric_line_id.condition', readonly=False) | 1708 |
| active_photo | fields.Image(related='selected_fabric_line_id.photo', readonly=False) | 1709 |
| active_product_id | fields.Many2one(related='selected_fabric_line_id.product_id', readonly=False) | 1710 |
| active_pos_reference | fields.Char(related='selected_fabric_line_id.pos_reference', readonly=False) | 1711 |
| active_fabric_status | fields.Selection(related='selected_fabric_line_id.status', readonly=False) | 1712 |
| active_suggested_length | fields.Float(related='selected_fabric_line_id.suggested_length', readonly=True) | 1717 |
| active_length_difference | fields.Float(related='selected_fabric_line_id.length_difference', readonly=True) | 1718 |
| active_shortage_warning | fields.Char(related='selected_fabric_line_id.shortage_warning', readonly=True) | 1719 |
| active_cutting_suitability | fields.Selection(related='selected_fabric_line_id.cutting_suitability', readonly=False) | 1720 |
| active_cutting_confirmed | fields.Boolean(related='selected_fabric_line_id.cutting_confirmed', readonly=True) | 1721 |
| active_cutting_confirmed_by | fields.Many2one(related='selected_fabric_line_id.cutting_confirmed_by', readonly=True) | 1722 |
| active_cutting_confirmed_date | fields.Datetime(related='selected_fabric_line_id.cutting_confirmed_date', readonly=True) | 1723 |
| active_cutter_id | fields.Many2one(related='selected_fabric_line_id.cutter_id', readonly=False) | 1724 |
| active_cutting_status | fields.Selection(related='selected_fabric_line_id.cutting_status', readonly=False) | 1725 |
| active_cutting_date | fields.Datetime(related='selected_fabric_line_id.cutting_date', readonly=True) | 1726 |
| active_cutting_notes | fields.Text(related='selected_fabric_line_id.cutting_notes', readonly=False, required=False) | 1727 |
| active_length_used | fields.Float(related='selected_fabric_line_id.length_used', readonly=False) | 1728 |
| active_length_remaining | fields.Float(related='selected_fabric_line_id.length_remaining', readonly=True) | 1729 |
| active_leftover_returned | fields.Boolean(related='selected_fabric_line_id.leftover_returned', readonly=False) | 1730 |
| active_returned_length | fields.Float(related='selected_fabric_line_id.returned_length', readonly=False) | 1731 |
| active_return_date | fields.Date(related='selected_fabric_line_id.return_date', readonly=False) | 1732 |
| active_return_notes | fields.Text(related='selected_fabric_line_id.return_notes', readonly=False) | 1733 |
| fabric_line_ids | fields.One2many('tailoring.order.line.fabric', 'order_id', string='Fabric Components', copy=False) | 1735 |
| registered_fabric_ids | fields.One2many('tailoring.order.line.fabric', 'order_id', string='Registered Fabrics', copy=False) | 1741 |
| fabric_shortage_alert | fields.Char(string='Fabric Shortage Alert', compute='_compute_fabric_alerts') | 1745 |
| has_fabric_shortage | fields.Boolean(string='Has Fabric Shortage', compute='_compute_fabric_alerts') | 1749 |
| fabric_cutting_ready | fields.Boolean(string='All Fabric Ready for Cutting', compute='_compute_fabric_alerts') | 1753 |
| fabric_type_filter_id | fields.Many2one('tailoring.fabric.type', string='Fabric Type', copy=False) | 1772 |
| fabric_color_filter_id | fields.Many2one('tailoring.fabric.color', string='Color', copy=False) | 1773 |
| visible_fabric_line_ids | fields.Many2many('tailoring.order.line.fabric', compute='_compute_visible_fabrics', string='Filtered Fabric Components') | 1774 |
| fabric_required_m | fields.Float(compute='_compute_fabric_summary', digits=(16, 2)) | 1793 |
| fabric_received_m | fields.Float(compute='_compute_fabric_summary', digits=(16, 2)) | 1794 |
| fabric_shortage_m | fields.Float(compute='_compute_fabric_summary', digits=(16, 2)) | 1795 |
| fabric_summary_details | fields.Text(compute='_compute_fabric_summary') | 1796 |
| fabric_readiness | fields.Selection([('pending', 'Pending'), ('review', 'Needs Review'), ('partial', 'Partially Received'), ('short', 'Shortage'), ('ready', 'Ready'), ('unconfigured', 'Requirements Not Configured — Review Required')], compute='_compute_fabric_summary', string='Fabric Readiness') | 1797 |
| cutting_readiness | fields.Selection([('ready', 'Ready'), ('pending', 'Pending')], compute='_compute_cutting_summary', string='Cutting Readiness') | 1869 |
| cutting_summary_details | fields.Text(compute='_compute_cutting_summary', string='Cutting Summary Details') | 1873 |

`models/receive_payment.py:8` — `ReceivePaymentOrder`, extends model.

`models/style_order.py:5` — `TailoringOrder`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| department_warning | fields.Text(compute='_compute_department_warning') | 8 |

`models/tailoring_order.py:27` — `TailoringOrder`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| stitching_started | fields.Boolean(readonly=True, copy=False, default=False) | 32 |
| active | fields.Boolean(default=True, index=True) | 33 |
| company_id | fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, required=True, index=True) | 34 |
| currency_id | fields.Many2one('res.currency', string='Currency', readonly=True, default=lambda self: self._get_tailoring_currency(), help='Currency for tailoring order pricing and payments.') | 41 |
| reset_log_ids | fields.One2many('tailoring.order.reset.log', 'order_id', string='Administrative Reset History', readonly=True, copy=False, groups='base.group_system,nx_tailoring_management.group_tailoring_manager') | 48 |
| name | fields.Char(string='Order Reference', default='New', readonly=True, copy=False, required=True, index=True) | 86 |
| partner_id | fields.Many2one('res.partner', string='Customer Contact', readonly=True, help='Automatically linked from customer details for invoices, receipts and customer history.', ondelete='restrict', copy=False, index=True) | 96 |
| customer_name | fields.Char(string='Customer Name', required=True) | 107 |
| customer_phone | fields.Char(string='Customer Phone', required=True) | 112 |
| customer_id_code | fields.Char(string='Customer ID', compute='_compute_customer_id_code', store=True, readonly=True, index=True, copy=False, help='Last four numeric phone digits. This code is not unique and does not replace the order reference. At least four numeric digits are needed to generate it.') | 117 |
| gender | fields.Selection([('gents', 'Gents'), ('ladies', 'Ladies'), ('both', 'Both')], string='Suit Type', required=True) | 137 |
| garment_type_id | fields.Many2one('tailoring.garment.type', string='Garment Type', required=False, readonly=True, help='Legacy order summary retained for compatibility. Select garments on order lines.') | 147 |
| suit_details | fields.Text(string='Suit Details') | 155 |
| price | fields.Float(string='Stitching Price', required=True, default=0.0, readonly=True, help='Legacy price retained for compatibility. Enter stitching prices on order lines.') | 159 |
| order_date | fields.Date(string='Order Date', default=fields.Date.context_today, required=True, index=True) | 167 |
| delivery_date | fields.Date(string='Delivery Date', required=False, copy=False, help='Confirmed delivery date for the tailoring order.', index=True) | 174 |
| order_line_ids | fields.One2many('tailoring.order.line', 'order_id', string='Garments', copy=True) | 186 |
| auto_garment_filter | fields.Boolean(string='Auto Garment Types (based on Department)', default=True, help='Automatically filter available garment types based on the selected Department (Gents, Ladies, or Both).') | 193 |
| order_line_count | fields.Integer(string='Garments Count', compute='_compute_order_line_count', store=True) | 199 |
| quantity | fields.Integer(string='Quantity', compute='_compute_kanban_details', store=True) | 214 |
| tailor_id | fields.Many2one('tailoring.tailor', string='Assigned Tailor', compute='_compute_kanban_details', store=True) | 220 |
| tailor_name | fields.Char(string='Tailor Name', compute='_compute_kanban_details', store=True) | 227 |
| kanban_garment_summary | fields.Char(compute='_compute_kanban_garment_summary') | 233 |
| kanban_invoice_state | fields.Selection(string='Invoice Posting State', related='invoice_id.state', readonly=True) | 234 |
| is_overdue | fields.Boolean(string='Is Overdue', compute='_compute_is_overdue') | 242 |
| delivered_at | fields.Datetime(string='Actual Delivery Time', readonly=True, copy=False) | 279 |
| state | fields.Selection([('pending', 'Pending'), ('stitching', 'Stitching'), ('done', 'Done'), ('delivered', 'Delivered'), ('cancelled', 'Cancelled')], string='Status', default='pending', group_expand=True, required=True, copy=False, index=True) | 281 |
| measurement_lang | fields.Selection([('ur', 'Urdu'), ('en', 'English')], string='Measurement & Style Language', default='ur') | 308 |
| measurement_readiness | fields.Selection([('pending', 'Pending Measurements'), ('ready', 'Ready')], compute='_compute_measurement_readiness', string='Measurement Readiness') | 313 |
| measurement_summary_details | fields.Text(compute='_compute_measurement_readiness') | 317 |
| amount_total | fields.Monetary(string='Order Total', currency_field='currency_id', compute='_compute_amount_total', store=True) | 479 |
| advance_payment | fields.Monetary(string='Advance Received', currency_field='currency_id', default=0.0) | 486 |
| remaining_balance | fields.Monetary(string='Remaining Balance', currency_field='currency_id', compute='_compute_remaining_balance', store=True) | 492 |
| amount_paid | fields.Monetary(string='Total Amount Paid', currency_field='currency_id', compute='_compute_remaining_balance', store=True, help='Reconciled invoice settlement once posted; recorded advances before posting. Never added together.') | 498 |
| invoice_id | fields.Many2one('account.move', string='Customer Invoice', readonly=True, copy=False, ondelete='restrict', index=True) | 577 |
| invoice_status | fields.Selection(related='invoice_id.payment_state', string='Invoice Payment Status', readonly=True) | 586 |

`pos_integration/tailoring_order.py:5` — `TailoringOrder`, extends model.

## tailoring.order.line

`models/classic_interface.py:172` — `ClassicOrderLine`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| shirt_dobat | fields.Boolean(string='Shirt Dobat') | 175 |
| coat_gala | fields.Selection([('ban', 'Ban Gala'), ('sherwani', 'Sherwani'), ('none', 'None')], compute='_compute_coat_styles', inverse='_inverse_coat_gala') | 177 |
| coat_damn | fields.Selection([('gol', 'Gol Damn'), ('sedha', 'Sedha Damn')], compute='_compute_coat_styles', inverse='_inverse_coat_damn') | 178 |
| coat_style | fields.Selection([('single', 'Single Bress'), ('double', 'Double Bress'), ('none', 'None')], compute='_compute_coat_styles', inverse='_inverse_coat_style') | 179 |
| coat_button_value | fields.Integer(string='Coat Button Value', default=0, copy=True) | 180 |
| coat_buttons | fields.Selection([('1', '1'), ('2', '2'), ('3', '3'), ('4', '4'), ('5', '5'), ('6', '6')], compute='_compute_coat_styles', inverse='_inverse_coat_buttons') | 181 |
| gents_toggle_available | fields.Boolean(compute='_compute_classic_configuration') | 182 |
| wc_gala | fields.Selection([('v', 'V Gala'), ('ban', 'Ban Gala'), ('u', 'U Gala')], compute='_compute_wc_gala', inverse='_inverse_wc_gala') | 183 |
| wc_link_button | fields.Boolean(string='Link Button') | 184 |
| wc_fusing | fields.Boolean(string='Mukamal Fusing Bukram') | 185 |
| wc_sanja_back | fields.Boolean(string='Sanja Back') | 186 |
| wc_inner_pocket | fields.Boolean(string='V ke Andr Pocket') | 187 |
| wc_zip_pocket | fields.Boolean(string='Zip Pocket') | 188 |
| classic_available | fields.Boolean(compute='_compute_classic_configuration') | 189 |
| classic_schema | fields.Json(compute='_compute_classic_configuration') | 190 |
| interface_mode | fields.Selection([('classic', 'Classic'), ('modern', 'Modern')], copy=True) | 192 |
| classic_nokdar_tera | fields.Boolean(string='Nokdar tera') | 193 |
| classic_chalk_asteen | fields.Boolean(string='Chalk Asteen') | 194 |
| classic_kuf_dbl_kaj | fields.Boolean(string='Kuf Dbl Kaj') | 195 |
| classic_large_buttons | fields.Boolean(string='Large Buttons') | 196 |
| classic_kaf_dboty | fields.Boolean(string='Kaf Dboty') | 197 |
| classic_kaj_patti | fields.Boolean(string='Kaj Patti') | 198 |
| classic_btn_dboty | fields.Boolean(string='Btn Dboty') | 199 |
| classic_five_btn | fields.Boolean(string='5 Btn') | 200 |
| classic_no_lbl | fields.Boolean(string='No Lbl') | 201 |
| classic_two_jeb | fields.Boolean(string='2 Jeb') | 202 |
| classic_no_jeb | fields.Boolean(string='No Jeb') | 203 |
| classic_shalwar_zip | fields.Boolean(string='Shalwar Zip') | 204 |
| classic_pocket | fields.Selection([('one', '1 Side Pocket'), ('two', '2 Side Pocket'), ('none', 'None')], string='Side Pockets') | 205 |
| classic_gala | fields.Selection([('gool_bain', 'Gool Bain'), ('sida_bain', 'Sida Bain'), ('half_bain', 'Half Bain'), ('gol_gala', 'Gol Gala'), ('none', 'None')], string='Gala') | 206 |
| classic_cut | fields.Selection([('color', 'Color'), ('american', 'American Cut'), ('english', 'English Cut'), ('french', 'French Cut'), ('none', 'None')], string='Color / Cut') | 207 |
| classic_finish | fields.Selection([('qurta', 'Qurta'), ('sida_daman', 'Sida Daman'), ('none', 'None')], string='Additional Options') | 208 |
| classic_sleeve_design | fields.Char(string='Sleeve Design') | 209 |
| classic_sleeve_size_1 | fields.Char(string='Sleeve Size 1') | 210 |
| classic_sleeve_size_2 | fields.Char(string='Sleeve Size 2') | 211 |
| classic_cuff_design | fields.Char(string='Cuff Design') | 212 |
| classic_cuff_size_1 | fields.Char(string='Cuff Size 1') | 213 |
| classic_cuff_size_2 | fields.Char(string='Cuff Size 2') | 214 |
| classic_button_patti_design | fields.Char(string='Button Patti Design') | 215 |
| classic_button_patti_size_1 | fields.Char(string='Button Patti Size 1') | 216 |
| classic_button_patti_size_2 | fields.Char(string='Button Patti Size 2') | 217 |
| classic_pocket_design | fields.Char(string='Pocket Design') | 218 |
| classic_pocket_size_1 | fields.Char(string='Pocket Size 1') | 219 |
| classic_pocket_size_2 | fields.Char(string='Pocket Size 2') | 220 |

`models/customer_measurements.py:159` — `CustomerOrderLine`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| customer_measurement_revision_id | fields.Many2one('tailoring.customer.measurement.profile', string='Reusable Measurement Source', readonly=True, copy=False, ondelete='restrict') | 162 |

`models/delivered_protection.py:60` — `ProtectedGarment`, declares model.

`models/department_measurement.py:62` — `TailoringOrderLine`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| measurement_profile_id | fields.Many2one('tailoring.measurement.template', string='Measurement Profile', ondelete='restrict', domain="[('id', 'in', available_measurement_profile_ids)]", help='Select a configured profile when the order department or template mapping is ambiguous.') | 65 |
| available_measurement_profile_ids | fields.Many2many('tailoring.measurement.template', compute='_compute_department_configuration') | 70 |
| measurement_configuration_warning | fields.Text(compute='_compute_department_configuration') | 73 |
| measurement_effective_gender | fields.Selection([('gents', 'Gents'), ('ladies', 'Ladies'), ('both', 'Both')], compute='_compute_department_configuration') | 74 |

`models/fabric_management.py:1457` — `TailoringOrderLine`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| fabric_line_ids | fields.One2many('tailoring.order.line.fabric', 'order_line_id', string='Fabric Components', copy=True) | 1460 |
| fabric_component_count | fields.Integer(string='Fabric Components Count', compute='_compute_fabric_component_count', store=True) | 1466 |
| has_fabric_requirement | fields.Boolean(string='Has Fabric Requirement Profile', compute='_compute_has_fabric_requirement') | 1489 |

`models/measurement_value.py:327` — `TailoringOrderLine`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| show_measurement_guide | fields.Boolean(compute='_compute_show_measurement_guide') | 330 |
| gents_measurement_input | fields.Boolean(compute='_compute_gents_measurement_input') | 331 |
| coat_measurement_input | fields.Boolean(compute='_compute_coat_measurement_input') | 332 |
| pant_measurement_input | fields.Boolean(compute='_compute_pant_measurement_input') | 333 |
| shirt_measurement_input | fields.Boolean(compute='_compute_shirt_measurement_input') | 334 |
| garment_guide_image | fields.Char(related='garment_type_id.guide_image_filename', readonly=True) | 335 |
| has_configured_guide_image | fields.Boolean(related='garment_type_id.has_configured_guide_image', readonly=True) | 336 |
| garment_write_date | fields.Datetime(related='garment_type_id.write_date', readonly=True) | 337 |
| garment_has_custom_diagram | fields.Boolean(compute='_compute_garment_has_custom_diagram') | 338 |
| measurement_diagram | fields.Image(related='garment_type_id.measurement_diagram', readonly=True) | 339 |
| measurement_guide_image | fields.Image(related='garment_type_id.measurement_guide_image', readonly=True) | 340 |
| configured_measurement_type_ids | fields.Many2many('tailoring.measurement.type', related=False, compute='_compute_configured_measurement_types') | 406 |

`models/pant_classic.py:6` — `PantClassicOrderLine`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| pant_type | fields.Selection([('plain', 'Plain Pant'), ('single', 'Single Paloi'), ('double', 'Double Paloi')], compute='_compute_pant_choices', inverse='_inverse_pant_type') | 9 |
| pant_bottom_style | fields.Selection([('plain', 'Plain'), ('turn', 'Turn'), ('bell', 'Bell Bottom')], compute='_compute_pant_choices', inverse='_inverse_pant_bottom_style') | 10 |
| pant_cutting | fields.Selection([('sedha', 'Sedha'), ('cross', 'Cross')], copy=True) | 11 |
| pant_quantity_style | fields.Selection([('1', '1'), ('2', '2')], copy=True) | 12 |
| pant_opening_style | fields.Selection([(v, v + '"') for v in ('1', '1.5', '1.75', '2', '2.25')], copy=True) | 13 |
| pant_classic_initialized | fields.Boolean(copy=True) | 14 |

`models/shirt_classic.py:7` — `ShirtClassicOrderLine`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| shirt_measurement_8 | fields.Char(string='Shirt Classic Measurement 8', copy=True) | 10 |
| shirt_classic_initialized | fields.Boolean(copy=True) | 12 |

`models/style_order.py:69` — `TailoringOrderLine`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| style_answer_ids | fields.One2many('tailoring.style.answer', 'order_line_id', copy=True, string='Style Options') | 72 |
| style_setup_requested | fields.Integer(store=False) | 73 |
| configured_measurement_type_ids | fields.Many2many(related='garment_type_id.measurement_type_ids') | 74 |
| save_as_measurement_template | fields.Boolean(string='Save as Customer Measurement Template', copy=False, help='Reuse this garment line as the customer template. Repeated saves update this same record.') | 75 |
| measurement_source_line_id | fields.Many2one('tailoring.order.line', string='Historical Measurement Source', ondelete='set null', copy=False) | 79 |

`models/tailoring_order_line.py:5` — `TailoringOrderLine`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| sequence | fields.Integer(string='#', default=10) | 10 |
| order_id | fields.Many2one('tailoring.order', string='Tailoring Order', required=True, ondelete='cascade', index=True) | 19 |
| partner_id | fields.Many2one('res.partner', string='Customer', related='order_id.partner_id', readonly=True) | 27 |
| order_gender | fields.Selection(related='order_id.gender', string='Order Department', readonly=True) | 34 |
| auto_garment_filter | fields.Boolean(related='order_id.auto_garment_filter', string='Auto Garment Filter', readonly=True) | 40 |
| product_id | fields.Many2one('product.product', string='Stitching Service Product', related='garment_type_id.product_id', readonly=True, store=True) | 46 |
| delivery_date | fields.Date(string='Delivery Date', related='order_id.delivery_date', readonly=True) | 54 |
| garment_type_id | fields.Many2one('tailoring.garment.type', string='Garment Type', required=True, domain="([('active', '=', True)] + ([('gender', 'in', [order_gender, 'both'])] if order_gender in ('gents', 'ladies') else [])) if order_gender else [('id', '=', False)]", help='Active garment types for the selected department and Both are available. Type to search, or use Search More to browse the configured garments.') | 60 |
| measurement_diagram | fields.Image(related='garment_type_id.measurement_diagram', string='Garment Diagram', readonly=True) | 69 |
| tailor_id | fields.Many2one('tailoring.tailor', string='Assigned Tailor', domain="[('active', '=', True)]", default=_default_tailor_id, ondelete='restrict') | 78 |
| currency_id | fields.Many2one('res.currency', string='Currency', related='order_id.currency_id', readonly=True, store=True) | 90 |
| quantity | fields.Integer(string='Quantity', default=1, required=True) | 98 |
| price_unit | fields.Monetary(string='Stitching Price', currency_field='currency_id', default=2200.0, required=True) | 104 |
| is_custom_price | fields.Boolean(string='Is Custom Price', default=False, help='Flag indicating whether a custom stitching price was chosen.') | 111 |
| price_subtotal | fields.Monetary(string='Subtotal', currency_field='currency_id', compute='_compute_subtotal', store=True) | 117 |
| notes | fields.Text(string='Legacy Garment Notes', readonly=True, help='Historical instruction text retained for compatibility; no longer used by order screens or receipts.') | 124 |
| measurement_lang | fields.Selection([('ur', 'Urdu'), ('en', 'English')], string='Measurement & Style Language', default='ur') | 130 |
| measurement_line_ids | fields.One2many('tailoring.measurement.line', 'order_line_id', string='Measurements') | 135 |

## tailoring.order.line.fabric

`models/delivered_protection.py:70` — `ProtectedFabric`, declares model.

`models/fabric_catalog.py:135` — `TailoringFabricBrandSelection`, extends model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| brand_id | fields.Many2one('tailoring.fabric.brand', string='Fabric Brand', ondelete='restrict') | 138 |
| listing_fabric_name | fields.Char(string='Fabric Brand', compute='_compute_listing_fabric_name') | 139 |

`models/fabric_management.py:661` — `TailoringOrderLineFabric`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| sequence | fields.Integer(string='Sequence', default=10) | 666 |
| row_number | fields.Integer(string='#', compute='_compute_row_number') | 667 |
| order_line_id | fields.Many2one('tailoring.order.line', string='Garment Order Line', required=True, ondelete='cascade', index=True) | 678 |
| order_id | fields.Many2one('tailoring.order', string='Tailoring Order', related='order_line_id.order_id', store=True, readonly=True, index=True, ondelete='cascade') | 685 |
| garment_type_id | fields.Many2one('tailoring.garment.type', string='Garment Type', related='order_line_id.garment_type_id', store=True, readonly=True) | 694 |
| name | fields.Char(string='Fabric Reference', required=True, default='Main Fabric', help='e.g. Outer Fabric, Lining Fabric, Shirt Fabric, Trouser Fabric, Dupatta Fabric') | 702 |
| fabric_source | fields.Selection([('customer', 'Customer Provided'), ('store', 'Store Stock'), ('purchased', 'Purchased'), ('shop', 'Store Stock'), ('custom', 'Custom')], string='Fabric Source', default='customer', required=True) | 716 |
| custom_source_name | fields.Char(string='Custom Source Name') | 723 |
| product_id | fields.Many2one('product.product', string='Fabric Name') | 731 |
| fabric_name | fields.Char(string='Fabric Name') | 735 |
| pos_reference | fields.Char(string='POS Receipt / Sale Reference', help='Reference identifier for matching POS sale, ensuring physical receipt is tracked without double stock deductions.') | 754 |
| fabric_type_id | fields.Many2one('tailoring.fabric.type', string='Fabric Type') | 759 |
| color_id | fields.Many2one('tailoring.fabric.color', string='Fabric Color') | 763 |
| color_hex | fields.Char(string='Color Preview', related='color_id.color_code', readonly=True) | 767 |
| color_display | fields.Html(string='Color', compute='_compute_color_display', sanitize=True) | 772 |
| custom_color | fields.Char(string='Custom Color Description') | 785 |
| pattern_id | fields.Many2one('tailoring.fabric.pattern', string='Fabric Pattern') | 788 |
| custom_pattern | fields.Char(string='Custom Pattern / Details') | 792 |
| length_preset_id | fields.Many2one('tailoring.fabric.length.preset', string='Length Preset', help='Select a standard length preset or enter custom received length below.') | 797 |
| suggested_length | fields.Float(string='Recommended Length', digits=(16, 2), default=0.0, help='Configured or suggested fabric requirement.') | 802 |
| length_received | fields.Float(string='Actual Received Length', digits=(16, 2), default=0.0) | 808 |
| length_unit | fields.Selection([('meter', 'm'), ('yard', 'yd')], string='Length Unit', default='meter', required=True) | 813 |
| width_preset_id | fields.Many2one('tailoring.fabric.width.preset', string='Width Preset') | 819 |
| width | fields.Float(string='Fabric Width', digits=(16, 2), default=56.0) | 823 |
| width_unit | fields.Selection([('inch', 'inches'), ('cm', 'cm')], string='Width Unit', default='inch', required=True) | 828 |
| status | fields.Selection([('pending', 'Pending Receipt'), ('received', 'Received'), ('inspecting', 'Under Inspection'), ('ready', 'Ready for Cutting'), ('cutting', 'Cutting Started'), ('used', 'Used'), ('returned', 'Returned to Customer')], string='Fabric Status', default='pending', required=True) | 834 |
| condition | fields.Selection([('good', 'Good / Flawless'), ('minor_defects', 'Minor Defects / Needs Care'), ('stained', 'Stained / Pre-Washed'), ('damaged', 'Damaged / Customer Informed'), ('shrinkage_needed', 'Needs Pre-Shrinking / Tarap')], string='Fabric Condition', default='good', required=True) | 844 |
| cutting_suitability | fields.Selection([('not_reviewed', 'Tailor Confirmation Required'), ('sufficient', 'Sufficient'), ('short', 'Short Fabric'), ('needs_review', 'Needs Review')], string='Cutting Suitability', compute='_compute_suitability', store=True, readonly=False) | 853 |
| shortage_warning | fields.Char(string='Shortage Warning', compute='_compute_suitability', store=True) | 860 |
| length_difference | fields.Float(string='Length Difference', digits=(16, 2), compute='_compute_suitability', store=True, help='Difference between received and suggested length (Received - Suggested).') | 865 |
| cutting_confirmed | fields.Boolean(string='Cutting Confirmed', default=False, help='Cutter has physically reviewed fabric, pattern, and approved cutting.') | 873 |
| cutting_confirmed_by | fields.Many2one('res.users', string='Confirmed By', readonly=True) | 878 |
| cutting_confirmed_date | fields.Datetime(string='Confirmation Date', readonly=True) | 883 |
| cutter_id | fields.Many2one('tailoring.cutter', string='Assigned Cutter', ondelete='restrict', index=True) | 889 |
| cutter_phone | fields.Char(related='cutter_id.phone', string='Cutter Phone', readonly=True) | 895 |
| tailor_id | fields.Many2one('tailoring.tailor', string='Assigned Tailor', ondelete='restrict', index=True) | 900 |
| cutting_status | fields.Selection([('pending', 'Pending'), ('in_progress', 'In Progress'), ('completed', 'Completed')], string='Cutting Status', default='pending', required=True, copy=False) | 906 |
| cutting_date | fields.Datetime(string='Cutting Date', copy=False) | 911 |
| cutting_notes | fields.Text(string='Cutting Notes', required=False, help='Optional pattern notes, adjustments, or cutter instructions.') | 915 |
| cutting_history_ids | fields.One2many('tailoring.fabric.cutting.history', 'fabric_line_id', string='Cutting History', readonly=True) | 920 |
| length_used | fields.Float(string='Fabric Used', digits=(16, 2), default=0.0, help='Length of fabric actually cut and consumed for the garment.') | 928 |
| length_remaining | fields.Float(string='Remaining / Leftover Fabric', digits=(16, 2), compute='_compute_leftover', store=True, help='Leftover unstitched fabric (Received - Used).') | 934 |
| leftover_returned | fields.Boolean(string='Leftover Returned to Customer', default=False) | 941 |
| returned_length | fields.Float(string='Returned Length', digits=(16, 2), default=0.0, help='Length of leftover fabric actually handed back to customer.') | 945 |
| return_date | fields.Date(string='Leftover Return Date') | 951 |
| return_notes | fields.Text(string='Leftover Return Notes') | 954 |
| photo | fields.Image(string='Fabric Photograph', max_width=1920, max_height=1920) | 959 |
| registration_origin | fields.Selection([('popup', 'Add Fabric Registration'), ('generated', 'Generated / Operational Component')], copy=False, help='Historical records without origin metadata are preserved in the listing.') | 1147 |
| fabric_shortage_m | fields.Float(compute='_compute_fabric_presentation', digits=(16, 2)) | 1150 |
| suggested_length_m | fields.Float(compute='_compute_fabric_presentation', digits=(16, 2)) | 1151 |
| received_length_m | fields.Float(compute='_compute_fabric_presentation', digits=(16, 2)) | 1152 |
| width_inch | fields.Float(compute='_compute_fabric_presentation', digits=(16, 2)) | 1153 |
| readiness | fields.Selection([('pending', 'Pending'), ('review', 'Needs Review'), ('partial', 'Partially Received'), ('short', 'Shortage'), ('ready', 'Ready')], compute='_compute_fabric_presentation', string='Readiness') | 1154 |

## tailoring.order.reset.log

`models/tailoring_order.py:1538` — `TailoringOrderResetLog`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| operation | fields.Selection([('reset', 'Reset to Pending'), ('cancel', 'Cancel Order'), ('delete', 'Delete Order')], default='reset', required=True, readonly=True) | 1544 |
| order_id | fields.Many2one('tailoring.order', required=False, ondelete='set null', index=True) | 1546 |
| order_reference | fields.Char(string='Order Reference', readonly=True, index=True) | 1547 |
| previous_state | fields.Selection(selection=lambda self: self.env['tailoring.order']._fields['state'].selection, required=True, readonly=True) | 1548 |
| administrator_id | fields.Many2one('res.users', string='Performed By', required=True, readonly=True, ondelete='restrict') | 1552 |
| performed_at | fields.Datetime(required=True, readonly=True, default=fields.Datetime.now) | 1553 |
| reason | fields.Text(required=True, readonly=True) | 1554 |
| operational_history | fields.Text(string='Operational History', readonly=True) | 1555 |
| company_id | fields.Many2one('res.company', readonly=True, index=True) | 1556 |
| customer_name | fields.Char(readonly=True) | 1557 |
| currency_id | fields.Many2one('res.currency', readonly=True) | 1558 |
| order_total | fields.Monetary(readonly=True) | 1559 |
| amount_paid | fields.Monetary(readonly=True) | 1560 |
| advance_received | fields.Monetary(readonly=True) | 1561 |
| remaining_balance | fields.Monetary(readonly=True) | 1562 |

## tailoring.order.reset.wizard

`wizard/order_reset_wizard.py:6` — `TailoringOrderResetWizard`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| operation | fields.Selection([('reset', 'Reset to Pending'), ('cancel', 'Cancel Order'), ('delete', 'Delete Order')], default='reset', required=True, readonly=True) | 10 |
| order_id | fields.Many2one('tailoring.order', required=True, readonly=True, ondelete='cascade') | 25 |
| previous_state | fields.Selection(selection=lambda self: self.env['tailoring.order']._fields['state'].selection, required=True, readonly=True) | 26 |
| reason | fields.Text(required=True) | 30 |
| order_ids | fields.Many2many('tailoring.order', string='Orders to Delete', readonly=True, context={'active_test': False}) | 48 |
| deletion_summary | fields.Text(compute='_compute_deletion_summary') | 50 |

## tailoring.receipt.wizard

`wizard/tailoring_receipt_wizard.py:5` — `TailoringReceiptWizard`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| receipt_type | fields.Selection([('counter', 'Counter Copy'), ('customer', 'Customer Copy'), ('tailor', 'Tailor Copy')], string='Receipt Type', required=True, default='counter') | 9 |
| order_id | fields.Many2one('tailoring.order', string='Order Reference', required=True) | 15 |
| partner_id | fields.Many2one('res.partner', string='Customer', related='order_id.partner_id', readonly=True) | 21 |
| delivery_date | fields.Date(string='Delivery Date', related='order_id.delivery_date', readonly=True) | 28 |
| garment_line_id | fields.Many2one('tailoring.order.line', string='Garment / Tailor Work', help='Leave empty to print tailor copy for all garments in this order.') | 34 |
| measurement_lang | fields.Selection([('ur', 'Urdu'), ('en', 'English')], string='Language', default='ur') | 40 |

## tailoring.style.answer

`models/delivered_protection.py:75` — `ProtectedStyle`, declares model.

`models/style_option.py:115` — `TailoringStyleAnswer`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| order_line_id | fields.Many2one('tailoring.order.line', required=True, ondelete='cascade', index=True) | 120 |
| option_id | fields.Many2one('tailoring.style.option', required=True, ondelete='restrict', index=True) | 121 |
| choice_id | fields.Many2one('tailoring.style.choice', ondelete='restrict', string='Style Choice', domain="[('option_id', '=', option_id), ('active', '=', True)]") | 122 |
| question_label | fields.Char(required=True, string='Question', copy=True) | 126 |
| choice_label | fields.Char(string='Saved Choice', copy=True) | 127 |
| bilingual_style | fields.Json(compute='_compute_bilingual_style', string='Bilingual Style Display') | 128 |
| sequence | fields.Integer(related='option_id.sequence', store=True) | 129 |
| is_required | fields.Boolean(related='option_id.required') | 130 |
| applicable | fields.Boolean(compute='_compute_applicable') | 131 |
| _line_question_unique | models.Constraint('UNIQUE(order_line_id, option_id)', 'A garment line can have only one answer per style question.') | 133 |

## tailoring.style.choice

`models/style_option.py:89` — `TailoringStyleChoice`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| name | fields.Char(string='English Choice Label', required=True) | 94 |
| name_urdu | fields.Char(string='Urdu Choice Label') | 95 |
| description | fields.Text(string='Description') | 96 |
| reference_image | fields.Image(string='Reference Image', max_width=1024, max_height=1024, help='Optional visual reference image for this style option.') | 97 |
| option_id | fields.Many2one('tailoring.style.option', required=True, ondelete='cascade', index=True) | 103 |
| sequence | fields.Integer(default=10) | 104 |
| active | fields.Boolean(default=True) | 105 |

## tailoring.style.option

`models/style_option.py:5` — `TailoringStyleOption`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| name | fields.Char(string='English Question Label', required=True) | 10 |
| name_urdu | fields.Char(string='Urdu Question Label') | 11 |
| description | fields.Text(string='Description') | 12 |
| reference_image | fields.Image(string='Reference Image', max_width=1024, max_height=1024, help='Optional visual reference image for this style category.') | 13 |
| sequence | fields.Integer(default=10) | 19 |
| active | fields.Boolean(default=True) | 20 |
| garment_type_ids | fields.Many2many('tailoring.garment.type', string='Applicable Garments', required=True) | 21 |
| gender | fields.Selection([('gents', 'Gents'), ('ladies', 'Ladies'), ('both', 'Both')], required=True, default='both', string='Department') | 22 |
| required | fields.Boolean(string='Answer Required') | 25 |
| choice_ids | fields.One2many('tailoring.style.choice', 'option_id', string='Choices', copy=True) | 26 |
| choice_count | fields.Integer(string='Choices Count', compute='_compute_choice_count') | 27 |
| default_choice_id | fields.Many2one('tailoring.style.choice', string='Default Choice', ondelete='set null', copy=False, domain="[('option_id', '=', id), ('active', '=', True)]") | 28 |

## tailoring.tailor

`models/tailoring_tailor.py:5` — `TailoringTailor`, declares model.

| Field/index | Actual declaration (required/store/compute/related/ondelete/default/options) | Line |
|---|---|---|
| name | fields.Char(string='Tailor Name', required=True) | 11 |
| phone | fields.Char(string='Phone Number') | 16 |
| specialization | fields.Selection([('gents', 'Gents Tailor'), ('ladies', 'Ladies Tailor'), ('both', 'Both')], string='Specialization', default='both', required=True) | 20 |
| active | fields.Boolean(string='Active', default=True) | 26 |
| is_default | fields.Boolean(string='Default Tailor', default=False, help='Automatically assign this tailor when creating garment order lines.') | 31 |
| notes | fields.Text(string='Notes') | 37 |

## Python constraint entry points

| Source | Model | Method | Line |
|---|---|---|---|
| models/account_move.py | account.move | _check_unique_active_tailoring_order_invoice | 32 |
| models/customer_history.py | res.partner | _check_tailoring_phone | 77 |
| models/fabric_management.py | tailoring.fabric.length.preset | _check_length | 196 |
| models/fabric_management.py | tailoring.fabric.width.preset | _check_width | 239 |
| models/fabric_management.py | tailoring.garment.fabric.requirement | _check_quantities | 341 |
| models/fabric_management.py | tailoring.order.line.fabric | _check_custom_source_name | 726 |
| models/fabric_management.py | tailoring.order.line.fabric | _check_fabric_order_relationship | 1282 |
| models/fabric_management.py | tailoring.order.line.fabric | _check_color_mandatory | 1356 |
| models/fabric_management.py | tailoring.order.line.fabric | _check_suggested_length_mandatory | 1363 |
| models/fabric_management.py | tailoring.order.line.fabric | _check_fabric_quantities | 1370 |
| models/fabric_management.py | tailoring.order | _check_fabric_selection | 1765 |
| models/garment_measurement_line.py | tailoring.measurement.line | _check_value | 38 |
| models/garment_type.py | tailoring.garment.type | _check_measurement_guide_image | 61 |
| models/garment_type.py | tailoring.garment.type | _check_service_product | 404 |
| models/measurement_value.py | tailoring.measurement.line | _check_finite_measurement | 296 |
| models/measurement_value.py | tailoring.measurement.line | _check_input_representation | 304 |
| models/measurement_value.py | tailoring.measurement.line | _check_component | 312 |
| models/style_option.py | tailoring.style.option | _check_default_choice | 39 |
| models/style_option.py | tailoring.style.choice | _check_question_reassignment | 108 |
| models/style_option.py | tailoring.style.answer | _check_choice | 217 |
| models/style_order.py | tailoring.order.line | _check_measurement_source | 230 |
| models/tailoring_order.py | tailoring.order | _check_customer_phone_format | 131 |
| models/tailoring_order.py | tailoring.order | _check_advance_payment | 556 |
| models/tailoring_order.py | tailoring.order | _check_delivery_date | 564 |
| models/tailoring_order_line.py | tailoring.order.line | _check_values | 372 |
| models/tailoring_tailor.py | tailoring.tailor | _check_default_active | 42 |

Invoice index: one non-cancelled linked accounting move per order, including drafts. Duplicate preflight is read-only and blocks upgrade. Receipt UUID uniqueness is on account.payment. Cutting history is append-only through private server capabilities; whole-order audited cleanup is the guarded exception. Order company/currency are frozen after creation. Deletion reverses eligible posted invoices through Accounting, retains payments and credits, and rolls back on unsafe accounting operations; it does not promise unchanged reconciliation state when a requested reversal legitimately creates customer credit.
