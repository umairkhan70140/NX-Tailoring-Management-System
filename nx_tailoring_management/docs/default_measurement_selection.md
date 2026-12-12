# Shalwar Kameez default measurement selections

Implemented in module version `19.0.1.5.0`.

## Behavior

New Gents and Ladies Shalwar Kameez lines select these eight configured entries:

| Component | English | Urdu |
|---|---|---|
| Kameez | Sleeve Length | بازو |
| Kameez | Shoulder / Teera | تیرا |
| Kameez | Neck | گلا |
| Kameez | Chest | چھاتی |
| Kameez | Waist | کمر |
| Kameez | Ghera / Hem | گھیرا |
| Shalwar | Shalwar Length | شلوار لمبائی |
| Shalwar | Bottom / Paancha | پائنچہ |

These are exactly the eight entries supplied in the requirement. No chart image was attached to this request, so no additional measurements were inferred.

Checked entries appear under Default Measurements, grouped by component. Unchecked entries remain under an expandable Additional Measurements section. Checking one moves it into the editable primary section. Unchecking retains its numeric value and unit; the additional option explicitly shows that a saved value is retained. Existing archived/removed definitions with values remain recoverable through the existing historical section. The Urdu/English switcher is preserved.

Configuration → Measurement Templates provides a Default Checked column independently of Required, along with the existing labels, units, sequence, active status and custom-definition functionality. New custom definitions in a simplified profile start unchecked. Default changes affect new garment lines; saved per-line selections remain unchanged. Completion counters count selected measurements only. No new workflow validation was added.

## Architecture and data safety

Existing measurement type/value/component models are reused. Three Boolean fields were added: template `selection_profile` (internal configuration metadata), template entry `default_checked`, and measurement value `selected`.

Gents and Ladies receive separate profiles copied once from their current template configuration. They reuse existing measurement definitions and component identities. This preserves Ladies-specific extra definitions, Required flags, labels, sequences and units, and avoids changing templates shared with other garments. The eight core display labels use the requested terminology only on the new profiles. No measurement type or historical value is deleted or renamed.

The initializer has stable profile/entry XML IDs and leaves an existing profile untouched on subsequent upgrades, including edited defaults. Intentionally empty garment template assignments are respected. Pre-existing measurement rows retain their former visible selection set through the new field's compatibility default; no numeric measurements or historical write timestamps are changed by initialization. Old rows are not rebound to new entries or reset to eight fields.

Per-line selections persist on save. Explicit history application enables measurements it fills and preserves existing entered values. Existing order duplication behavior is retained: duplicated orders initialize fresh measurement values/default selections, with independent records.

No pricing, accounting, receipt, fabric or workflow code was changed for this requirement. Earlier Kanban changes and concurrent fabric work remain in the workspace independently of this task.

## Actual validation — 2026-11-01

Final isolated Odoo 19 run: **65 tests, 0 failures, 0 errors** (nine new selection tests plus 56 existing Kanban/garment/style/measurement regressions). Python/XML syntax, JavaScript syntax and Git whitespace checks passed. Fresh installation and repeated module upgrades were executed.

| Required test | Result | Evidence |
|---|---|---|
| 1 Create new Gents order | Passed | ORM tests and actual browser fixture |
| 2 Only eight default selections | Passed | Browser measured eight checked entries; six Kameez and two Shalwar |
| 3 Extras initially unchecked | Passed | Browser showed 20 additional entries, zero checked |
| 4 Enable extra and enter value | Passed | Native checkbox enabled Bicep; entered a review-only 14.25-inch value |
| 5 Save/reopen order | Passed | Native Save followed by full page reload |
| 6 Selections/values persist | Passed | Bicep remained checked at 14.2500; deselection retained 14.25 under Additional Measurements |
| 7 Urdu/English switching | Passed | Both languages checked in actual browser; selected values preserved |
| 8 Configuration defaults editable | Passed | Native form changed optional Neck's Default Checked; new order had seven selections, existing order retained eight; review default restored afterwards |
| 9 Historical measurements unchanged | Passed | Before/after comparison of 192 legacy rows matched IDs, values, units and write timestamps; later final-upgrade snapshots also preserved saved selections |
| 10 Other garments unaffected | Passed | Coat browser check retained ten checked fields; shared-template and garment regression tests passed |
| 11 Upgrade twice without duplicates | Passed | Actual repeated upgrades; configuration IDs/settings and measurement IDs/values/selections/timestamps matched before/after |

Ladies browser checks independently showed eight checked and 20 additional entries. An automated initialization test preserved a client-specific Ladies definition, Urdu label, Required status, sequence, centimeters unit and saved value. Invoice/receipt regressions passed with the existing business logic.

Validation used isolated addon snapshots/databases, including the uniquely named `nx_sk_checked_review_20261101`, to exclude concurrent fabric development. Combined integration with that work, hosted deployment and physical printing have not been verified. Client databases were not modified. This task did not push changes.

## Exact files changed for this requirement

Modified:

- `__manifest__.py` — version and selection-data registration; preserve other pending registrations.
- `models/measurement_template.py` — editable default flags and one-time independent profiles.
- `models/measurement_value.py` — saved selections, default initialization and explicit history application.
- `static/src/js/style_editor.js` — selected/additional groups and history selection.
- `static/src/xml/style_editor.xml` — primary checkboxes, additional section and counts.
- `static/src/scss/style_editor.scss` — scoped checkbox/additional-section layout.
- `views/measurement_template_views.xml` — Default Checked and configuration guidance.
- `views/tailoring_order_views.xml` — load the per-measurement selection metadata.
- `views/customer_measurement_views.xml` — selection control in the existing native measurement list.
- `views/tailoring_order_line_views.xml` — selection control in the existing native measurement list.
- `tests/__init__.py` — register selection tests; preserve existing imports.

Added:

- `data/measurement_selection_data.xml`
- `tests/test_measurement_selection.py`
- `docs/default_measurement_selection.md`
