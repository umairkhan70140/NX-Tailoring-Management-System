# Tailoring Urdu font

The bundled temporary fallback is **Noto Nastaliq Urdu Regular**, version 4.000 (the official hinted static release), SIL Open Font License 1.1. The font's embedded license declares OFL 1.1; the complete redistribution terms are in `NotoNastaliqUrdu-LICENSE.txt`. It is served by this module, not a system font or third-party CDN.

Jameel Noori Nastaleeq was not present in the workspace and a commercial web-embedding/redistribution license could not be verified. It has not been bundled or renamed as Noto. Noto Nastaliq Urdu is the user's authorized temporary fallback.

Browser and report typography share `static/src/css/urdu_typography.css`. The `NX Urdu Nastaliq` font-face is an application alias for the actual font. To install a licensed Jameel asset later, add the authorized font and its license here and change only the font-face `src` in that CSS file. Keep the alias and Arabic unicode ranges: no UI/report template edits or changes to saved data are needed. Font files are served from this module's static directory; do not configure a local-only font source.

Source: https://github.com/notofonts/nastaliq/releases/tag/NotoNastaliqUrdu-v4.000 . The older system-packaged v2.000 font was tested and rejected: it produced missing-glyph boxes in patched-Qt wkhtmltopdf. The unmodified v4.000 static release rendered the same Urdu sample correctly. No renderer replacement or system-font installation is required.

## Typography changes and actual verification

All changes are inside `nx_tailoring_management/`. Modified/added files:

- `__manifest__.py`
- `controllers/main.py`
- `report/urdu_typography.xml`
- `report/tailoring_tailor_receipt.xml`
- `report/tailoring_customer_receipt.xml`
- `report/tailoring_counter_receipt.xml`
- `report/customer_measurement_sheet.xml`
- `static/src/css/urdu_typography.css`
- `static/src/scss/style_editor.scss`
- `static/src/xml/style_editor.xml`
- `static/src/fonts/NotoNastaliqUrdu-Regular.ttf`
- `static/src/fonts/NotoNastaliqUrdu-LICENSE.txt`
- `static/src/fonts/README.md`
- `views/customer_measurement_views.xml`
- `wizard/measurement_history_wizard_views.xml`

The shared face is scoped to tailoring screens/reports and Arabic Unicode blocks; existing Latin UI text retains the standard font stack. Urdu controls use regular weight with 2.2 line-height. Numeric fractions use compact stacked spans with an explicit horizontal rule. No measurement parser, storage, security, workflow, or financial calculation was changed.

The thermal Design/Size table now uses the full existing Style/Design column, with the same saved fields and all checkbox options retained above it. Explicit column widths and non-wrapping headings avoid the old compressed nested table. The existing 80 mm paper format and receipt-height calculation are unchanged. Automatic browser printing waits for `document.fonts.ready` before the existing measurement/print sequence.

Executed in isolated database `nx_classic_test_20261110`:

- 16 JavaScript tests passed: inch parser (8), stable input state (4), Classic interface (4).
- Chrome confirmed the self-hosted font loaded, Urdu labels at regular weight/16 px/35.2 px line height, visible 1 px fraction bars, and no fraction overflow inside inputs.
- Browser checks passed for Classic/Modern, Urdu/English, all 19 measurement positions, saving/reopening fractional values, desktop/mobile layouts, and existing print HTML.
- Actual Odoo/wkhtmltopdf PDFs were generated and raster-inspected for the tailor copy, Urdu-named customer receipt, and customer measurement sheet. `pdffonts` confirmed embedded Noto Nastaliq Urdu.
- PDF text bounding boxes confirmed `Design #`, `Size 1`, and `Size 2` share one baseline and do not overlap. The sample tailor PDF spans two pages using the pre-existing 80 x 160 mm format; browser thermal printing retains its existing automatic height calculation.
- A reusable customer measurement profile saved all nine required `34 1/2` values with their original fractional input text.
- Python compilation, changed XML parsing, and whitespace checks passed.

Physical printer output was not tested. Production records were not modified. Upgrade only `nx_tailoring_management` to version `19.0.2.0.14` and restart Odoo when deploying these assets and report templates.

## Thermal PDF typography repair (2026-11-17)

`NXReceiptSans-Regular.ttf` and `NXReceiptSans-Bold.ttf` are unmodified
DejaVu Sans faces from the development system's `fonts-dejavu-core` package.
Redistribution terms are in `DejaVu-LICENSE.txt`. Their CSS alias is
`NX Receipt Sans`. They are loaded only by `thermal_typography.css` through
the existing report-local typography template, not by backend UI assets.
Noto Nastaliq Urdu remains first for Arabic glyphs; its existing Unicode
range lets English and Western measurement digits use DejaVu Sans.
The separate regular and bold Latin faces avoid platform-specific Arial
substitution. Explicitly tagged Urdu stays regular at a larger size.

## All-print genuine bold typography (2026-11-17)

`NotoNastaliqUrdu-Bold.ttf` is the official hinted static v4.000 build from
https://notofonts.github.io/nastaliq/fonts/NotoNastaliqUrdu/hinted/ttf/NotoNastaliqUrdu-Bold.ttf
Its internal OS/2 weight is 700; the existing regular face is v4.000/400.
The bold face covers the regular face's Unicode cmap and contains GSUB/GPOS.
The existing `NotoNastaliqUrdu-LICENSE.txt` contains its SIL OFL terms.
`NXReceiptSans-BoldOblique.ttf` is unmodified DejaVu Sans Bold Oblique from
the system fonts-dejavu-core package; `DejaVu-LICENSE.txt` supplies its terms.
It preserves italic English instructions with a genuine bold italic face.
Only `print_typography.css` registers these faces; it is loaded by NX print
QWeb and report-ID-guarded PDF assets, never by backend bundles. Existing
regular Urdu backend typography and all print sizes/geometry are unchanged.

Verified source SHA-256 for Noto Nastaliq Urdu Bold v4.000:
`d1fc6d41ccc54ca4017a4ce366edae8db4467b53eea2c71315c20b6725cc7363`.
The print CSS requests its real 700 face; PDF checks also inspect embedded
TrueType weight metadata rather than relying on CSS weight declarations alone.
