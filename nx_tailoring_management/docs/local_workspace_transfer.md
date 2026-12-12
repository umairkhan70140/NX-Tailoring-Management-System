# Verified transfer to the intended local project

## Paths and Git state

- Destination: `/home/sangar/odoo19-docker/custom_addons/nx_tailor_managment_system`.
- Read-only transfer source:
  `/home/sangar/odoo19-docker/dashboard-review/nx-warning-cleanup-dev`.
- Destination originally clean on `main`, HEAD
  `40fb2a8949e99a177cce43ddb15fa975030b5b52`.
- Source on `dev`, HEAD `1dd2abeb7cb391ed6293dda7e441357ce22864e6`, with
  reviewed uncommitted consolidation changes.
- Original destination HEAD is an ancestor of source HEAD. There were no newer
  destination commits, local changes or target-only files to overwrite.
- Created local branch `integration/single-addon-local-20261102` from destination
  HEAD before copying. Main remains at its original hash. No Git reset, merge,
  commit, push or source-checkout edit was performed.

The destination was backed up, including `.git`, before branch creation:
`dashboard-review/transfer-single-addon-20261102/destination-before.tar.gz`.
SHA256: `707e8538a4c11ec07caa729252e5eca39f81b72ac8de392d81158dc056856097`.
The backup is outside this repository.

Transferred 26 updates and 36 new files; all source files compared byte-for-byte
after copying. Existing Git metadata, remotes and `.gitignore` were preserved.
This includes the reviewed development changes since the older main checkout,
not merely the POS file moves. No new business-method edits were introduced.
Only this transfer report and README links were then added to identify the actual
destination; earlier consolidation reports describe the prior worktree/history.

## Current project tree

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
    ├── migrations/
    ├── models/
    ├── pos_integration/
    ├── report/
    ├── security/
    ├── static/
    ├── tests/
    ├── views/
    └── wizard/
```

Only `nx_tailoring_management/__manifest__.py` identifies a custom addon within
this repository. POS controllers, model extension, templates, SCSS, security,
native action targets, tests and retirement scripts are all present. The sibling
POS implementation's five functional files compare identically with their
destinations in main. Native Point of Sale remains a dependency. The scoped
1000-suggestion garment widget and active-only domains are unchanged from source.

## Executed validation against the destination

- 43 Python files and 29 XML documents parsed; manifest files and assets exist.
- All backend JavaScript files passed `node --check`.
- Five accessibility tests passed.
- Three JavaScript test files passed using
  `node --experimental-vm-modules --test nx_tailoring_management/tests/js/*.test.mjs`.
  An initial invocation without the required VM flag failed; no code change was
  needed to correct the invocation.
- Restored a new isolated local copy named
  `nx_retirement_disposable_transfer_20261102` and took a pre-change database
  backup. No live local or Odoo.sh database was modified.
- Ran the guarded pre-upgrade retirement against that copy, mounting **only this
  destination's main addon**. All 87 focused Odoo tests passed, including all
  navigation and consolidation tests. Official upgrade-util revision remained
  `05fba727e9fd89dbff593df359ee6d3dde45f7b0`.
- Repeated the main-only upgrade without the retirement script/utility.
- Required original navigation records and six protected legacy XML-ID aliases
  are checked after retirement, together with business-data snapshots.

Full-suite baseline remains the previously recorded 157 passes, 7 failures and
2 errors; it was not rerun for this byte-identical source transfer. The duplicate/
fabric fixtures, measurement assertions and missing diagnostic attachment remain
open. Actual POS cashier-screen/browser acceptance is not established by these
focused server tests. Main-only fresh-install evidence is from the prior identical
source, not a new fresh installation here.

`git diff --check` against the older destination HEAD reports four inherited
trailing spaces in `static/src/xml/style_editor.xml` (lines 98, 101, 104, 107).
They already exist in the verified source; they were preserved rather than
silently changing transferred code. No syntax or functional test failed because
of them.

## Sibling retirement is prepared, not executed

The sibling `/home/sangar/odoo19-docker/custom_addons/nx_tailoring_pos_integration`
is outside this NX repository and is retained. Its live local database migration
has not been authorized or executed. Passing a disposable migration does not
authorize deleting that sibling from an existing live installation.

Prospective source files affected by its eventual approved removal:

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

A sibling archive and exact file hashes were saved outside the repo at
`dashboard-review/transfer-single-addon-20261102/` (retirement inventory and
`sibling-before-future-retirement.tar.gz`). Removal would also cover generated
caches under that directory, not business records. No sibling files are deleted
or queued for automatic deletion.

Before using this source with an existing two-addon live database, separately
approve and validate a complete database/filestore migration using the documented
staged bridge/adoption/pre-upgrade procedure. The retirement script deliberately
rejects arbitrary live database names. It must not be automatically repointed to
live local or Odoo.sh databases. Staging/production acceptance remains pending.
