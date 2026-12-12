# POS navigation consolidation — 19.0.1.6.0

Final local product: the empty bridge folder has now been removed following the
user's explicit approval to separate baseline test failures from consolidation
acceptance. See `single_addon_final.md`. Bridge-related steps below describe the
intermediate migration release, not a second addon shipped in this final tree.

## Functional architecture

The main addon now depends on native `point_of_sale` in addition to its existing
dependencies. It owns all navigation functionality:

- `pos_integration/tailoring_order.py`: the unchanged `tailoring.order` extension
  implements `action_open_pos`, `action_open_stitching` and `_navigation_action`.
  Tailoring read access, POS user membership and `pos.config` read access are
  checked before resolving a native action. Navigation creates no orders,
  sessions, invoices or payments.
- `controllers/pos_navigation.py`: preserves the authenticated GET routes
  `/nx_tailoring_pos_integration/pos` and
  `/nx_tailoring_pos_integration/stitching`, including local 303 redirects.
- `views/tailoring_pos_views.xml`: server action, POS-user-only menu and one
  inherited Open POS link. The link opens a new tab without submitting a draft.
- POS templates and SCSS live under the main addon's `static/src` and are
  registered once in `point_of_sale._assets_pos`. Existing template identifiers
  retain the `nx_tailoring_pos_integration` prefix for compatibility; their
  content and desktop/overflow/mobile/navbar placements are unchanged.

The garment autocomplete extension, five selector domains, Search More view
context, historical references and all measurement/style/fabric/accounting
business methods are untouched by this consolidation.

## Fresh installations

Install only `nx_tailoring_management`. The optional legacy bridge is not needed
and must not be selected. Native POS is an ordinary dependency, not copied code.

## Existing installations: stage one

Take and restore a **complete database and filestore backup** in a disposable
environment first. A database-only restore cannot validate attachment contents.
Keep the empty compatibility bridge available during this stage.

1. Verify the deployed revision and both installed module versions.
2. Inventory every external ID owned by `nx_tailoring_pos_integration`, its model
   and record ID. Inventory downstream addons that refer to legacy identifiers.
3. Upgrade the main addon to `19.0.1.6.0`. Its pre-migration calls
   `adopt_legacy_pos_records` before new navigation XML is loaded.
4. The migration validates known records, database asset overrides and collisions first. Unexpected IDs,
   missing targets and differing destination records cause a transactional abort;
   nothing is silently merged, deleted or reassigned to a different business record.
5. The three existing navigation IDs are adopted into the main namespace. Their
   original `ir.model.data` rows retain their IDs; new protected legacy aliases
   point at exactly the same view/action/menu records. Existing shared model/field
   aliases are protected. No `ir.module.module` state is manually written.
6. Upgrade the empty bridge normally. Its manifest loads no Python, XML or assets.
7. Verify both routes, POS permissions, new-tab/draft behavior, all garment
   selectors, styles, measurements, fabric, invoices and receipts.
8. Verify one active navigation inherited view, one menu and one server action,
   correct original record IDs and unchanged business-data snapshots. Repeat the
   upgrade to verify idempotency.

Do not uninstall the bridge. Do not remove its source while it remains installed.
Legacy aliases deliberately remain resolvable for external callers.

## Final retirement: separate stage

The current no-deletion rule prevents automatically retiring the old registry
record. Odoo's supported `odoo.upgrade.util.merge_module` performs metadata
deletions and may remove conflicting records; it must not be called blindly.
It also requires the official upgrade utilities, absent from the local Community
image used for this validation.

If metadata-only retirement is approved, prepare a guarded pre-upgrade operation
using the official utility. First inventory and explicitly map collisions, retain
the original navigation IDs, validate downstream dependencies and decide whether
legacy external-ID aliases remain necessary. Test on another full backup restore
before removing the bridge in a later release. No retirement script, module-state
change or automatic uninstall is included in this release.

Official reference: https://www.odoo.com/documentation/19.0/developer/reference/upgrades/upgrade_utils.html

## Test coverage and limits

Transferred navigation tests exercise both directions, access denial, native
action targets and no business writes. The old HTTP-request-proxy mock is repaired
by supplying an explicit mock and returning a real HTTP Response; the test is
retained and now checks the 303 status and Location header. POS asset tests now
run through Odoo's test runner instead of being silently skipped as plain unittest
classes. New consolidation tests cover single-view registration, original record
identity, legacy aliases, idempotency and conflict rejection.

The full pre-existing suites are still run and reported separately. Their known
accounting fixture, duplicate/fabric fixture and measurement assertion failures
are not suppressed or rewritten. Passing focused integration tests do not imply
that the entire suite or Odoo.sh staging acceptance is green.

Validation uses local disposable databases, including a copy with both old addons
installed. No production migration or client-database acceptance is claimed.

## Executed validation — 2026-11-02

Base: `dev`, `1dd2abeb7cb391ed6293dda7e441357ce22864e6`. No commit,
push, merge, production upgrade or deployment was performed.

| Check | Actual result |
| --- | --- |
| Main-only fresh installation, legacy addon absent from addons path | Installed; full suite ran 166 tests, 7 failures and 10 errors |
| Focused garment, order-line, fabric, style, kanban and POS regression run | 86 tests passed |
| Final repeated legacy-copy upgrade: navigation, assets and migration guards | 17 tests passed |
| Original navigation view/menu/action record identities | Preserved; legacy aliases resolve to the same IDs |
| Repeated upgrade and business-data snapshots | Unchanged hashes across eight order, garment, measurement, style, fabric and accounting tables |
| Python/XML static parsing | 44 Python files and 29 XML files parsed |
| Standalone accessibility checks | 5 tests passed |
| Git whitespace validation | `git diff --check` passed |

The 17 failing full-suite test names all occur in the earlier recorded baseline
of 20 failures. They concern nine accounting-journal fixture errors, one archived
garment duplicate fixture error, four duplicate/fabric fixture assertions, two
measurement-label assertions and one negative-inch validation assertion. This
comparison establishes no newly failing test names; it is not proof that every
unexercised behavior is correct. These tests remain present and enabled.

Browser checks on the disposable main-only installation confirmed exactly one
Open POS link, nine garment suggestions, native POS dashboard navigation in a new
tab and return-route navigation to Tailoring Orders. The original unsaved order
remained open with its entered customer value. The POS JavaScript asset bundle
returned HTTP 200 and included the moved templates. There was no configured POS
register in that database: actual cashier-screen Stitching button interaction,
mobile layout, receipts and an end-to-end invoice flow remain manual staging
checks. Navigation tests cover both access-granted and access-denied cases.

The legacy upgrade test used a copy of a local diagnostic database, **not a
restored customer Odoo.sh database**. Full customer backup/filestore migration,
fresh Odoo.sh logs, cashier UI and regression acceptance remain required. The
temporary compatibility addon remains in the repository; final one-directory
retirement is pending the separate metadata-migration approval described above.
The diagnostic snapshot had no invoices or invoice lines; matching accounting
hashes therefore do not establish preservation of populated financial records.
