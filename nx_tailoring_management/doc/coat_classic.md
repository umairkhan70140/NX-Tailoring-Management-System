# Coat Gents Classic interface

New Coat garment lines default to Classic. Existing saved modes remain unchanged;
old lines without a saved mode retain Modern. Language remains independent.
Both modes use the existing order line, measurement lines, and style answers.
No new models or access rights are introduced.

## Measurement mapping

Each row uses the Coat group and its existing definition for box 1 (`inch_input`),
with an independent canonical `measurement_2` for box 2:

| Display | Definition key |
| --- | --- |
| Length / لمبائی | length_coat |
| Chest / چھاتی | chest |
| Waist / کمر | waist |
| Hip / ہپ | hip |
| Sleeve / آستین | sleeve |
| Tera / تیرا | shoulder |
| Half Back / ہاف بیک | half_back |
| Moora / موڑا | moora |
| Collar / کالر | collar |

Half Back is a new definition, not a derived back measurement. Moora and Collar
reuse existing definitions, with new optional Coat profile entries. Existing
profile entries and historical values are not rewritten. Extra boxes retain
neutral position identities; their unconfirmed meanings are not inferred.

## Style mapping

Four computed/inverse selection fields persist through existing style answers:
`coat_gala` (new coat_classic_gala question), `coat_damn` (new coat_classic_damn),
`coat_style` (existing coat_button_style), `coat_buttons` (existing coat_button_count).
None is added to Button Style and 5 to Button Count. Canonical IDs are preferred;
a single exact-named choice in the same question is accepted if a client already
created it. Existing customized wording is preserved. Urdu starter translations
fill empty labels only.

Classic shows all 18 inputs, notes, four radio groups and the configured guide.
Modern keeps its existing renderer and exposes the same persisted style answers.
The shared history/template/repeat path preserves both measurement positions.
Notes reuse order suit_details. No duplicate orders or garment lines are created.

The guide uses the selected garment configuration, including uploaded images or
its configured default filename. No Coat image is inserted into the template.
The existing empty state handles missing images. Classic reports use saved rows,
style answers and notes, preserving the existing report action and Modern branch.

## Upgrade and verification

Upgrade nx_tailoring_management to install the new definition and profile entries.
The upgrade is idempotent and does not migrate historical orders into Classic.

Focused tests:

    odoo -c /etc/odoo/odoo.conf -d TEST_DATABASE -u nx_tailoring_management \
      --stop-after-init --no-http --test-enable \
      --test-tags /nx_tailoring_management:TestClassicInterface
    node nx_tailoring_management/tests/js/classic_interface.test.mjs
    node nx_tailoring_management/tests/js/measurement_input.test.mjs

Tests run against the isolated nx_classic_test_20261110 database, never production.
Chrome checks exercised 18 centered inputs, whole/decimal/fraction save/reopen,
bilingual labels, all radio groups and mode switching. Actual PDF output was
generated with embedded Noto Nastaliq Urdu. Backend tests cover reusable customer
snapshots, repeat orders, saved-data print markup, historical modes, company rules,
and Shalwar Kameez/Waistcoat regressions. Physical printer output is not tested.

The final PDF was visually inspected: all nine rows, both boxes, stacked fractions
and labeled style groups render without overlap. The existing fixed 80 x 160 mm
paper format may put the module footer on a second page; paper calculations and
report actions were intentionally preserved. Dynamic guide filename changes and
missing-guide empty state were verified in Chrome and restored in the isolated DB;
Chrome reported no severe console errors. Physical printing remains untested.
