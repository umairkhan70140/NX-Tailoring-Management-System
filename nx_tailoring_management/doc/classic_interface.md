# Gents Classic and Modern interfaces

Only the canonical Shalwar Kameez Gents garment exposes these modes (including a Gents garment on a Both-department order). Both layouts use the same order and garment line. Modern's existing panel markup is retained inside its mode branch.

## Storage and defaults

`tailoring.order.line.interface_mode` stores `classic` or `modern`. New Gents lines default to Classic through onchange and ORM create. The field deliberately has no database default: historical NULL values continue to display and print Modern. Language uses the existing `measurement_lang` independently.

No new models are introduced. Existing order-line ACLs, company rules and delivered-record guards protect the added fields. A measurement-line company rule additionally protects direct child RPC reads and writes. No security elevation is added.

## All 19 measurement positions

Each box 1 uses the existing component/definition measurement line. Its `inch_input` inverse retains the existing numeric `value`, `input_text`, `input_unit`, and recorded-unit conversion. Exact XML identities determine mappings; labels are not used for identity matching.

| Row | Existing definition suffix | Existing component | Box 1 | Box 2 | Box 3 |
| --- | --- | --- | --- | --- | --- |
| لمبائی | length_kameez | kameez | inch_input | measurement_2 | — |
| چھاتی | chest | kameez | inch_input | measurement_2 | — |
| بازو | sleeve | kameez | inch_input | measurement_2 | — |
| تیرا | shoulder | kameez | inch_input | measurement_2 | — |
| کالر | collar | kameez | inch_input | measurement_2 | — |
| کمر | waist | kameez | inch_input | measurement_2 | — |
| دامن | hem | kameez | inch_input | measurement_2 | — |
| شلوار لمبائی | length_shalwar | shalwar | inch_input | measurement_2 | measurement_3 |
| پائنچہ | bottom_ankle | shalwar | inch_input | measurement_2 | — |

Definitions are `nx_tailoring_management.measurement_definition_<suffix>`; components are `measurement_group_<component>` in the same namespace.

`measurement_2` and `measurement_3` are new persistent Char fields on each existing measurement record. Their deliberately positional names assign no unconfirmed tailoring meaning. Values are canonical, nonnegative inch measurements validated by the existing parser on create/write. They retain explicit fractions, decimal intent and compact-half normalization. They do not change box 1's calculations or recorded unit. Only the Shalwar Length row exposes position 3.

The existing `GentsInchField` supplies all 19 controls, preserving local typing state, focus, canonical storage and stacked display. Layout changes flush pending widgets before unmounting; invalid drafts keep the current layout. Switching modes does not save or recreate orders or measurements.

Extra positions are retained in immutable reusable customer snapshots and compatible history loading, without overwriting populated positions. Older snapshots without these keys remain supported. Repeat-order copying includes the new positions and Classic style fields.

## Every style control

All following fields are stored on the same `tailoring.order.line`:

| Reference control | Field |
| --- | --- |
| Nokdar tera | classic_nokdar_tera |
| Chalk Asteen | classic_chalk_asteen |
| Kuf Dbl Kaj | classic_kuf_dbl_kaj |
| Large Buttons | classic_large_buttons |
| Kaf Dboty | classic_kaf_dboty |
| Kaj Patti | classic_kaj_patti |
| Btn Dboty | classic_btn_dboty |
| 5 Btn | classic_five_btn |
| No Lbl | classic_no_lbl |
| 2 Jeb | classic_two_jeb |
| No Jeb | classic_no_jeb |
| Shalwar Zip | classic_shalwar_zip |
| Pocket radios | classic_pocket: one, two, none |
| Gala radios | classic_gala: gool_bain, sida_bain, half_bain, gol_gala, none |
| Color / Cut radios | classic_cut: color, american, english, french, none |
| Additional radios | classic_finish: qurta, sida_daman, none |

The two unlabeled reference dropdowns reuse the existing Collar Style and Front Style questions, `style_gents_collar` and `style_gents_front`. They edit the same `tailoring.style.answer.choice_id` values as Modern, using configured choices and bilingual labels. The UI labels them explicitly rather than inventing meanings or new choices. Other Classic controls have no established Modern equivalence and remain stored independently when Modern is displayed.

### All 12 Design / Size cells

| Row | Design # | Size 1 | Size 2 |
| --- | --- | --- | --- |
| بازو | classic_sleeve_design | classic_sleeve_size_1 | classic_sleeve_size_2 |
| کف | classic_cuff_design | classic_cuff_size_1 | classic_cuff_size_2 |
| بٹن پٹی | classic_button_patti_design | classic_button_patti_size_1 | classic_button_patti_size_2 |
| جیب | classic_pocket_design | classic_pocket_size_1 | classic_pocket_size_2 |

These are independent Char fields, allowing design identifiers and reference notation. They are not measurement definitions.

Notes reuse existing order-level `suit_details`, shared with Modern's Additional Style Instructions. No legacy notes are repurposed.

## Printing and deployment

The existing Tailor Work Copy action branches on the saved line mode. Classic renders all 19 positions, 12 cells, checked/unchecked options, radio selections, existing style answers and saved notes in two columns. Fractions use the existing report formatter. Modern retains the original report body. Existing 80 mm paper format and print actions are preserved; physical printer output should be reviewed before rollout.

Upgrade **only this module** in the intended database and restart Odoo to load version `19.0.2.0.13`. No production upgrade or data modification was performed during implementation. Added columns require the module upgrade before the interface is used.

## Reproducible focused checks

From the repository root:

```sh
node nx_tailoring_management/tests/js/gents_inch_parser.test.mjs
node nx_tailoring_management/tests/js/measurement_input.test.mjs
node nx_tailoring_management/tests/js/measurement_loading.test.mjs
node nx_tailoring_management/tests/js/classic_interface.test.mjs
```

Use an isolated database for Odoo tests, with the normal addon paths and database connection configured:

```sh
odoo -d nx_classic_test -i nx_tailoring_management --without-demo=all \
  --test-enable --test-tags /nx_tailoring_management:TestClassicInterface \
  --http-port=8075 --gevent-port=8076 --stop-after-init
```

Repeat with `-u nx_tailoring_management` to exercise upgrade loading. Never point this command at production for testing.

## Files changed

All paths below are relative to `nx_tailoring_management/`:

- `__manifest__.py`
- `models/__init__.py`
- `models/classic_interface.py` (new)
- `models/customer_history.py`
- `models/customer_measurements.py`
- `models/measurement_value.py`
- `views/tailoring_order_views.xml`
- `static/src/js/style_editor.js`
- `static/src/xml/style_editor.xml`
- `static/src/scss/style_editor.scss`
- `report/tailoring_tailor_receipt.xml`
- `security/tailoring_security_rules.xml`
- `tests/__init__.py`
- `tests/test_classic_interface.py` (new)
- `tests/test_measurement_formatting.py` (Gents label expectation only)
- `tests/js/classic_interface.test.mjs` (new)
- `doc/classic_interface.md` (new)

## Executed verification

- The module was installed and upgraded in the separate `nx_classic_test_20261110` database.
- Five new Odoo Classic tests passed: positional measurement persistence, all style fields and report cells, history/template extras, other garments/historical mode fallback, and cross-company access denial.
- The final combined Odoo run executed 24 tests: 23 passed, one failed. The remaining failure is the existing `TestMeasurementFormatting.test_blouse_dupatta_pant_shirt_defaults` assertion expecting 11 Pant measurements while the configured Pant has 12. Pant configuration and that assertion were left unchanged. The obsolete Gents Urdu-label assertion was updated to the required `لمبائی` and passed.
- All 18 focused JavaScript tests passed across the parser, stable input state, measurement configuration loading and Classic mode suites.
- A headless Chrome session against the isolated test server verified 19 editable inputs, nine rows, 12 design cells, 12 checkboxes, four radio groups and two dropdowns. It exercised typing and caret position, all four language/layout combinations, unsaved mode switching, saved/reopened fractions, notes, design cells, checkboxes and radio selections. Desktop two-column positioning and mobile overflow checks passed, with no browser console errors in the successful run.
- A final browser style check confirmed golden checked controls, left-aligned values, matching whole/fraction fonts and text colors, and no console errors.
- Python compilation, JavaScript syntax, changed XML parsing and `git diff --check` passed.
- QWeb HTML rendering was tested. Physical printer output and PDF pagination were not verified.
