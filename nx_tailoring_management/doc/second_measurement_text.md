# Second measurement column

Column two (`tailoring.measurement.line.measurement_2`) is unrestricted text.
It already used Char storage; no type conversion or data migration is needed.
`trim=False` preserves surrounding spaces. Existing values are retained as stored.
Older numeric formatting cannot be reversed to recover previously discarded text.

The Classic input explicitly enables free-text commits. It keeps the existing
local draft/focus handling but bypasses numeric parsing and fraction overlays for
this position only. Readonly and QWeb output escape text instead of interpreting
slashes as fractions. First-column and third-column parsing remain unchanged.

Customer snapshots, history loading and repeat orders retain the exact text,
including on records not classified as a multi-box Classic row. Existing access
checks and component/profile identity checks remain in place. Shirt's approved
single-box layout is unchanged; its underlying second value is preserved without
adding a new visible column.

Upgrade the module to `19.0.2.0.26` and refresh browser assets to deploy.
Production records were not modified during implementation.

Focused tests cover quote characters, `1/2`, `33.5`, `ABC`, compact fraction-like
text, whitespace, negative-looking text and escaped HTML, alongside existing
first-column numeric validation. See `test_second_column_unrestricted_text` and
the free-text case in `tests/js/measurement_input.test.mjs`.

Verification on 12 November 2026 in isolated database `nx_classic_test_20261110`:

- Module upgrade and 18 focused Odoo tests passed, including persistence across
  mode changes, customer snapshots, repeat orders and escaped QWeb text output.
- 12 Node checks passed (7 Classic interface and 5 input-state checks).
- Actual Chrome typing, Save, reopen and Classic/Modern switching passed for all
  four existing two-column garment layouts, using `"`, `'`, `''''`, `1/2`, `33.5`
  and `ABC`. First-column `34 1/2` remained unchanged. No severe console errors.
- Inspected the resulting Waistcoat browser screenshot; second-column text stayed
  literal while first-column fractions retained their stacked rendering.
- Shirt second-value ORM, snapshot and repeat-order coverage passed; its existing
  single-column UI and printed layout were preserved.
- Python/XML/JavaScript syntax and whitespace checks passed. QWeb HTML was tested;
  no new PDF or physical-print visual check was performed.
