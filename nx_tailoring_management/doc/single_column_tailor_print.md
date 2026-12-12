# Single-box measurement printing

Print-only change, module version `19.0.2.0.29`. It supersedes the earlier
multi-box report descriptions; measurement entry forms and storage are unchanged.

## Files and coverage

| File | Change |
| --- | --- |
| `report/tailoring_tailor_receipt.xml` | Shared Classic Shalwar Kameez/Waistcoat/Coat and general Modern/Ladies measurements use one full-width row per measurement. Classic Style / Design content follows the measurement section. |
| `report/pant_classic.xml` | Six measurements, one combined box each; original style groups retained below. |
| `report/shirt_classic.xml` | Existing printed definitions become vertical rows, replacing the two-measurements-per-row arrangement. |
| `report/customer_measurement_sheet.xml` | Shared print styles/value fragment and the same combined values for saved customer sheets; component names remain group headings. |
| `models/measurement_value.py` | Read-only `_combine_tailor_print_values()` and `_tailor_print_value()` helpers. |
| `models/customer_measurements.py` | Read-only `_tailor_print_snapshot_label()` for saved/configured language labels. |
| `tests/test_classic_interface.py` | New formatter/all-garment print coverage and updated obsolete multi-box assertions. |
| `__manifest__.py` | Version increment; existing report actions and paper formats retained. |

This document is also new. Counter/customer receipts contain no measurement
sections and were not changed. Invoice reports were not changed.

## Composition

The primary value uses its existing saved display representation and report unit
basis. Quotes/apostrophes attach directly; ordinary secondary notation receives
one separating space unless boundary whitespace already exists. Text is escaped
by QWeb, never parsed, evaluated or converted to a decimal. Existing whitespace
inside notation is preserved. Empty components add no separator or extra box.

Examples: `33` + `"` → `33"`; `39` + `'` → `39'`; `39` + `1/2` → `39 1/2`;
`39` + empty → `39`; empty + `"` → `"`. An existing third Shalwar value is also
retained inline in the same box, without assigning it a new meaning. No automatic
`in` or `cm` suffix is printed. Explicit user-entered notation remains unchanged.

Labels remain on the left, combined values are centered, and the shared golden
border/cream styling uses the existing Urdu font. Style/Design selections,
translations, design cells, notes and receipt identification remain present.

## Executed verification

All checks used isolated database `nx_classic_test_20261110`. Production records
were not modified.

- Final module upgrade and **23 Odoo tests passed**, zero failures/errors.
- Browser HTML and actual Odoo PDFs passed for **28 combinations**:
  - Gents Shalwar Kameez, Waistcoat, Coat, Shirt, Pant: Classic and Modern, Urdu
    and English (20 combinations).
  - Ladies Shalwar Kameez, Ladies Trouser, Plain Ladies Shirt, Ghagra: existing
    interface, Urdu and English (8 combinations).
- Each combination checked the five requested composition examples, one value
  box per measurement, no automatic unit suffix, selected-language labels and
  unchanged measurement records after HTML/PDF rendering.
- PDF text checks confirmed the composition examples appear on page one. Initial
  visual inspection caught narrow Classic labels and a Waistcoat pagination gap;
  full-width vertical measurement tables corrected both. Final PDFs were inspected
  for the garment paths, including a shared Classic continuation page containing
  notes, design cells and style selections.
- Four additional browser/PDF pairs covered customer sheets: Shirt-specific and
  shared Ladies paths, each saved/printed in Urdu and English. Snapshot language
  behavior is preserved; rendering does not change measurements.
- `pdffonts` confirmed embedded Noto Nastaliq Urdu in the generated tailor PDF.
- Python/XML syntax and `git diff --check` passed. The browser console recorded an
  unrelated missing `favicon.ico` (404), without report rendering errors.

## Preview artifacts and limits

`/tmp/nx-single-print/index.html` is a gallery of all 32 verified browser/PDF pairs.
Each entry links its complete PDF and both screenshots. The archive is
`/tmp/nx-single-print-previews.zip`. A JSON manifest records garment, mode,
language and isolated fixture line IDs.

Thermal reports retain the existing 80 × 160 mm format; long measurement/style
content can span pages. Open the complete PDF to inspect continuation pages.
Physical printer output was not tested. No schema migration, frontend change,
validation change, history/repeat change, access-right change or new dependency
was introduced. Upgrade the target module to apply the QWeb changes.
