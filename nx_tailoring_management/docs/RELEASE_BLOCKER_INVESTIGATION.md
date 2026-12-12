# Release-blocker investigation — 2026-11-14–15

## Result and scope
**READY FOR STAGING; NOT YET APPROVED FOR PRODUCTION.** The final true fresh installation, restored v34 upgrade and existing isolated database rerun each pass 430 tests with zero failures/errors. All original failures are classified and resolved. Production deployment still requires the target-data, environment and printer acceptance gates below.

Repository: `/home/sangar/odoo19-docker/custom_addons/nx_tailor_managment_system`; branch `dev`; HEAD remains `a7c376d`; candidate `19.0.2.0.42`. Existing approved audit repairs were preserved. All edits are inside this module. No commit, push, production upgrade, production currency change, or historical production-data repair was performed.

## Every original failure
See [the complete failure matrix](RELEASE_FAILURE_MATRIX.md): 68 distinct original tests/subtests, with exact names, environments, categories and root causes. All 66 fresh failures/errors recur in upgrade; two extra upgrade-only failures involved an additional custom fabric brand and company-dependent product accounting properties. Original logs remain `/tmp/nx-audit-verified-fresh.log` and `/tmp/nx-audit-verified-upgrade.log`; extracted full tracebacks remain `/tmp/nx-release-original-failures.json`.

No original failure was attributed to an unexplained environment problem. Configuration-dependent failures were reproduced and their fixtures corrected explicitly. Source bugs were repaired separately from obsolete test assumptions.

## Confirmed repairs
1. **False cutting prerequisite:** a blank generated duplicate slot was counted alongside the completed real fabric/cutting row representing it. Cutting readiness now uses the existing applicable-row filter. No records are deleted; every real garment still requires completed/confirmed cutting.
2. **False duplicate-garment configuration blocker:** a stored related garment field was mistaken for independent configuration. Derived related references are excluded from duplicate assessment; actual independent references, differing prices and per-company accounting properties still block unsafe consolidation.
3. **Archived deletion selection:** the confirmation wizard's Many2many hid archived orders through the default active filter, leaving an empty selection. The relation now includes archived orders. Company rules, accounting permissions, explicit confirmation, atomic deletion and audit retention remain active.
4. **Approved audited reset:** mandatory cutting made the old blanket cutting-history reset prohibition incompatible with normal progression. Administrators/Managers can reset eligible Stitching/Cancelled orders with a reason. A transaction/savepoint and parent locks protect the transition. Existing cutting entries are unchanged; the reset audit stores actor/time/reason and the prior cutting snapshot. Live confirmations are revoked through the existing action with an unforgeable private capability, appending reopening entries. Fresh cutting confirmation is required before Stitching. Customer measurements, garment/fabric records and assignments remain attached. Staff and forged context flags cannot reset or bypass cutting. Already-Pending requests, stale/repeated dialogs, protected accounting/stock and Done/Delivered resets remain blocked.

Earlier explicitly approved currency, company-isolation, invoice-index, immutable-history, explicit measurement-history loading and lxml dependency repairs remain present and covered by the suites.

## Test corrections without weakening production rules
- Workflow fixtures now create actual garment lines where needed, assign a cutter and invoke Confirm Cutting. No new stitching bypass was added.
- Deletion tests invoke the required confirmation wizard and assert audit/attachment/accounting retention under the approved all-stage deletion policy. Staff denial, financial access denial, unsafe-journal blockers, rollback and batch atomicity remain tested. Existing newer deletion-stage tests were retained.
- New-line price assertions use the approved 2200 default; custom amounts and subtotal checks remain.
- Explicit fixtures fill required Classic fields before native-form saving. Optional and required validation were retained.
- Catalog tests require every starter entry and aliases while preserving additional configured brands.
- Equivalent-product fixtures explicitly reproduce company-dependent account properties rather than silently changing production accounts.
- Odoo's assertion helper now expects the actual PostgreSQL uniqueness exception within a savepoint.
- A true clean installation exposed ten additional early order-test errors: no sales journal existed. The class now provisions its own income/receivable accounts and journal instead of skipping automatic invoicing. A subsequent run exposed the hardcoded `INV/` prefix assertion; the test now checks its explicit journal and journal-code sequence. Invoice numbering source was unchanged.
- Intermediate reruns were retained: pass1 had 7 failures/6 errors; clean v1 had ten missing-journal errors; clean v2 had one journal-prefix failure. These do not replace the final verification results.

## Executed verification
| Check | Actual result / evidence |
|---|---|
| Full existing isolated database rerun | 430 tests; 0 failures, 0 errors. `/tmp/nx-blocker-pass2.log` |
| Complete restored v34 upgrade | 430 tests; 0 failures, 0 errors. `/tmp/nx-release-upgrade.log` |
| Final order fixtures on restored upgrade | 10 tests; 0 failures, 0 errors. `/tmp/nx-release-upgrade-order-final.log` |
| Complete fresh installation | 430 tests; 0 failures, 0 errors. `/tmp/nx-release-fresh-v3.log` |
| All JavaScript files | 20 passed, 0 failed/skipped. `/tmp/nx-release-js.log` |
| Static checks | Python compilation; 95 Python / 58 XML / 23 JS files parsed; 56 ACL rows checked; no missing manifest paths, duplicate same-class fields/methods, duplicate XML IDs, XML/JS syntax or ACL flag errors; git diff whitespace check passes. `/tmp/nx-release-static.log` |
| Multi-company/role regression | Full suites include currency, invoice, audit-log, profile-source and Staff/Manager/Admin permission checks; no separate all-role manual browser claim. |
| Actual cutting/reset browser | All five Gents garments: pending/in-progress blocked, confirmed cutting permits Stitching without material details, UI reset preserves old history, new confirmation required; no severe console entries. `/tmp/nx-release-reset-browser.log` |
| Actual measurements browser | Five garments × Classic/Modern × Urdu/English; typing/caret stable, stacked halves after blur, language/mode independence and unchanged saved measurements. `/tmp/nx-release-measurement-browser.log` |
| Actual payment browser | 2200 default/all presets/empty custom price; zero ignored; failed overpayment retains input and paid balance; 1000 + 500 + 1500 recorded once on blur/Enter; paid 3000/balance 0; initial advance retained; refresh no duplicates; desktop/mobile rendered. `/tmp/nx-release-payment-browser.log` |
| Actual phone browser | Continuous typing, fifth-digit dash, 11-digit cap, clipboard paste, middle editing and save/reopen; no country selector. `/tmp/nx-release-phone-browser.log` |
| Actual archived deletion browser | Passed: archived selection retained, Cancel preserves the order, confirmation deletes the order and retains its attachment audit. `/tmp/nx-release-archived-delete-browser.log` |
| Actual PDFs | 28 generated, all five Gents tailor reports × both modes/languages, plus Shirt customer/counter copies × both modes/languages. [Sample PDF](/tmp/nx-release-pdfs/garment_shirt-classic-ur-tailor.pdf), [PDF preview](/tmp/nx-release-tailor-preview.png), [measurement browser screenshot](/tmp/nx-release-measurement-browser.png), [reset cutting warning](/tmp/nx-release-reset-requires-cutting.png); local `/tmp/nx-release-pdfs/`; generation `/tmp/nx-release-pdf.log` in Odoo container. Embedded Noto Nastaliq Urdu verified with pdffonts; Shirt Classic Urdu preview visually inspected. |

Expected deliberate uniqueness violations are logged by PostgreSQL inside passing negative tests; these are not unexplained test errors. Registry/install/upgrade run in actual Odoo Community 19.0-20261015, PostgreSQL 15; this does not certify an untested Enterprise/Odoo.sh target.

## Historical preservation and database safety
A genuine v34 audit dump and its matching filestore were restored under `nx_tailor_audit_release_upgrade_20261114`. Before/after SHA256 fingerprints match for 20 orders (currency/company/prices/advance), 11 accounting moves (currency/company/state/totals/residuals) and 26 ledger lines (accounts/partners/debits/credits/foreign amounts). The restored source contains **zero historical payments**: payment preservation is tested with isolated created/reconciled fixtures, not asserted for absent legacy payment data.

All 550 original stored attachments remain present with valid checksums. After upgrade there are 551: the expected obsolete-fabric-selector backup. No original files are missing/corrupt. The approved invoice uniqueness preflight never repairs/deletes historical invoices; duplicates block upgrade for review. No production backup or migration was executed.

## Remaining deployment gates and risks
- The actual production database/version and target backup destination were not identified. Restore and test the real target with representative historical payments, company settings and data volumes before production approval.
- Test actual Enterprise/Odoo.sh dependencies and target assets; the local test runtime is Community 19.
- Configure accounting chart, correct company journals, incoming methods/receipt accounts, exchange rates, company-specific new-order currency and cashier accounting roles. Old inconsistent currencies require manual review, never silent relabeling.
- Inspect real print-device output. Modern Coat/Waistcoat/Shalwar Kameez fixtures produce two pages, with signatures/footer on the second; Classic previews use fixed-height roll paper with unused lower space. These are known print-acceptance items, not a claim that every copy fits one page. No print layout was changed in this repair.
- Noto Nastaliq Urdu remains the previously authorized licensed fallback; licensed Jameel is not bundled.
- Review legacy orphan company logs without assigning guessed owners, residual nonfinancial exception handlers, privileged delivery overrides and currency-specific PKR captions noted in the initial audit.
- Full durable offline ERP order/customer/payment writes are not implemented. No offline synchronization was added.
- Physical thermal printing, production backup restoration and all-role manual browser acceptance are not marked passed.

## Exact verification commands
From `/home/sangar/odoo19-docker`, using only the named disposable databases:

```sh
docker compose exec -T odoo /usr/bin/odoo -c /etc/odoo/odoo.conf -d nx_tailor_audit_release_fresh_v3_20261114 -i nx_tailoring_management --test-enable --test-tags /nx_tailoring_management --stop-after-init --http-port=8085 --gevent-port=8086 --max-cron-threads=0 --logfile=/tmp/nx-release-fresh-v3.log

docker compose exec -T odoo /usr/bin/odoo -c /etc/odoo/odoo.conf -d nx_tailor_audit_release_upgrade_20261114 -u nx_tailoring_management --test-enable --test-tags /nx_tailoring_management --stop-after-init --http-port=8079 --gevent-port=8080 --max-cron-threads=0 --logfile=/tmp/nx-release-upgrade.log
```

Fresh installation requires an empty database; rerunning `-i` against an already installed database is not a new fresh-install proof. For another clean run create a NEW disposable database name. For another upgrade proof restore the matching database dump AND filestore under another NEW audit name first; do not reset an existing/production database.

From the repository root:

```sh
python3 -m compileall -q nx_tailoring_management
NODE_OPTIONS=--experimental-vm-modules node --test nx_tailoring_management/tests/js/*.test.mjs
python3 /tmp/nx-source-audit.py
git diff --check
python3 /tmp/nx-release-reset-browser.py
python3 /tmp/nx-release-measurement-browser.py
python3 /tmp/nx-release-payment-browser.py
python3 /tmp/nx-release-phone-browser.py
python3 /tmp/nx-release-archived-delete-browser.py
```

Browser scripts require the isolated audit server on 8075, its test login/fixtures and local Selenium/Chrome. They create disposable test records. PDF command (isolated saved fixtures):

```sh
docker compose exec -T odoo sh -c '/usr/bin/odoo shell -c /etc/odoo/odoo.conf -d nx_tailor_audit_legacy_upgrade_20261114 --no-http < /tmp/nx-audit-pdf.py'
```

## Exact modified/new files relative to reviewed HEAD
Includes earlier approved repairs, release fixes, tests and reports; all remain uncommitted.

- `nx_tailoring_management/__init__.py`
- `nx_tailoring_management/__manifest__.py`
- `nx_tailoring_management/controllers/main.py`
- `nx_tailoring_management/docs/PRODUCTION_READINESS_AUDIT.md`
- `nx_tailoring_management/docs/RELEASE_BLOCKER_INVESTIGATION.md`
- `nx_tailoring_management/docs/RELEASE_FAILURE_MATRIX.md`
- `nx_tailoring_management/migrations/19.0.2.0.42/post-migrate.py`
- `nx_tailoring_management/migrations/19.0.2.0.42/pre-migrate.py`
- `nx_tailoring_management/models/account_move.py`
- `nx_tailoring_management/models/customer_history.py`
- `nx_tailoring_management/models/customer_measurements.py`
- `nx_tailoring_management/models/fabric_management.py`
- `nx_tailoring_management/models/garment_type.py`
- `nx_tailoring_management/models/measurement_value.py`
- `nx_tailoring_management/models/res_config_settings.py`
- `nx_tailoring_management/models/tailoring_order.py`
- `nx_tailoring_management/security/ir.model.access.csv`
- `nx_tailoring_management/security/tailoring_security_rules.xml`
- `nx_tailoring_management/static/src/js/style_editor.js`
- `nx_tailoring_management/tests/__init__.py`
- `nx_tailoring_management/tests/js/measurement_input.test.mjs`
- `nx_tailoring_management/tests/test_currency_integrity.py`
- `nx_tailoring_management/tests/test_customer_history.py`
- `nx_tailoring_management/tests/test_fabric_catalog.py`
- `nx_tailoring_management/tests/test_fabric_management.py`
- `nx_tailoring_management/tests/test_garment_configuration.py`
- `nx_tailoring_management/tests/test_garment_order_lines.py`
- `nx_tailoring_management/tests/test_measurement_selection.py`
- `nx_tailoring_management/tests/test_order_archive_delete.py`
- `nx_tailoring_management/tests/test_order_kanban.py`
- `nx_tailoring_management/tests/test_reset_cutting_history.py`
- `nx_tailoring_management/tests/test_security_remediations.py`
- `nx_tailoring_management/tests/test_style_configuration.py`
- `nx_tailoring_management/tests/test_tailoring_order.py`
- `nx_tailoring_management/tests/workflow_fixture.py`
- `nx_tailoring_management/views/res_config_settings_views.xml`
- `nx_tailoring_management/wizard/order_reset_wizard.py`
- `nx_tailoring_management/wizard/order_reset_wizard_views.xml`
