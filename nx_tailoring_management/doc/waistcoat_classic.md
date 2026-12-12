# Waistcoat Classic

Classic uses the same garment line, measurement records, notes, customer revisions and repeat-order copy pipeline as Modern. Saved historical lines without a mode retain Modern; new supported lines default to Classic. Other eligible Gents/Both garments show the same segmented control, with Modern active and Classic disabled with a planned-feature tooltip.

## Measurements

Each row uses existing `inch_input` for box 1 and the same record's `measurement_2` for box 2. Both preserve canonical fractions and backend validation.

| Urdu | Definition suffix in waistcoat component |
| --- | --- |
| لمبائی | length_waistcoat |
| چھاتی | chest |
| کمر | waist |
| ہپ | hip |
| تیرا | shoulder |
| موڑا | moora |
| گلا | neck |
| کراس بیک | across_back |

Moora is a separate new optional template definition, not an assumed alias for Armhole or Shoulder. Existing Waistcoat measurements and optional fields remain available in Modern. No historical values or other garment measurement configurations are rewritten.

## Style

Five stored booleans on the existing order-line model: `wc_link_button`, `wc_fusing`, `wc_sanja_back`, `wc_inner_pocket`, `wc_zip_pocket`. They have no established equivalent in Modern and remain stored when that layout is displayed.

`wc_gala` is a computed/inverse presentation of the existing Waistcoat Collar Style answer: V Gala maps to V-Neck (Collarless), Ban Gala to Ban Collar, U Gala to the newly added U Gala choice. Existing Mandarin Collar is retained in Modern without being relabeled as another Gala. No duplicate style-answer records are introduced. Existing access, company and delivered-order protections apply.

Waistcoat uses the existing three Classic cards, configured guide loader, bilingual labels and bundled Urdu typography. No guide image or filename is hardcoded. Classic tailoring print uses its eight rows / sixteen boxes, five checkboxes and Gala selections; it excludes the Shalwar Design table and Shalwar Zip control. Modern printing retains its existing branch.

## Files

- `models/classic_interface.py`
- `models/measurement_template.py`
- `data/waistcoat_classic.xml`
- `views/tailoring_order_views.xml`
- `static/src/js/style_editor.js`
- `static/src/xml/style_editor.xml`
- `report/tailoring_tailor_receipt.xml`
- `tests/test_classic_interface.py`
- `__manifest__.py`
- `doc/waistcoat_classic.md`

## Executed verification

Seven focused Odoo tests passed in the isolated `nx_classic_test_20261110` database, including existing Shalwar cases and new Waistcoat mappings, ORM persistence, customer profile snapshots, actual repeat-order copying, sixteen printed measurement boxes, and the absence of Shalwar-only print controls. Eight existing JavaScript tests passed for mode/language separation and stable input behavior.

A real Chrome session verified Waistcoat's exact eight Urdu labels, sixteen inputs, five checkboxes, three Gala radios, configured Waistcoat guide, and both independent language/layout combinations. No production records were modified. Waistcoat PDF pagination and physical printer output were not tested in this task; saved-data QWeb print rendering was executed.

Upgrade only `nx_tailoring_management` to `19.0.2.0.15` and restart Odoo before use. Coat, Pant, Shirt and other Gents Classic forms remain future work.
