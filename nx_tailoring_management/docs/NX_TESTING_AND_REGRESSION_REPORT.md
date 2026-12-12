# Testing And Regression Report

Candidate `19.0.2.0.42`, Odoo 19 Community. Documentation-only audit on 2026-11-15; approved uncommitted source repairs preserved. No production access, commit or push.

## Evidence policy

Source inventory and documentation are not executed tests. The complete current pass results will be entered below when the isolated runs finish. Earlier execution is distinguished from checks rerun in this documentation pass. Never interpret intentional negative-test AccessError/unique-index log messages as suite failure without the test summary.

| Check | Status/evidence |
|---|---|
| New fresh install | **Passed: 430 tests, 0 failures/errors**, `nx_tailor_audit_docs_fresh_20261115`, container log `/tmp/nx-docs-fresh.log` |
| New restored v34 upgrade/migrations | **Passed: 430 tests, 0 failures/errors**, `nx_tailor_audit_docs_upgrade_20261115` with matching filestore; `/tmp/nx-docs-upgrade.log` |
| JavaScript rerun | 20 test files passed, 0 failed/skipped; `/tmp/nx-docs-js.log` |
| Previous final fresh/upgrade | Each 430 tests, 0 failures/errors, recorded in release report. This is earlier evidence, not a newly executed browser run. |
| Previous browser execution | Five Gents × Classic/Modern × Urdu/English; stable fractions, reset/cutting, payment, phone and archived deletion checks recorded in release report |
| Previous PDF execution | 28 actual generated PDFs, Noto font embedding and visual sample inspected; not physical printer certification |
| Physical thermal printer | Not tested / requires environment verification |
| Historical real payments | Not covered by restored source (0 records); synthetic/accounting/browser tests cover created receipts |
| Enterprise/Odoo.sh | Not tested on target; Community Odoo19 only |

## Coverage and requirements

Full module suites include measurement/category validation, fractions, guides, history/repeat, style mapping, fabric/cutting, workshop, payments/reconciliation, invoice uniqueness, reset/deletion/retention, multi-company role isolation, POS assets/navigation and report rendering. Python test declaration count differs from executed test count: AST includes declarations independent of test tags/imports; subtests and framework counts also differ. Use Odoo's actual result summary.

All 68 original failures/subtests are individually classified in RELEASE_FAILURE_MATRIX.md. Tests were corrected earlier for approved defaults/policies and missing accounting/cutting fixtures; none are changed in this documentation pass. Skipped/not-executed/environment-dependent scenarios are not counted as passed.

## Repeatable commands (isolated only)

```sh
# Inside the configured audit container; use a NEW empty DB for -i.
/usr/bin/odoo -c /etc/odoo/odoo.conf -d nx_tailor_audit_docs_fresh_20261115 -i nx_tailoring_management --test-enable --test-tags /nx_tailoring_management --stop-after-init --http-port=8087 --gevent-port=8088 --max-cron-threads=0 --logfile=/tmp/nx-docs-fresh.log
# Restore the original previous-version dump + exact filestore first for -u.
/usr/bin/odoo -c /etc/odoo/odoo.conf -d nx_tailor_audit_docs_upgrade_20261115 -u nx_tailoring_management --test-enable --test-tags /nx_tailoring_management --stop-after-init --http-port=8089 --gevent-port=8090 --max-cron-threads=0 --logfile=/tmp/nx-docs-upgrade.log
# Repository root:
python3 -m compileall -q nx_tailoring_management
NODE_OPTIONS=--experimental-vm-modules node --test nx_tailoring_management/tests/js/*.test.mjs
git diff --check
```

Existing backup restore and test databases are disposable; no production migration or currency rewrite is authorized. Archive logs outside ephemeral /tmp. Revalidate assets, XML IDs, schema/indexes and original financial/measurement/attachment hashes; use the detailed staging checklist. UI/PDF evidence should record source SHA/content hash, runtime, fixture IDs, language/mode, screenshots and operator/time.

Current documentation-pass syntax/link checks: {'Python': 95, 'XML': 58, 'JS': 23} parsed successfully; all new README/document relative links resolve; git whitespace validation passed.

## Current visual rerun limitation

The current-pass isolated browser/PDF server launch was attempted and retried once. Automatic permission approval review timed out on both attempts; it did not report an unsafe action. Therefore a **new browser/PDF run was not completed in this pass**. The earlier five-garment browser checks and 28 PDF previews remain explicitly prior evidence. The temporary current browser script is `/tmp/nx-docs-browser.py`; it is not marked passed. No production server was used as a substitute. Resolve the test-server launch approval/environment before declaring current target visual acceptance complete.
