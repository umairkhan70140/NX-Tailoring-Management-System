# Shirt Gents Classic and Modern

New Shirt garment lines default to Classic. Existing saved modes are preserved;
legacy lines with no preference continue in Modern. Both modes edit the existing
order line, measurements and style answers. Language and mode remain independent.
No new model, access rule, sudo call, raw SQL or accounting/workflow change is added.

## Configuration and measurement mapping

Classic displays exactly seven configured Shirt component/definition identities
in reference order, followed by the neutral shirt_measurement_8 input. Modern
and printing continue using the full applicable configuration. `value_input` keeps recorded units, original decimals
and canonical fractions. Entering a positive Shirt measurement selects it for Modern
as well; a later explicit uncheck still preserves its value.

The existing profile already contains the seven named reference measurements.
Classic English Label, Classic Urdu Label and Classic Sequence are optional settings
on template lines, exposed in Configuration. Initial values affect only Classic:

| Existing definition | English | Urdu | Classic sequence |
| --- | --- | --- | --- |
| length_shirt | Length | لمبائی | 10 |
| chest | Chest | چھاتی | 20 |
| sleeve | Sleeve | بازو | 30 |
| shoulder | Tera | تیرا | 40 |
| collar | Collar | کالر | 50 |
| waist | Waist | کمر | 60 |
| hem | Daman | دامن | 70 |

The idempotent seed retains administrator edits on upgrade. It adds a profile entry
only if the exact existing definition/component is missing, without duplicating
measurement definitions or changing Modern labels, required flags or units.
Additional configured measurements remain available in Modern after Refresh
Configuration. Classic restricts visibility to the seven confirmed identities. Archiving configuration
hides its input while retaining saved values.

The test configuration has **14 measurements**, including seven additional fields:
Collar / Neck Size, Cuff, Armhole, Front (Placket), Collar Height, Pocket Height /
Position, and Sleeve Opening. These remain in Modern, Configuration, history and reports, and are hidden in the
Classic measurement panel.
Collar and Collar / Neck Size retain their distinct existing identities.

The reference's unlabeled eighth box has no confirmed identity. It now uses the
separate persistent Char field shirt_measurement_8, with neutral positional naming,
canonical fractions and server validation. It is never mapped to an existing
measurement definition. Its value follows the existing snapshot/repeat hooks.
The print layouts and their full configured measurement rows remain unchanged.

## Controls and persistence

The matching existing `classic_*` flags, `classic_gala`, `classic_cut`, and 12
`sleeve/cuff/button_patti/pocket` design cells are reused. Shirt has nine flags;
`shirt_dobat` is a separate Boolean because its meaning was not equated to another
Dboty option. `shirt_classic_initialized` prevents repeated initialization from
replacing current selections. The two dropdowns use existing Shirt Collar Style
and Front Style answers, as explicitly confirmed by the user. No inference maps
Classic radio choices onto different Modern collar/front choices.

Snapshots include Classic fields, notes and dropdown labels/choices in the existing
immutable customer measurement JSON. Repeat orders copy the same fields and
existing style answers. New compatible Shirt lines may reuse customer snapshots;
explicit values and existing historical orders are preserved. Explicit history
application fills empty Classic values and notes while retaining current selections.
The existing parser and validation reject negative values without new bypasses.

The shared guide loader reads the selected Shirt configuration. Default filenames
and uploaded/database diagrams are supported, with contain sizing and a clean
empty state. The Pant illustration in the reference is never installed as Shirt's
guide.

## Printing

A Shirt-only Classic tailor template prints saved configuration rows in paired
measurement columns, with independent labels, values and units. Design values,
checkboxes, radio choices, dropdown selections and notes follow as flow content.
Small rows can paginate without the old single large two-column table being moved
off the first page. Modern and all other garment print branches remain unchanged.
The customer measurement sheet also prints immutable saved Shirt Classic snapshots,
even if the original order is no longer linked. Existing Urdu fonts and stacked
fraction templates are reused.

## Verification

Run in an isolated Odoo 19 database:

    odoo -c /etc/odoo/odoo.conf -d TEST_DATABASE -u nx_tailoring_management \
      --no-http --stop-after-init --test-enable \
      --test-tags /nx_tailoring_management:TestClassicInterface
    node nx_tailoring_management/tests/js/classic_interface.test.mjs
    node nx_tailoring_management/tests/js/measurement_input.test.mjs

11 focused Odoo tests and 9 JavaScript tests passed in nx_classic_test_20261110.
Coverage includes dynamic configuration, centimeter units, fractions, snapshots,
repeat orders, Classic/Modern and language persistence, report markup, and existing
Shalwar Kameez/Waistcoat/Coat regressions. Python/XML syntax and diff checks passed.
Chrome tests cover the actual controls, configuration guide, mode/language switching,
save/reopen and actual PDF generation. No production records were changed.
A module upgrade is required for the added fields and presentation settings.

Final browser verification also exercised missing-guide and database-diagram modes;
the original isolated configuration was restored afterward. No severe Chrome console
errors were reported. Actual tailor and customer-sheet PDFs were generated and
visually inspected with embedded Noto Nastaliq Urdu, saved style values and stacked
fractions. With all 14 configured measurements the tailor copy takes two 80 x 160 mm
pages; the customer sheet takes two A4 pages. Row-level pagination keeps data together
without the former large empty block. Physical printer testing was not performed.

## Files added or modified for Shirt

- `__manifest__.py`
- `models/__init__.py`
- `models/classic_interface.py`
- `models/shirt_classic.py` (new)
- `models/customer_measurements.py`
- `data/shirt_classic.xml` (new)
- `views/measurement_template_views.xml`
- `views/tailoring_order_views.xml`
- `static/src/js/style_editor.js`
- `static/src/xml/style_editor.xml`
- `static/src/scss/style_editor.scss`
- `report/tailoring_tailor_receipt.xml`
- `report/shirt_classic.xml` (new)
- `report/customer_measurement_sheet.xml`
- `tests/test_classic_interface.py`
- `tests/js/classic_interface.test.mjs`
- `doc/shirt_classic.md` (new)

All paths are relative to nx_tailoring_management. Earlier uncommitted Coat layout
corrections remain intact in the shared files; this task did not revert them.


## Exact measurement display correction

The display-only correction preserves all 14 configured measurement records and
shows seven labeled inputs plus one unlabeled input in Classic. Chrome screenshots
were inspected against the supplied Golden reference. The neutral eighth fraction
survived mode/language changes and save/reopen; backend tests cover negative input,
customer snapshots and repeat copying. 12 Odoo tests and 9 JavaScript tests passed
in the isolated database. Configuration, report templates, Style / Design, the
guide and other garments were not changed by this correction. Upgrade to version
19.0.2.0.19 for the new stored field.
