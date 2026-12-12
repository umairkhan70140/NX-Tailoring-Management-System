# Fabric Details UI review

## Scope and reference

Implemented in the actual local repository on `dev`, based on `8fa0686`.
Only Fabric Details and its direct supporting assets, action and tests changed.
No commit, push, live upgrade, production operation or live service restart was
performed. Preview/upgrade operations used disposable databases only.

The sole supplied image shows Garment Order Lines, not a Fabric Details before/
after reference. Clarification was requested; implementation followed the written
purple/lavender brief. Pixel-level matching to the missing Screenshot 2 is not
claimed. The screenshots below are actual Odoo browser captures, not mockups.

## Existing architecture preserved

- Fabric components are `tailoring.order.line.fabric` records attached to garment
  order lines; their stored related `order_id` connects the order's component list.
- Types, colors and patterns come from existing configuration models. Color
  swatches use the existing validated hex code and escaped display name.
- `visible_fabric_line_ids` filters by garment line, type and color. Filtering
  does not create/delete/modify component records. Summary totals cover the entire
  order, independently of the visible table or checkbox selection.
- Presentation fields normalize yards to metres and centimetres to inches.
  Readiness still requires configured component requirements, valid width/type,
  receipts, accepted status and cutting confirmation. Surplus cannot offset a
  different component's shortage. No calculation, consumption or return rule changed.
- Add Fabric and Add to Order both open the existing guarded creation dialog.
  They do not automatically copy selected rows or create duplicate components.
  Selecting a garment filter supplies the existing default garment-line context.
  Odoo's standard object-button save/validation behavior is preserved.

## Changed files

| File | Purpose |
| --- | --- |
| views/fabric_management_views.xml | Only the order's Fabric Details inherited view: header, filter toolbar, empty states, normalized table, row actions, summary presentation |
| static/src/scss/fabric_management.scss | Purple/lavender cards, compact fields/table, swatches, badges, responsive layout and desktop sticky row actions; all under `.nx-fabric-panel` |
| static/src/js/fabric_components_field.js | Small native X2ManyField subclass enabling Odoo 19 `allowSelectors` only on this table; no custom search, RPC or template |
| __manifest__.py | Register that single backend asset |
| models/fabric_management.py | Add only `action_delete_fabric`: check unlink permission, invoke existing history-protected unlink, then let native form refresh keep the active tab |
| tests/test_fabric_management.py | Two real Odoo tests for deletion/history safety and portal access rejection |
| tests/js/fabric_components_field.test.mjs | Native-field delegation and no global relational-widget changes |
| docs/fabric_details_ui.md | This review record |

An AST comparison confirmed every existing Python definition is unchanged after
excluding the new delete entry point. XML comparison confirmed every record other
than `view_tailoring_order_form_fabric_inherit` is unchanged. Existing component
dialog input styles, order views, garment selector, styles, accounting, POS code,
security declarations and configuration data were not edited.

## Actual behavior and limitations

- Full-width heading, compact purple actions and a four-column filter/action bar.
- The existing first selector filters **garment lines**, so it remains honestly
  labeled Garment Line. There is no independent fabric-catalogue selector in this
  implementation; product links are optional fields on components. No new
  catalogue or configuration system was invented.
- Scan Barcode and Check Availability are omitted: no working scanner workflow
  or inventory-availability action exists here. Computed component readiness is
  already shown, but is not advertised as a stock availability check.
- Native row checkboxes are available at desktop widths. There are no invented
  bulk operations. Native aggregate behavior is retained; the whole-order summary
  is unaffected. The table note identifies its view/selection scope.
- Edit opens the existing component dialog. Delete asks for confirmation and
  refuses any receipt/cutting/return history using the existing unlink rule.
  No permissions are bypassed. Native button handling saves/validates the parent;
  customer changes blocked by existing invoice rules remain blocked.
- No components and components hidden by filters have separate empty states.
- Desktop uses approximately 80/20 columns with a usable summary minimum width.
  Tablet/mobile stack. Wide tables scroll locally; row actions remain sticky on
  desktop and scroll normally on mobile to avoid covering the component columns.
- Ready displays All Fabric Ready; shortage and unconfigured states are derived
  from existing backend values. The long unconfigured heading is displayed once.

## Executed validation

- Disposable `nx_fabric_ui_20261102`: module upgrade and final view validation
  passed. Restored source filestore assets before taking the baseline screenshot.
- Disposable `nx_retirement_disposable_transfer_20261102`: final focused run
  passed **98 Odoo tests**, including 35 fabric tests, garment selection, styles,
  POS navigation/access, order workflow, invoice posting and receipt rendering.
- **16** pure fabric-summary tests, **5** accessibility tests and **4** JavaScript
  test files passed. Python/XML parsing, JavaScript syntax and `git diff --check`
  passed. The final unconfigured-badge visibility refinement was additionally
  validated by an Odoo preview upgrade and browser capture.
- Actual browser checks: type search/filter, combined color filter, filtered-empty
  state, Clear Filters, native selection, Add to Order with default garment,
  create/edit pending fabric, confirmed pending deletion, received-fabric deletion
  rejection, and active Fabric tab retention after deletion.
- Browser summary checks: ready 5.00 m required/received; changing a 2.00 m receipt
  to 1.75 m showed 0.25 m shortage; zeroing a requirement showed unconfigured even
  with received fabric. Sample values were restored afterward.
- Browser empty-state check on a saved order with no components passed.
- Browser unsaved-order check: nine autocomplete options and nine Search More
  rows with configuration columns; selecting Shirt populated the draft line;
  customer text survived switching tabs, with no Add action offered before save.
- At 390px and 1024px, document width matched viewport width and Fabric layout
  stacked. Desktop was reviewed at 1600px. Final views had no OWL error dialogs.
- An initial browser-only selector error (`hasSelectors`) was corrected to the
  actual Odoo 19 API (`allowSelectors`); no validation was disabled.

The entire pre-existing suite was not rerun. Previously documented unrelated
fixture/measurement/diagnostic-filestore failures remain outside this UI scope.
No claim of full-suite or production acceptance is made. No physical printer,
barcode hardware or POS cashier session was exercised for this UI change.

## Actual screenshots and logs

Saved outside the addon under:
`/home/sangar/odoo19-docker/dashboard-review/fabric-ui-20261102/`.

- `before-desktop.png` / `after-desktop.png`: actual desktop comparison.
- `after-mobile.png` / `after-mobile-summary.png`: stacked mobile layout.
- `after-shortage.png` / `after-unconfigured.png`: actual summary warnings.
- `filtered-empty.png` / `empty-components.png`: distinct empty states.
- `unsaved-order.png`: preserved draft with save-first guidance.
- `odoo-tests-final.log`: final 98-test run.

The actual live local Odoo database was not upgraded. To publish this UI to a
live environment, follow the separately approved consolidated-addon migration/
upgrade process and perform its staging checks. No live approval is inferred.
