# Disposable POS retirement results — 2026-11-02

Historical checkpoint: folder removal was subsequently authorized despite the
unrelated baseline failures. See `single_addon_final.md` for the final tree and
post-removal focused results. The stop recorded below describes the earlier run.

## Scope and isolation

Executed only on newly created local Docker PostgreSQL database
`nx_retirement_disposable_20261102`, restored from the earlier local diagnostic
migration copy. No production or Odoo.sh connection was used. This is a
database-only diagnostic restore, not a complete customer database/filestore.

Before changes, a custom-format pg_dump backup was created and preserved at
`dashboard-review/pos-retirement-evidence/nx-retirement-before.dump` outside Git.
SHA256: `a266a05edb07901df502d2a6de6fb74140105aebe873d5724cca52bfe6675266`.

## Executed procedure

Official upgrade-util revision:
`05fba727e9fd89dbff593df359ee6d3dde45f7b0`.
The explicit `docs/scripts/retire_pos_bridge.py` entry point ran through Odoo 19's
`--pre-upgrade-scripts`, with utility `src` on `--upgrade-path`. It is not imported
by the addon and requires an environment opt-in matching the disposable DB name.
It validates installed states, known XML IDs, identical targets, existing records,
constraints, relations, dependers and asset overrides before calling merge_module.

Retirement removed registry record 390, obsolete dependency 832 and the obsolete
registry XML ID. Six protected compatibility aliases were restored. The original
server action 467, menu 291, view 1219, model 577 and fields 7446/7447 retained
their IDs. Main registry record 389 remains installed. Exactly one navigation
view remains active; no legacy module dependencies remain.

Only the main addon was mounted on the custom addons path for every executed
retirement/upgrade command; the legacy source was unavailable to Odoo. A second
upgrade with the pre-upgrade script exercised its already-retired no-op path.
A third, full-suite upgrade ran without the pre-upgrade script or utility path.

Eight business-table fingerprints matched before retirement, immediately after,
and after all tests. Accounting tables were initially empty: this does not prove
preservation of populated financial records. Invoice creation/posting and receipt
rendering/print-action tests nevertheless executed successfully in transactions.

## Results and stop condition

| Check | Result |
| --- | --- |
| Retirement identity and metadata checks | PASS |
| Main-only initial and repeated upgrades | PASS |
| Focused regression suite after retirement | 87 passed, zero failures/errors |
| Complete suite after retirement | 166 tests: 7 failures, 2 errors |
| Invoice numbering/posting, receipt rendering and print actions | Passed in the full run |
| Business-data comparisons | Unchanged |
| Business-model and garment-widget Git diff | Unchanged |
| Git diff --check | PASS |
| Fresh installation | Previously installed main-only; not repeated after this stop |
| Actual cashier-screen browser interaction | Not executed in this attempt |

The complete suite failed with the previously observed duplicate/fabric and
measurement assertions, plus a missing-filestore environment error:

- `test_garment_configuration.py:128`: archived duplicate cleanup raises UserError
  because Fabric Requirements differ (`garment_type.py:229`).
- Same file, lines 34, 50, 60 and 86: four duplicate-cleanup fixture assertions.
- `test_measurement_selection.py:100` and `:387`: expected Ghera / Hem, got
  Daman / Hem.
- Same file, negative-inch validation test at line 39: ValidationError not raised.
- `test_gents_correction_backup_and_later_edits_are_preserved`: attachment file
  `f9/f94620ab56ee259c09ff14146d00224868807b34` absent from the diagnostic
  filestore; JSON backup cannot be read. No attachment was deleted by retirement.

These failure names were already observed before retirement. No test was hidden,
skipped or deleted. The previous fresh full run had 7 failures and 10 errors;
fixture/environment differences mean those counts are not a controlled before/
after performance or regression comparison.

Following the user's condition that all regression checks must pass before
folder removal, work stopped here. The compatibility bridge was NOT removed.
No commits, pushes, merges or deployment operations were performed.

## Actual current structure (directories summarized)

```text
nx_tailor_managment_system/
├── .gitignore
├── nx_tailoring_management/
│   ├── controllers/
│   ├── data/
│   ├── docs/scripts/retire_pos_bridge.py
│   ├── migrations/19.0.1.6.0/
│   ├── models/
│   ├── pos_integration/
│   ├── report/
│   ├── security/
│   ├── static/
│   ├── tests/
│   ├── views/
│   ├── wizard/
│   ├── README.md
│   ├── MEASUREMENT_SYSTEM.md
│   ├── __init__.py
│   └── __manifest__.py
└── nx_tailoring_pos_integration/
    ├── README.md
    ├── __init__.py
    └── __manifest__.py
```

Empty legacy directories/caches may remain locally. The requested root README
and final one-addon structure have not been finalized because cleanup stopped.
Previous POS file moves remain intact; this attempt added the guarded retirement
entry point and these documentation updates, without changing business methods.

Evidence logs and snapshots are preserved under
`dashboard-review/pos-retirement-evidence/`. Staging is not ready: resolve or
explicitly review the existing regression failures, restore a complete filestore,
test a complete customer backup and actual cashier UI, and separately authorize
any Odoo.sh pre-upgrade execution. The database-name safety guard intentionally
rejects deployment to production or arbitrary staging database names.
