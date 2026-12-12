# Measurement categories and required validation

The measurement panel now has a Classic/Modern selector for the five implemented
Gents garments. It uses the existing saved `interface_mode`, synchronized with
the toolbar selector. There is no second conflicting preference or duplicated
measurement storage. Switching flushes local drafts before changing the view and
clears validation messages from the previous category.

Classic uses the existing resolved Classic schema, including the selected
profile's component identities. Modern retains its existing configured fields.
Compatible definitions remain shared, as before; distinct Classic/Modern fields
retain their own records and values. No definitions, labels or mappings changed.

## Save correction

The reusable customer-measurement save action previously required every required
field in the selected profile, including hidden Modern fields. The Classic counter
also used the entire profile. Order readiness used another broad list.

Backend `_category_measurements()` and `_category_required_measurements()` now
select the active category's configured records. Customer save and Gents order
readiness use those requirements; the frontend counter and missing-field list
use the corresponding category. Required fields remain mandatory even if their
checkbox was unset. Missing/ambiguous Classic configuration still blocks customer
save with its specific configuration error.

Snapshots continue preserving all categories' values. Switching never clears an
inactive category. Standard form Save now validates the complete submitted payload, as does customer-
measurement publication. Intermediate ORM/onchange construction can remain incomplete
until this form-save boundary; it is not treated as a validated completed form.
History, repeat orders and QWeb source remain unchanged.

## Input length

Inspection found no two-digit `maxlength`, numeric ceiling of 99, or two-digit
parser expression in the measurement inputs. Float precision `(16, 2)` limits
decimal precision, not whole-number length. No artificial limit was added or
removed. Focused tests exercise `100`, `125`, `33.5`, and `125 1/2` through the
actual component, ORM storage and browser. Column two remains unrestricted text.

## Files

- `models/classic_interface.py`: active-category record helpers.
- `models/customer_measurements.py`: category-aware customer-save validation.
- `models/tailoring_order.py`: Gents readiness and recomputation dependencies.
- `static/src/js/style_editor.js`: category-aware counters/errors and selector sync.
- `static/src/xml/style_editor.xml`: shared selector within both measurement panels.
- `tests/test_classic_interface.py`, `tests/js/measurement_input.test.mjs`: focused regressions.
- `__manifest__.py`: version `19.0.2.0.28`.

Upgrade the module and refresh assets in the target environment. All implementation
tests and browser fixtures use isolated database `nx_classic_test_20261110`; no
production records were changed.

## Executed checks

- Module upgrade and 19 focused Odoo tests passed with zero failures/errors.
- 14 Node checks passed: 7 Classic and 7 input/category checks.
- Python/XML/JavaScript syntax and `git diff --check` passed.
- Chrome verified Pant Classic customer save with Modern Inseam/Thigh empty,
  then verified those fields block Modern save until entered. Classic counter
  showed `5/5`, preserving the profile's optional Gidri definition.
- Chrome customer-save confirmation passed in both categories for all five
  garments. Category/toolbar synchronization, saving/reopening, independent
  Urdu/English, three-digit/fraction values and existing second-column text passed.
  The first attempt to verify an unchanged Shalwar Modern save incorrectly expected
  a new revision; the existing snapshot deduplication correctly reused it. The
  browser check was corrected to wait for save success and verify persisted data.
- Inspected actual Classic screenshots for all five garments. Local captures are
  `/tmp/category-classic-1.png` (Shalwar), `-4.png` (Waistcoat), `-3.png` (Coat),
  `-6.png` (Shirt), and `-5.png` (Pant). No severe browser console errors occurred.

No new PDF/physical-print comparison was made; existing report source was untouched
and report regressions run within the Odoo test class.


## Follow-up: normal form Save and exact error labels

The original correction covered customer-measurement publication but not Odoo's
standard form Save. `ClassicOrderSave` now extends the existing order model's
`web_save` and `web_save_multi`: it applies the complete payload, validates every
implemented Gents line, and rolls back the whole save if any required value is
missing. Standard ORM access checks remain active. This adds no database model,
field, accounting bypass or workflow-state change.

`_category_validation_errors()` supplies category-specific errors to form Save,
customer Save and Gents readiness checks. Classic names come from the exact visible
Classic rows; Modern names come from the configured profile, in the selected
language. Optional fields and open-notation secondary inputs do not become
required. There is no configured rule requiring both interfaces, so only each
line's saved active category is required. A mixed-garment order may report separate
Classic and Modern errors for its respective lines.

History lookup on a persisted line whose garment/profile still matches the saved
record is read-only and no longer forces an incomplete form to save. New lines or
changed profiles still require a valid save before looking up their persisted
history context. The empty-history (`false`) response is handled without a
JavaScript exception. Existing permission checks and identity matching remain.

Second-column parsing/storage were already unrestricted; this follow-up retains
that implementation and adds explicit two-apostrophe coverage alongside the other
notation samples. No report source, mappings, labels, numeric parser, or CSS was
changed in this follow-up.

Follow-up modified files: `__manifest__.py`, `models/classic_interface.py`,
`models/customer_measurements.py`, `models/tailoring_order.py`,
`static/src/js/style_editor.js`, `tests/test_classic_interface.py`,
`tests/js/measurement_input.test.mjs`, and this document.

Follow-up verification:

- Final isolated Odoo upgrade: **21 tests passed, zero failures/errors**, including
  standard form-save validation, payload rollback, failed new-order creation,
  atomic batch saves, exact Classic labels, history/repeat and existing reports.
- **15 Node checks passed** (7 Classic and 8 input/category/history checks).
- Actual Chrome normal Save checks passed across all five Gents garments: missing
  required Classic fields rejected without saving partial values; complete Classic
  values saved/reopened with Modern-only entries empty; Modern Save validated its
  own fields; category/language switching preserved values and notation.
- The final Pant recheck confirmed visible Classic labels in the error rather
  than Modern aliases, and a separate Modern error for empty Inseam/Thigh. Shirt
  also passed the final Save/reopen run. No severe console errors occurred in that
  final run. Screenshot evidence uses `/tmp/normal-save-error-Pant-Classic.png`,
  `/tmp/normal-save-error-Pant-Modern.png`, and `/tmp/normal-save-classic-<id>.png`.
- Browser testing first exposed the empty-history response exception; after the
  optional-chain correction, history lookup on incomplete existing lines passed
  without saving. Node coverage checks both matching and changed profile cases.
- Syntax and `git diff --check` passed. The isolated database alone was upgraded;
  production still requires the module upgrade and browser asset refresh.
