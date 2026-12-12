# Production readiness audit — 2026-11-14

> Historical baseline report: the red-suite results below are retained as audit evidence. The completed repair and current recommendation are in [Release Blocker Investigation](RELEASE_BLOCKER_INVESTIGATION.md), with all original failures mapped in [Release Failure Matrix](RELEASE_FAILURE_MATRIX.md).

## 1. Executive Summary
**NOT READY.** Confirmed financial/security defects were repaired with explicit approval, but the full regression suite remains red and deployment-specific acceptance is incomplete. Nothing was committed or pushed. Production databases were not modified.

Baseline: clean `dev`, `a7c376d`, version `19.0.2.0.41`, exactly matching the reviewed commit. Candidate: uncommitted `19.0.2.0.42`. No separately uploaded archive was available for an independent comparison.

## 2. Actual Module Structure
Repository: `/home/sangar/odoo19-docker/custom_addons/nx_tailor_managment_system`.
Scope: `nx_tailoring_management` only. Inventory initially contained 253 files, including 29 model files, three controller files, seven wizard files, ten report files, 16 view files, 15 data XML files, 16 migration scripts, and documentation/assets/tests. Static parsing covered all Python/XML/JavaScript files; manual investigation concentrated on financial, security, lifecycle, measurement/history, migration and report paths. This is not a claim that every possible runtime path or every SCSS rule has been manually exercised.
Environment: official Odoo 19 Community image, build `19.0-20261015`, PostgreSQL 15, wkhtmltopdf present. Enterprise/Odoo.sh target validation remains outstanding.

## 3. Verified Functional Features
Real Odoo tests exercised currency defaults/conversion, company-correct invoices, existing payment registration/reconciliation, deletion reversals/rollback, cutting prerequisites, immutable cutting history, and measurement persistence. JavaScript checks cover existing interactive components. See actual results below; a passing focused suite does not supersede failed full-suite runs.

## 4. Critical Bugs
| ID | Finding and evidence | Status |
|---|---|---|
| C01 | Settings used sudo to attempt company-currency changes and relabel existing order/customer currencies, swallowing exceptions. Post-init also rewrote existing currency fields. | Repaired: company-scoped new-order defaults; stored historical currencies retained; no company-currency writes; no financial blanket exception handling. |
| C02 | Saved order currency/company could be changed without converting existing monetary values. | Repaired: backend rejects reassignment; new records get a company-specific default. |

No production currency migration was run. Existing inconsistent currencies cannot be reconstructed automatically; audit historical records against their invoices before deployment.

## 5. High-Priority Issues
| ID | Confirmed defect or risk | Status |
|---|---|---|
| H01 | Customer summaries treated company-currency signed totals and reconciliation amounts as invoice currency, producing double conversion. | Repaired, tested with PKR/USD. |
| H02 | Invoice creation could use the current company instead of the order company. | Repaired: explicit company and company-aware creation; relational company validation. |
| H03 | Latest-order customer searches used raw SQL without order record rules. A restricted user matched a hidden company's latest state. | Reproduced and repaired using Odoo's rule-filtered SQL query. |
| H04 | Profile-read synchronization searched all companies with sudo and could create hidden-company revisions. | Approved repair restricts discovery to normal record rules and checks source read access. |
| H05 | Python-only invoice uniqueness could race. | Approved partial unique PostgreSQL index plus read-only duplicate preflight. No historical invoices automatically repaired. |
| H06 | Unknown-company orphan audit logs were exposed by the permissive legacy rule. | Approved strict stored-company rule; unknown logs retained but hidden from normal users. |
| H07 | Cutting audit records were editable by staff and deletable by managers. | Approved append-only guards and ACL repair; creation only through existing confirmation/reopen actions; no historical entries rewritten. |
| H08 | Full regression suite is not green. | OPEN deployment blocker. Some assertions/fixtures are obsolete; others require investigation. Never bypass cutting or weaken security to satisfy them. |

## 6. Medium and Low-Priority Issues
- **Medium, confirmed:** undeclared BeautifulSoup import. Replaced with Odoo's existing lxml dependency; receipt extraction regression added.
- **Medium, confirmed:** explicit history loading ignored already-prefilled optional values. Backend and OWL now enable compatible rows on explicit application while preserving entered values and flushing local drafts.
- **Medium, confirmed:** legacy global currency may be inactive. Legacy fallback now warns and uses company currency for defaults; explicit per-company settings remain strict. Existing currencies are never rewritten. Settings/history screens can still open.
- **Medium, open:** hardcoded PKR price captions are misleading for a foreign-currency order. Existing predefined prices/layout were preserved; currency-aware presentation needs follow-up.
- **Medium, open:** duplicate garment assessment treats a stored related fabric/garment reference as additional configuration and blocks safe archival review.
- **Medium, open:** migration 36 creates a fixed backup parameter; arbitrary manual reruns are not idempotent. Normal versioned execution is once; retry only from a restored snapshot.
- **Low:** remaining broad exception suppression exists in optional guide/default-tailor/fabric-assignment paths. Financial blanket suppression was removed; remaining cases need narrowed exceptions/logging.
- **Low:** view accessibility warnings and outdated documentation/test expectations remain.
- **Informational:** bundled Noto Nastaliq Urdu is SIL OFL licensed. A commercially licensed Jameel asset is not bundled. Font licenses are present.

## 7. Security Findings
Existing Staff/Manager/System Administrator groups were preserved. Accounting roles remain separate. Tests explicitly cover forbidden direct history edits/deletes/creation, company-scoped customer searches, invoice ownership, deletion permissions and audit access. Internal capability objects cannot be forged through JSON context booleans.
Privileged accounting discovery and immutable snapshot insertion still use narrow sudo paths. They are not blanket cleanup permission. Remaining sudo sites need continuing review; this report is not an absolute guarantee of absence of all privilege-escalation paths.
The administrator-only delivery-validation context override remains an existing privileged exception; non-admin bypass attempts are tested. Business owners should explicitly approve its operational use and audit requirements before deployment.

## 8. Accounting Findings
Original posted invoices/payments are retained during deletion; standard credit notes reverse sales and reconcile only the unpaid receivable. Paid money remains customer credit, not an automatic cash refund. Financial invariants roll deletion back if retained amounts change.
Currency repair preserves historical stored values, uses company currency for signed accounting totals, and converts new repeat-order pricing into the configured target currency while retaining the original company. No guessed exchange rates or production data corrections were applied. Actual deployment must provide valid rates, accounts, tax settings and company-specific receipt journals.
The duplicate preflight stops on existing duplicate active invoice ownership; it does not cancel, delete or merge documents. Index installation requires a maintenance window.

## 9. Database and Migration Findings
Isolated backups/restores were rehearsed from versions 34 and 30. The version-34 database dump and matching filestore were restored; all 550 original external attachments were present and checksum-valid. Version 30 genuinely contained the obsolete `requirement_id` column: upgrade retained its backup attachment and removed the obsolete column.
Version 42 adds a duplicate-invoice preflight and stricter audit-rule migration. It performs no historical invoice updates or orphan-company assignment. Migrations earlier than the available version-30 snapshot were source-reviewed, not individually replayed from every historical release.
Before/after version-34 upgrade fingerprints matched for 20 orders' financial fields, 11 accounting documents and 26 ledger lines. The source snapshot contained zero payments: an empty payment fingerprint does not prove preservation of a production population of historical payments. One expected migration-backup attachment increased the attachment count to 551; zero missing/corrupt files were detected.
Test backup hashes:
- Database v34 SHA256: `46755366be8ab3e425923c8b09df30541443436fd4a76550663aa2b356d42828`
- Matching filestore SHA256: `ae32bc307b35055120ec98e9b276f602110b3e9c6d66763c745573c5034ebaef`
These are test backups, not a verified production backup.

## 10. Automated Test Results
Baseline `a7c376d`:
- Fresh install: 403 counted tests, 22 failures, 53 errors.
- Restored v34 upgrade: 403 counted tests, 25 failures, 45 errors.
Latest full candidate runs:
- Fresh-install database, full candidate retest: 427 counted tests, 21 failures, 45 errors.
- Restored-upgrade database, full candidate retest: 427 counted tests, 23 failures, 45 errors.
A subsequent correction changed an incompatible tuple-based test assertion to expect PostgreSQL's actual uniqueness exception. Full-suite results above are retained rather than replaced with an unsupported green claim. Latest targeted results are appended below.
- All 20 JavaScript test files passed, including the new explicit history-load draft-preservation checks.
- Python compilation, XML parsing, JavaScript syntax, manifest-path existence, duplicate same-class definitions, duplicate module XML IDs, ACL flag validation and git whitespace checks passed.
- Registry initialization/upgrade succeeded; test failures still prevent release acceptance.
Typical failures: old direct-unlink expectations, context-based cutting bypass fixtures, absent sales journals in fresh test fixtures, obsolete 1,200 default-price assertions, historical configuration assumptions and a related-field duplicate-garment guard. These must be resolved individually; not every failure is classified as stale.
Commands used: actual `/usr/bin/odoo -c /etc/odoo/odoo.conf` with `-i` or `-u`, `--test-enable --test-tags /nx_tailoring_management --stop-after-init`, unique isolated DB names and ports; `NODE_OPTIONS=--experimental-vm-modules node --test nx_tailoring_management/tests/js/*.test.mjs`.

## 11. Manual Functional Testing Checklist
Actual browser and PDF results are appended as they complete. Physical thermal printing was not available and is NOT passed. Full offline synchronization is absent: form/order/payment/customer writes use server ORM/RPC; local input buffering and POS behavior do not provide durable offline ERP writes. Browser offline acceptance and recovery, real printer/cutter behavior, target Enterprise assets and production-like data acceptance remain gates.

## 12. Files Modified
See the exact final Git status appendix below. Changes are confined to this module: approved currency, company-query/profile, history/audit and invoice safeguards, lxml receipt extraction, regressions and this report. No commits or pushes.

## 13. Outstanding Issues
Resolve all full-suite failures/errors; complete target-company configuration and exchange-rate review; test the actual production-version restore with historical payments; validate all language/layout/report combinations and the physical printer; review legacy orphan logs without guessing ownership; review privileged delivery overrides and residual silent exceptions. No actual production database/version or approved production backup path was confirmed during the audit.

## 14. Deployment Prerequisites
1. Approve reviewed candidate code and remaining business decisions.
2. Obtain a green, meaningful full regression run on fresh and restored target data.
3. Validate on the actual Enterprise/Odoo.sh environment with declared POS dependency.
4. Configure the accounting chart, journals, manual incoming method, receipt account, exchange rates, cashier accounting roles and company-specific tailoring currency.
5. Check duplicate-invoice preflight, tenant rules, history retention and all real print devices.
6. Preserve original code SHA, database dump and matching filestore outside containers before maintenance.

## 15. Backup and Rollback Procedure
- Identify the production target explicitly; stop user writes and cron for a consistent maintenance snapshot.
- Use `pg_dump -Fc` and archive the exact database's filestore from the configured Odoo data directory. Store both encrypted/off-container with SHA256 checksums and a version/configuration manifest.
- Restore both under a disposable database name, validate attachment checksums, record financial fingerprints, and run the upgrade there first.
- Deploy only the approved source under a maintenance window; run one module upgrade, restart workers, rebuild assets, then perform role/company/payment/print smoke checks.
- On failure, stop writes/workers and restore BOTH the pre-upgrade database and matching filestore with the original code revision. Do not point old code at an upgraded schema. Preserve failed-environment evidence for diagnosis. Reconcile any transactions accepted after the snapshot before restoring service.
No production backup, restore or migration was performed here. The tested isolated backups do not replace this prerequisite.

## 16. Final Deployment Recommendation
**NOT READY.** Approved repairs materially improve integrity, but red full suites, missing actual-target restoration/acceptance and unavailable physical printer verification prohibit a production-ready recommendation.

### Git status at report preparation
```
 M nx_tailoring_management/__init__.py
 M nx_tailoring_management/__manifest__.py
 M nx_tailoring_management/controllers/main.py
 M nx_tailoring_management/models/account_move.py
 M nx_tailoring_management/models/customer_history.py
 M nx_tailoring_management/models/customer_measurements.py
 M nx_tailoring_management/models/fabric_management.py
 M nx_tailoring_management/models/measurement_value.py
 M nx_tailoring_management/models/res_config_settings.py
 M nx_tailoring_management/models/tailoring_order.py
 M nx_tailoring_management/security/ir.model.access.csv
 M nx_tailoring_management/security/tailoring_security_rules.xml
 M nx_tailoring_management/static/src/js/style_editor.js
 M nx_tailoring_management/tests/__init__.py
 M nx_tailoring_management/tests/js/measurement_input.test.mjs
 M nx_tailoring_management/tests/test_measurement_selection.py
 M nx_tailoring_management/tests/test_security_remediations.py
 M nx_tailoring_management/views/res_config_settings_views.xml
?? nx_tailoring_management/migrations/19.0.2.0.42/
?? nx_tailoring_management/tests/test_currency_integrity.py
```

### Final focused and manual evidence
- Final focused Odoo run: **129 counted tests, 0 failures, 0 errors** (`/tmp/nx-audit-release-focused.log`). Includes currency, tenant searches/profile synchronization, index/preflight, immutable history, classic interfaces, selection/history, stitching, delivery/payments and deletion.
- Latest JS run: **20 test files passed**, including explicit history application across both modes/languages and local draft preservation.
- Actual browser: all five Gents garments passed Classic/Modern half-fraction entry, idle stacked display, focus/caret stability and unchanged saved values. This run did not independently execute every Urdu/English history-button sequence, phone scenario, POS session or offline recovery scenario; these remain manual acceptance items beyond automated coverage.
- **28 actual wkhtmltopdf PDFs generated**: Tailor Copy for five Gents garments × two modes × two languages, plus Customer/Counter copies for Shirt × both modes/languages. Every rendered HTML document contained an embedded logo. Output: `/tmp/nx-audit-pdfs/`.
- Urdu Shirt Classic Tailor PDF: one page, 226 × 992 pt (approximately 80 × 350 mm); `pdffonts` confirmed embedded Noto Nastaliq Urdu. First-page raster inspected: readable Urdu and fractions, side-by-side measurement/design sections, no observed clipping in that sample. Significant blank roll space remains below content due to fixed PDF page height: **Medium print-layout follow-up**, not repaired without a separate layout decision.
- Shirt Classic PDF also lists additional configured measurement rows beyond the narrow seven-row frontend reference: **Medium presentation discrepancy requiring business review**. Values were not removed or remapped to hide it.
- Physical printer, automatic cutter behavior, every PDF's detailed visual acceptance, actual deployment-target logo and Enterprise/Odoo.sh remain unverified.

### Verification limits
Full-suite figures above remain release blockers even though all 129 focused tests pass. The final full runs preceded the one-line test-framework assertion correction; no claim is made that the entire suite is now green. Remaining legacy fixtures must be updated with real accounting setup and mandatory cutting steps, while genuine functional failures must be separately repaired. Source snapshot version 42 remains local and uncommitted. Production currency/settings, invoices, payment records and migrations were not touched.
