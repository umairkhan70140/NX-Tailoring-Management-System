# Coat measurement defaults — 19.0.1.5.1

The canonical Coat garment (`garment_coat`) now receives its own editable Coat Measurements profile. Its eight checked defaults are, in order: Chest (چھاتی), Waist (کمر), Hip (کولہے), Shoulder (کندھے), Sleeve Opening (بازو کا کھلاؤ), Sleeve Length (بازو کی لمبائی), Back Length (پچھلی لمبائی), and Front Length (اگلی لمبائی).

The existing selection UI is reused. Default Measurements displays its live count. Additional Measurements contains unchecked configured extras. In the tested default configuration these are Coat Length, Neck, Armhole and Bicep. Administrators can add other existing definitions through Configuration → Measurement Templates without code changes. Required and Default Checked remain independent. Urdu remains the default language, with English switching preserved.

Initialization reuses existing measurement types and the Coat component. Existing equivalent names, including Hip / Seat, are mapped without creating duplicate measurement types. Back Length and Front Length reuse existing definitions. The profile copies existing Coat configuration, preserving Required flags, units, archived settings and additional definitions. Other templates are not edited. Only the canonical Coat garment is reassigned; separate department-specific garment records are untouched.

Historical measurement rows are never rebound, reset or deleted. Existing selections/values remain unchanged. The one-time initializer creates stable XML IDs and skips an existing profile on subsequent upgrades, preserving administrator edits. No invoice, receipt, pricing, workflow or fabric code was changed.

## Actual tests — 2026-11-01

Final isolated Odoo 19 run: **68 tests, 0 failures, 0 errors**, including three new Coat tests and the existing 65-test regression suite. Python/XML syntax and Git whitespace checks passed.

| Requested check | Result | Evidence |
|---|---|---|
| 1 Exactly eight checked | Passed | Automated assertions and actual browser order |
| 2 Others unchecked | Passed | Four configured extras initially unchecked in browser and tests |
| 3 Exact sequence | Passed | English/Urdu label and sequence assertions; browser inspection |
| 4 Enable additional field | Passed | Neck enabled through native checkbox |
| 5 Enter/save value | Passed | Review-only Neck value 16.5 saved through native form |
| 6 Reopen selections | Passed | Full reload restored checked Neck and 16.5000 |
| 7 Urdu/English | Passed | Browser initially Urdu; English switch preserved saved value |
| 8 Editable defaults | Passed | Automated configuration edit affects new lines while existing lines retain selections; Required unchanged |
| 9 Historical values | Passed | Pre-Coat and post-upgrade measurement snapshots matched exactly |
| 10 Other templates | Passed | Original templates retained; configuration snapshots and existing garment regressions passed |
| 11 Repeat upgrades | Passed | Actual repeated upgrade, unchanged configuration IDs/settings and measurement values/selections/timestamps; edited-default idempotency test passed |

Verification used an isolated addon snapshot and test database to exclude unrelated pending fabric work. Combined fabric integration, hosted deployment and physical printing were not tested. No client database was modified. Changes were not pushed by this task.

## Exact files

Modified:

- `models/measurement_template.py` — Coat-only, one-time profile initialization.
- `data/measurement_selection_data.xml` — call the Coat initializer on installation/upgrade.
- `__manifest__.py` — version `19.0.1.5.1`; unrelated local registrations preserved.
- `static/src/xml/style_editor.xml` — live selected count in the existing heading.
- `tests/test_measurement_selection.py` — Coat assertions; existing other-garment check now uses Waistcoat.

Added:

- `docs/coat_measurement_defaults.md`
