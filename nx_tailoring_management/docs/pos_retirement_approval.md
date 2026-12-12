# Final POS addon retirement — approval request

Status: approved for a new disposable local copy and executed there. Retirement
and focused checks passed; full regression checks failed, so source-folder
removal was stopped. See `pos_retirement_results.md`. The remaining text records
the reviewed procedure and original approval boundary.

## Verified checkout and integration

Repository: `git@github.com:NerithonX/nx_tailor_managment_system.git`.
Checkout: `/home/sangar/odoo19-docker/dashboard-review/nx-warning-cleanup-dev`.
Branch: `dev`; base: `1dd2abeb7cb391ed6293dda7e441357ce22864e6`.
All existing uncommitted consolidation work is preserved.

The main addon imports `controllers/pos_navigation.py` and
`pos_integration/tailoring_order.py`. Both authenticated public routes retain
their original URLs and use the existing access checks and native actions.
The menu and inherited form link live in `views/tailoring_pos_views.xml`.
`static/src/xml/pos_stitching_button.xml` supplies the desktop, modal, mobile and
navbar templates; `static/src/scss/pos_stitching_button.scss` supplies styling.
There was no separate POS JavaScript component to transfer. Existing template
identifiers and URLs intentionally keep their legacy prefix for compatibility.
The main manifest depends on `point_of_sale` and registers those assets once.
Navigation, asset and migration tests are imported by the main addon.
The bridge imports no functional code and declares no views or assets.

## Exact proposed metadata changes

Read-only inventory on local disposable database
`nx_pos_consolidation_upgrade_20261102`, 2026-11-02:

| Metadata | Observed identity | Proposed effect |
| --- | --- | --- |
| `ir.module.module` | ID 390, `nx_tailoring_pos_integration` | Retire obsolete registry row through official merge utility |
| `ir.module.module_dependency` | ID 832, bridge depends on main | Remove obsolete bridge dependency, including verified FK cleanup |
| `ir.model.data` | `base.module_nx_tailoring_pos_integration` → module 390 | Remove obsolete registry XML ID |
| `ir.model.data` | Six legacy aliases listed below | Utility may delete duplicate metadata rows; recreate the same six protected XML-ID names pointing to the original records |

Original referenced records, which must not be deleted or recreated:

| Legacy alias suffix | Model | Record ID in disposable copy |
| --- | --- | --- |
| `action_open_pos` | `ir.actions.server` | 467 |
| `menu_open_pos` | `ir.ui.menu` | 291 |
| `view_tailoring_order_form_pos` | `ir.ui.view` | 1219 |
| `model_tailoring_order` | `ir.model` | 577 |
| `field_tailoring_order__id` | `ir.model.fields` | 7446 |
| `field_tailoring_order__display_name` | `ir.model.fields` | 7447 |

All six already have matching main-addon XML IDs. No legacy constraints,
relations or third-party dependers were observed in this copy. IDs and counts
must be re-inventoried on each restored database; these are not production IDs.
Compatibility alias metadata row IDs may change; their external names and
referenced record IDs must remain valid. The obsolete module-registration XML
ID is deliberately retired, not preserved as an alias to the main module.

## Guarded procedure to implement after approval

1. Pin and inspect the official Odoo upgrade-util revision. Install it only in
   the isolated test environment first; do not vendor native Odoo code into the
   custom addon. Verify its Odoo 19 pre-upgrade entry point locally.
2. Restore the diagnostic backup into another new disposable database. Later,
   repeat using a full customer database and filestore backup before staging.
3. Prepare an explicit pre-upgrade operation which runs before module graph
   construction. A normal main-addon pre-migration is too late to rely on when
   the installed legacy addon is already absent from the addons path.
4. Validate the two module states, all legacy IDs, matching target IDs, asset
   overrides, constraint/relation metadata and downstream dependencies. Abort on
   unknown records, differing targets, missing targets or unexpected dependencies.
5. Snapshot the six compatibility aliases and referenced records. Invoke
   `odoo.upgrade.util.merge_module(cr, old, into)` only after all collisions are
   proven to point to identical records. The utility otherwise includes code
   capable of deleting conflicting views/menus and must not run unguarded.
6. Restore the six legacy aliases as `noupdate=True`, targeting the exact same
   records. Assert the old registry row and its registry XML ID are gone, the
   main module remains installed, and no references remain to the retired module
   ID. Roll back on any unexpected change. Never call an uninstall operation.
7. Run with only the main addon on the custom addons path. Upgrade it, compare
   navigation identities and business snapshots, and rerun all focused tests.
   Repeat the upgrade to verify idempotency; include rollback and conflict tests.
8. Verify browser navigation, one inherited Open POS link, the actual configured
   POS cashier screen, access denial, garment selectors and unsaved drafts.
9. Only after successful retirement and repeat-upgrade tests remove the bridge
   source folder, update README/release instructions and deliver one custom
   addon. Keep the pre-upgrade entry point outside addon discovery or as an
   explicitly invoked resource within the main addon's documentation/scripts.

This procedure is a proposal, not an executed or verified retirement script.
It requires confirming Odoo.sh's supported pre-upgrade execution mechanism on
staging. No production operation, commit, push or deployment is included.

## Approval boundary

Approval requested only for implementing and executing the guarded technical
metadata retirement above on a newly restored disposable local database, then
removing the bridge folder after the tests succeed. Customer/business records,
production databases and Odoo.sh deployments are outside that approval.

Until approved, retain the bridge and report that the final one-addon folder
structure has not yet been achieved. Existing results remain 86 focused tests,
17 POS/migration tests and 5 standalone accessibility tests passing; the prior
full suite has 7 failures and 10 errors. No new retirement tests have run.

Reference implementation inspected:
https://github.com/odoo/upgrade-util/blob/master/src/util/modules.py
(`merge_module`; its exact revision will be pinned before execution).
