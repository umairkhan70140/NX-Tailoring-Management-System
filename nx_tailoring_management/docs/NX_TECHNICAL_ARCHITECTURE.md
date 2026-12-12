# Technical architecture

Audit date: 2026-11-15. Candidate `19.0.2.0.42`, uncommitted approved repairs over `a7c376d`. Documentation audit only: no business logic/test expectations changed. Source locations are relative to module root. Source inspection is not runtime proof; test evidence and limits are stated separately.

Manifest dependencies: `['base', 'contacts', 'account', 'point_of_sale']`. Module version `19.0.2.0.42`. Source snapshot contains 266 files excluding bytecode; 451 Python test method declarations (not executed test-count/subtest count). Binary assets were inventoried/hashed; visual inspection was limited to executed browser/PDF samples. All UTF-8 source/doc files were read by the inventory/parser; semantic review concentrates on actual workflow/security/accounting paths. This is not a claim of independent line-by-line manual certification of every asset or third-party file.

## Functional and technical layers

Odoo ORM owns orders, garment lines, measurements, profiles, style answers, fabric/cutting and audit snapshots. Config XML seeds master data. Native forms and OWL widgets share the same order/line data, independent mode/language preferences and category-aware measurement validation. Frontend input commits preserve local drafts. Accounting owns posted moves/payments/reconciliations; tailoring delegates payment creation to account.payment.register. Authenticated controllers build printable pages and authorize navigation. QWeb provides saved-data report projections, with shared Classic two-column rendering. SQL locks/indexes protect invoice/payment races.

Main entry imports models, pos_integration, wizard and controllers. POS integration is inside this addon; the legacy external bridge is retired through migration utilities. No separate POS bridge installation is required. `post_init_hook` initializes illustrations without financial relabeling.

## Directory structure (complete inspected snapshot)

```text
MEASUREMENT_SYSTEM.md
README.md
__init__.py
__manifest__.py
controllers/__init__.py
controllers/main.py
controllers/pos_navigation.py
data/README.md
data/coat_classic.xml
data/customer_history_data.xml
data/fabric_data.xml
data/garment_type_data.xml
data/measurement_selection_data.xml
data/measurement_template_data.xml
data/pant_classic.xml
data/shirt_classic.xml
data/style_option_data.xml
data/style_translation_data.xml
data/tailoring_cutter_sequence.xml
data/tailoring_sequence.xml
data/waistcoat_classic.xml
data/workshop_staff_data.xml
doc/classic_configuration_fix.md
doc/classic_interface.md
doc/classic_layout.md
doc/classic_two_column_print.md
doc/coat_classic.md
doc/measurement_categories.md
doc/pant_classic.md
doc/second_measurement_text.md
doc/shirt_classic.md
doc/single_column_tailor_print.md
doc/waistcoat_classic.md
docs/CUSTOMER_HISTORY.md
docs/NX_DATABASE_MODEL_REFERENCE.md
docs/NX_MODULE_COMPLETE_FEATURE_INVENTORY.md
docs/NX_SECURITY_AUDIT.md
docs/NX_TECHNICAL_ARCHITECTURE.md
docs/PRODUCTION_READINESS_AUDIT.md
docs/RELEASE_BLOCKER_INVESTIGATION.md
docs/RELEASE_FAILURE_MATRIX.md
docs/STAGING_DEPLOYMENT_CHECKLIST.md
docs/coat_measurement_defaults.md
docs/customer_phone_input.md
docs/default_measurement_selection.md
docs/disposable_order_cleanup.md
docs/fabric_catalog.md
docs/fabric_component_removal.md
docs/fabric_details_ui.md
docs/kanban_ui.md
docs/local_workspace_transfer.md
docs/optional_fabric_stitching.md
docs/payment_receiving.md
docs/pos_consolidation.md
docs/pos_retirement_approval.md
docs/pos_retirement_results.md
docs/scripts/retire_pos_bridge.py
docs/single_addon_final.md
docs/style_configuration.md
i18n/ur.po
migrations/19.0.1.4.0/post-migrate.py
migrations/19.0.1.6.0/pre-adopt-pos-navigation.py
migrations/19.0.1.7.0/post-migrate.py
migrations/19.0.1.8.0/post-migrate.py
migrations/19.0.1.9.0/post-migrate.py
migrations/19.0.2.0.0/post-migrate.py
migrations/19.0.2.0.1/post-migrate.py
migrations/19.0.2.0.10/post-migrate.py
migrations/19.0.2.0.31/post-migrate.py
migrations/19.0.2.0.31/pre-migrate.py
migrations/19.0.2.0.34/post-migrate.py
migrations/19.0.2.0.34/pre-migrate.py
migrations/19.0.2.0.36/post-migrate.py
migrations/19.0.2.0.4/post-migrate.py
migrations/19.0.2.0.41/post-migrate.py
migrations/19.0.2.0.42/post-migrate.py
migrations/19.0.2.0.42/pre-migrate.py
migrations/19.0.2.0.5/post-migrate.py
models/__init__.py
models/account_move.py
models/classic_interface.py
models/customer_history.py
models/customer_measurements.py
models/customer_phone.py
models/delivered_protection.py
models/department_measurement.py
models/fabric_catalog.py
models/fabric_catalog_data.py
models/fabric_management.py
models/fabric_summary.py
models/garment_measurement_line.py
models/garment_type.py
models/measurement_template.py
models/measurement_type.py
models/measurement_value.py
models/pant_classic.py
models/phone_utils.py
models/receipt_logo.py
models/receive_payment.py
models/res_config_settings.py
models/shirt_classic.py
models/style_option.py
models/style_order.py
models/tailoring_cutter.py
models/tailoring_order.py
models/tailoring_order_line.py
models/tailoring_tailor.py
pos_integration/__init__.py
pos_integration/migration.py
pos_integration/tailoring_order.py
report/classic_two_column.xml
report/customer_measurement_sheet.xml
report/pant_classic.xml
report/shirt_classic.xml
report/tailoring_counter_receipt.xml
report/tailoring_customer_receipt.xml
report/tailoring_report_actions.xml
report/tailoring_tailor_receipt.xml
report/tailoring_thermal_paperformat.xml
report/urdu_typography.xml
security/ir.model.access.csv
security/tailoring_security.xml
security/tailoring_security_rules.xml
static/description/icon.png
static/src/css/urdu_typography.css
static/src/fonts/Noto-LICENSE.txt
static/src/fonts/NotoNaskhArabic-Regular.ttf
static/src/fonts/NotoNastaliqUrdu-LICENSE.txt
static/src/fonts/NotoNastaliqUrdu-Regular.ttf
static/src/fonts/README.md
static/src/img/coat_measurement_guide.png
static/src/img/jinah_fabrics_logo.png
static/src/img/ladies_ghagra_guide.png
static/src/img/ladies_plain_shirt_measurement_guide.png
static/src/img/ladies_shalwar_kameez_measurement_guide.png
static/src/img/ladies_trouser_guide.png
static/src/img/order_header_measuring_tape.png
static/src/img/pant_measurement_guide.png
static/src/img/shalwar_kameez_measurement_guide.png
static/src/img/shirt_measurement_guide.png
static/src/img/waistcoat_measurement_guide.png
static/src/js/customer_id_search.js
static/src/js/customer_phone_field.js
static/src/js/customer_phone_service.js
static/src/js/customer_profile.js
static/src/js/fabric_components_field.js
static/src/js/fabric_popup.js
static/src/js/full_date_field.js
static/src/js/garment_many2one.js
static/src/js/garment_quantity.js
static/src/js/gents_inch_parser.js
static/src/js/measurement_display.js
static/src/js/order_deletion.js
static/src/js/order_kanban.js
static/src/js/order_management.js
static/src/js/order_validation.js
static/src/js/pakistani_phone_field.js
static/src/js/pakistani_phone_utils.js
static/src/js/phone_format_utils.js
static/src/js/receive_payment.js
static/src/js/stitching_price.js
static/src/js/style_editor.js
static/src/js/style_language.js
static/src/js/tailoring_receipt_print.js
static/src/scss/customer_history.scss
static/src/scss/customer_id_search.scss
static/src/scss/customer_phone.scss
static/src/scss/fabric_management.scss
static/src/scss/fabric_popup.scss
static/src/scss/order_header.scss
static/src/scss/order_kanban.scss
static/src/scss/order_validation.scss
static/src/scss/pos_stitching_button.scss
static/src/scss/receive_payment.scss
static/src/scss/style_editor.scss
static/src/xml/customer_id_search.xml
static/src/xml/customer_phone_field.xml
static/src/xml/customer_profile.xml
static/src/xml/fabric_popup.xml
static/src/xml/garment_quantity.xml
static/src/xml/order_kanban.xml
static/src/xml/order_management.xml
static/src/xml/order_validation.xml
static/src/xml/pakistani_phone_field.xml
static/src/xml/pos_stitching_button.xml
static/src/xml/receive_payment.xml
static/src/xml/stitching_price.xml
static/src/xml/style_editor.xml
tests/__init__.py
tests/js/classic_interface.test.mjs
tests/js/customer_id_search.test.mjs
tests/js/customer_profile.test.mjs
tests/js/fabric_components_field.test.mjs
tests/js/fabric_popup.test.mjs
tests/js/garment_many2one.test.mjs
tests/js/garment_quantity.test.mjs
tests/js/gents_inch_parser.test.mjs
tests/js/measurement_display.test.mjs
tests/js/measurement_input.test.mjs
tests/js/measurement_loading.test.mjs
tests/js/order_deletion.test.mjs
tests/js/order_kanban.test.mjs
tests/js/order_management.test.mjs
tests/js/order_validation.test.mjs
tests/js/phone_formatting.test.mjs
tests/js/receive_payment.test.mjs
tests/js/stitching_price.test.mjs
tests/js/style_language.test.mjs
tests/js/tailoring_receipt_print.test.mjs
tests/phone_fixture.py
tests/test_classic_interface.py
tests/test_currency_integrity.py
tests/test_customer_history.py
tests/test_customer_id.py
tests/test_delivery_payment.py
tests/test_department_measurement.py
tests/test_fabric_catalog.py
tests/test_fabric_management.py
tests/test_fabric_summary.py
tests/test_fabric_summary_sync.py
tests/test_garment_configuration.py
tests/test_garment_dropdown.py
tests/test_garment_guide_mapping.py
tests/test_garment_order_lines.py
tests/test_measurement_formatting.py
tests/test_measurement_guide_configuration.py
tests/test_measurement_selection.py
tests/test_order_archive_delete.py
tests/test_order_deletion_stages.py
tests/test_order_kanban.py
tests/test_phone_number_formatting.py
tests/test_pos_assets.py
tests/test_pos_consolidation.py
tests/test_pos_navigation.py
tests/test_res_config_settings.py
tests/test_reset_cutting_history.py
tests/test_security_remediations.py
tests/test_stitching_fabric.py
tests/test_style_configuration.py
tests/test_tailoring_order.py
tests/test_view_accessibility.py
tests/test_workshop_cutter.py
tests/workflow_fixture.py
views/account_move_views.xml
views/actions.xml
views/customer_history_views.xml
views/customer_measurement_views.xml
views/fabric_brand_views.xml
views/fabric_management_views.xml
views/garment_type_views.xml
views/measurement_template_views.xml
views/menus.xml
views/res_config_settings_views.xml
views/style_option_views.xml
views/tailoring_cutter_views.xml
views/tailoring_order_line_views.xml
views/tailoring_order_views.xml
views/tailoring_pos_views.xml
views/tailoring_tailor_views.xml
wizard/__init__.py
wizard/measurement_history_wizard.py
wizard/measurement_history_wizard_views.xml
wizard/order_reset_wizard.py
wizard/order_reset_wizard_views.xml
wizard/tailoring_receipt_wizard.py
wizard/tailoring_receipt_wizard_views.xml
```

## Menus and actions

| Source | Menu ID | Label | Action | Groups |
|---|---|---|---|---|
| views/customer_history_views.xml | menu_tailoring_customers | Customers | action_tailoring_customers | inherited/default |
| views/fabric_brand_views.xml | menu_fabric_brands | Fabric Brands | action_fabric_brand | inherited/default |
| views/fabric_management_views.xml | menu_tailoring_fabric_types | Fabric Types | action_tailoring_fabric_type | inherited/default |
| views/fabric_management_views.xml | menu_tailoring_fabric_colors | Fabric Colors | action_tailoring_fabric_color | inherited/default |
| views/measurement_template_views.xml | menu_measurement_templates | Measurement Templates | action_measurement_templates | nx_tailoring_management.group_tailoring_manager |
| views/measurement_template_views.xml | menu_measurement_groups | Measurement Components | action_measurement_groups | nx_tailoring_management.group_tailoring_manager |
| views/menus.xml | menu_tailoring_root | Tailoring Management | None | nx_tailoring_management.group_tailoring_user |
| views/menus.xml | menu_tailoring_orders | Orders | None | inherited/default |
| views/menus.xml | menu_tailoring_order_list | Tailoring Orders | action_tailoring_order | inherited/default |
| views/menus.xml | menu_tailoring_workshop | Workshop | None | inherited/default |
| views/menus.xml | menu_tailoring_progress | Progress Tracking | action_tailoring_progress | inherited/default |
| views/menus.xml | menu_tailoring_measurement_entry | Customer Measurements | action_measurement_type | inherited/default |
| views/menus.xml | menu_tailoring_tailors | Tailors | action_tailoring_tailor | inherited/default |
| views/menus.xml | menu_tailoring_cutters | Cutters | action_tailoring_cutter | inherited/default |
| views/menus.xml | menu_tailoring_reports | Reports | None | inherited/default |
| views/menus.xml | menu_report_counter | Counter Copy | action_open_counter_report_wizard | inherited/default |
| views/menus.xml | menu_report_customer | Customer Copy | action_open_customer_report_wizard | inherited/default |
| views/menus.xml | menu_report_tailor | Tailor Copy | action_open_tailor_report_wizard | inherited/default |
| views/menus.xml | menu_tailoring_config | Configuration | None | nx_tailoring_management.group_tailoring_manager |
| views/menus.xml | menu_garment_types | Garment Types | action_garment_type | inherited/default |
| views/menus.xml | menu_measurement_types | Measurement Parameters | action_tailoring_measurement_type | inherited/default |
| views/menus.xml | menu_tailoring_settings | Settings | action_tailoring_configuration | inherited/default |
| views/menus.xml | menu_order_deletion_history | Order Deletion History | action_order_deletion_audit | nx_tailoring_management.group_tailoring_manager,base.group_system |
| views/style_option_views.xml | menu_tailoring_style_options | Style Options | action_tailoring_style_option | nx_tailoring_management.group_tailoring_manager |
| views/tailoring_pos_views.xml | menu_open_pos | Open POS | action_open_pos | point_of_sale.group_pos_user |

## Migration inventory

| Source | Module docstring / purpose | SQL snippets (review full script before target upgrade) |
|---|---|---|
| migrations/19.0.1.4.0/post-migrate.py |  | cr.execute('\n        UPDATE tailoring_measurement_line AS value\n           SET unit = definition.unit,\n               label_snapshot = COALESCE(value.label_snapshot, definition.name),\n             |
| migrations/19.0.1.6.0/pre-adopt-pos-navigation.py |  |  |
| migrations/19.0.1.7.0/post-migrate.py |  |  |
| migrations/19.0.1.8.0/post-migrate.py |  |  |
| migrations/19.0.1.9.0/post-migrate.py |  |  |
| migrations/19.0.2.0.0/post-migrate.py |  |  |
| migrations/19.0.2.0.1/post-migrate.py |  |  |
| migrations/19.0.2.0.10/post-migrate.py | Retain tenant scope and provenance before source links become detachable. |  |
| migrations/19.0.2.0.31/post-migrate.py | Remove only the backed-up obsolete column; Odoo cleans its field metadata. | cr.execute("SELECT 1 FROM information_schema.columns\n                  WHERE table_schema = current_schema()\n                    AND table_name = 'tailoring_order_line_fabric'\n                    A; cr.execute('ALTER TABLE tailoring_order_line_fabric DROP COLUMN requirement_id') |
| migrations/19.0.2.0.31/pre-migrate.py | Back up the obsolete selector before any schema cleanup can remove it. | cr.execute("SELECT 1 FROM information_schema.columns\n                  WHERE table_schema = current_schema()\n                    AND table_name = 'tailoring_order_line_fabric'\n                    A; cr.execute('SELECT to_jsonb(f) FROM tailoring_order_line_fabric f ORDER BY id'); cr.execute('SELECT to_jsonb(r) FROM tailoring_garment_fabric_requirement r ORDER BY id') |
| migrations/19.0.2.0.34/post-migrate.py | International normalization superseded by the backed-up Pakistan-only migration. |  |
| migrations/19.0.2.0.34/pre-migrate.py | International normalization superseded by the backed-up Pakistan-only migration. |  |
| migrations/19.0.2.0.36/post-migrate.py | Back up phone strings and localize valid historical Pakistani mobiles only. | cr.execute('SELECT id, phone FROM res_partner WHERE is_tailoring_customer OR id IN (SELECT partner_id FROM tailoring_order)'); cr.execute('SELECT id, customer_phone FROM tailoring_order'); cr.execute('UPDATE res_partner SET phone=%s WHERE id=%s', (value, record_id)); cr.execute('UPDATE tailoring_order SET customer_phone=%s WHERE id=%s', (value, record_id)) |
| migrations/19.0.2.0.4/post-migrate.py |  |  |
| migrations/19.0.2.0.41/post-migrate.py |  |  |
| migrations/19.0.2.0.42/post-migrate.py | Apply the approved tenant boundary without assigning unknown audit records. |  |
| migrations/19.0.2.0.42/pre-migrate.py | Refuse duplicate active invoice ownership; never repair financial records. | cr.execute("SELECT 1 FROM information_schema.columns\n                  WHERE table_schema = current_schema() AND table_name = 'account_move'\n                    AND column_name = 'tailoring_order_id; cr.execute("SELECT tailoring_order_id, array_agg(id ORDER BY id)\n                    FROM account_move\n                   WHERE tailoring_order_id IS NOT NULL AND state != 'cancel'\n                 |
| migrations/19.0.2.0.5/post-migrate.py |  |  |

Scripts are version-gated; `.31`/`.34` obsolete-selector backup/removal paths, `.36` Pakistani phone normalization and `.41` deletion/audit history and `.42` invoice preflight/audit-company rule must be exercised from the actual previous version. No migration is deleted. SQL snippets are an index, not approval to execute them on production.

## All Python method entry points

| Source | Class | Method | Line |
|---|---|---|---|
| controllers/main.py | TailoringReceiptPrintController | print_receipt | 16 |
| controllers/main.py | TailoringReceiptPrintController | _build_printable_document | 59 |
| controllers/pos_navigation.py | TailoringPosNavigation | pos | 8 |
| controllers/pos_navigation.py | TailoringPosNavigation | stitching | 14 |
| models/account_move.py | AccountMove | create | 24 |
| models/account_move.py | AccountMove | _check_unique_active_tailoring_order_invoice | 32 |
| models/account_move.py | AccountMove | action_view_tailoring_order | 46 |
| models/account_move.py | AccountMoveLine | _compute_price_unit | 73 |
| models/classic_interface.py | ClassicOrderLine | _coat_choice_map | 222 |
| models/classic_interface.py | ClassicOrderLine | _compute_coat_styles | 250 |
| models/classic_interface.py | ClassicOrderLine | _set_coat_style | 257 |
| models/classic_interface.py | ClassicOrderLine | _inverse_coat_gala | 270 |
| models/classic_interface.py | ClassicOrderLine | _inverse_coat_damn | 274 |
| models/classic_interface.py | ClassicOrderLine | _inverse_coat_style | 278 |
| models/classic_interface.py | ClassicOrderLine | _inverse_coat_buttons | 282 |
| models/classic_interface.py | ClassicOrderLine | _wc_gala_choices | 285 |
| models/classic_interface.py | ClassicOrderLine | _compute_wc_gala | 290 |
| models/classic_interface.py | ClassicOrderLine | _inverse_wc_gala | 295 |
| models/classic_interface.py | ClassicOrderLine | _onchange_wc_gala | 309 |
| models/classic_interface.py | ClassicOrderLine | _configured_classic_rows | 312 |
| models/classic_interface.py | ClassicOrderLine | _compute_classic_configuration | 355 |
| models/classic_interface.py | ClassicOrderLine | _onchange_classic_mode | 383 |
| models/classic_interface.py | ClassicOrderLine | create | 389 |
| models/classic_interface.py | ClassicOrderLine | _classic_copy_values | 403 |
| models/classic_interface.py | ClassicOrderLine | _classic_two_column_print_data | 421 |
| models/classic_interface.py | ClassicOrderLine | _category_measurements | 475 |
| models/classic_interface.py | ClassicOrderLine | _category_required_measurements | 485 |
| models/classic_interface.py | ClassicOrderLine | _category_validation_errors | 490 |
| models/classic_interface.py | ClassicOrderLine | _classic_measurement_rows | 516 |
| models/classic_interface.py | ClassicOrderSave | _validate_gents_measurement_save | 532 |
| models/classic_interface.py | ClassicOrderSave | web_save | 540 |
| models/classic_interface.py | ClassicOrderSave | web_save_multi | 551 |
| models/classic_interface.py | ClassicMeasurement | _compute_classic_row | 569 |
| models/classic_interface.py | ClassicMeasurement | _canonical_classic_values | 589 |
| models/classic_interface.py | ClassicMeasurement | create | 597 |
| models/classic_interface.py | ClassicMeasurement | write | 600 |
| models/customer_history.py | Customer | _compute_tailoring_phone | 69 |
| models/customer_history.py | Customer | _check_tailoring_phone | 77 |
| models/customer_history.py | Customer | _tailoring_orders | 82 |
| models/customer_history.py | Customer | _get_tailoring_currency | 86 |
| models/customer_history.py | Customer | _tailoring_invoices | 89 |
| models/customer_history.py | Customer | _tailoring_payments | 96 |
| models/customer_history.py | Customer | _search_tailoring_latest_order_id | 100 |
| models/customer_history.py | Customer | _search_tailoring_latest_order_state | 162 |
| models/customer_history.py | Customer | _compute_tailoring_history | 219 |
| models/customer_history.py | Customer | _history_action | 303 |
| models/customer_history.py | Customer | action_tailoring_orders | 308 |
| models/customer_history.py | Customer | action_open_customer_list | 312 |
| models/customer_history.py | Customer | _get_view | 321 |
| models/customer_history.py | Customer | action_print_customer_measurements | 330 |
| models/customer_history.py | Customer | action_tailoring_measurements | 337 |
| models/customer_history.py | Customer | action_tailoring_invoices | 341 |
| models/customer_history.py | Customer | action_tailoring_payments | 345 |
| models/customer_history.py | Customer | action_latest_tailoring_order | 349 |
| models/customer_history.py | Customer | action_create_tailoring_order | 356 |
| models/customer_history.py | Customer | action_add_customer_measurement | 367 |
| models/customer_history.py | Customer | _sync_customer_measurement_profiles | 371 |
| models/customer_history.py | Customer | action_repeat_order | 385 |
| models/customer_history.py | GarmentType | _initialize_suit_classification | 402 |
| models/customer_history.py | TailoringOrder | _compute_customer_quantities | 418 |
| models/customer_history.py | TailoringOrder | _find_customer_partner | 424 |
| models/customer_history.py | TailoringOrder | _get_customer_partner | 449 |
| models/customer_history.py | TailoringOrder | _onchange_tailoring_customer | 454 |
| models/customer_history.py | TailoringOrder | create | 462 |
| models/customer_history.py | TailoringOrder | write | 473 |
| models/customer_history.py | TailoringOrder | _check_delivered_edit | 481 |
| models/customer_history.py | TailoringOrder | action_customer_profile | 491 |
| models/customer_history.py | TailoringOrder | action_open_history_order | 498 |
| models/customer_history.py | TailoringOrder | action_repeat_order | 504 |
| models/customer_history.py | TailoringOrder | _create_repeat_order | 510 |
| models/customer_history.py | TailoringOrder | get_view | 636 |
| models/customer_history.py | TailoringOrder | _initialize_customer_history | 650 |
| models/customer_measurements.py | CustomerMeasurementProfile | _compute_row_number | 39 |
| models/customer_measurements.py | CustomerMeasurementProfile | _compute_table_fields | 48 |
| models/customer_measurements.py | CustomerMeasurementProfile | action_open_profile | 102 |
| models/customer_measurements.py | CustomerMeasurementProfile | action_delete_profile | 114 |
| models/customer_measurements.py | CustomerMeasurementProfile | _compute_summary | 121 |
| models/customer_measurements.py | CustomerMeasurementProfile | _tailor_print_snapshot_label | 127 |
| models/customer_measurements.py | CustomerMeasurementProfile | format_measurement | 135 |
| models/customer_measurements.py | CustomerMeasurementProfile | create | 139 |
| models/customer_measurements.py | CustomerMeasurementProfile | write | 148 |
| models/customer_measurements.py | CustomerMeasurementProfile | unlink | 153 |
| models/customer_measurements.py | CustomerOrderLine | _customer_measurement_profile | 165 |
| models/customer_measurements.py | CustomerOrderLine | _previous_measurement_line | 175 |
| models/customer_measurements.py | CustomerOrderLine | _reuse_customer_measurements | 190 |
| models/customer_measurements.py | CustomerOrderLine | create | 244 |
| models/customer_measurements.py | CustomerOrderLine | _initialize_configuration | 252 |
| models/customer_measurements.py | CustomerOrderLine | _onchange_customer_measurements | 259 |
| models/customer_measurements.py | CustomerOrderLine | action_save_customer_measurements | 262 |
| models/customer_measurements.py | CustomerOrderLine | _sync_to_customer_measurement_profile | 314 |
| models/customer_phone.py | TailoringPhoneOrder | create | 11 |
| models/customer_phone.py | TailoringPhoneOrder | formatted_customer_phone | 24 |
| models/customer_phone.py | TailoringPhoneContact | name_search | 34 |
| models/customer_phone.py | TailoringPhoneContact | create | 46 |
| models/customer_phone.py | TailoringPhoneContact | write | 55 |
| models/customer_phone.py | TailoringPhoneContact | formatted_tailoring_phone | 65 |
| models/delivered_protection.py | DeliveredRecordProtection | _compute_delivery_locked | 15 |
| models/delivered_protection.py | DeliveredRecordProtection | _get_view | 20 |
| models/delivered_protection.py | DeliveredRecordProtection | _protected_orders | 30 |
| models/delivered_protection.py | DeliveredRecordProtection | create | 35 |
| models/delivered_protection.py | DeliveredRecordProtection | write | 46 |
| models/delivered_protection.py | DeliveredRecordProtection | unlink | 54 |
| models/department_measurement.py | GarmentType | _department_templates | 9 |
| models/department_measurement.py | TailoringOrder | write | 49 |
| models/department_measurement.py | TailoringOrder | _onchange_department_warning | 56 |
| models/department_measurement.py | TailoringOrderLine | _compute_department_configuration | 82 |
| models/department_measurement.py | TailoringOrderLine | _check_new_garment_selection | 95 |
| models/department_measurement.py | TailoringOrderLine | _check_new_measurement_profile | 105 |
| models/department_measurement.py | TailoringOrderLine | _measurement_specs | 110 |
| models/department_measurement.py | TailoringOrderLine | default_get | 121 |
| models/department_measurement.py | TailoringOrderLine | create | 133 |
| models/department_measurement.py | TailoringOrderLine | write | 147 |
| models/department_measurement.py | TailoringOrderLine | _onchange_measurement_profile | 159 |
| models/fabric_catalog.py | FabricCatalogMixin | _catalog_keys | 34 |
| models/fabric_catalog.py | FabricCatalogMixin | _catalog_lock | 39 |
| models/fabric_catalog.py | FabricCatalogMixin | _equivalent | 44 |
| models/fabric_catalog.py | FabricCatalogMixin | create | 50 |
| models/fabric_catalog.py | FabricCatalogMixin | write | 65 |
| models/fabric_catalog.py | FabricCatalogMixin | name_search | 81 |
| models/fabric_catalog.py | FabricCatalogMixin | _initialize_catalog | 89 |
| models/fabric_catalog.py | TailoringFabricBrand | _seed_fabric_catalog | 113 |
| models/fabric_catalog.py | TailoringFabricBrand | _seed_pakistani_catalog | 117 |
| models/fabric_catalog.py | TailoringFabricTypeCatalog | _seed_fabric_catalog | 127 |
| models/fabric_catalog.py | TailoringFabricTypeCatalog | _seed_pakistani_catalog | 131 |
| models/fabric_catalog.py | TailoringFabricBrandSelection | _compute_listing_fabric_name | 142 |
| models/fabric_catalog.py | TailoringFabricBrandSelection | _onchange_brand_id | 147 |
| models/fabric_management.py | TailoringFabricType | _seed_default_fabric_types | 29 |
| models/fabric_management.py | TailoringFabricColor | get_or_create_palette_color | 78 |
| models/fabric_management.py | TailoringFabricColor | _seed_default_fabric_colors | 103 |
| models/fabric_management.py | TailoringFabricPattern | _seed_default_fabric_patterns | 157 |
| models/fabric_management.py | TailoringFabricLengthPreset | _compute_name | 189 |
| models/fabric_management.py | TailoringFabricLengthPreset | _check_length | 196 |
| models/fabric_management.py | TailoringFabricLengthPreset | _seed_default_length_presets | 202 |
| models/fabric_management.py | TailoringFabricWidthPreset | _compute_name | 232 |
| models/fabric_management.py | TailoringFabricWidthPreset | _check_width | 239 |
| models/fabric_management.py | TailoringFabricWidthPreset | _seed_default_width_presets | 245 |
| models/fabric_management.py | TailoringGarmentFabricRequirement | _suggested_length_for_line | 335 |
| models/fabric_management.py | TailoringGarmentFabricRequirement | _check_quantities | 341 |
| models/fabric_management.py | TailoringGarmentFabricRequirement | _seed_default_requirements | 351 |
| models/fabric_management.py | TailoringFabricCuttingHistory | create | 636 |
| models/fabric_management.py | TailoringFabricCuttingHistory | write | 651 |
| models/fabric_management.py | TailoringFabricCuttingHistory | unlink | 654 |
| models/fabric_management.py | TailoringOrderLineFabric | _compute_row_number | 670 |
| models/fabric_management.py | TailoringOrderLineFabric | _compute_display_name | 709 |
| models/fabric_management.py | TailoringOrderLineFabric | _check_custom_source_name | 726 |
| models/fabric_management.py | TailoringOrderLineFabric | _onchange_product_id | 740 |
| models/fabric_management.py | TailoringOrderLineFabric | _compute_color_display | 775 |
| models/fabric_management.py | TailoringOrderLineFabric | default_get | 966 |
| models/fabric_management.py | TailoringOrderLineFabric | create | 991 |
| models/fabric_management.py | TailoringOrderLineFabric | write | 1057 |
| models/fabric_management.py | TailoringOrderLineFabric | _is_unused_requirement_placeholder | 1091 |
| models/fabric_management.py | TailoringOrderLineFabric | _applicable_summary_components | 1099 |
| models/fabric_management.py | TailoringOrderLineFabric | action_edit_fabric | 1111 |
| models/fabric_management.py | TailoringOrderLineFabric | action_delete_fabric | 1138 |
| models/fabric_management.py | TailoringOrderLineFabric | _fabric_summary_input | 1159 |
| models/fabric_management.py | TailoringOrderLineFabric | _stitching_readiness_issues | 1177 |
| models/fabric_management.py | TailoringOrderLineFabric | _compute_fabric_presentation | 1185 |
| models/fabric_management.py | TailoringOrderLineFabric | _has_protected_history | 1194 |
| models/fabric_management.py | TailoringOrderLineFabric | unlink | 1200 |
| models/fabric_management.py | TailoringOrderLineFabric | _onchange_popup_garment | 1210 |
| models/fabric_management.py | TailoringOrderLineFabric | _onchange_tailor_id | 1241 |
| models/fabric_management.py | TailoringOrderLineFabric | _garment_fabric_defaults | 1247 |
| models/fabric_management.py | TailoringOrderLineFabric | _configured_fabric_requirement | 1274 |
| models/fabric_management.py | TailoringOrderLineFabric | _check_fabric_order_relationship | 1282 |
| models/fabric_management.py | TailoringOrderLineFabric | _onchange_length_preset_id | 1291 |
| models/fabric_management.py | TailoringOrderLineFabric | _onchange_width_preset_id | 1299 |
| models/fabric_management.py | TailoringOrderLineFabric | _compute_suitability | 1310 |
| models/fabric_management.py | TailoringOrderLineFabric | _compute_leftover | 1342 |
| models/fabric_management.py | TailoringOrderLineFabric | _check_color_mandatory | 1356 |
| models/fabric_management.py | TailoringOrderLineFabric | _check_suggested_length_mandatory | 1363 |
| models/fabric_management.py | TailoringOrderLineFabric | _check_fabric_quantities | 1370 |
| models/fabric_management.py | TailoringOrderLineFabric | action_confirm_cutting_completed | 1396 |
| models/fabric_management.py | TailoringOrderLineFabric | action_confirm_cutting | 1421 |
| models/fabric_management.py | TailoringOrderLineFabric | action_revoke_cutting | 1431 |
| models/fabric_management.py | TailoringOrderLine | _compute_display_name | 1473 |
| models/fabric_management.py | TailoringOrderLine | _compute_fabric_component_count | 1485 |
| models/fabric_management.py | TailoringOrderLine | _compute_has_fabric_requirement | 1495 |
| models/fabric_management.py | TailoringOrderLine | action_initialize_fabric | 1507 |
| models/fabric_management.py | TailoringOrderLine | _fabric_blocking_issues | 1515 |
| models/fabric_management.py | TailoringOrderLine | _cutting_blocking_issues | 1532 |
| models/fabric_management.py | TailoringOrderLine | action_configure_fabric_requirements | 1554 |
| models/fabric_management.py | TailoringOrderLine | _prepare_default_fabric_components | 1558 |
| models/fabric_management.py | TailoringOrderLine | _onchange_quantity_fabric | 1601 |
| models/fabric_management.py | TailoringOrderLine | _onchange_garment_type_fabric | 1610 |
| models/fabric_management.py | TailoringOrderLine | create | 1626 |
| models/fabric_management.py | TailoringOrderLine | write | 1639 |
| models/fabric_management.py | TailoringOrder | _compute_selected_order_line_id | 1759 |
| models/fabric_management.py | TailoringOrder | _check_fabric_selection | 1765 |
| models/fabric_management.py | TailoringOrder | _compute_visible_fabrics | 1780 |
| models/fabric_management.py | TailoringOrder | action_clear_fabric_filters | 1787 |
| models/fabric_management.py | TailoringOrder | _compute_fabric_summary | 1816 |
| models/fabric_management.py | TailoringOrder | _fabric_blocking_reasons | 1858 |
| models/fabric_management.py | TailoringOrder | _compute_cutting_summary | 1892 |
| models/fabric_management.py | TailoringOrder | _cutting_blocking_reasons | 1898 |
| models/fabric_management.py | TailoringOrder | _stitching_blocking_reasons | 1909 |
| models/fabric_management.py | TailoringOrder | action_add_fabric | 1912 |
| models/fabric_management.py | TailoringOrder | action_save_fabric_order | 1941 |
| models/fabric_management.py | TailoringOrder | _compute_selected_fabric_line_id | 1947 |
| models/fabric_management.py | TailoringOrder | _onchange_selected_order_line_id | 1957 |
| models/fabric_management.py | TailoringOrder | _onchange_active_length_preset_id | 1969 |
| models/fabric_management.py | TailoringOrder | _onchange_active_width_preset_id | 1975 |
| models/fabric_management.py | TailoringOrder | action_confirm_active_cutting | 1980 |
| models/fabric_management.py | TailoringOrder | action_revoke_active_cutting | 1986 |
| models/fabric_management.py | TailoringOrder | action_initialize_selected_line_fabric | 1992 |
| models/fabric_management.py | TailoringOrder | action_configure_garment_requirements | 2000 |
| models/fabric_management.py | TailoringOrder | _backfill_existing_order_line_fabrics | 2005 |
| models/fabric_management.py | TailoringOrder | _compute_fabric_alerts | 2024 |
| models/garment_measurement_line.py | GarmentMeasurementLine | _check_value | 38 |
| models/garment_type.py | GarmentType | _check_measurement_guide_image | 61 |
| models/garment_type.py | GarmentType | _compute_style_option_count | 113 |
| models/garment_type.py | GarmentType | action_view_style_options | 117 |
| models/garment_type.py | GarmentType | _duplicate_name_key | 136 |
| models/garment_type.py | GarmentType | _duplicate_pairs | 140 |
| models/garment_type.py | GarmentType | _duplicate_product_conflicts | 148 |
| models/garment_type.py | GarmentType | _duplicate_assessment | 178 |
| models/garment_type.py | GarmentType | _compute_duplicate_review | 275 |
| models/garment_type.py | GarmentType | action_review_duplicate_garments | 287 |
| models/garment_type.py | GarmentType | action_archive_selected_safe_duplicates | 295 |
| models/garment_type.py | GarmentType | action_archive_confirmed_duplicate | 322 |
| models/garment_type.py | GarmentType | _compute_kanban_image_url | 349 |
| models/garment_type.py | GarmentType | create | 361 |
| models/garment_type.py | GarmentType | write | 381 |
| models/garment_type.py | GarmentType | _check_service_product | 404 |
| models/garment_type.py | GarmentType | _ensure_default_garment_types | 410 |
| models/garment_type.py | GarmentType | _compute_guide_image_filename | 491 |
| models/garment_type.py | GarmentType | _default_diagram_filename_for_garment | 511 |
| models/garment_type.py | GarmentType | _read_static_image_base64 | 566 |
| models/garment_type.py | GarmentType | _initialize_default_diagrams | 578 |
| models/garment_type.py | GarmentType | _sync_diagram_custom_flags | 592 |
| models/garment_type.py | GarmentType | _get_or_create_service_product | 625 |
| models/garment_type.py | GarmentType | action_load_default_measurements | 657 |
| models/measurement_template.py | MeasurementTemplate | _sync_garments | 39 |
| models/measurement_template.py | MeasurementTemplate | copy | 42 |
| models/measurement_template.py | MeasurementTemplate | write | 46 |
| models/measurement_template.py | MeasurementTemplate | _seed_measurement_templates | 54 |
| models/measurement_template.py | MeasurementTemplate | _seed_pakistani_templates | 113 |
| models/measurement_template.py | MeasurementTemplate | _ensure_coat_classic | 117 |
| models/measurement_template.py | MeasurementTemplate | _ensure_waistcoat_classic | 146 |
| models/measurement_template.py | MeasurementTemplate | _ensure_shalwar_kameez_default_profiles | 159 |
| models/measurement_template.py | MeasurementTemplate | _correct_ladies_ten_defaults | 239 |
| models/measurement_template.py | MeasurementTemplate | _correct_gents_nine_defaults | 298 |
| models/measurement_template.py | MeasurementTemplate | _sync_required_measurement_defaults | 364 |
| models/measurement_template.py | MeasurementTemplate | _ensure_coat_default_profile | 409 |
| models/measurement_template.py | MeasurementTemplate | _update_coat_reference_labels | 478 |
| models/measurement_template.py | MeasurementTemplate | _ensure_pant_default_profile | 495 |
| models/measurement_template.py | MeasurementTemplate | _ensure_shirt_default_profile | 622 |
| models/measurement_template.py | MeasurementTemplateLine | _onchange_definition | 784 |
| models/measurement_template.py | MeasurementTemplateLine | create | 791 |
| models/measurement_template.py | MeasurementTemplateLine | write | 804 |
| models/measurement_template.py | MeasurementTemplateLine | unlink | 815 |
| models/measurement_template.py | MeasurementType | write | 828 |
| models/measurement_template.py | GarmentType | _matching_measurement_templates | 849 |
| models/measurement_template.py | GarmentType | _ensure_measurement_templates | 859 |
| models/measurement_template.py | GarmentType | _active_measurement_entries | 871 |
| models/measurement_template.py | GarmentType | _sync_template_measurement_types | 877 |
| models/measurement_template.py | GarmentType | write | 893 |
| models/measurement_template.py | GarmentType | _get_default_measurement_names | 901 |
| models/measurement_template.py | GarmentType | _load_default_measurements | 907 |
| models/measurement_value.py | GarmentMeasurementLine | _compute_measurement_inputs | 94 |
| models/measurement_value.py | GarmentMeasurementLine | _combine_tailor_print_values | 100 |
| models/measurement_value.py | GarmentMeasurementLine | _tailor_print_value | 113 |
| models/measurement_value.py | GarmentMeasurementLine | _display_in_unit | 118 |
| models/measurement_value.py | GarmentMeasurementLine | _set_measurement_input | 123 |
| models/measurement_value.py | GarmentMeasurementLine | _update_measurement_values | 129 |
| models/measurement_value.py | GarmentMeasurementLine | _inverse_value_input | 138 |
| models/measurement_value.py | GarmentMeasurementLine | _inverse_inch_input | 142 |
| models/measurement_value.py | GarmentMeasurementLine | _onchange_value_input | 147 |
| models/measurement_value.py | GarmentMeasurementLine | _onchange_inch_input | 151 |
| models/measurement_value.py | GarmentMeasurementLine | _compute_value_display | 155 |
| models/measurement_value.py | GarmentMeasurementLine | _compute_inch_value | 160 |
| models/measurement_value.py | GarmentMeasurementLine | _inverse_inch_value | 164 |
| models/measurement_value.py | GarmentMeasurementLine | _identity_key | 201 |
| models/measurement_value.py | GarmentMeasurementLine | _compute_presentation | 216 |
| models/measurement_value.py | GarmentMeasurementLine | create | 235 |
| models/measurement_value.py | GarmentMeasurementLine | _default_selected | 252 |
| models/measurement_value.py | GarmentMeasurementLine | write | 255 |
| models/measurement_value.py | GarmentMeasurementLine | _validate_inch_input | 281 |
| models/measurement_value.py | GarmentMeasurementLine | _check_finite_measurement | 296 |
| models/measurement_value.py | GarmentMeasurementLine | _check_input_representation | 304 |
| models/measurement_value.py | GarmentMeasurementLine | _check_component | 312 |
| models/measurement_value.py | GarmentMeasurementLine | action_convert_unit | 317 |
| models/measurement_value.py | TailoringOrderLine | _compute_garment_has_custom_diagram | 343 |
| models/measurement_value.py | TailoringOrderLine | _compute_pant_measurement_input | 355 |
| models/measurement_value.py | TailoringOrderLine | _compute_shirt_measurement_input | 368 |
| models/measurement_value.py | TailoringOrderLine | _compute_coat_measurement_input | 379 |
| models/measurement_value.py | TailoringOrderLine | _compute_gents_measurement_input | 385 |
| models/measurement_value.py | TailoringOrderLine | _compute_show_measurement_guide | 394 |
| models/measurement_value.py | TailoringOrderLine | _new_measurement_commands | 409 |
| models/measurement_value.py | TailoringOrderLine | default_get | 419 |
| models/measurement_value.py | TailoringOrderLine | create | 427 |
| models/measurement_value.py | TailoringOrderLine | _compute_configured_measurement_types | 441 |
| models/measurement_value.py | TailoringOrderLine | _measurement_specs | 446 |
| models/measurement_value.py | TailoringOrderLine | _specs_for_garment | 451 |
| models/measurement_value.py | TailoringOrderLine | _measurement_configuration_commands | 468 |
| models/measurement_value.py | TailoringOrderLine | _history_values | 510 |
| models/measurement_value.py | TailoringOrderLine | _previous_measurement_line | 537 |
| models/measurement_value.py | TailoringOrderLine | get_measurement_history | 553 |
| models/measurement_value.py | TailoringOrderLine | action_load_measurements | 577 |
| models/pant_classic.py | PantClassicOrderLine | _is_pant_classic | 16 |
| models/pant_classic.py | PantClassicOrderLine | _pant_choice_map | 20 |
| models/pant_classic.py | PantClassicOrderLine | _compute_pant_choices | 39 |
| models/pant_classic.py | PantClassicOrderLine | _set_pant_choice | 46 |
| models/pant_classic.py | PantClassicOrderLine | _inverse_pant_type | 59 |
| models/pant_classic.py | PantClassicOrderLine | _inverse_pant_bottom_style | 63 |
| models/pant_classic.py | PantClassicOrderLine | _pant_classic_fields | 66 |
| models/pant_classic.py | PantClassicOrderLine | _pant_classic_snapshot | 69 |
| models/pant_classic.py | PantClassicOrderLine | _reuse_customer_measurements | 79 |
| models/pant_classic.py | PantClassicOrderLine | create | 100 |
| models/pant_classic.py | PantClassicOrderLine | get_measurement_history | 106 |
| models/pant_classic.py | PantClassicConfiguration | _ensure_pant_classic | 118 |
| models/pant_classic.py | PantClassicMeasurement | _inverse_value_input | 149 |
| models/pant_classic.py | PantClassicMeasurement | _inverse_inch_input | 156 |
| models/receipt_logo.py | ReceiptCompanyLogo | _tailoring_receipt_logo | 9 |
| models/receive_payment.py | ReceivePaymentOrder | action_receive_payment | 11 |
| models/receive_payment.py | ReceivePaymentOrder | action_auto_receive_payment | 31 |
| models/receive_payment.py | TailoringReceiptPayment | create | 110 |
| models/receive_payment.py | TailoringReceiptPayment | write | 115 |
| models/receive_payment.py | TailoringPaymentRegister | create | 127 |
| models/receive_payment.py | TailoringPaymentRegister | write | 132 |
| models/receive_payment.py | TailoringPaymentRegister | _create_payments | 137 |
| models/res_config_settings.py | ResConfigSettings | get_values | 24 |
| models/res_config_settings.py | ResConfigSettings | set_values | 35 |
| models/shirt_classic.py | ShirtClassicOrderLine | _is_shirt_classic | 14 |
| models/shirt_classic.py | ShirtClassicOrderLine | _shirt_classic_fields | 18 |
| models/shirt_classic.py | ShirtClassicOrderLine | _shirt_classic_snapshot | 23 |
| models/shirt_classic.py | ShirtClassicOrderLine | _reuse_customer_measurements | 40 |
| models/shirt_classic.py | ShirtClassicOrderLine | _canonical_shirt_measurement | 66 |
| models/shirt_classic.py | ShirtClassicOrderLine | write | 72 |
| models/shirt_classic.py | ShirtClassicOrderLine | create | 76 |
| models/shirt_classic.py | ShirtClassicOrderLine | get_measurement_history | 83 |
| models/shirt_classic.py | ShirtClassicMeasurement | _inverse_value_input | 106 |
| models/shirt_classic.py | ShirtClassicConfiguration | _ensure_shirt_classic | 121 |
| models/shirt_classic.py | ShirtClassicCustomerProfile | _shirt_classic_print_data | 147 |
| models/style_option.py | TailoringStyleOption | _compute_choice_count | 34 |
| models/style_option.py | TailoringStyleOption | _check_default_choice | 39 |
| models/style_option.py | TailoringStyleOption | _ensure_starter_options | 45 |
| models/style_option.py | TailoringStyleOption | _ensure_urdu_labels | 79 |
| models/style_option.py | TailoringStyleChoice | _check_question_reassignment | 108 |
| models/style_option.py | TailoringStyleAnswer | _compute_bilingual_style | 144 |
| models/style_option.py | TailoringStyleAnswer | _compute_applicable | 189 |
| models/style_option.py | TailoringStyleAnswer | create | 195 |
| models/style_option.py | TailoringStyleAnswer | write | 207 |
| models/style_option.py | TailoringStyleAnswer | _check_choice | 217 |
| models/style_order.py | TailoringOrder | _compute_department_warning | 11 |
| models/style_order.py | TailoringOrder | _onchange_department_warning | 24 |
| models/style_order.py | TailoringOrderLine | _compute_display_name | 84 |
| models/style_order.py | TailoringOrderLine | _applicable_style_options | 89 |
| models/style_order.py | TailoringOrderLine | _initialize_configuration | 102 |
| models/style_order.py | TailoringOrderLine | create | 150 |
| models/style_order.py | TailoringOrderLine | write | 156 |
| models/style_order.py | TailoringOrderLine | _validate_required_styles | 165 |
| models/style_order.py | TailoringOrderLine | _onchange_style_setup | 195 |
| models/style_order.py | TailoringOrderLine | _onchange_garment_type_id | 199 |
| models/style_order.py | TailoringOrderLine | _previous_measurement_line | 211 |
| models/style_order.py | TailoringOrderLine | _check_measurement_source | 230 |
| models/style_order.py | TailoringOrderLine | get_measurement_history | 237 |
| models/style_order.py | TailoringOrderLine | action_load_measurements | 258 |
| models/style_order.py | TailoringOrderLine | action_preview_measurements | 277 |
| models/style_order.py | TailoringOrderLine | _initialize_missing_style_answers | 289 |
| models/style_order.py | GarmentMeasurementLine | write | 304 |
| models/tailoring_cutter.py | TailoringCutter | create | 56 |
| models/tailoring_order.py | TailoringOrder | _get_tailoring_currency | 54 |
| models/tailoring_order.py | TailoringOrder | _compute_customer_id_code | 125 |
| models/tailoring_order.py | TailoringOrder | _check_customer_phone_format | 131 |
| models/tailoring_order.py | TailoringOrder | _compute_order_line_count | 206 |
| models/tailoring_order.py | TailoringOrder | _compute_kanban_garment_summary | 237 |
| models/tailoring_order.py | TailoringOrder | _compute_is_overdue | 248 |
| models/tailoring_order.py | TailoringOrder | _compute_kanban_details | 258 |
| models/tailoring_order.py | TailoringOrder | _search | 298 |
| models/tailoring_order.py | TailoringOrder | _compute_measurement_readiness | 325 |
| models/tailoring_order.py | TailoringOrder | _measurement_blocking_reasons | 331 |
| models/tailoring_order.py | TailoringOrder | _fabric_blocking_reasons | 365 |
| models/tailoring_order.py | TailoringOrder | _cutting_blocking_reasons | 369 |
| models/tailoring_order.py | TailoringOrder | _validate_stitching_measurements | 373 |
| models/tailoring_order.py | TailoringOrder | _validate_stitching_cutting | 382 |
| models/tailoring_order.py | TailoringOrder | _validate_stitching_readiness | 391 |
| models/tailoring_order.py | TailoringOrder | action_start_stitching | 452 |
| models/tailoring_order.py | TailoringOrder | action_mark_done | 463 |
| models/tailoring_order.py | TailoringOrder | action_mark_delivered | 469 |
| models/tailoring_order.py | TailoringOrder | _compute_amount_total | 507 |
| models/tailoring_order.py | TailoringOrder | _paid_amount_in_order_currency | 511 |
| models/tailoring_order.py | TailoringOrder | _compute_remaining_balance | 526 |
| models/tailoring_order.py | TailoringOrder | _validate_delivery_payment | 531 |
| models/tailoring_order.py | TailoringOrder | _check_advance_payment | 556 |
| models/tailoring_order.py | TailoringOrder | _check_delivery_date | 564 |
| models/tailoring_order.py | TailoringOrder | _lock_management_records | 592 |
| models/tailoring_order.py | TailoringOrder | _linked_accounting_records | 617 |
| models/tailoring_order.py | TailoringOrder | _financial_blocking_reasons | 625 |
| models/tailoring_order.py | TailoringOrder | _operational_blocking_reasons | 651 |
| models/tailoring_order.py | TailoringOrder | _cancellation_blocking_reasons | 683 |
| models/tailoring_order.py | TailoringOrder | _reset_blocking_reasons | 696 |
| models/tailoring_order.py | TailoringOrder | _draft_invoice_deletion_reasons | 705 |
| models/tailoring_order.py | TailoringOrder | _deletion_blocking_reasons | 733 |
| models/tailoring_order.py | TailoringOrder | _check_order_deletion_access | 749 |
| models/tailoring_order.py | TailoringOrder | action_open_deletion_wizard | 758 |
| models/tailoring_order.py | TailoringOrder | unlink | 771 |
| models/tailoring_order.py | TailoringOrder | _deletion_snapshot | 778 |
| models/tailoring_order.py | TailoringOrder | _prepare_accounting_for_deletion | 793 |
| models/tailoring_order.py | TailoringOrder | _unlink_eligible_orders | 845 |
| models/tailoring_order.py | TailoringOrder | _check_admin_reset_access | 926 |
| models/tailoring_order.py | TailoringOrder | action_open_reset_wizard | 931 |
| models/tailoring_order.py | TailoringOrder | _check_cancel_access | 943 |
| models/tailoring_order.py | TailoringOrder | action_cancel | 950 |
| models/tailoring_order.py | TailoringOrder | action_open_cancel_wizard | 962 |
| models/tailoring_order.py | TailoringOrder | _cancel_order | 975 |
| models/tailoring_order.py | TailoringOrder | _reset_to_pending | 1022 |
| models/tailoring_order.py | TailoringOrder | _find_customer_partner | 1061 |
| models/tailoring_order.py | TailoringOrder | _get_customer_partner | 1096 |
| models/tailoring_order.py | TailoringOrder | action_print_counter_receipt | 1113 |
| models/tailoring_order.py | TailoringOrder | action_print_customer_receipt | 1125 |
| models/tailoring_order.py | TailoringOrder | action_print_tailor_receipt | 1137 |
| models/tailoring_order.py | TailoringOrder | action_print_all_receipts | 1154 |
| models/tailoring_order.py | TailoringOrder | create | 1176 |
| models/tailoring_order.py | TailoringOrder | write | 1236 |
| models/tailoring_order.py | TailoringOrder | _sync_draft_invoice | 1347 |
| models/tailoring_order.py | TailoringOrder | action_create_invoice | 1395 |
| models/tailoring_order.py | TailoringOrder | action_view_invoice | 1498 |
| models/tailoring_order.py | TailoringOrder | action_register_payment | 1513 |
| models/tailoring_order.py | TailoringOrderResetLog | create | 1565 |
| models/tailoring_order_line.py | TailoringOrderLine | _default_tailor_id | 75 |
| models/tailoring_order_line.py | TailoringOrderLine | _compute_display_name | 142 |
| models/tailoring_order_line.py | TailoringOrderLine | default_get | 157 |
| models/tailoring_order_line.py | TailoringOrderLine | create | 197 |
| models/tailoring_order_line.py | TailoringOrderLine | write | 236 |
| models/tailoring_order_line.py | TailoringOrderLine | unlink | 246 |
| models/tailoring_order_line.py | TailoringOrderLine | _onchange_garment_type_id | 261 |
| models/tailoring_order_line.py | TailoringOrderLine | action_load_measurements | 297 |
| models/tailoring_order_line.py | TailoringOrderLine | _onchange_price_unit | 355 |
| models/tailoring_order_line.py | TailoringOrderLine | _compute_subtotal | 363 |
| models/tailoring_order_line.py | TailoringOrderLine | _check_values | 372 |
| models/tailoring_tailor.py | TailoringTailor | _check_default_active | 42 |
| models/tailoring_tailor.py | TailoringTailor | _check_default_tailor_permission | 47 |
| models/tailoring_tailor.py | TailoringTailor | create | 52 |
| models/tailoring_tailor.py | TailoringTailor | write | 66 |
| models/tailoring_tailor.py | TailoringTailor | _get_default_tailor | 94 |
| pos_integration/tailoring_order.py | TailoringOrder | _navigation_action | 9 |
| pos_integration/tailoring_order.py | TailoringOrder | action_open_pos | 23 |
| pos_integration/tailoring_order.py | TailoringOrder | action_open_stitching | 29 |
| tests/test_classic_interface.py | TestClassicInterface | _printed_value | 11 |
| tests/test_classic_interface.py | TestClassicInterface | _line | 21 |
| tests/test_classic_interface.py | TestClassicInterface | test_nineteen_values_modes_and_notes | 29 |
| tests/test_classic_interface.py | TestClassicInterface | test_second_column_unrestricted_text | 64 |
| tests/test_classic_interface.py | TestClassicInterface | test_category_validation_and_long_measurements | 94 |
| tests/test_classic_interface.py | TestClassicInterface | test_form_save_category_validation_and_rollback | 138 |
| tests/test_classic_interface.py | TestClassicInterface | test_form_save_batch_is_atomic | 176 |
| tests/test_classic_interface.py | TestClassicInterface | test_all_styles_and_printed_cells | 196 |
| tests/test_classic_interface.py | TestClassicInterface | test_combined_print_notation_examples | 234 |
| tests/test_classic_interface.py | TestClassicInterface | test_measurements_and_design_only_on_tailor_copy | 244 |
| tests/test_classic_interface.py | TestClassicInterface | test_single_print_box_all_configured_garments | 289 |
| tests/test_classic_interface.py | TestClassicInterface | test_history_preserves_extra_positions | 325 |
| tests/test_classic_interface.py | TestClassicInterface | test_other_garments_and_legacy_mode | 338 |
| tests/test_classic_interface.py | TestClassicInterface | test_company_protection | 349 |
| tests/test_classic_interface.py | TestClassicInterface | test_waistcoat_classic_mapping_and_persistence | 363 |
| tests/test_classic_interface.py | TestClassicInterface | test_other_gents_toggle_without_classic_layout | 399 |
| tests/test_classic_interface.py | TestClassicInterface | test_coat_classic_persistence_history_repeat_and_print | 405 |
| tests/test_classic_interface.py | TestClassicInterface | test_coat_additional_button_value | 441 |
| tests/test_classic_interface.py | TestClassicInterface | test_shirt_configuration_persistence_history_repeat_and_print | 453 |
| tests/test_classic_interface.py | TestClassicInterface | test_shirt_configuration_is_dynamic_and_unit_safe | 513 |
| tests/test_classic_interface.py | TestClassicInterface | test_shirt_classic_exact_display_and_neutral_eighth_value | 542 |
| tests/test_classic_interface.py | TestClassicInterface | test_pant_classic_persistence_history_repeat_and_print | 565 |
| tests/test_classic_interface.py | TestClassicInterface | test_pant_configuration_idempotence_and_legacy_choices | 632 |
| tests/test_classic_interface.py | TestClassicInterface | test_pant_gidri_spelling_upgrade_preserves_identity_and_values | 650 |
| tests/test_classic_interface.py | TestClassicInterface | test_classic_pant_selected_profile_uses_configured_component | 676 |
| tests/test_classic_interface.py | TestClassicInterface | test_classic_configuration_does_not_guess_from_labels | 724 |
| tests/test_classic_interface.py | TestClassicInterface | test_receipt_logo_uses_order_company_and_bundled_fallback | 737 |
| tests/test_classic_interface.py | TestClassicInterface | test_half_display_in_customer_measurement_sheet_preserves_other_text | 764 |
| tests/test_currency_integrity.py | TestCurrencyIntegrity | setUpClass | 13 |
| tests/test_currency_integrity.py | TestCurrencyIntegrity | order | 40 |
| tests/test_currency_integrity.py | TestCurrencyIntegrity | test_settings_preserve_existing_orders_company_and_posted_money | 50 |
| tests/test_currency_integrity.py | TestCurrencyIntegrity | test_customer_summary_converts_company_signed_totals_once | 72 |
| tests/test_currency_integrity.py | TestCurrencyIntegrity | test_invoice_company_follows_order_not_current_company | 91 |
| tests/test_currency_integrity.py | TestCurrencyIntegrity | test_receipt_parser_keeps_pages_styles_unicode_and_void_elements | 101 |
| tests/test_currency_integrity.py | TestCurrencyIntegrity | test_latest_order_search_cannot_infer_another_company_state | 111 |
| tests/test_currency_integrity.py | TestCurrencyIntegrity | test_active_invoice_uniqueness_is_enforced_by_database | 125 |
| tests/test_currency_integrity.py | TestCurrencyIntegrity | test_unproven_orphan_audit_is_retained_but_not_exposed | 142 |
| tests/test_currency_integrity.py | TestCurrencyIntegrity | test_uniqueness_preflight_stops_without_rewriting_duplicates | 153 |
| tests/test_currency_integrity.py | TestCurrencyIntegrity | test_cutting_history_append_only_for_staff_manager_and_admin | 172 |
| tests/test_currency_integrity.py | TestCurrencyIntegrity | test_inactive_legacy_default_does_not_brick_or_relabel_history | 204 |
| tests/test_currency_integrity.py | TestCurrencyIntegrity | test_customer_profile_read_does_not_sync_hidden_company_measurements | 219 |
| tests/test_customer_history.py | TestCustomerHistory | setUpClass | 14 |
| tests/test_customer_history.py | TestCustomerHistory | order | 36 |
| tests/test_customer_history.py | TestCustomerHistory | line | 44 |
| tests/test_customer_history.py | TestCustomerHistory | deliver | 48 |
| tests/test_customer_history.py | TestCustomerHistory | test_01_identity_normalizes_phone_and_preserves_collisions | 57 |
| tests/test_customer_history.py | TestCustomerHistory | test_02_ambiguous_contacts_require_explicit_choice | 67 |
| tests/test_customer_history.py | TestCustomerHistory | test_03_repeat_order_is_fresh_and_requires_delivery | 74 |
| tests/test_customer_history.py | TestCustomerHistory | test_04_measurement_revision_reuse_is_an_independent_snapshot | 157 |
| tests/test_customer_history.py | TestCustomerHistory | test_05_reuse_is_customer_garment_and_department_specific | 181 |
| tests/test_customer_history.py | TestCustomerHistory | test_06_units_and_archived_history_are_preserved | 196 |
| tests/test_customer_history.py | TestCustomerHistory | test_07_suit_and_item_totals_and_stage_counts | 209 |
| tests/test_customer_history.py | TestCustomerHistory | test_08_new_fabric_does_not_copy_or_change_old_fabric | 235 |
| tests/test_customer_history.py | TestCustomerHistory | test_09_delivered_children_are_protected_for_staff | 249 |
| tests/test_customer_history.py | TestCustomerHistory | test_10_migration_preserves_existing_links_and_business_snapshots | 269 |
| tests/test_customer_history.py | TestCustomerHistory | test_11_profile_publish_is_explicit_and_duplicate_saves_do_not_duplicate | 280 |
| tests/test_customer_history.py | TestCustomerHistory | test_12_separate_invoices_and_posted_accounting_totals | 290 |
| tests/test_customer_history.py | TestCustomerHistory | test_13_master_edits_do_not_rewrite_historical_order_snapshots | 319 |
| tests/test_customer_history.py | TestCustomerHistory | test_14_legacy_ambiguous_links_are_reported_not_guessed | 330 |
| tests/test_customer_history.py | TestCustomerHistory | test_15_delivered_styles_and_child_deletions_are_protected | 337 |
| tests/test_customer_history.py | TestCustomerHistory | test_16_native_new_order_loads_profile_before_save | 350 |
| tests/test_customer_history.py | TestCustomerHistory | test_17_existing_receipt_templates_render_customer_and_order | 365 |
| tests/test_customer_history.py | TestCustomerHistory | test_18_dashboard_latest_records_reuse_existing_history | 377 |
| tests/test_customer_history.py | TestCustomerHistory | test_19_customer_dashboard_menu_and_source_layout | 402 |
| tests/test_customer_history.py | TestCustomerHistory | test_20_reference_profile_view_and_navigation | 419 |
| tests/test_customer_history.py | TestCustomerHistory | test_21_measurement_sheet_prints_saved_revisions | 439 |
| tests/test_customer_history.py | TestCustomerHistory | test_mandatory_measurement_validation_and_fraction_display | 473 |
| tests/test_customer_history.py | TestCustomerHistory | test_22_customer_remaining_balance_calculation | 534 |
| tests/test_customer_history.py | TestCustomerHistory | test_28_tailoring_latest_order_search_and_dependency | 596 |
| tests/test_customer_id.py | TestCustomerId | order | 9 |
| tests/test_customer_id.py | TestCustomerId | test_phone_is_required | 16 |
| tests/test_customer_id.py | TestCustomerId | test_formats_and_preserves_leading_zeroes | 21 |
| tests/test_customer_id.py | TestCustomerId | test_phone_edits_update_code_without_changing_order_reference | 32 |
| tests/test_customer_id.py | TestCustomerId | test_collisions_archived_cancelled_and_other_pages_remain_searchable | 41 |
| tests/test_customer_id.py | TestCustomerId | test_short_numbers_do_not_get_invented_digits | 56 |
| tests/test_customer_id.py | TestCustomerId | test_native_form_requires_phone_and_updates_readonly_customer_id | 64 |
| tests/test_delivery_payment.py | TestDeliveryPayment | setUpClass | 12 |
| tests/test_delivery_payment.py | TestDeliveryPayment | order | 33 |
| tests/test_delivery_payment.py | TestDeliveryPayment | pay | 50 |
| tests/test_delivery_payment.py | TestDeliveryPayment | assert_blocked | 55 |
| tests/test_delivery_payment.py | TestDeliveryPayment | test_01_missing_draft_and_cancelled_invoices_block_delivery | 62 |
| tests/test_delivery_payment.py | TestDeliveryPayment | test_02_multiple_reconciled_payments_update_balance_and_allow_delivery | 71 |
| tests/test_delivery_payment.py | TestDeliveryPayment | test_03_delivered_order_and_children_lock_even_for_administrators | 93 |
| tests/test_delivery_payment.py | TestDeliveryPayment | test_04_forged_create_and_combined_status_write_are_blocked | 118 |
| tests/test_delivery_payment.py | TestDeliveryPayment | test_05_delivered_views_lock_admin_fields_but_keep_print_actions | 127 |
| tests/test_delivery_payment.py | TestDeliveryPayment | test_06_invoice_price_unit_and_draft_synchronization | 144 |
| tests/test_delivery_payment.py | TestDeliveryPayment | test_receive_now_multiple_payments_and_idempotency | 186 |
| tests/test_delivery_payment.py | TestDeliveryPayment | test_receive_now_rejects_invalid_and_overpayments | 203 |
| tests/test_delivery_payment.py | TestDeliveryPayment | test_new_presets_and_historical_prices | 210 |
| tests/test_delivery_payment.py | TestDeliveryPayment | test_automatic_receipts_use_accounting_and_durable_tokens | 218 |
| tests/test_delivery_payment.py | TestDeliveryPayment | test_automatic_payment_failure_rolls_back_and_preserves_totals | 236 |
| tests/test_delivery_payment.py | TestDeliveryPayment | test_default_price_custom_blank_and_historical_values | 246 |
| tests/test_delivery_payment.py | TestDeliveryPayment | test_failed_automatic_receipt_can_retry_without_duplicate | 257 |
| tests/test_delivery_payment.py | TestDeliveryPayment | test_advance_input_records_full_advance_once | 272 |
| tests/test_department_measurement.py | TestDepartmentMeasurement | order | 9 |
| tests/test_department_measurement.py | TestDepartmentMeasurement | line | 15 |
| tests/test_department_measurement.py | TestDepartmentMeasurement | shared | 20 |
| tests/test_department_measurement.py | TestDepartmentMeasurement | test_explicit_garment_classification_is_required | 36 |
| tests/test_department_measurement.py | TestDepartmentMeasurement | test_department_is_required_before_new_garment_selection | 40 |
| tests/test_department_measurement.py | TestDepartmentMeasurement | test_new_selection_validation_and_historical_department_change | 54 |
| tests/test_department_measurement.py | TestDepartmentMeasurement | test_canonical_department_measurements | 74 |
| tests/test_department_measurement.py | TestDepartmentMeasurement | test_shared_department_mapping_preserves_old_values_units_and_selection | 83 |
| tests/test_department_measurement.py | TestDepartmentMeasurement | test_both_order_requires_explicit_profile_and_persists_it | 102 |
| tests/test_department_measurement.py | TestDepartmentMeasurement | test_missing_and_conflicting_configuration_warn_without_inventing_measurements | 114 |
| tests/test_department_measurement.py | TestDepartmentMeasurement | test_profile_cannot_select_unrelated_or_opposite_configuration | 128 |
| tests/test_department_measurement.py | TestDepartmentMeasurement | test_shared_garment_history_does_not_copy_opposite_profile_values | 137 |
| tests/test_department_measurement.py | TestDepartmentMeasurement | test_manual_shared_definitions_remain_supported_with_configuration_warning | 146 |
| tests/test_fabric_catalog.py | TestFabricCatalog | test_starters_and_aliases | 8 |
| tests/test_fabric_catalog.py | TestFabricCatalog | test_explicit_creation_permissions_and_reuse | 23 |
| tests/test_fabric_catalog.py | TestFabricCatalog | test_alias_conflicts_and_archives | 38 |
| tests/test_fabric_catalog.py | TestFabricCatalog | test_initialization_preserves_user_data | 50 |
| tests/test_fabric_catalog.py | TestFabricCatalog | test_brand_selection_keeps_independent_type_and_product | 61 |
| tests/test_fabric_catalog.py | TestFabricCatalog | test_gender_suitability_labels_and_values | 73 |
| tests/test_fabric_management.py | TestFabricManagement | setUpClass | 13 |
| tests/test_fabric_management.py | TestFabricManagement | test_01_default_fabric_types_created | 71 |
| tests/test_fabric_management.py | TestFabricManagement | test_02_custom_fabric_type_creation | 83 |
| tests/test_fabric_management.py | TestFabricManagement | test_03_gents_shalwar_kameez_fabric_presets | 111 |
| tests/test_fabric_management.py | TestFabricManagement | test_04_ladies_shalwar_kameez_multiple_components | 134 |
| tests/test_fabric_management.py | TestFabricManagement | test_05_waistcoat_outer_and_lining_components | 159 |
| tests/test_fabric_management.py | TestFabricManagement | test_06_fabric_colors_and_custom_color | 196 |
| tests/test_fabric_management.py | TestFabricManagement | test_07_custom_length_preset | 222 |
| tests/test_fabric_management.py | TestFabricManagement | test_08_width_variations | 240 |
| tests/test_fabric_management.py | TestFabricManagement | test_09_fabric_shortage_warning_and_readiness | 262 |
| tests/test_fabric_management.py | TestFabricManagement | test_10_existing_order_unaffected | 295 |
| tests/test_fabric_management.py | TestFabricManagement | test_11_multiple_garment_lines_independent_fabrics | 316 |
| tests/test_fabric_management.py | TestFabricManagement | test_12_leftover_fabric_calculation | 344 |
| tests/test_fabric_management.py | TestFabricManagement | test_13_repeated_upgrade_idempotence | 377 |
| tests/test_fabric_management.py | TestFabricManagement | test_14_access_control | 396 |
| tests/test_fabric_management.py | TestFabricManagement | test_15_regression_accounting_receipts_measurements | 421 |
| tests/test_fabric_management.py | TestFabricManagement | test_16_garment_quantity_multiplication | 452 |
| tests/test_fabric_management.py | TestFabricManagement | test_17_shop_provided_fabric_and_pos_reference | 478 |
| tests/test_fabric_management.py | TestFabricManagement | test_18_returned_leftover_fabric_validation | 510 |
| tests/test_fabric_management.py | TestFabricManagement | test_19_garment_selector_filter | 548 |
| tests/test_fabric_management.py | TestFabricManagement | test_20_preservation_of_entered_fabric_data | 575 |
| tests/test_fabric_management.py | TestFabricManagement | test_21_unconfigured_garment_type_handling | 603 |
| tests/test_fabric_management.py | TestFabricManagement | test_22_active_panel_fields_mapping | 629 |
| tests/test_fabric_management.py | TestFabricManagement | test_23_backfill_existing_orders | 668 |
| tests/test_fabric_management.py | TestFabricManagement | _fabric_ui_order | 692 |
| tests/test_fabric_management.py | TestFabricManagement | test_24_fabric_filters_are_read_only_and_restore_all_garments | 701 |
| tests/test_fabric_management.py | TestFabricManagement | test_25_cross_order_selector_rejected | 715 |
| tests/test_fabric_management.py | TestFabricManagement | test_26_add_and_edit_dialog_context | 721 |
| tests/test_fabric_management.py | TestFabricManagement | test_27_received_components_cannot_be_deleted | 738 |
| tests/test_fabric_management.py | TestFabricManagement | test_28_returns_and_usage_with_zero_receipt_rejected | 744 |
| tests/test_fabric_management.py | TestFabricManagement | test_29_selector_changes_do_not_initialize_legacy_orders | 751 |
| tests/test_fabric_management.py | TestFabricManagement | test_30_staff_can_edit_but_portal_cannot_access_fabric | 763 |
| tests/test_fabric_management.py | TestFabricManagement | test_31_unsaved_order_and_cross_order_dialog_creation | 770 |
| tests/test_fabric_management.py | TestFabricManagement | test_32_type_color_filters_and_clear_preserve_receipt | 781 |
| tests/test_fabric_management.py | TestFabricManagement | test_33_zero_requirement_with_receipt_never_looks_ready | 802 |
| tests/test_fabric_management.py | TestFabricManagement | test_34_delete_action_preserves_history_and_parent_records | 811 |
| tests/test_fabric_management.py | TestFabricManagement | test_35_delete_action_obeys_access_rights | 827 |
| tests/test_fabric_management.py | TestFabricManagement | test_36_popup_defaults_presets_and_color_persistence | 834 |
| tests/test_fabric_management.py | TestFabricManagement | test_37_popup_does_not_choose_between_multiple_components | 856 |
| tests/test_fabric_management.py | TestFabricManagement | test_38_popup_preserves_saved_dimensions_and_returns | 863 |
| tests/test_fabric_management.py | TestFabricManagement | test_39_popup_profiles_search_by_component_name | 875 |
| tests/test_fabric_management.py | TestFabricManagement | test_40_popup_garment_change_clears_incompatible_component | 882 |
| tests/test_fabric_management.py | TestFabricManagement | test_41_popup_component_search_is_garment_specific | 899 |
| tests/test_fabric_management.py | TestFabricManagement | test_42_popup_garment_change_preserves_received_values | 907 |
| tests/test_fabric_management.py | TestFabricManagement | test_43_custom_palette_colors_reuse_records_and_keep_permissions | 922 |
| tests/test_fabric_management.py | TestFabricManagement | test_44_component_suggestions_preserve_received_units | 941 |
| tests/test_fabric_management.py | TestFabricManagement | test_45_custom_source_saves_and_requires_a_name | 963 |
| tests/test_fabric_management.py | TestFabricManagement | test_46_legacy_sources_survive_popup_editing | 986 |
| tests/test_fabric_management.py | TestFabricManagement | test_48_automatic_defaults_do_not_guess_between_multiple_materials | 995 |
| tests/test_fabric_management.py | TestFabricManagement | test_47_fabric_image_defaults_preserve_user_choices | 1006 |
| tests/test_fabric_management.py | TestFabricManagement | test_49_fabric_notes_field_removed_completely | 1032 |
| tests/test_fabric_management.py | TestFabricManagement | test_50_fabric_type_optional_on_save | 1037 |
| tests/test_fabric_management.py | TestFabricManagement | test_51_multi_garment_all_fabrics_appear_in_registered_fabrics | 1055 |
| tests/test_fabric_management.py | TestFabricManagement | test_52_repeat_order_copies_historical_fabric_details | 1078 |
| tests/test_fabric_management.py | TestFabricManagement | test_component_selector_removed_from_registry_schema_and_form | 1121 |
| tests/test_fabric_management.py | TestFabricManagement | test_save_and_repeat_without_selector_preserves_fabric_data | 1146 |
| tests/test_fabric_summary.py | TestFabricSummary | setUpClass | 11 |
| tests/test_fabric_summary.py | TestFabricSummary | component | 16 |
| tests/test_fabric_summary.py | TestFabricSummary | test_empty_is_pending | 22 |
| tests/test_fabric_summary.py | TestFabricSummary | test_receipt_alone_is_not_ready | 25 |
| tests/test_fabric_summary.py | TestFabricSummary | test_confirmed_receipt_ready | 28 |
| tests/test_fabric_summary.py | TestFabricSummary | test_short_component_cannot_be_offset_by_another | 31 |
| tests/test_fabric_summary.py | TestFabricSummary | test_yards_converted_to_meters | 37 |
| tests/test_fabric_summary.py | TestFabricSummary | test_different_width_requires_review | 41 |
| tests/test_fabric_summary.py | TestFabricSummary | test_missing_receipt_even_when_confirmed | 44 |
| tests/test_fabric_summary.py | TestFabricSummary | test_pending_status_is_not_receipt | 47 |
| tests/test_fabric_summary.py | TestFabricSummary | test_missing_profile_components_prevents_ready | 50 |
| tests/test_fabric_summary.py | TestFabricSummary | test_unknown_requirement_needs_review | 53 |
| tests/test_fabric_summary.py | TestFabricSummary | test_manual_review_not_overridden | 56 |
| tests/test_fabric_summary.py | TestFabricSummary | test_returned_fabric_not_available_for_cutting | 59 |
| tests/test_fabric_summary.py | TestFabricSummary | test_table_dialogs_and_summary_registration | 62 |
| tests/test_fabric_summary.py | TestFabricSummary | test_upgrade_does_not_backfill_historical_orders | 75 |
| tests/test_fabric_summary.py | TestFabricSummary | test_missing_configuration_is_distinct_from_missing_components | 80 |
| tests/test_fabric_summary.py | TestFabricSummary | test_empty_state_and_clear_filters_registered | 89 |
| tests/test_fabric_summary_sync.py | TestFabricSummarySync | setUpClass | 11 |
| tests/test_fabric_summary_sync.py | TestFabricSummarySync | order | 20 |
| tests/test_fabric_summary_sync.py | TestFabricSummarySync | receipt | 26 |
| tests/test_fabric_summary_sync.py | TestFabricSummarySync | assert_summary | 36 |
| tests/test_fabric_summary_sync.py | TestFabricSummarySync | test_01_popup_fills_empty_generated_slot_without_a_second_record | 41 |
| tests/test_fabric_summary_sync.py | TestFabricSummarySync | test_02_existing_duplicate_placeholder_is_retained_but_not_counted_twice | 54 |
| tests/test_fabric_summary_sync.py | TestFabricSummarySync | test_03_single_component_numbers_agree_with_popup_fields | 69 |
| tests/test_fabric_summary_sync.py | TestFabricSummarySync | test_04_distinct_components_and_widths_never_offset_shortages | 81 |
| tests/test_fabric_summary_sync.py | TestFabricSummarySync | test_05_edit_recomputes_and_history_cannot_be_deleted | 91 |
| tests/test_fabric_summary_sync.py | TestFabricSummarySync | test_06_deleting_an_unused_slot_retains_the_configured_requirement | 103 |
| tests/test_fabric_summary_sync.py | TestFabricSummarySync | test_07_multiple_real_receipts_are_not_merged_or_hidden | 110 |
| tests/test_fabric_summary_sync.py | TestFabricSummarySync | test_08_yards_normalize_identically_in_popup_and_parent | 119 |
| tests/test_fabric_summary_sync.py | TestFabricSummarySync | test_09_popup_records_receipt_without_inventing_cutting_approval | 128 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | _suspected_duplicate | 13 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_duplicate_archiving_preserves_historical_references | 22 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_selected_cleanup_archives_safe_records_and_reports_conflicts | 45 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_selected_cleanup_is_idempotent_and_rechecks_latest_configuration | 59 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_selected_cleanup_requires_administrator | 74 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_separate_equivalent_service_products_are_preserved | 82 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_different_product_prices_remain_blocked | 98 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_different_configuration_and_both_gender_are_not_merged | 107 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_missing_products_are_reported_without_creating_products | 119 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_archived_duplicate_stays_archived_across_default_reloads | 130 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_duplicate_cleanup_is_restricted_and_ignores_other_garments | 141 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_alias_initialization_normalizes_names_and_reuses_archives | 153 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | _reload_defaults | 177 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_defaults_and_repeated_xml_loading | 183 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_upgrade_preserves_customized_defaults_and_custom_garments | 199 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_adopts_exact_department_alias_without_writing_legacy_data | 217 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_unique_both_legacy_record_is_reused_without_changes | 231 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_ambiguous_legacy_records_require_review | 246 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_xml_upgrade_adopts_legacy_both_pant | 257 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_all_default_measurement_templates | 273 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_unknown_names_do_not_receive_substring_template | 289 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_manual_creation_order_lines_and_existing_data | 297 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_existing_internal_access_and_configuration_menu | 324 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_automatic_service_creation_and_batch_reuse | 340 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_reused_service_configuration_and_rename_are_preserved | 356 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_explicit_product_and_archived_legacy_service_reuse | 378 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_unrelated_products_and_literal_names | 390 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_automatic_templates_for_all_nine_names | 403 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_manual_measurements_are_never_overwritten | 415 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_failed_creation_rolls_back_garment_and_service | 428 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_internal_user_automation_does_not_grant_product_write_access | 436 |
| tests/test_garment_configuration.py | TestGarmentConfiguration | test_automated_garment_order_invoice_uses_order_price | 448 |
| tests/test_garment_dropdown.py | TestGarmentDropdown | selectors | 14 |
| tests/test_garment_dropdown.py | TestGarmentDropdown | domain | 22 |
| tests/test_garment_dropdown.py | TestGarmentDropdown | context | 27 |
| tests/test_garment_dropdown.py | TestGarmentDropdown | test_all_compiled_selectors_respect_department | 32 |
| tests/test_garment_dropdown.py | TestGarmentDropdown | test_search_more_uses_the_configuration_list_and_search_views | 43 |
| tests/test_garment_dropdown.py | TestGarmentDropdown | test_autocomplete_and_dialog_search_share_active_records_for_staff | 66 |
| tests/test_garment_dropdown.py | TestGarmentDropdown | test_new_archived_and_historical_garments | 83 |
| tests/test_garment_dropdown.py | TestGarmentDropdown | test_unsaved_line_selection_preserves_order_data | 103 |
| tests/test_garment_dropdown.py | TestGarmentDropdown | test_order_dropdown_creation_uses_full_form_and_requires_department | 122 |
| tests/test_garment_guide_mapping.py | TestGarmentGuideMapping | _get_model | 38 |
| tests/test_garment_guide_mapping.py | TestGarmentGuideMapping | test_all_guide_image_files_exist_and_non_empty | 48 |
| tests/test_garment_guide_mapping.py | TestGarmentGuideMapping | test_backend_resolver_function_exact_matches | 56 |
| tests/test_garment_guide_mapping.py | TestGarmentGuideMapping | test_xml_id_resolver_matches_data_file | 69 |
| tests/test_garment_guide_mapping.py | TestGarmentGuideMapping | test_waistcoat_not_misidentified_as_coat | 87 |
| tests/test_garment_guide_mapping.py | TestGarmentGuideMapping | test_ladies_trouser_not_misidentified_as_pant | 94 |
| tests/test_garment_guide_mapping.py | TestGarmentGuideMapping | test_unknown_garment_returns_false_no_misleading_fallback | 101 |
| tests/test_garment_guide_mapping.py | TestGarmentGuideMapping | test_non_garment_images_never_assigned | 117 |
| tests/test_garment_order_lines.py | TestGarmentOrderLines | setUpClass | 16 |
| tests/test_garment_order_lines.py | TestGarmentOrderLines | _get_allowed_garments | 41 |
| tests/test_garment_order_lines.py | TestGarmentOrderLines | test_09_configuration_create_rename_archive_and_both | 49 |
| tests/test_garment_order_lines.py | TestGarmentOrderLines | test_10_configuration_settings_and_archived_reference_preserved | 71 |
| tests/test_garment_order_lines.py | TestGarmentOrderLines | test_01_gents_order_garment_filtering | 108 |
| tests/test_garment_order_lines.py | TestGarmentOrderLines | test_02_ladies_order_garment_filtering | 123 |
| tests/test_garment_order_lines.py | TestGarmentOrderLines | test_03_both_department_filtering | 138 |
| tests/test_garment_order_lines.py | TestGarmentOrderLines | test_04_new_configuration_garment | 152 |
| tests/test_garment_order_lines.py | TestGarmentOrderLines | test_05_department_change_preserves_lines_and_warns | 176 |
| tests/test_garment_order_lines.py | TestGarmentOrderLines | test_06_price_and_subtotal_calculation | 211 |
| tests/test_garment_order_lines.py | TestGarmentOrderLines | test_07_existing_orders_integrity | 235 |
| tests/test_garment_order_lines.py | TestGarmentOrderLines | test_08_auto_garment_filter_toggle | 263 |
| tests/test_garment_order_lines.py | TestGarmentOrderLines | test_09_department_onchange_blocks_cross_switching_between_gents_and_ladies | 285 |
| tests/test_garment_order_lines.py | TestGarmentOrderLines | test_11_stitching_price_dropdown_and_subtotal | 340 |
| tests/test_garment_order_lines.py | TestGarmentOrderLines | test_12_default_tailor_configuration_and_assignment | 397 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | _line | 14 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | _active | 34 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_gents_kameez_shalwar_groups_and_independent_waists | 39 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_ladies_kameez_configuration | 53 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_waistcoat_is_dedicated | 60 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_ghagra_optional_blouse_and_dupatta_package | 67 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_gharara_is_not_ghagra_or_shalwar | 83 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_blouse_dupatta_pant_shirt_defaults | 90 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_custom_definition_appears_and_can_be_archived_without_data_loss | 102 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_urdu_labels_and_required_metadata | 123 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_multiple_garment_lines_do_not_share_values | 131 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_history_matches_components_customer_and_preserves_input | 139 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_units_are_snapshotted_and_conversion_is_numerically_correct | 155 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_legacy_migration_preserves_numeric_values | 175 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_repeated_seed_preserves_custom_configuration_and_counts | 190 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_ambiguous_legacy_waist_remains_historical | 203 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_staff_enter_values_but_template_management_remains_restricted | 221 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_missing_measurements_block_stitching | 233 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_copy_template_creates_independent_configuration | 240 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_legacy_adoption_payload_can_omit_readonly_component | 249 |
| tests/test_measurement_formatting.py | TestMeasurementFormatting | test_intentional_template_removal_is_not_reinitialized | 262 |
| tests/test_measurement_guide_configuration.py | TestMeasurementGuideConfiguration | test_garment_type_fields_exist | 22 |
| tests/test_measurement_guide_configuration.py | TestMeasurementGuideConfiguration | test_order_line_fields_exist | 37 |
| tests/test_measurement_guide_configuration.py | TestMeasurementGuideConfiguration | test_static_guide_images_all_exist | 51 |
| tests/test_measurement_guide_configuration.py | TestMeasurementGuideConfiguration | test_garment_type_views_configuration_page | 69 |
| tests/test_measurement_guide_configuration.py | TestMeasurementGuideConfiguration | test_tailoring_order_views_contain_related_guide_fields | 92 |
| tests/test_measurement_guide_configuration.py | TestMeasurementGuideConfiguration | test_database_garment_guide_defaults | 102 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_gents_default_repair_restores_nine_without_changing_other_profiles | 10 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_suit_panel_inch_input_rounds_without_rewriting_history | 29 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_suit_panel_inch_input_converts_centimeters | 54 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_suit_reference_is_scoped_to_composite_suits | 64 |
| tests/test_measurement_selection.py | TestMeasurementSelection | _line | 72 |
| tests/test_measurement_selection.py | TestMeasurementSelection | _profile | 85 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_exact_gents_nine_and_ladies_ten_defaults | 88 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_gents_history_values_do_not_override_new_checkbox_defaults | 124 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_additional_selection_and_value_survive_reopen_and_deselection | 146 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_gents_nine_labels_and_group_counts | 161 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_gents_correction_backup_and_later_edits_are_preserved | 172 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_configuration_changes_only_future_orders_and_required_is_independent | 195 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_profiles_reuse_definitions_and_other_garments_are_unchanged | 209 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_custom_definition_and_bilingual_labels | 226 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_repeated_initialization_preserves_configuration_and_history | 241 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_duplicate_order_retains_existing_fresh_measurement_behavior | 256 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_ladies_custom_configuration_is_preserved_when_profile_is_initialized | 277 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_explicit_history_application_enables_filled_additional_measurements | 302 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_coat_exact_eight_in_reference_order | 313 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_coat_reference_input_is_scoped_and_preserves_historical_precision | 329 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_coat_reference_labels_preserve_custom_wording_and_saved_values | 343 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_coat_selection_and_configuration_preserve_saved_values | 366 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_coat_initializer_is_idempotent_and_other_profiles_unchanged | 385 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_exact_ladies_shalwar_kameez_measurement_design | 400 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_pant_default_profile_and_dynamic_configuration | 447 |
| tests/test_measurement_selection.py | TestMeasurementSelection | test_shirt_default_profile_and_dynamic_configuration | 488 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | setUpClass | 15 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | order | 55 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | assert_protected | 66 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | delete | 71 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | start | 75 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | assert_delete_retains_audit | 81 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | invoiced_order | 101 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_unused_pending_order_and_draft_children_delete | 107 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_invoice_and_reverse_link_block_delete_but_allow_archive | 123 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_draft_and_posted_journal_entry_block_delete | 136 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_payment_and_advance_history_preserved | 150 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_workflow_and_assigned_workshop_activity | 174 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_fabric_receipt_cutting_returns_and_pos_history | 191 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_archive_filter_unarchive_and_delete_permissions | 205 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_batch_delete_is_atomic | 226 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_recorded_measurements_and_shared_history | 234 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_uninstall_context_cannot_bypass_business_guard | 249 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | reset_wizard | 255 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_admin_reset_preserves_garments_and_records_audit | 261 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_non_admin_cannot_open_or_execute_reset | 283 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_unsafe_resets_are_blocked | 296 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_reset_requires_reason_and_rejects_stale_or_duplicate_requests | 317 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_reset_history_protects_delete_and_preserves_archive_flag | 334 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_direct_state_writes_cannot_bypass_reset_workflow | 346 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | cancel_wizard | 359 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_cancel_is_independent_of_archive_and_default_visibility | 365 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_cancelled_reset_respects_independent_archiving | 394 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_done_delivered_cancellation_is_blocked_for_everyone | 409 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_accounting_workshop_and_receipts_block_cancellation | 429 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_stock_reference_blocks_cancel_delete_and_reset | 462 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_cancellation_requires_reason_and_rejects_stale_confirmation | 484 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_cancel_cannot_bypass_reason_or_create_new_accounting | 496 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_cancelled_board_counts_movement_and_archive | 507 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_stitching_cancellation_requires_administrator | 532 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_unpaid_draft_cancelled_invoice_and_assigned_tailor_allow_correction | 543 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_operation_specific_reasons_report_every_blocker | 568 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_cancelled_deletion_retains_restrictive_audit | 582 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_payment_links_block_correction_even_with_draft_invoice_and_zero_advance | 594 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_disposable_invoice_cleanup_sequence_preserves_constraints | 626 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_disposable_cleanup_failure_rolls_back_both_links_and_invoice | 651 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_previously_posted_cancelled_invoice_keeps_order_and_accounting_history | 679 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_cleanup_without_accounting_permissions_restores_link | 695 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_scenario_01_pending_order_without_fabric_cancellation_succeeds | 710 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_scenario_02_pending_order_with_4m_fabric_cancellation_succeeds | 720 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_scenario_03_stitching_order_with_fabric_receipt_cancellation_succeeds | 738 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_scenario_04_stitching_order_with_completed_cutting_history_cancellation_succeeds | 754 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_scenario_05_done_order_cancellation_blocked | 776 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_scenario_06_delivered_order_cancellation_blocked | 788 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_scenario_07_cancelled_order_no_protected_dependencies_admin_can_delete | 801 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_scenario_08_cancelled_order_with_protected_accounting_deletion_blocked_with_clear_explanation | 818 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_scenario_09_ordinary_staff_cannot_permanently_delete_orders | 832 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_scenario_10_archiving_preserves_all_records_and_history | 842 |
| tests/test_order_archive_delete.py | TestOrderArchiveDelete | test_scenario_11_unarchive_restores_order_cleanly | 857 |
| tests/test_order_deletion_stages.py | TestOrderDeletionStages | setUpClass | 14 |
| tests/test_order_deletion_stages.py | TestOrderDeletionStages | order | 28 |
| tests/test_order_deletion_stages.py | TestOrderDeletionStages | confirm | 41 |
| tests/test_order_deletion_stages.py | TestOrderDeletionStages | start | 45 |
| tests/test_order_deletion_stages.py | TestOrderDeletionStages | pay | 50 |
| tests/test_order_deletion_stages.py | TestOrderDeletionStages | test_production_stage_matrix_preserves_audit | 55 |
| tests/test_order_deletion_stages.py | TestOrderDeletionStages | test_payment_matrix_preserves_money_and_reconciliations | 91 |
| tests/test_order_deletion_stages.py | TestOrderDeletionStages | test_advance_and_draft_invoice | 116 |
| tests/test_order_deletion_stages.py | TestOrderDeletionStages | test_confirmation_permissions_and_cross_company | 127 |
| tests/test_order_deletion_stages.py | TestOrderDeletionStages | test_batch_failure_rolls_back_credit_notes_and_all_deletions | 144 |
| tests/test_order_deletion_stages.py | TestOrderDeletionStages | test_shared_reusable_measurements_and_attachments_survive | 157 |
| tests/test_order_deletion_stages.py | TestOrderDeletionStages | test_accounting_failure_is_atomic | 180 |
| tests/test_order_deletion_stages.py | TestOrderDeletionStages | test_existing_credit_note_blocks_duplicate_reversal | 191 |
| tests/test_order_deletion_stages.py | TestOrderDeletionStages | test_no_accounting_permission_cannot_erase_invoice | 202 |
| tests/test_order_deletion_stages.py | TestOrderDeletionStages | test_deleted_order_audit_keeps_company_isolation | 211 |
| tests/test_order_kanban.py | TestOrderKanban | setUpClass | 14 |
| tests/test_order_kanban.py | TestOrderKanban | _order | 28 |
| tests/test_order_kanban.py | TestOrderKanban | test_empty_stages_and_original_technical_selection | 35 |
| tests/test_order_kanban.py | TestOrderKanban | test_multiple_garments_quantity_and_tailors | 46 |
| tests/test_order_kanban.py | TestOrderKanban | test_workflow_buttons_and_group_membership_preserve_data | 58 |
| tests/test_order_kanban.py | TestOrderKanban | test_zero_order_balance_does_not_change_invoice_payment_status | 77 |
| tests/test_order_kanban.py | TestOrderKanban | test_board_uses_scoped_renderer_and_prevents_dragging | 88 |
| tests/test_phone_number_formatting.py | TestPhoneNumberFormatting | test_mobile_validation | 9 |
| tests/test_phone_number_formatting.py | TestPhoneNumberFormatting | test_save_reopen_and_contact_sync | 17 |
| tests/test_pos_assets.py | TestPosAssets | setUp | 14 |
| tests/test_pos_assets.py | TestPosAssets | test_stitching_registered_in_main_and_overflow_controls | 19 |
| tests/test_pos_assets.py | TestPosAssets | test_shared_link_keeps_current_pos_tab_and_cart | 30 |
| tests/test_pos_assets.py | TestPosAssets | test_mobile_actionpad_reuses_stitching_link_with_empty_cart | 41 |
| tests/test_pos_assets.py | TestPosAssets | test_hamburger_menu_available_without_cart_or_width_condition | 52 |
| tests/test_pos_assets.py | TestPosAssets | test_native_pos_bundle_and_dependencies | 63 |
| tests/test_pos_assets.py | TestPosAssets | test_backend_menu_and_form_registration | 72 |
| tests/test_pos_consolidation.py | TestPosConsolidation | test_one_navigation_view_action_and_menu | 12 |
| tests/test_pos_consolidation.py | TestPosConsolidation | test_legacy_transfer_is_idempotent_and_preserves_record_ids | 24 |
| tests/test_pos_consolidation.py | TestPosConsolidation | test_conflicting_external_id_aborts_without_merging_records | 45 |
| tests/test_pos_consolidation.py | TestPosConsolidation | test_custom_legacy_asset_override_requires_review | 61 |
| tests/test_pos_navigation.py | TestTailoringPosNavigation | setUpClass | 16 |
| tests/test_pos_navigation.py | TestTailoringPosNavigation | test_navigation_destinations_without_business_writes | 29 |
| tests/test_pos_navigation.py | TestTailoringPosNavigation | test_non_pos_user_denied_both_directions | 47 |
| tests/test_pos_navigation.py | TestTailoringPosNavigation | test_portal_user_cannot_navigate_to_tailoring | 53 |
| tests/test_pos_navigation.py | TestTailoringPosNavigation | test_navigation_menu_restricted_to_pos_users | 57 |
| tests/test_pos_navigation.py | TestTailoringPosNavigation | test_tailoring_acl_checked_even_for_pos_user | 61 |
| tests/test_pos_navigation.py | TestTailoringPosNavigation | test_links_preserve_current_tab_and_do_not_submit_forms | 67 |
| tests/test_pos_navigation.py | TestTailoringPosNavigation | test_authenticated_routes_redirect_to_checked_actions | 81 |
| tests/test_res_config_settings.py | TestResConfigSettings | setUp | 12 |
| tests/test_res_config_settings.py | TestResConfigSettings | test_01_classified_fields_no_exception | 26 |
| tests/test_res_config_settings.py | TestResConfigSettings | test_02_default_get_loads_settings_cleanly | 33 |
| tests/test_res_config_settings.py | TestResConfigSettings | test_03_default_tailor_assigned_to_new_order_lines | 41 |
| tests/test_res_config_settings.py | TestResConfigSettings | test_04_switching_default_tailor_preserves_existing_orders | 60 |
| tests/test_res_config_settings.py | TestResConfigSettings | test_05_clearing_default_tailor | 101 |
| tests/test_reset_cutting_history.py | TestResetCuttingHistory | setUpClass | 11 |
| tests/test_reset_cutting_history.py | TestResetCuttingHistory | order | 19 |
| tests/test_reset_cutting_history.py | TestResetCuttingHistory | wizard | 26 |
| tests/test_reset_cutting_history.py | TestResetCuttingHistory | test_reset_preserves_history_and_requires_fresh_cutting | 30 |
| tests/test_reset_cutting_history.py | TestResetCuttingHistory | test_cancelled_reset_and_staff_denial | 58 |
| tests/test_reset_cutting_history.py | TestResetCuttingHistory | test_completed_and_delivered_remain_protected | 69 |
| tests/test_security_remediations.py | TestSecurityRemediations | setUpClass | 29 |
| tests/test_security_remediations.py | TestSecurityRemediations | _create_basic_order | 119 |
| tests/test_security_remediations.py | TestSecurityRemediations | _advance_order_to_done | 140 |
| tests/test_security_remediations.py | TestSecurityRemediations | test_01_unauthorized_delivery_context_bypass_blocked | 149 |
| tests/test_security_remediations.py | TestSecurityRemediations | test_02_unpaid_order_delivery_strictly_rejected | 168 |
| tests/test_security_remediations.py | TestSecurityRemediations | test_03_unauthorized_default_tailor_modification_blocked | 180 |
| tests/test_security_remediations.py | TestSecurityRemediations | test_04_cross_company_record_isolation | 199 |
| tests/test_security_remediations.py | TestSecurityRemediations | test_05_unauthorized_master_data_deletion_blocked | 220 |
| tests/test_security_remediations.py | TestSecurityRemediations | test_06_fabric_cutting_audit_log_unlink_permanently_blocked | 245 |
| tests/test_security_remediations.py | TestSecurityRemediations | test_07_unauthorized_customer_measurement_access_blocked | 277 |
| tests/test_security_remediations.py | TestSecurityRemediations | test_08_concurrent_invoice_creation_protection | 288 |
| tests/test_security_remediations.py | TestSecurityRemediations | test_09_measurement_guide_image_validation | 312 |
| tests/test_security_remediations.py | TestSecurityRemediations | test_10_authorized_administrator_operations | 331 |
| tests/test_security_remediations.py | TestSecurityRemediations | test_11_authorized_tailoring_manager_operations | 348 |
| tests/test_security_remediations.py | TestSecurityRemediations | test_12_front_desk_workflow_fully_preserved | 370 |
| tests/test_security_remediations.py | TestSecurityRemediations | test_13_staff_contacts_without_configuration_or_history_privileges | 388 |
| tests/test_stitching_fabric.py | TestStitchingFabric | setUpClass | 10 |
| tests/test_stitching_fabric.py | TestStitchingFabric | order | 24 |
| tests/test_stitching_fabric.py | TestStitchingFabric | ready | 31 |
| tests/test_stitching_fabric.py | TestStitchingFabric | blocked | 38 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_01_cutting_without_material_details_allows_button_and_direct_write | 44 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_02_complete_details_without_receipt_are_not_ready | 62 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_03_shortage_cannot_be_offset_by_another_components_surplus | 69 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_04_all_components_ready_allow_stitching | 82 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_05_optional_fabric_diagnostics_do_not_block_confirmed_cutting | 90 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_06_generated_cutting_slots_require_confirmation | 100 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_07_fabric_diagnostics_optional_but_recorded_cutting_required | 114 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_08_forged_initial_state_and_combined_write_cannot_bypass | 132 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_scenario_01_measurements_complete_no_fabric_added | 142 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_scenario_02_fabric_added_measurements_missing | 172 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_scenario_03_both_measurements_and_fabric_missing | 204 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_scenario_04_measurements_and_fabric_complete_starts_stitching | 233 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_scenario_05_multiple_garment_lines_validated_independently | 285 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_scenario_06_optional_measurements_empty_does_not_block_stitching | 341 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_scenario_07_repeat_order_validates_its_new_fabric_records | 375 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_saved_zero_quantity_fabric_and_complete_cutting_allow_stitching | 443 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_without_fabric_tailor_and_delivery_date_remain_required | 464 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_repeat_without_registered_fabric_does_not_invent_required_material | 477 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_pending_in_progress_and_admin_context_cannot_bypass | 496 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_every_garment_must_be_cut | 508 |
| tests/test_stitching_fabric.py | TestStitchingFabric | test_reopening_before_stitching_requires_reconfirmation | 523 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_bilingual_style_payload_preserves_saved_ids_and_measurements | 10 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_custom_bilingual_options_and_missing_translation | 24 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_archived_and_renamed_choices_keep_historical_english_fallback | 39 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_urdu_initialization_preserves_custom_labels_and_saved_answers | 51 |
| tests/test_style_configuration.py | TestStyleConfiguration | setUpClass | 62 |
| tests/test_style_configuration.py | TestStyleConfiguration | _order | 91 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_gents_and_ladies_questions_and_measurements | 103 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_multiple_garments_keep_independent_answers | 122 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_custom_question_appears_without_code_change | 139 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_history_preview_apply_and_template_idempotence | 153 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_history_never_uses_other_customer_or_later_order | 182 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_department_changes_preserve_configuration_and_warn | 196 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_archived_and_renamed_style_answers_remain_readable | 211 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_order_copy_owns_independent_style_and_measurement_records | 221 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_style_choices_defaults_required_and_cross_line_protection | 232 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_configuration_access_is_not_granted_to_order_users | 248 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_double_data_reload_preserves_defaults_and_historical_notes | 260 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_invoice_totals_and_all_receipt_actions_are_unchanged | 271 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_native_order_form_department_and_new_line_onchange | 289 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_coat_independent_style_configuration_options | 304 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_garment_type_switch_clears_other_garment_styles | 339 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_pant_and_shirt_independent_style_configurations | 356 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_ghagra_style_configuration_options_and_choices | 389 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_ghagra_order_line_initialization_and_saving | 447 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_ghagra_and_coat_multi_line_independence | 478 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_ghagra_switch_to_coat_clears_ghagra_styles | 497 |
| tests/test_style_configuration.py | TestStyleConfiguration | test_ghagra_choice_reference_image_and_description_in_bilingual_payload | 512 |
| tests/test_tailoring_order.py | TestTailoringOrder | setUpClass | 11 |
| tests/test_tailoring_order.py | TestTailoringOrder | test_01_create_tailoring_order | 62 |
| tests/test_tailoring_order.py | TestTailoringOrder | test_02_advance_payment_validation | 87 |
| tests/test_tailoring_order.py | TestTailoringOrder | test_03_order_workflow_transitions | 119 |
| tests/test_tailoring_order.py | TestTailoringOrder | test_04_customer_measurements_copy | 174 |
| tests/test_tailoring_order.py | TestTailoringOrder | test_05_reports_rendering | 226 |
| tests/test_tailoring_order.py | TestTailoringOrder | test_06_kanban_fields_and_stage_skipping_prevention | 266 |
| tests/test_tailoring_order.py | TestTailoringOrder | test_07_auto_fetch_garment_type_and_price | 330 |
| tests/test_tailoring_order.py | TestTailoringOrder | test_create_from_garment_lines_without_quick_setup | 410 |
| tests/test_tailoring_order.py | TestTailoringOrder | test_08_browser_print_actions | 431 |
| tests/test_tailoring_order.py | TestTailoringOrder | test_09_invoice_sequential_numbering | 478 |
| tests/test_view_accessibility.py | TestViewAccessibility | test_consolidated_addon_identifies_the_author | 12 |
| tests/test_view_accessibility.py | TestViewAccessibility | test_alerts_have_appropriate_roles | 16 |
| tests/test_view_accessibility.py | TestViewAccessibility | test_fabric_region_provides_an_accessible_icon_description | 24 |
| tests/test_view_accessibility.py | TestViewAccessibility | test_pos_button_link_has_button_role_and_preserves_new_tab | 30 |
| tests/test_view_accessibility.py | TestViewAccessibility | test_reported_related_fields_have_distinct_explicit_labels | 37 |
| tests/test_workshop_cutter.py | TestWorkshopCutter | setUpClass | 10 |
| tests/test_workshop_cutter.py | TestWorkshopCutter | _create_order | 64 |
| tests/test_workshop_cutter.py | TestWorkshopCutter | test_01_cutter_profile_creation_and_sequence | 82 |
| tests/test_workshop_cutter.py | TestWorkshopCutter | test_02_cutter_dropdown_and_assignment_to_fabric | 89 |
| tests/test_workshop_cutter.py | TestWorkshopCutter | test_03_cutting_confirmation_requires_cutter | 111 |
| tests/test_workshop_cutter.py | TestWorkshopCutter | test_04_confirm_cutting_completed_saves_data_and_history | 122 |
| tests/test_workshop_cutter.py | TestWorkshopCutter | test_04b_cutting_notes_is_optional_on_confirmation | 152 |
| tests/test_workshop_cutter.py | TestWorkshopCutter | test_05_reopen_and_recutting_preserves_previous_history | 175 |
| tests/test_workshop_cutter.py | TestWorkshopCutter | test_06_start_stitching_blocked_when_cutting_incomplete | 209 |
| tests/test_workshop_cutter.py | TestWorkshopCutter | test_07_start_stitching_allowed_when_all_cutting_completed | 250 |
| tests/test_workshop_cutter.py | TestWorkshopCutter | test_08_fabric_field_mandate_and_optionality | 277 |
| tests/test_workshop_cutter.py | TestWorkshopCutter | test_13_auto_select_active_cutter_and_tailor | 331 |
| wizard/measurement_history_wizard.py | MeasurementHistoryWizard | _compute_source | 14 |
| wizard/measurement_history_wizard.py | MeasurementHistoryWizard | action_apply | 18 |
| wizard/order_reset_wizard.py | TailoringOrderResetWizard | create | 14 |
| wizard/order_reset_wizard.py | TailoringOrderResetWizard | action_confirm_reset | 32 |
| wizard/order_reset_wizard.py | TailoringOrderResetWizard | action_confirm_cancel | 40 |
| wizard/order_reset_wizard.py | TailoringOrderResetWizard | _compute_deletion_summary | 53 |
| wizard/order_reset_wizard.py | TailoringOrderResetWizard | action_confirm_delete | 63 |
| wizard/tailoring_receipt_wizard.py | TailoringReceiptWizard | _onchange_order_id | 46 |
| wizard/tailoring_receipt_wizard.py | TailoringReceiptWizard | action_print_receipt | 51 |

## File identity at inspection

Hashes describe pre-documentation-generation content, including existing historical docs; newly produced docs are not recursively included.

| Path | Bytes | SHA256 |
|---|---|---|
| MEASUREMENT_SYSTEM.md | 6880 | e3ad48af1e8ed7f5ed6553cda78b9cfebcdfe960045b228b32752584a848a5b2 |
| README.md | 43878 | bb52d28f60ad9d89640514ded51c49890035a562f1cb8bb222b21d64af5f934b |
| __init__.py | 354 | 679610ab5316d1efeb43c6cafd2e68c38b138c4950ef41d4a20f3e016e1baa62 |
| __manifest__.py | 6978 | 3246c8a77b8daf3f30bcdcd2cce20496f2328acecd2d7c2c7ef0af09d45f770a |
| controllers/__init__.py | 48 | 0b050f52b3c070d68eb50500ef6986d03a9c430e6635dcd23dc018b045c59a57 |
| controllers/main.py | 8645 | 3b90fb508fdc26ae03c6c39402e691cab7f15a32cafb98feeb34e1c97a7b4c49 |
| controllers/pos_navigation.py | 780 | 26c449f444b4fe75d2880db35d4c057dd58037c09e03edaec0c5193550aaef36 |
| data/README.md | 3115 | 4bfaacd19c07c00b33a5f2e4838e30cbf81e11cda7f53d9c6c7171546d78bf42 |
| data/coat_classic.xml | 91 | b3d8b6448a60c5e6f57c213b1bbd703de257f38aad48da500caf6a21ef86a664 |
| data/customer_history_data.xml | 238 | d40b835a806116b6bc3e780ba16a97737b000a51cf3594257334ca359cd94805 |
| data/fabric_data.xml | 699 | 788d5a95ceedcaee3944be494e4e4593b194107f5061da10d1c4282a64433873 |
| data/garment_type_data.xml | 1334 | eaf763a1a5d39740b6a5d8a21731496b8fda4963e2b7866037bd295f6a1cf273 |
| data/measurement_selection_data.xml | 1073 | 46724a7e69ff321def5ab45521ca2b24b409b1965e97449a8d9649b1acb64bfe |
| data/measurement_template_data.xml | 19329 | 7977ff5c79a9c74d2dd399f2e20fad1d316b4ad2d0fd00421ab4f12ee333c30d |
| data/pant_classic.xml | 131 | 8177c10fbdbebee58e4fd623a2cf5d3b675f75699f2844f54efccde6b35a4980 |
| data/shirt_classic.xml | 132 | b055ac60c307499cdf8e848ef6784048c7f7f58a5f6f1abfa5af41c83d87c01b |
| data/style_option_data.xml | 8100 | 8bdee9abab794b146b94f14a20d18420e058f3205e82294bb8329e6031d7791d |
| data/style_translation_data.xml | 21888 | ac2191fc076a00423c4d20c58461a66cc54813c0f98ac27a62945f4edfc92c7e |
| data/tailoring_cutter_sequence.xml | 579 | ee9f7dd8e4dabac03f96264d159182c55f7e1a8754f923e6d36a1e3bf239f1a3 |
| data/tailoring_sequence.xml | 454 | b1534840098d754706cdd15064a65837e71af8737ecbe53711b521a7b97f2227 |
| data/waistcoat_classic.xml | 96 | 892fb285572f77fc8fc16c4c9868d097dd2fc3754158f54f888637ca604fb292 |
| data/workshop_staff_data.xml | 877 | 43bf64f5e2262156b3a3072980de18946f4f20d0e1b7be549e48dc0324efc159 |
| doc/classic_configuration_fix.md | 4644 | 6a5df84d9a5a8071d116bb5d1ca206834b650505ee0a8932cd018a0430a1bb17 |
| doc/classic_interface.md | 8976 | 07b1b5bec47d6f52d757ccd3d9c6f51765d693c16a675df387e6df40a31f1398 |
| doc/classic_layout.md | 3771 | ef817d6f33873cc7635e72ce2f5c6f081beb39790d09a5252d7755d3256eb780 |
| doc/classic_two_column_print.md | 5659 | ca9db3e9086ea22d8abca82ee2970bff045f3390e97eebff2a31e8a423335abe |
| doc/coat_classic.md | 3810 | 437993bc8e53074e9751095caba9362627f58ea2f9ae33f6597f25d5aa55ec44 |
| doc/measurement_categories.md | 7754 | e21a767dd6d161c8d080af2b3682d5fc43e633040f4c07ef6babbfbe8d71f599 |
| doc/pant_classic.md | 9769 | 90768594e61a3d5e0f360daf558c33a41ff14dad1432346a79ba4a042ae8b742 |
| doc/second_measurement_text.md | 2446 | ecb7d5ec4a2691093247738ff722f4616c7bfc7c1fdfa515d574f3e111e1b0ec |
| doc/shirt_classic.md | 7568 | 1750f7ab761034df5d348c88a39309edc80885c432200cd2a67c9521ba8dba39 |
| doc/single_column_tailor_print.md | 4734 | 8f8943be57cadba19f2cf616992b062056b3dbda0751896bafa86f12a214bef3 |
| doc/waistcoat_classic.md | 3361 | d8a8e78d87019f961d4628c47019f84f3206735c9cdfaeb7425ca0b459949429 |
| docs/CUSTOMER_HISTORY.md | 10926 | 8d24fc0f4268efbc998fd19d73df09e6b2ede428bbc0d147a6aa564d4f8b82e3 |
| docs/NX_DATABASE_MODEL_REFERENCE.md | 78637 | 6ac8af0d9e1028b677cedfe4488bd72a0af143bcc3591a4a7ca18ede29ce474b |
| docs/NX_MODULE_COMPLETE_FEATURE_INVENTORY.md | 7579 | ff7767a21042c9baac003b29a01d17de1ba4908ffa37f3a806ffdeee404bc677 |
| docs/NX_SECURITY_AUDIT.md | 12224 | 0292fa95fcd9a09b506a071aa3e4b9d7d4e22b1057446e73dd81187a8381fdf3 |
| docs/NX_TECHNICAL_ARCHITECTURE.md | 143205 | 3520dedd7c4aace7f9d75e49034e148dc10262bb15b4631f8a47485b4efe6fd3 |
| docs/PRODUCTION_READINESS_AUDIT.md | 17757 | 3352fae13a4bee508fbee9b1d0a735c712e9feebef4ad02bc2e4cfd24b4a734d |
| docs/RELEASE_BLOCKER_INVESTIGATION.md | 15034 | 9c9fe2dae3793f29ec6593e8a2ae44383c9e801216bee8269a1fd9c343b2b3ef |
| docs/RELEASE_FAILURE_MATRIX.md | 30490 | 3031186f89785e0f150a4cdb7edc6f55c94fd752d19a5f25b4a5cbf8be04ca9e |
| docs/STAGING_DEPLOYMENT_CHECKLIST.md | 24744 | 4eec1060f2ba2e9d0e0e6f6335ad73bad86c2438dad9bd3d6bfd658ad09655cc |
| docs/coat_measurement_defaults.md | 3956 | 55c15af01ae07c8e54e8dfd5c02bda889f806fb881c035c517c99d952f68fc2d |
| docs/customer_phone_input.md | 2165 | 36a6a08ce651c397f2515b2af1da4a6843d52612788e3b7e9d04e15b1d9445b6 |
| docs/default_measurement_selection.md | 6982 | 6c6716836317500b46f21f7ee02712b0ede38a4c7cd62c235bc530778e2b3da5 |
| docs/disposable_order_cleanup.md | 7149 | c95ce1637245bcaf60cb695b9324cf4f1f09e91dc42ec382b71ca5910fd9d197 |
| docs/fabric_catalog.md | 2452 | 4a3e784c58b0450c9d556f1376d14d876c373ee9e1aceee4ffe8a2215d7c38e9 |
| docs/fabric_component_removal.md | 5408 | c60d64ce2f310be6596f581c4b06d3a3ad7391cd0cbba7950645b6e9acec1067 |
| docs/fabric_details_ui.md | 7984 | f7703f25d0c5b8a01f9a9a3bc0d19a89fb89deeac1f235b83b7ec4c246762e37 |
| docs/kanban_ui.md | 4083 | e25c47b2210cac0a235b372051942c092d105b7d52bcbd06a9bb3714e585453c |
| docs/local_workspace_transfer.md | 6001 | b66df7399b81dd482e994815804aee3afcb88fe5d73fe78a406745d9774d8220 |
| docs/optional_fabric_stitching.md | 5153 | acdc79a683be335018beff5783af99526cffbf6ab094de401922bba1f0c288fc |
| docs/payment_receiving.md | 4922 | cbb484b7179f0951f4bccf1f930a501dcac67bd9a0e204d38fcd5fe203e1b697 |
| docs/pos_consolidation.md | 8338 | c73d5191bcd477b1d2b8e9e5fe87bc32e790f08c9282a422989c0935cbbcc5ce |
| docs/pos_retirement_approval.md | 6454 | d37c1891c7c48dcbba624a4e88a2df8d0e2ebc0519a80e9a62d42a8fd97a68a9 |
| docs/pos_retirement_results.md | 5862 | 4650d2e9b5ec33936c6c7e85d5ef4f4068c3ef053cd1d457d80cb85205603975 |
| docs/scripts/retire_pos_bridge.py | 4110 | 34317052aae80d6bd33cfbdece2f109e61c6d3ec2c15166e9a370b0ca0828df4 |
| docs/single_addon_final.md | 7613 | 3f435db760f4786d4a214b1b0b32403db637963b260484416012be5fa6b65922 |
| docs/style_configuration.md | 6002 | 5777144117c5cfbc9dee2f9d4a515bcbb6fb0d3b788db4cf1fea56307cf74651 |
| i18n/ur.po | 1208 | af2774c23bafacf7ceaafc43d4706e9de81f36924310c7c72bbc84dc3db4bc65 |
| migrations/19.0.1.4.0/post-migrate.py | 606 | 266fe46474cc2a8fdcdcbebde0061d68df13e39473b6a0302a5f844d917e397f |
| migrations/19.0.1.6.0/pre-adopt-pos-navigation.py | 230 | 134f01b7ff5becd147927b3100058301acaaa8f574456fe6d4b21cc85bc2e65f |
| migrations/19.0.1.7.0/post-migrate.py | 237 | a6b6c85e31524667e1d9b1971e79c23d9ce2c367b69b987be22a876300f7cdb9 |
| migrations/19.0.1.8.0/post-migrate.py | 746 | 5d1b95bf1d056cbffd15dd96099b18cc21e650cd4c8087d97ee8852d4c24d4f7 |
| migrations/19.0.1.9.0/post-migrate.py | 470 | de5d8f7c839d0ad808d91747a0e41a203856d4f32d2648ae74c1e0745d9818fe |
| migrations/19.0.2.0.0/post-migrate.py | 183 | 1adf942d919bcb70850bdd8e7b746eb99dda175a6729cdd77fe08edfa258e821 |
| migrations/19.0.2.0.1/post-migrate.py | 344 | a216a9ba3cf7a76c76e0b49f2b51fe7f37f341a8c0e0d9d63497d5d8620dba51 |
| migrations/19.0.2.0.10/post-migrate.py | 1443 | d1a6b7beb035872a5c1027f426439cb0dcdb1d2ceb7eaffe9ae6dd7338a51cd2 |
| migrations/19.0.2.0.31/post-migrate.py | 1468 | 58612361b37531ac374942328783fdcb71c9d9caaaf6f7706664e6cd76dfea00 |
| migrations/19.0.2.0.31/pre-migrate.py | 1799 | da01a57817900ec5ced748869d90acc2d8162f318198c39783686ce6f542b855 |
| migrations/19.0.2.0.34/post-migrate.py | 122 | cc667dc4aade808980e5689123c248b231becc01a17115881503aaf5730516a5 |
| migrations/19.0.2.0.34/pre-migrate.py | 122 | cc667dc4aade808980e5689123c248b231becc01a17115881503aaf5730516a5 |
| migrations/19.0.2.0.36/post-migrate.py | 1709 | 69eec3799442c719f48aff834049c880ee99618b8c3d2d7e7da6f24c25035575 |
| migrations/19.0.2.0.4/post-migrate.py | 3774 | 3388a6ab68dc6f0dd2601b78f208dd04665304892d01776cbb994bdb8a28fedd |
| migrations/19.0.2.0.41/post-migrate.py | 546 | 95e64bf3552110d540fbf3dec9c8c1c4eb8e962ab1ef24c2dd4c15d1ba49c9b9 |
| migrations/19.0.2.0.42/post-migrate.py | 346 | 1356081e13cd221f04408c43cd38bea1b6a868e31bf99c63f735e7fbd931e81b |
| migrations/19.0.2.0.42/pre-migrate.py | 874 | 4b20a8b7a1670b63371a63c3e716b7de5a0eddc5d9f43943b3cd38727eb97826 |
| migrations/19.0.2.0.5/post-migrate.py | 1291 | 8cd27353d4a3f2d0ecd53a3c1492349197a2f3dbb50019933e650daa8dfdd4f5 |
| models/__init__.py | 784 | 7b7ae3dc8fb54bcf6ba5d8248dcffd772a1eb2a80f1801fdc6858ea914fb54b6 |
| models/account_move.py | 3762 | 21e9610e25888cbd4e58aeabb7f526e4dfeaba0c38fedcd81a1941a904f92cb8 |
| models/classic_interface.py | 39301 | 5ad76bf6b9a88cd6b75c7a6601998c0cd518867bb3f9c0834ccf26682867eb37 |
| models/customer_history.py | 38728 | 4af56b0b6a680c791ced1172995d90fb757b42d749a26f4d0b1148cb946fa450 |
| models/customer_measurements.py | 21224 | c76b7aa3fbb62aa443763ed50f0eedb799b32a83116a7e5c4ed9947e113fba38 |
| models/customer_phone.py | 2923 | 6c1a1a22e6c8b8ad1abc578b274b248f878af072513c0ef97022db574419602a |
| models/delivered_protection.py | 3583 | 61f0d06ed88b528dad8e82280fe2f4c81cd7b0b3e5b9c0ea06be4c8cb2eb0a6d |
| models/department_measurement.py | 8963 | 9e1beed1959e20059bd8b4f69e1f33f2019cbeb53c8a29672c1cec1f203b1ed0 |
| models/fabric_catalog.py | 6411 | 1352c092b552694ae29906d333ab9e7f127a25975b7a7280a3983407759173c3 |
| models/fabric_catalog_data.py | 2331 | fb36c24e46a245b1dbcebd27618a710411c2ab439497b895de268b641fbd75e1 |
| models/fabric_management.py | 92693 | fac92d9d52bc4cc526e349dfc885c74d596dd5b6cbfb8dbe19c16d42ae6ca1b7 |
| models/fabric_summary.py | 2084 | c38e1805a5657bfce1bb767bc6c6184a19c4aeb3b3e7cb7db33a880a68243944 |
| models/garment_measurement_line.py | 1065 | aebedc2584ac7172b2f7a761d9de35808a0086a84f92af3a54ea18ea900ed18c |
| models/garment_type.py | 34547 | 56e80a21d6e7928e26c264a4470e48f23368bf972a643f117ab446d088db1d53 |
| models/measurement_template.py | 50853 | d0a8a826283e50f27e02230c87f517f562f38600d2dab938e65a352a5964658e |
| models/measurement_type.py | 492 | c3b842150fc0c61d6bfc9a3b1ca03fb5f58a63732c4279523d24924baa7e9316 |
| models/measurement_value.py | 34172 | 78862b05e4f5e2c1eb4507d6ad636e9491c0ddbbdc8dcb48bcb5474b6b3fe402 |
| models/pant_classic.py | 8572 | 94b6d832abdfe8186338ff70cceca43628d53017599a625adb2a4943d3c24ef8 |
| models/phone_utils.py | 1350 | aacdb4d4bffae5d38a36a93df893c1a1597967118578bdaf9b696c8340ede088 |
| models/receipt_logo.py | 516 | 792558bb0932344d45af266e87fedaf5febf07ba016f35b89b9e80da4f012638 |
| models/receive_payment.py | 10219 | 11cbc2ae2fb1956f281b13cf504365cd29b8072061f40a41274f5bd737be34fc |
| models/res_config_settings.py | 3123 | 1d2ce2761a3c7e12745971494be42a4d848a62daf9ac7e12b096349d267901dc |
| models/shirt_classic.py | 8493 | 1d957841d95e75382dfcc7b141c12327756d77fe8ad27d7e182949cf759e54ea |
| models/style_option.py | 12140 | 6634830f89e583a000d6f8c870a16bbe922472f76e42e136be16db28b11ffa87 |
| models/style_order.py | 15063 | 87a82f1e2dd32c6bb7c932c85c472667f0903e06e217a47b4c860dc11cb6ad15 |
| models/tailoring_cutter.py | 1425 | 26b90a731735aeef44e0330adf57c0484950e8f0de12aefcbea9cc2a607b0fc3 |
| models/tailoring_order.py | 75082 | 0cd486d17f356060b018625d447457bcc45bac95eb3b26b6b666944b63d387ff |
| models/tailoring_order_line.py | 13579 | 921e3452505233633217848f8377e6c7a8774ca0bd9c5000108d373baf9d46d3 |
| models/tailoring_tailor.py | 4538 | e2f3e1712d62dca1aeb3438ca9e94a18697157a83dbc4d9a0c9a368bd0ebbcff |
| pos_integration/__init__.py | 30 | ab012aecfa5ba805ba3bf715fe87f4345dab1196555ef7efe20b9e6c3de24258 |
| pos_integration/migration.py | 3133 | cc777b0f152a620e8ae971208ecf9f565c54c2aa25bb8edf8541388f42249124 |
| pos_integration/tailoring_order.py | 1305 | c3cb1cc2258ff2462916899b6067c15cfc275b4d7b4da8edf8faf15450ca658c |
| report/classic_two_column.xml | 4448 | c521f8d339f3ab8b75b8f475ff04e730c612a6f0c1f9e5fc85f8221a1c26a8d3 |
| report/customer_measurement_sheet.xml | 8308 | 60e4b458626380ed3a400f5c99e588e6f532067b16f4e2cc934d696b01117eed |
| report/pant_classic.xml | 185 | 4075d9bd4d76f06c68d625552c4250c346b719226591bdd2710b10c43ac67d5e |
| report/shirt_classic.xml | 3113 | cd6cee309bb80026a5d7589af3b1e5ec2803630596365e8f91ea7ffea3091709 |
| report/tailoring_counter_receipt.xml | 12214 | aaae7fbf48229f3a88282987b7c512c3542800e7c269a8ed8172b97f3ec40768 |
| report/tailoring_customer_receipt.xml | 12006 | 5d795720998750e06d6db12dc1c34dec4e7c58c46b327156cd22406898a5714b |
| report/tailoring_report_actions.xml | 2715 | 46e928ffe117f4202a543b9d7daf797ea58f58246a34ebedce222ca1fe265713 |
| report/tailoring_tailor_receipt.xml | 13608 | 9fa0fd48e58a221ea02abbcdea1d790c00cbb9f711205584d77a9584d3de8ef6 |
| report/tailoring_thermal_paperformat.xml | 848 | 0eb6648b2655bcd9cf2c6de0c2cf2fee6a663301f1e6ddf98d2080fa94fb891f |
| report/urdu_typography.xml | 213 | 521b2ec6032a5244d096631be1c4677cf8f64d1bff55de8f599cf6401fc3a1db |
| security/ir.model.access.csv | 8370 | cba475cad5b94c24795300d882808a88d4cf0a7f1d51bc7d63597e27c8dc5f8b |
| security/tailoring_security.xml | 2646 | 2f9df0be20f5aae7d466fead4290b3827af0c60d6b76118972ba90ffc9f89d35 |
| security/tailoring_security_rules.xml | 3092 | 5bd017ca510d927827302d12c1ec638967db21f554e9b9ae6f01e44260d2893c |
| static/description/icon.png | 33270 | c1b6ffe52cc66e60b3dd446755753922a579a87b4d88c2ce7cf77e58def291e0 |
| static/src/css/urdu_typography.css | 2741 | 01033a2de303019ba39a0c5b09b806219a1552e296c2a0a7fae4a64819ddd15a |
| static/src/fonts/Noto-LICENSE.txt | 5258 | 11d17a4dfe9e8ff4168089d80136779d88291e94204a3bb89a294e44bb0066e1 |
| static/src/fonts/NotoNaskhArabic-Regular.ttf | 175792 | 8c67eaa2f0086872628fc3f7f760386f83c8be5c5e9a1ba3a38891237b2ac7cb |
| static/src/fonts/NotoNastaliqUrdu-LICENSE.txt | 4384 | ba3bdc1a53ed88874f32302b720523980d4351e9dd10de0395af1e7f7a18faa3 |
| static/src/fonts/NotoNastaliqUrdu-Regular.ttf | 253396 | 4d05b6821862ca1f3c80c47c80a352b47dd349ab73814f60e377eea311e0e42c |
| static/src/fonts/README.md | 4305 | d101ce60bda78150016504df1ee22ed528548bce3156621a4264c5713ac94cfc |
| static/src/img/coat_measurement_guide.png | 737573 | ddadf982cab9d68e398426537be30e21dc760566d29f9365d8e9946af2801a64 |
| static/src/img/jinah_fabrics_logo.png | 29161 | d5f743be25d611f59ec61149eab5e7cb3349a953d6e851e974df02f5d35ddf88 |
| static/src/img/ladies_ghagra_guide.png | 1740371 | d4730d319ac3e465e125543af4d29998f5142d5da2c5b9a88a2b1daae45dc9d4 |
| static/src/img/ladies_plain_shirt_measurement_guide.png | 1289806 | 4d1a85b55df2cc9e284c45d83972c2a3a4a8f48c10dd0a35813b4f09ac156935 |
| static/src/img/ladies_shalwar_kameez_measurement_guide.png | 1186979 | aa0be4fab779f16c86dc8c04fc4b34a1b4e375d25f6951d0c8bc72e4d7ed87aa |
| static/src/img/ladies_trouser_guide.png | 1147749 | b66aac6893406c4e0b15934c2ae25cd3e0c9be3153a4319c262db4790b9cffce |
| static/src/img/order_header_measuring_tape.png | 258162 | 54c4975241efcf5e9ec3c69eed128846c8e502c56aab618ee3c0db108528a3f9 |
| static/src/img/pant_measurement_guide.png | 1132794 | 408425d95cd10c6e3f6d9e98b2138d11a6054f750c90be895f921f54acba5ab5 |
| static/src/img/shalwar_kameez_measurement_guide.png | 1048179 | ae7960c3f7b25136fc842a10fcca5ed68a2f6983cd09e75d13e23cefa1946fdd |
| static/src/img/shirt_measurement_guide.png | 1159031 | 5d4798ca3ae3dd03f222ac829a7584a478b3937200d63bf3e30781d25898b917 |
| static/src/img/waistcoat_measurement_guide.png | 1203595 | e747395ce368a820fa1eba429ec433eb63f36d22a8c0875e77330824288f3f02 |
| static/src/js/customer_id_search.js | 3965 | 4f640a8b4756094a07d517c7d41f6240cbeab7d08cc6d9e6cd04777ee0a3dbd2 |
| static/src/js/customer_phone_field.js | 5274 | 5f9b9a63f002c4f00aa39aa668370db3f0bb628ab8e33fd3dce9b70dccccd770 |
| static/src/js/customer_phone_service.js | 249 | 00633bfc3c4cc6b135e14868508c31000899c7f1240aa38c4fc4bd418ee38ad0 |
| static/src/js/customer_profile.js | 14975 | 40d9efa3aded420d39bb7c98f76af53c4224bf75ba76fb15e5d95ec256ecd73d |
| static/src/js/fabric_components_field.js | 1155 | 20f6fc75d02c9841995db28d0d6b6c2457e11a0289059fc17bf401a903093e52 |
| static/src/js/fabric_popup.js | 8688 | cea24ee0cefde2772bc96a259dce3545829908e6b496d48e699b98c0661de385 |
| static/src/js/full_date_field.js | 811 | 97028644c30fadae6110e4f5e762db75718e17db7aea66964a8220678f6790c4 |
| static/src/js/garment_many2one.js | 1681 | aa9fca194a83fc2fd46f6330816505643a03317fda2867362bef416b309c6c96 |
| static/src/js/garment_quantity.js | 1358 | ee31555615faf67b1ef028f9da26bb585057b9c9cd6bcd42672ce69f6dfb159b |
| static/src/js/gents_inch_parser.js | 3410 | f7ed4db5ef18b7ed76c0a0d867a1cbe5ca131cf81ac7d72b4974f76a3f513058 |
| static/src/js/measurement_display.js | 602 | 57f82c9c7f0c8d34118ac0cd2e095049eddb3cb1d159b0f3ce690b531a1b8902 |
| static/src/js/order_deletion.js | 1533 | cbde0fb6539a767fb941c80fa657dfb0dd3e35b206cb8f61ca1f9c4aa9dc687a |
| static/src/js/order_kanban.js | 1916 | 78f90aebc77d75ac2e9fd078da43104afb735d335c6bf0302ec228c9170e5e65 |
| static/src/js/order_management.js | 12633 | 4cd47e4076de673f2b9dceb429790b3fbfe65465a871dd894e1b6d58c1fa43da |
| static/src/js/order_validation.js | 4822 | 99496d475ad60656637c372ac9f783e4d5d03b2f267e6854f5ef535a1cd45d46 |
| static/src/js/pakistani_phone_field.js | 61 | 64a6381a0f18498ec2abea6f702f7c5f249a5581ab0eb0324da39a9515346097 |
| static/src/js/pakistani_phone_utils.js | 59 | e954452c175cd397def48b579bccd2adc7b0be26b8805b81ea30fe4db5ff32de |
| static/src/js/phone_format_utils.js | 1321 | bb86cc38c7f1c2aedeb337694f019b1624407861e472187acc3c9720e2cef8d2 |
| static/src/js/receive_payment.js | 4022 | cc08c7fbe918e2b00cdad7f0c46bea7a3f842aa7fd0d24881b85e3b654b126f9 |
| static/src/js/stitching_price.js | 2618 | 0df183e56d0193fea1fc4bcd32dc98e69ce6850a9472ad8010bbc28953ad3772 |
| static/src/js/style_editor.js | 61908 | 97681a8f87a6ebb2f0fd17692f6ace349cb7607ddaee8e1cf15b24086d0f5e90 |
| static/src/js/style_language.js | 2263 | 29eef29f4446c38e76c881cd94f4a0ffc61031f538db9ccea7ebb48653d8a541 |
| static/src/js/tailoring_receipt_print.js | 2569 | 2e0f5a9450fd7e2f5280d00712d93e7267125ebc1f5344ba63d6c1cf55179565 |
| static/src/scss/customer_history.scss | 36194 | 48ee59286363db49c2f756e39766c5c7983333a43d63ac45127ebd7a4600fd79 |
| static/src/scss/customer_id_search.scss | 1345 | 1325d2c0145df47751c17285c933273f743875358f85f98d0e3f2c00f57e35b6 |
| static/src/scss/customer_phone.scss | 436 | 685f38e8974bc826260b7902800c4b2bc0d3d37b36d20f1996bb13927ecde1cd |
| static/src/scss/fabric_management.scss | 26531 | 6f4996ea8b828f6fc5df3dac607dcc722d8765e8c1ffa8def6d30f425a3921c1 |
| static/src/scss/fabric_popup.scss | 23642 | f1bb8bee286e11d4baa770fbb86775a6a02504afa9113ed585f413586e98a116 |
| static/src/scss/order_header.scss | 18927 | a60741dae497cdf9964e6496d95763a44dc42d268198000a9b1cb9a90d3534ec |
| static/src/scss/order_kanban.scss | 14619 | 05da1bf068bd0016963557293d5b693eb7c47e11633264e64763bdbacb860488 |
| static/src/scss/order_validation.scss | 800 | 8224c8c857667de540a9210a25f494e9052ee382dee78201507b58a164088cf3 |
| static/src/scss/pos_stitching_button.scss | 458 | ae04017bfbc1e4a592c17994c72151a466337617c718a1abee9f9840386fec60 |
| static/src/scss/receive_payment.scss | 1112 | ee71a908d16f3111c47516ce55879dc9657cb2cc3af35173bdaa79f24113198a |
| static/src/scss/style_editor.scss | 66291 | a6c82852621358231dbbd65ac2051bac6894d13185ef0e660e73cef49d7e2558 |
| static/src/xml/customer_id_search.xml | 1118 | 8654c7e4ea81178b12aba91ba6fb4b6be0c82430a22ea1d06e6379c6033f9590 |
| static/src/xml/customer_phone_field.xml | 830 | 66d455cfb136e4d8a95183e49e744d97cf3d5faef044975152d8e3d3f67ecda4 |
| static/src/xml/customer_profile.xml | 16790 | 7bfbea0de818020a245a739bd4e27a780e1b08478dfdcf9a946f4b229f118257 |
| static/src/xml/fabric_popup.xml | 10022 | e6ed7ff59badbb171c0e463636b08f0e923880f4499075251bc9e0dfaacacf81 |
| static/src/xml/garment_quantity.xml | 975 | b9fba13191937bf04b1acf159b456e69eac35a7302804ea92804a293a5017b07 |
| static/src/xml/order_kanban.xml | 778 | 4b0b2e14271b3944bcd09d415901c75335d421a235cf3414510ec4d67312a550 |
| static/src/xml/order_management.xml | 3930 | c8bfa9288a08e3620f55ae4484566806d88e476edbf187fa80cd07f02eba5efe |
| static/src/xml/order_validation.xml | 2067 | 16042d0016af2ca9731afa57fced387cb980439bb582242ce2965738763f02b9 |
| static/src/xml/pakistani_phone_field.xml | 173 | 511f5fb387858e6500f230e1bc00cd12f4a0abdc2e7d1a7708265de3105b7f42 |
| static/src/xml/pos_stitching_button.xml | 2417 | 9b49df8aad7d0a0e3de607841098a2ec29c1bd09e76cf8e1ad6a34b12df33a1f |
| static/src/xml/receive_payment.xml | 2092 | 5028df1f6c78fdabfa064eb30856185c3a59f91dee898f919f0c819410d57a33 |
| static/src/xml/stitching_price.xml | 1538 | 0aed4c55d8d1a191fc8ae34be36aab36c41230852c6c1404bbfac1597975f5b8 |
| static/src/xml/style_editor.xml | 49903 | 1b31b079f40782bab1937d02760f8b120a3c66b843ff74487a3ff647db9389af |
| tests/__init__.py | 1225 | 56380ce609f3b13e5e5edd0222f3fca8486a203a10d79f96e20b4863071e344b |
| tests/js/classic_interface.test.mjs | 6836 | 6cd2a49ef74f98bc0dcdcee35b72582f5f0f8e598e4dcc8935a69e9103ead03e |
| tests/js/customer_id_search.test.mjs | 6010 | 11e7379053b2747d343741006864325386cf74f9e980ffaf79fb04270cd872a4 |
| tests/js/customer_profile.test.mjs | 10853 | 5fadd4b64df875ecc482dc94e5d6c7928d095bcf6beb8811377966c2b20d0dbd |
| tests/js/fabric_components_field.test.mjs | 3365 | 173415ac8066c2470d0c47082d320cf8969ce3d61adbbf1cad2ccd431abfada9 |
| tests/js/fabric_popup.test.mjs | 12832 | f86f8720a98a98c736034ed2c328605c9c1ed1a05feffb1f3f6e6a3480ed4c56 |
| tests/js/garment_many2one.test.mjs | 4292 | e1e4a111a67166b602a72e66646ec489dc900a8b1bacad99b3978e5965164ab5 |
| tests/js/garment_quantity.test.mjs | 2727 | 70f628e1a98e436f937753d86c8a1cfff9ad1e8ffc016cf7a86e92a3c594c607 |
| tests/js/gents_inch_parser.test.mjs | 4149 | a75dfeae7fa80fcac80344f5b5f38778d1b452e87d1ef0387de78bc7ebc1b3b5 |
| tests/js/measurement_display.test.mjs | 832 | 52d836442c1d12cdb384c43eab93a229491c7ee83aaa0785441df2ad1b15254e |
| tests/js/measurement_input.test.mjs | 11871 | 928c3f32e65ddc198d267774d2adeba35baf35d7a2ffcc41a2950c879cec41bd |
| tests/js/measurement_loading.test.mjs | 4967 | a636f81dd18e6bc4141d55ccba4b5203efa290e45d7428a3a67e1a17a53fd842 |
| tests/js/order_deletion.test.mjs | 3597 | 9a145d1c8f92e37fd1d525c539a96296f6b9d1ad14b382a9b6dd6d2d5c193328 |
| tests/js/order_kanban.test.mjs | 3616 | 2eac309b91c1364cb51055ea75d8579b6f17e9cedca5b43b85c512e159d90942 |
| tests/js/order_management.test.mjs | 13431 | 65ec4d5ce238fc3db3b3effd9d7756e9e995c17647c3152e800b5b1bf96f7c7d |
| tests/js/order_validation.test.mjs | 5553 | bde8f16fae480c47543ee68ef53e19f8c3ab7a4ba2efb50aa5a1853e24fd2cb1 |
| tests/js/phone_formatting.test.mjs | 3054 | d3196b9e7f4d7c3272ab8936e289964c99fb0a18d57090ddd1174df547119d02 |
| tests/js/receive_payment.test.mjs | 3180 | fb24323d675f9f55d8648b6394e58a4115cdd24e4eb9988487cbff73d9f970e5 |
| tests/js/stitching_price.test.mjs | 5137 | 03b84e8703cec567100fb1cdd58dac3da4147fb2e64d3dfd78ce610c73b30f7f |
| tests/js/style_language.test.mjs | 45987 | d531ba9030e77896cfb900fc31fe28b4904a0ddc8a223b7370af858639986cd2 |
| tests/js/tailoring_receipt_print.test.mjs | 3464 | ca9c37285ec4f4e438ce4f8f523e7e83258f966e41e7a6a8e37a7f3db17db708 |
| tests/phone_fixture.py | 274 | 277a85b09e2dc98095f774ac4a022652b4e81f630220960b12524fdcdd157916 |
| tests/test_classic_interface.py | 51519 | 49ff77eb66763a1819dc3a019ed331368a4200dae83d968746180f2821136c81 |
| tests/test_currency_integrity.py | 16263 | 6707a533b87fbe3a0acd11b404cd29c0b74f8e29a68290a4f487fe8fba0dc3d1 |
| tests/test_customer_history.py | 35333 | e0c0a89ae60582b0327f989d0593e96fddfa6820aabc15ea58dcec23f43523bf |
| tests/test_customer_id.py | 4338 | 406b5562f0654a0338eef3104738fab78ade66654a47512f8f3824bafc5bb805 |
| tests/test_delivery_payment.py | 16504 | 668bdf2169549f8f2fa7703ccf1897292ba4cf183cc060c4ce849db4d5c57f84 |
| tests/test_department_measurement.py | 9142 | 2c567a56aef3d87be37ce9825da533238aecbb60dc4b2f6d12b9b0c17343f87b |
| tests/test_fabric_catalog.py | 5142 | 410876678ede2f2e5ec21819387771a7d7ac8ee1a96ee51a0669af47ead6d12f |
| tests/test_fabric_management.py | 60157 | 8d89ce39f8c0a14d36d28eba71ac65ec2f321c53f79064894784a72e1d909fda |
| tests/test_fabric_summary.py | 4811 | c6b9f0e9f233f62fe3d828b59172abbb7d6fafca459413c7bd2c3b80306a45a3 |
| tests/test_fabric_summary_sync.py | 7833 | d26d23fcb4888c898480f34cc287151430b54d215ffa07a403ede7b9bff8819a |
| tests/test_garment_configuration.py | 29125 | b51ca41d6cae9c877ff7fd3b1de8f3df47de3316be0f46fa81277d9b86f0538c |
| tests/test_garment_dropdown.py | 8437 | 2e6c76acb9e5caeb33d694400e8215d8783491a255c6b1770893b4f2357580d6 |
| tests/test_garment_guide_mapping.py | 6316 | 12c42c128a9718d6c4603afe7626910a06d9b26c72f9b1bac91dfd6b89d642c6 |
| tests/test_garment_order_lines.py | 21118 | e53ef752be2d4a849eb4582aeb25e736ad5971f6d2f62d4644f101c5bc8e11f5 |
| tests/test_measurement_formatting.py | 16004 | 6493df923ef2cdb212b43dfc44417ef498cbd46034d2449aa877a39ca17ee8ca |
| tests/test_measurement_guide_configuration.py | 4934 | 4e992d6981a0525e8828f314827ca995aea7d177a00a6d6a058c1133d109450b |
| tests/test_measurement_selection.py | 33570 | 7aec8f91ad59252b9b01b74548672c102ed0c7db44977e6ad684e4c597dcfb29 |
| tests/test_order_archive_delete.py | 43909 | 16e57565e142a495a762487ee793891a58b43152e841d36145458e257517eaad |
| tests/test_order_deletion_stages.py | 13229 | bc63506b9a1163b35d16d6fbb1e2d8c9728e72625fed209c02f870769bb38c9e |
| tests/test_order_kanban.py | 5356 | 28116d62483fd1c19246a8f4170b82cc02230c69453b82d79871d552df45014a |
| tests/test_phone_number_formatting.py | 1770 | 57856af6da3a4e3dd2191ac6cb22d6aff7863172668a53ce34da348d90099377 |
| tests/test_pos_assets.py | 3751 | 3a5b12ec56036d9a718c4ae63d90298162eca8c7492a123ded61f3e88769bb54 |
| tests/test_pos_consolidation.py | 3913 | 2ed1b35a6fe8677c988969f263a65c1aab6ac7c99d87155821704d37c780b8f4 |
| tests/test_pos_navigation.py | 4720 | 1d926e8c44b1c7e32597458538791b88dcad665366dda9a26a206dbbfda6e0e8 |
| tests/test_res_config_settings.py | 4735 | 859621272e431a5e8d07b32310d8b28699e8e5c3b3bd2c71f7c5bf090e32e463 |
| tests/test_reset_cutting_history.py | 4775 | c48006f5e03a8ebe88e2db145f74c62f824ab48d7c05dd623c18ced74747ac78 |
| tests/test_security_remediations.py | 20217 | eedbe7826e07809d4f8a4d8b5c774126867ea02b3562db63736d2d4de95d432c |
| tests/test_stitching_fabric.py | 27248 | 72ea0d323a5e96e2785dacb709b78b2b2cd9095c4c51d931b8a60ae405224388 |
| tests/test_style_configuration.py | 30335 | 4aa4d0c1360d63a6e5b5c14ac5b8e68066fb45ef0fe2072455362ab31c51c314 |
| tests/test_tailoring_order.py | 20960 | 1aad04ef8d16273e9d9fd15d85daf0949df4d9fc819447313635bfba9a7ca6ac |
| tests/test_view_accessibility.py | 2774 | 4fc2a4aa6129dfc990fcb5eeb3d8664cd2344969c3ba619d3f43034eaaa493d9 |
| tests/test_workshop_cutter.py | 16435 | cc98d26149a12ebd540322c4f75af9c6d36cb8f9d49406d54f1f6f809826a5ff |
| tests/workflow_fixture.py | 590 | dbb23def857b2d272afca92908bdfb6c80c382ac216e176eacdea5488348170d |
| views/account_move_views.xml | 2370 | e9585b9ed57f37571bf4fa0398a86a468e62f4aa421bf64f9e819246195bc319 |
| views/actions.xml | 7529 | e97377b1b8789f0bdc81fb3cb545486eb79f0228ae432182b770539c03b7ece6 |
| views/customer_history_views.xml | 35067 | 603b6fec2fe7228369b77dd6a79606f84691b22767a29d505df1b4ca95bb4782 |
| views/customer_measurement_views.xml | 6005 | 4024be4185ac186765f634027468f8c8c360f2ecfcf19192f3a74e969129a421 |
| views/fabric_brand_views.xml | 2555 | 50e2bd4b707a7b53aa5d3c35579e5a18b26eaa65f123c46291613d0638b1aaff |
| views/fabric_management_views.xml | 25132 | 7c75886e71c625c733b70d49b8c1f24077bc455e3b653923448a13f1235cf49a |
| views/garment_type_views.xml | 13872 | 08d88fd4b45aaef0e9da8c264e8156d7d3f37735e7293de0fd3bc75d13a73282 |
| views/measurement_template_views.xml | 8737 | 96daa52416391f4a63d02a927877a828e99ffc459722055e2d4fa47700fe0efd |
| views/menus.xml | 4070 | 69e336828b33c014d27239e13176f7d91da3c12369d1e3c6b7624d738395112f |
| views/res_config_settings_views.xml | 2565 | 9f36ae310bf0940b19df05ef6c94cd9a5d1fb00cc0bf9fe7b45f33a1b3438e97 |
| views/style_option_views.xml | 6212 | 98350f1e296b862be54d3b2267070d30d770545d4896eb2db9abaf8302cde95e |
| views/tailoring_cutter_views.xml | 3706 | 2c954325b5918634f5d059fe10b24b9a39c851445f1503121b8f93a4ad02c7a7 |
| views/tailoring_order_line_views.xml | 8403 | 7606718d07557c72bfef105014a2d585fbed40895ffbd6f716565e8be21873f1 |
| views/tailoring_order_views.xml | 56753 | b176ba203ef1d53aba02e7c24608bdbe9bbe978b85eb4e079caeb150f3e4dfe9 |
| views/tailoring_pos_views.xml | 1507 | 137916172fad1cca3d97610e971b2f0fe0ad36c8b30ce65812fa723a0e27d4a9 |
| views/tailoring_tailor_views.xml | 3056 | c732140cffd5cc8cde607a0ae18c4bc0cd8141e4e536ecdfcf15d82186754b54 |
| wizard/__init__.py | 113 | 7c9567d61f8a8936aa5228f003e8df327dda7a51d477dd3e67d741502fdc1b3d |
| wizard/measurement_history_wizard.py | 1035 | 7a56ee4fdc24c20ab887cd38692c950dbbed3d4fc611065d7aeb1f31e74e127b |
| wizard/measurement_history_wizard_views.xml | 1623 | 5fa09d2a32a145224b8fc21e92744f1aec67cf69db63905d5d6793c5e807f53d |
| wizard/order_reset_wizard.py | 3643 | 6abaaaa31a2164ae4a99b40534acafcea660bf214cee586d05c62b2c4796f4ca |
| wizard/order_reset_wizard_views.xml | 4655 | 2cf84b08fae691451e5c790194c73694a2f6690cef671be14fdbf7993c2755ad |
| wizard/tailoring_receipt_wizard.py | 2421 | 5f62d9dd79e6c068460e388d7ccaef46bf94c0a315f9e6958042d5d0eda1be46 |
| wizard/tailoring_receipt_wizard_views.xml | 1898 | 283a4c3f9bb2a61aa0d60989290ec7a0c5cd1c2fdc7f167bdf334530afed8138 |
