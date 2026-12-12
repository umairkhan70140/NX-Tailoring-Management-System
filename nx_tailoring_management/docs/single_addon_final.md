# Final local single-addon consolidation

This is the earlier worktree's verification record. The verified files have since
been transferred to the user-confirmed local project; see
`local_workspace_transfer.md` for the authoritative current path and Git state.

2026-11-02; dev checkout:
`/home/sangar/odoo19-docker/dashboard-review/nx-warning-cleanup-dev`.
HEAD remains `1dd2abeb7cb391ed6293dda7e441357ce22864e6`; all consolidation
changes are uncommitted. This report supersedes the earlier folder-removal stop
after the user explicitly accepted separating known baseline failures from POS
consolidation acceptance.

## Final directory structure

```text
nx_tailor_managment_system/
├── .gitignore
├── README.md
└── nx_tailoring_management/
    ├── __init__.py
    ├── __manifest__.py
    ├── README.md
    ├── MEASUREMENT_SYSTEM.md
    ├── controllers/
    ├── data/
    ├── docs/
    │   └── scripts/retire_pos_bridge.py
    ├── migrations/19.0.1.6.0/
    ├── models/
    ├── pos_integration/
    ├── report/
    ├── security/
    ├── static/
    │   ├── description/
    │   └── src/
    │       ├── js/
    │       ├── xml/
    │       └── scss/
    ├── tests/
    ├── views/
    └── wizard/
```

Directory listing is summarized within each source directory; a full file tree
is saved with the local evidence. The only custom `__manifest__.py` is
`nx_tailoring_management/__manifest__.py`. No separate legacy addon directory
exists in this checkout. Other checkouts and the Docker custom_addons directory
were not overwritten or cleaned; the user-linked manifest there is not in this
dev worktree.

## Removed and moved files

All tracked paths formerly under `nx_tailoring_pos_integration/` are removed:

```text
__init__.py
__manifest__.py
controllers/__init__.py
controllers/navigation.py
models/__init__.py
models/tailoring_order.py
static/src/scss/pos_stitching_button.scss
static/src/xml/pos_stitching_button.xml
tests/__init__.py
tests/test_navigation.py
tests/test_pos_assets.py
views/tailoring_pos_views.xml
```

The temporary untracked bridge README, empty directories and generated caches
were removed with that folder. A pre-removal archive is preserved outside Git at
`dashboard-review/pos-retirement-evidence/bridge-before-local-removal.tar.gz`.

Functional destinations in the main addon:

| Legacy source | Main destination |
| --- | --- |
| controllers/navigation.py | controllers/pos_navigation.py |
| models/tailoring_order.py | pos_integration/tailoring_order.py |
| views/tailoring_pos_views.xml | views/tailoring_pos_views.xml |
| static/src/xml/pos_stitching_button.xml | same relative path |
| static/src/scss/pos_stitching_button.scss | same relative path |
| tests/test_navigation.py | tests/test_pos_navigation.py |
| tests/test_pos_assets.py | tests/test_pos_assets.py |

The five functional controller/model/view/template/SCSS files compare byte-for-
byte with the original HEAD versions. Tests were transferred and repaired as
documented in `pos_consolidation.md`. Initialization and manifest registrations
were updated; no business model method or garment widget was changed.

## Dependencies and assets

Main version: `19.0.1.6.0`. Dependencies: `base`, `contacts`, `account`,
`point_of_sale`. `views/tailoring_pos_views.xml` loads after its parent views and
menus. Bundle `point_of_sale._assets_pos` registers exactly:

```text
nx_tailoring_management/static/src/xml/pos_stitching_button.xml
nx_tailoring_management/static/src/scss/pos_stitching_button.scss
```

All original backend assets remain, including `garment_many2one.js` with scoped
searchLimit 1000. There is no runtime Python import from the old addon and no XML
`ref` to it. Legacy public URLs and template names deliberately remain unchanged;
they are registered by main and do not require an installed legacy module.

## Validation after removal

- 43 Python files parsed; 29 XML documents parsed; all backend JavaScript files
  passed `node --check`.
- Five standalone accessibility tests passed.
- Main-only Odoo upgrade and 87 focused tests passed: zero failures/errors.
  This includes all 17 navigation, assets and consolidation tests, plus garment,
  style, fabric, order-line and kanban tests.
- Garment tests verify all nine configured defaults in five compiled selectors,
  standard Search More list/search views and results, staff permissions, newly
  created active garments, archive/history behavior and unsaved line data.
- POS tests verify both native action targets, authenticated route redirects,
  access denial, preserved new-tab semantics, one compiled Open POS link, and
  original IDs/legacy aliases without duplicate view registrations.
- Read-only database inventory confirms only main installed, six protected legacy
  aliases and exactly one active POS navigation view.
- A further main-only upgrade ran after the focused test upgrade. Neither command
  had the legacy folder on its custom addons path.
- Existing fresh main-only installation evidence remains applicable: functional
  code is unchanged. A new fresh installation was not repeated in this step.
- Earlier browser evidence verified nine suggestions and both navigation routes.
  No new browser/cashier run was performed in this step; actual cashier-screen,
  mobile and printer acceptance remain staging checks.
- `git diff --check` passes; business-model and garment implementation diffs
  remain empty. No commit, push, merge or deployment was performed.

## Baseline failures and acceptance limits

The complete suite was not rerun after this folder-only removal. The latest full
main-only run executed 166 tests: 157 passed, 7 failures and 2 errors. Its failures
were four duplicate/fabric assertions and three measurement assertions; errors
were duplicate/fabric cleanup and a missing diagnostic attachment file. See
`pos_retirement_results.md` for files/lines and the filestore limitation. These
names occurred before retirement. Invoice posting, receipt rendering and print
action tests passed in that full run. These issues remain enabled and unresolved.

Original navigation IDs and business-table snapshots were preserved by the
retirement procedure. Accounting snapshots were empty, so a complete customer
backup remains necessary for populated financial-data migration acceptance.

## Migration path and deployment requirements

The tested staged path remains documented in the root README and
`pos_consolidation.md`: upgrade the intermediate bridge release first, adopt
navigation IDs, upgrade the empty bridge, then explicitly invoke the guarded
pre-upgrade retirement with official upgrade-util before the main-only graph
loads. Preserve all six legacy aliases with original targets and repeat upgrades.
Do not uninstall the old addon through Apps and do not deploy the final tree onto
an unretired two-addon database without that staged procedure.

The retained retirement script is restricted to named disposable databases. It
does not execute automatically. No Odoo.sh/prod metadata cleanup is authorized.
Staging requires a complete restored DB/filestore, a separately reviewed Odoo.sh
pre-upgrade mechanism and approval, all identity/data checks, actual cashier UI,
financial/report regression checks and review of outstanding baseline failures.
Pre-existing manifest-description RST warnings and the test read_group deprecation
remain; zero-warning acceptance is not claimed. This product is locally
consolidated, not production-ready.
