# Compact shared Gents Classic layout

Changes are restricted to Classic SCSS, its asset version and this report. No OWL,
Python, measurement definitions, radio mappings, history or report templates change.
Modern does not use the .nx_classic_layout selectors.

## Cause and corrections

The configured portrait image previously used width:100% with no maximum height.
Its intrinsic ratio made the guide tall; the grid's align-items:stretch then extended
both neighboring cards. Large note minimum heights and gaps added more height.
Pant's 6rem category column and .55rem gap left little room for Nastaliq overhang.

- Keep equal-height cards and aligned tops, but cap Classic guide images at 420px.
  Auto dimensions, max-width:100% and object-fit:contain preserve the complete image
  and its aspect ratio. The guide stays centered, with smaller frame padding.
- Use consistent 28/42/30 columns so Style / Design has room. Coat and Pant now follow
  the shared proportions. Stack below 1200px to avoid squeezing controls on tablets.
- Reduce shared card/body gaps and measurement row margins. Headers have a common
  3.25rem minimum height. Notes keep vertical resizing with a 96px minimum; longer
  notes can still grow naturally. Font family, size and line height are preserved.
- Pant category columns are 6.5rem with a 1rem gap and additional glyph clearance.
  All five rows share the same radio start position. Row padding and vertical gaps
  are reduced. Exact Urdu captions and English options are unchanged.

## Actual verification

Chrome checks used the isolated nx_classic_test_20261110 database. Classic layouts
were checked for Pant, Shalwar Kameez, Waistcoat, Coat and Shirt, in Urdu and English,
at window widths 1600, 1280, 1024, 430 and 375 pixels: 50 layout combinations.
Checks covered input counts/values, aligned card tops/heights on desktop, stacking
on smaller screens, no horizontal overflow, full guide aspect ratios and max height,
and Pant's label/radio gap. Classic/Modern round trips retained all measurements.
No severe browser errors were reported.

The browser checks explicitly waited for Odoo onchange requests and fonts to settle.
Earlier immediate return-mode clicks timed out in two verification attempts; a
comparison using the original stylesheet and stable checks helped distinguish this
from the CSS geometry. The final stable checks passed for all five garments without
changing mode-switch code.

Recorded desktop measurements at 1600px (heights vary with notes and other content):

| Garment | Before card height | After card height | Before guide | After guide |
| --- | ---: | ---: | ---: | ---: |
| Pant | 701px | 505px | 612px | 420px |
| Shalwar Kameez | 728px | 675px | 477px | 420px |
| Waistcoat | 685px | 571px | 425px | 420px |
| Coat | 728px | 612px | 340px | 288px |
| Shirt | 699px | 568px | 600px | 420px |

10 existing JavaScript tests passed:

    node nx_tailoring_management/tests/js/classic_interface.test.mjs
    node nx_tailoring_management/tests/js/measurement_input.test.mjs

The module upgrade completed successfully and Chrome compiled/loaded the SCSS.
No new automated test suite was added. Backend workflow tests were not rerun for
this CSS-only change. Printing uses separate report selectors/templates and remains
unchanged; physical printer output was not retested. No production records were used.

Files modified:

- static/src/scss/style_editor.scss
- __manifest__.py (19.0.2.0.24, asset refresh)
- doc/classic_layout.md (this verification report)

Final Pant editing check passed in Chrome: immediate fraction input stayed visible,
mode switching retained the unsaved draft, save/reopen retained the edited secondary
value, and all primary values plus other measurements stayed unchanged.
