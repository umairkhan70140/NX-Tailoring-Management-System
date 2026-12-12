# Shared Classic two-column print copies

Version `19.0.2.0.30`. This supersedes the full-width Classic layout described in
`single_column_tailor_print.md`; Modern/Ladies and saved customer measurement
sheets retain their existing layouts. Browser entry forms are unchanged.

## Implementation

`report/classic_two_column.xml` is the reusable component used by Customer,
Counter and Tailor copies. A four-cell table row represents two panels:
measurement label/value on the left (47%), category/selected value on the right
(53%). Both headers share one table-header row and repeat on continuation pages.
Rows paginate together, so the right panel does not move below the left panel.

`tailoring.order.line._classic_two_column_print_data()` reads each garment's
existing Classic schema and configured measurement records. Measurements retain
the existing single combined-value formatter, including secondary notation and
any populated third Shalwar position. No automatic unit suffix is added.

The style projection contains only selected Classic radio choices, checked
flags, nonempty design/size cells and configured Classic dropdown choices.
Equivalent computed selections and their underlying configured choices print
once. Unmapped legacy choices for an existing Classic control remain printable.
Hidden Modern defaults are excluded; they are not deleted or reset. Urdu/English
labels use the saved line language and existing schema/configuration translations.
Western digits are retained in numeric style captions. Values are escaped by QWeb.

Customer and Counter copies now include this panel for each Classic Gents line,
while preserving their identification, garment, payment and footer sections.
Tailor Copy keeps its existing production header and footer. Existing report and
print actions are unchanged. Legacy garment-specific template IDs forward to the
shared component for compatibility. No guide image is hardcoded or added to the
two-panel reference layout; existing guide configuration and form behavior remain
unchanged.

## Files modified

- `models/classic_interface.py`: read-only `_classic_two_column_print_data()`.
- `report/classic_two_column.xml`: new shared layout and scoped print styles.
- `report/tailoring_tailor_receipt.xml`: Classic component call and legacy alias.
- `report/tailoring_customer_receipt.xml`: Classic panels per garment line.
- `report/tailoring_counter_receipt.xml`: same Classic panels.
- `report/pant_classic.xml`: compatibility alias to shared layout.
- `report/shirt_classic.xml`: compatibility alias; existing customer-sheet helpers retained.
- `tests/test_classic_interface.py`: shared-copy, selected-only and Modern isolation checks.
- `__manifest__.py`: component registration and version increment.
- This document.

No fields, ACLs, models, measurement mappings, save validation, accounting logic,
history/repeat behavior or frontend files were changed.

## Executed verification

All checks used isolated database `nx_classic_test_20261110` on 13 November 2026.
Production records were not modified.

- Upgraded the module and ran **24 focused Odoo tests: zero failures/errors**.
  The shared table renders identically in all three copies, excludes unchecked
  flags and unselected alternatives, retains populated design cells, and does not
  appear in Modern copies. Existing history, repeat, validation and security
  regressions passed in the same test class.
- **30 actual browser/PDF cases passed**: Shalwar Kameez Gents, Waistcoat, Coat,
  Shirt and Pant × Customer/Counter/Tailor × Urdu/English. Each garment passed all
  six copy/language combinations.
- Actual `/tailoring/print/...` previews checked equal header top positions,
  left/right panel placement, bounded row heights, no horizontal overflow,
  selected-only styles and identical table markup across copies.
- Saved notation examples `33"`, `39'`, `39 1/2`, `39`, and notation-only `"`
  appeared correctly in HTML and the real wkhtmltopdf output. Measurement records
  remained unchanged after rendering.
- Browser checks confirmed Modern routes contain no Classic component for all
  five garments. Modern report branches and their actions remain unchanged.
- Actual Print All route produced three identical Classic panels; Chrome's print
  PDF was also generated.
- A long-text test retained 180 notation characters and all 12 populated design
  cells, wrapped without horizontal overflow, and repeated both headings on the
  second PDF page. PDF assertions allow legitimate line wrapping around hyphens.
- Python/XML syntax and `git diff --check` passed. Report previews had no rendering
  exceptions; the only console resource error was the unrelated favicon 404.

Initial PDF inspection found style-cell template whitespace inflating rows; the
final markup preserves whitespace only inside actual saved values. Subsequent
inspection also removed hidden Modern defaults from Classic output and widened
the label area to keep words readable.

## Preview artifacts and deployment

`/tmp/nx-two-column/index.html` links all browser screenshots, actual PDFs and PDF
screenshots. `/tmp/nx-two-column-previews.zip` contains the gallery and artifacts.
The manifest records garment, copy, language, fixture IDs and PDF page counts.

The existing 80 × 160 mm native PDF format and receipt information are retained.
Footers or lengthy measurement/design content can continue onto additional pages;
both panel headings repeat while table content continues. Very long individual
values can move a complete paired row onto the next page. Physical printer output
was not tested. Upgrade this module to deploy the new QWeb component.
