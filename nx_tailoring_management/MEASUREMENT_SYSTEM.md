# Garment measurement configuration

Implemented for module version `19.0.1.4.0`.

## Configuration and daily use

Administrators manage **Tailoring Management → Configuration → Measurement Templates**. Each template contains reusable measurement definitions, component groups, English/Urdu labels, order, required status, help text, active status and default units. Templates can be duplicated for independent customization. Garment Types exposes the assigned templates alongside the existing Required Measurements relationship. Ordinary tailoring staff can read templates and enter measurement values; template management is restricted to Settings administrators.

Initial data provides 12 editable templates: Kameez (17 entries), Shalwar (11), Ghagra (10), Blouse / Choli (12), Dupatta (3), Waistcoat (17), Coat (10), Pant (11), Ladies Trouser (11), Shirt (8), Plain Ladies Shirt (13) and Gharara (10). There are 10 component groups and 56 reusable definitions. Gents and Ladies Shalwar Kameez use independent Kameez and Shalwar entries. Ghagra does not include Blouse or Dupatta unless the administrator assigns those templates. Gharara has its own configuration.

Recognized garment names use configurable exact aliases with department compatibility. Unknown custom garments retain manual configuration. Explicitly clearing template assignments is respected, including after garment renaming. New default garments are not created by this measurement feature.

The existing Suit Details editor displays configured rows in component groups with bilingual labels, right-to-left Urdu, editable decimal values, units, required indicators and live completion/missing-required counters. Zero means not recorded; positive finite values count as completed. Negative/nonfinite values are rejected. Missing measurements do not introduce new workflow restrictions. Each garment order line retains its own values.

## Reused architecture and safety

Existing `tailoring.measurement.type`, `tailoring.measurement.line`, garment/order relationships, customer measurement history, style editor and history wizard are reused. New relational models are `tailoring.measurement.template`, `tailoring.measurement.template.line` and `tailoring.measurement.group`. No body measurement gets its own database column.

Component identity distinguishes Kameez Waist from Shalwar Waist even when they share a definition. Measurement values gain template/component references and label/unit snapshots. Removing or archiving configuration retains historical values. Ambiguous old measurements are preserved in a historical section rather than guessed into a component. Unambiguous legacy entries can be adopted without changing their numeric value or recorded unit. Existing manual definitions remain available.

Customer history remains restricted to the same customer and garment. Component identities and explicit legacy aliases control matching. Preview precedes application; applying history fills empty values and preserves entered measurements. The existing Save as Customer Measurement Template mechanism remains in use.

Inches are the default. Stored unit snapshots prevent later configuration changes from relabeling recorded values. Explicit unit conversion uses 2.54 cm/inch and four decimal places. The post-migration script snapshots the formerly related unit without changing numeric values. Past unit changes made before this version cannot be reconstructed.

Default XML IDs are stable. Initialization reuses matching existing definitions, preserves edited/archived records and adds recognized garment assignments once. Repeated upgrade does not reset configuration or duplicate default entries. Invoice, pricing, receipts, payment logic and workflow states are unchanged.

## Validation performed on 2026-11-01

Tests used isolated local Odoo 19 databases, not the client database. Fresh installation, legacy upgrade and repeated upgrades were executed. The final automated run reported **51 tests, 0 failures, 0 errors**: 19 measurement tests and 32 garment/style regression tests. Configuration ID/label/unit snapshots also matched before and after an upgrade.

| Requested test | Result | Evidence/scope |
|---|---|---|
| 1 Gents Shalwar Kameez | Passed | Component loading and separate Waist values; actual browser panel checked |
| 2 Ladies Shalwar Kameez | Passed | Automated compatible configuration assertions |
| 3 Waistcoat | Passed | Dedicated entries without Shalwar fields |
| 4 Ghagra | Passed | Independent template and optional component association |
| 5 Custom measurement | Passed | Automated test plus template/definition created through native Configuration UI |
| 6 Urdu labels | Passed | Automated metadata checks and browser right-to-left inspection |
| 7 Multiple garment lines | Passed | Independent values and duplication regression tests |
| 8 Customer history | Passed | Customer/component matching, unit conversion and entered-value preservation |
| 9 No data loss | Passed | Legacy migration and ambiguous historical values tested on isolated fixtures |
| 10 Repeated upgrade | Passed | Actual installation/upgrades and idempotent seeding tests |
| 11 Completion counter | Passed | Actual browser count changed immediately on value entry |
| 12 Security | Passed | Staff value entry/read access; administrator-only template maintenance |
| 13 Regression | Passed | Invoice posting/totals, style tests, all receipt actions and three QWeb renderings |

Python/XML parsing, JavaScript module syntax and Git whitespace checks passed. Desktop/tablet screenshots were captured from the actual local Odoo interface. Physical printer output, client database acceptance and hosted Odoo.sh deployment were **not executed**. No claim is made about uninspected production records.

## Files added

- `models/measurement_template.py`
- `models/measurement_value.py`
- `data/measurement_template_data.xml`
- `views/measurement_template_views.xml`
- `migrations/19.0.1.4.0/post-migrate.py`
- `tests/test_measurement_formatting.py`
- `MEASUREMENT_SYSTEM.md`

## Files modified for this task

- `__manifest__.py`
- `models/__init__.py`
- `models/garment_type.py`
- `models/style_order.py`
- `security/ir.model.access.csv`
- `static/src/js/style_editor.js`
- `static/src/xml/style_editor.xml`
- `static/src/scss/style_editor.scss`
- `views/tailoring_order_views.xml`
- `views/tailoring_order_line_views.xml`
- `views/customer_measurement_views.xml`
- `wizard/measurement_history_wizard_views.xml`
- `tests/__init__.py`
- `tests/test_garment_configuration.py`
- `tests/test_style_configuration.py`

Pre-existing local garment-order-line changes were retained. This task did not author changes to the core `models/tailoring_order.py`, `models/tailoring_order_line.py` or `tests/test_garment_order_lines.py`. Changes have not been pushed or deployed as part of this task.
