# Pant Gents Classic

New canonical Pant garment lines in Gents/Both orders default to Classic. Existing
saved modes and historical NULL/Modern preferences are retained. Both modes use the
same order line, measurement records, notes and style answers. Shared toggle,
language, input/fraction and configuration-guide components are reused.

## Measurements

Exactly six Classic rows use their configured Pant component/definition identities:

| Urdu label | English | Definition |
| --- | --- | --- |
| کمر | Waist | waist |
| ہپ | Hip | hip |
| لمبائی | Length | outseam |
| پانچہ | Bottom Opening | bottom_opening |
| گیدری | Gedri | pant_gedri (new) |
| گوڈا | Knee | knee |

کمر was explicitly confirmed by the user. Gedri has its own definition and profile
entry; no unconfirmed equivalence to crotch, inseam, thigh or rise was introduced.
The idempotent seed adds missing exact-definition profile entries without replacing
existing records. Additional Pant measurements remain configured and available in
Modern. Recorded units and canonical fraction/decimal representations are preserved.
Entering a Pant value makes that measurement visible in Modern as well; a later
explicit uncheck still retains its value.

## Style storage

| Classic group | Persistence |
| --- | --- |
| Plain Pant / Single Paloi / Double Paloi | pant_type computed/inverse alias to existing pant_pleat choices |
| Plain / Turn / Bell Bottom | pant_bottom_style alias to existing pant_bottom question; Turn uses Turn-up / Cuff; Plain and Bell Bottom are appended choices |
| Sedha / Cross | dedicated pant_cutting selection |
| 1 / 2 | dedicated pant_quantity_style selection |
| 1 / 1.5 / 1.75 / 2 / 2.25 inches | dedicated pant_opening_style selection |

The 1/2 style selection does not change order quantity. Opening Style never overwrites
the numeric Bottom Opening measurement. Existing Straight Bottom/Narrow Bottom
answers remain saved and are not arbitrarily equated to Plain. Their alias is empty
until a supported Classic choice is selected. The original Modern renderer, choices,
measurements and other saved style questions remain available.

pant_classic_initialized prevents reinitialization from resetting current choices.
Customer measurement snapshots retain the Pant Classic selections and notes through
the existing immutable revision mechanism. New compatible lines reuse them; explicit
new-line selections win. Repeat orders copy all five selections, measurements, saved
mode/language and notes. Explicit history application fills empty Pant controls and
notes without overwriting entered selections. No new model or ACL is introduced,
and no new sudo or SQL operation is used.

## Guide and printing

The selected Pant configuration supplies the default guide filename or uploaded/
database image. Classic has no hardcoded guide path, displays the full image using
contain sizing, and uses an empty state if the configuration is missing.

The existing tailor report action selects a dedicated Pant Classic template only
for a saved Classic Pant line. Six measurement rows appear on the left with the
five saved style groups on the right, followed by saved notes. Stacked fractions,
recorded units and the established bundled Urdu font are reused. Row-level print
pagination avoids moving the whole Classic body to a later page. Modern and other
garment print branches retain their existing templates.

## Verification and limits

Tests run only against the isolated nx_classic_test_20261110 database:

    odoo -c /etc/odoo/odoo.conf -d TEST_DATABASE -u nx_tailoring_management \
      --no-http --stop-after-init --test-enable \
      --test-tags /nx_tailoring_management:TestClassicInterface
    node nx_tailoring_management/tests/js/classic_interface.test.mjs
    node nx_tailoring_management/tests/js/measurement_input.test.mjs

14 focused Odoo tests and 10 JavaScript tests passed. They cover all selections,
measurements/fractions, history, customer snapshots, repeat orders, company access,
idempotent configuration, retained legacy choices, report markup and regressions for
Shalwar Kameez, Waistcoat, Coat and Shirt. Python/XML syntax and diff checks passed.
Chrome verified six labels/inputs, five independent radio groups, default Classic,
save/reopen, mode/language switches, configured guide/empty state and unchanged
measurement IDs, with no severe console errors. Actual PDF output was generated
and inspected. Physical printer output is not tested.

Existing required-measurement rules are unchanged. Where the Pant configuration
requires Inseam and Thigh, those additional values still need completion in Modern
before publishing a complete reusable customer measurement revision. The six Classic
inputs do not bypass those configured requirements. Gedri's further tailoring meaning
has not been inferred. Upgrade nx_tailoring_management to 19.0.2.0.20 before use.
No production records were modified. Earlier pending Shirt display corrections remain
intact in the workspace.

## Pant files added/modified

All paths are relative to nx_tailoring_management:

- __manifest__.py
- models/__init__.py
- models/classic_interface.py
- models/pant_classic.py (new)
- models/customer_measurements.py
- data/pant_classic.xml (new)
- views/tailoring_order_views.xml
- static/src/js/style_editor.js
- static/src/xml/style_editor.xml
- static/src/scss/style_editor.scss
- report/tailoring_tailor_receipt.xml
- report/pant_classic.xml (new)
- tests/test_classic_interface.py
- tests/js/classic_interface.test.mjs
- doc/pant_classic.md (new)

Final English and Urdu PDFs were generated from the same saved test line and visually
inspected. Both use two pages with the existing 80 x 160 mm receipt format; the
measurement/style rows now start on the first page, with continuation as needed.
The PDF embeds the established Noto Nastaliq Urdu font. Pant group captions use
regular weight to avoid synthesized bold Nastaliq strokes.


## Gidri spelling correction

Version 19.0.2.0.21 uses the exact Urdu spelling **گیدری**. The existing technical
identity `measurement_definition_pant_gedri` is retained. Upgrade corrects only its
Urdu definition label and matching Pant profile entries, including archived entries;
it creates no duplicate measurement and does not rewrite measurement values or
immutable customer snapshots. Classic keeps this row between پانچہ and گوڈا with
the shared font, input and fraction components. History/repeat identity and Classic
print labels remain consistent. Other measurement labels are untouched.

Spelling verification: 15 focused Odoo tests passed, followed by a passing targeted
upgrade test covering an archived profile entry without duplicating records. Chrome
confirmed the exact six-label order and retained Gidri value 15 1/2. QWeb regression
checks confirm گیدری is printed and the previous misspelling is absent. Only isolated
test data was used; production data was not modified during implementation.


## Two-input measurement rows

Version 19.0.2.0.22 reuses the unchanged Shalwar Kameez Classic two-box renderer for
all six Pant rows. Box 1 is existing inch_input with the in indicator; box 2 is the
existing independent measurement_2 Char field, blank by default with no suffix or
placeholder. Both reuse the shared canonical fraction parser and validation. No new
field, model or duplicate measurement definition is created. Recorded units remain
stored unchanged; the primary input displays/accepts inches through the existing
conversion mechanism. Labels and other garment renderers are unchanged.

Pant identities now participate in the existing classic_row extra-value hooks, so
customer snapshots, previous measurements and repeat orders carry measurement_2.
The Pant-only print table renders two saved, equal-width value cells per row; only
the first prints in. The style/guide controls and their storage are unchanged.

Two-input verification: 15 Odoo tests and 10 JavaScript tests passed, followed by a
passing focused persistence/history/repeat/print test asserting 12 distinct printed
cells with different primary and secondary fractions. Chrome measured equal box
widths/heights, checked first in/second no suffix and blank defaults, and verified
whole/decimal/fraction secondary values after mode changes and save/reopen without
altering primary values. The actual two-page PDF was generated and visually checked;
both saved values appear independently, with in only on the first. Physical printer
testing remains unperformed. No production records were changed.

## Pant Style / Design category captions

Version 19.0.2.0.23 adds UI-only category_ur captions in this exact order:
پلوی، پانچہ سٹائل، پاکٹ، بیک پاکٹ، بیلٹ. Each appears in a fixed left-hand Urdu
label column beside its existing radio options. Option captions use their existing
English names unchanged in both interface languages. The last three rows retain
pant_cutting, pant_quantity_style and pant_opening_style storage; this presentation
change does not remap them to different pocket/belt questions or change business
quantities. All five rows now align consistently and wrap only their option area
on narrow displays. Other garments and print labels/layouts remain unchanged.

The 15-test Odoo Classic regression suite passed with exact category/option checks
and existing persistence, history, repeat and print assertions.
Chrome verification passed in both Urdu and English: all five exact Urdu captions
remain on the left, every English option is unchanged, radio columns align, and
saved selections survive save/reopen. A 430px viewport had no horizontal overflow.
Desktop screenshots were visually inspected. Production records were untouched.
