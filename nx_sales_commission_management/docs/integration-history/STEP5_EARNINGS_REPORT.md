# Step 5 — Automatic Worker Earnings and Commission Ledger

NX Tailoring Management · Odoo 19 Community · Local verification 2026-11-16.

**Recommendation: YES for isolated staging review of the earnings-only scope.**
No production deployment, commit or push was performed. This is not payroll,
a settlement system, a customer balance or an accounting subledger.

## Scope and source preservation

Dependencies remain acyclic: core (`base`, `mail`, `account`, `product`) ← bridge
(`nx_tailoring_management`, core). No POS dependency or POS earning generation.
Both commission addons retain `19.0.1.0.0`; Tailoring retains `19.0.2.0.42`.
All 18 Tailoring migration scripts and every tracked Tailoring file are unchanged.
The two addon directories were already untracked at task start; Git therefore
shows the complete Step 3/4/5 addon trees as untracked, rather than a Step-5-only
diff. No existing source was reset, staged or discarded.

## Models and fields

| Model | Implemented data |
|---|---|
| `nx.commission.earning` | Reference; worker; company/currency; source module, order reference/ID key, garment-line key/name, assignment key; operation; quantity; approved unit rate (4 decimals); rounded earned amount; cycle; earning date/event timestamp; posted state; work/adjustment/reversal kind; original entry; correction entries; adjustment request; reason; private JSON audit snapshot; creation user/date; net including corrections |
| `nx.commission.earning.adjustment` | Original work entry; related worker/company/currency; signed adjustment or full remaining reversal; amount; mandatory reason; draft/approved/rejected state; approver/time; resulting posted entry; chatter audit |
| `nx.tailoring.earning.review` | Company, captured source reference/line key, operation/cycle, reason, resolution note, open/resolved/acknowledged status, reviewer/time and chatter |
| `nx.commission.worker` extension | Earnings relation; currency/mixed-currency warning; total, cutting, stitching and current-month earnings; completed stitched units; completed cutting units |
| `nx.tailoring.work.assignment` extension | Authorization history boundary and flag for cutting already completing before authorization |
| Ledger bridge extension | Live assignment reference restricted to Cost Managers; source order/line identities remain immutable captured keys |

Order/line relations are intentionally captured keys rather than cascading foreign
keys: approved whole-order deletion must not rewrite or delete posted earnings.
The retained assignment provides integration navigation and its original source
snapshot. Shared workers remain protected by restrictive deletion policy.

## Completion and calculation contract

1. Authorize a current-cycle assignment through existing approved default/custom
   rate workflow. Freeze worker, legacy mapping, quantity, rate/version and cycle.
2. Cutting capture runs **after** the original protected cutting-history creation.
   All applicable fabric rows must pass original readiness checks and have
   matching protected confirmation history. Earn the garment-line quantity once,
   not once per fabric/history row. Forged flags/history do not establish proof.
3. Stitching capture runs **after** the original valid transition to Done,
   including backend writes. It checks current authorization, cutting evidence
   and frozen tailor agreement. Repeating Done does not backfill old work.
4. Amount = `currency.round(whole eligible quantity × frozen 4-decimal unit rate)`.
   Example: cutting `2 × 100.1234 = 200.25 PKR`; stitching `2 × 300 = 600 PKR`.
   The same worker has two entries, totaling `800.25`, and two stitched units.
5. Missing, inconsistent or stale agreements produce review records, never
   guessed/zero wages. Explicit approved zero rates are valid. No reliable partial
   production quantity exists, so fractional/partial completion is not inferred.

Database partial unique indexes protect economic source line/operation/cycle and
assignment/operation/cycle. Adjustment request IDs are unique; only one full
reversal per original earning is permitted. Existing company-policy technical
serialization and original production locks work with Odoo transaction retries.
No cached/estimated customer amounts determine earnings.

## Reset, cancellation, rework and historical boundaries

- Cancel/reset retains all posted entries and opens reviews. No automatic money
  reversal and no deletion/rewrite of history.
- Original authorized reset and fresh-cutting requirements remain in force.
  A new authorized work cycle can earn separately; revoke/reconfirm within the
  same cycle cannot generate a second full earning.
- Replacing an agreement after an earning exists cannot generate another full
  earning for the same economic job. Use an approved signed correction.
- Installation/upgrade records the highest existing cutting-history ID once.
  This boundary is not reset on subsequent upgrades. No historic completion is
  automatically backfilled. Authorization also snapshots its history boundary.
- Pre-authorization cutting, historical cases and unsupported allocations are
  flagged for review. Acknowledgment requires a reason and posts no money.
  This phase intentionally has no arbitrary retrospective earning/backfill button.
- Signed corrections append new entries. A full reversal appends the negative
  remaining net. Corrections cannot reduce a source net below zero. After a full
  reversal, subsequent corrections require signed requests. Approval is explicit.

## Security and audit

Global company rules restrict ledger, requests and reviews. Workers read only
entries tied to their mapped user and permitted companies. Managers can review
and request corrections; Owner or explicit **Earning Adjustment Approver** approves.
Ordinary Tailoring Staff cannot read wages. Cost Managers alone navigate assignment
links. Audit JSON and adjustment request links are Manager-only.

Public create/write/unlink/copy of posted entries is blocked, including for Owners.
Private in-process capability tokens cannot be forged using RPC context booleans.
Production hooks preserve original ACL/token checks before narrowly scoped elevated
recording on the authorized line/company/cycle. The production user remains the
creation actor; financial entries/reviews do not automatically subscribe that user
to confidential chatter. Chatter does not replace immutable financial snapshots.

Worker totals include approved signed corrections. Completed garments mean stitched
units per line/cycle, not cutting plus stitching. Corrections do not erase physical
history. Dates use event/approval dates; a later correction appears in its posting
month. Mixed currencies are not added; the UI warns and offers currency grouping.
No foreign-exchange conversion or payable/paid calculation is introduced.

## Step 5 file inventory

Paths below are relative to their respective addon directories. Existing Step 3/4
files remain; these lists identify files introduced or changed during Step 5.

### nx_sales_commission_management

New:
- `models/earning.py`
- `models/worker_earnings.py`
- `security/earning_security.xml`
- `views/earning_views.xml`
- `views/worker_earning_views.xml`
- `static/src/scss/earnings.scss`
- `tests/test_earnings.py`

Modified:
- `__manifest__.py` — register models' security/views/assets; version unchanged.
- `models/__init__.py` — imports.
- `models/policy.py` — informational earning-policy labels only; existing technical
  value retained, settlement policy remains undecided.
- `security/ir.model.access.csv` — ledger/request permissions.
- `tests/__init__.py` — register tests.
- `tests/test_foundation.py` — replace obsolete assertion that earning model must
  not exist; settlement absence still asserted. No weaker business expectations.
- `README.md` — current functionality and limits.

### nx_tailoring_commission

New:
- `models/earning_capture.py`
- `data/earning_activation.xml`
- `views/earning_views.xml`
- `tests/test_earnings.py`
- `tests/check_earning_concurrency.py`
- `STEP5_EARNINGS_REPORT.md`

Modified:
- `__manifest__.py` — activation/view registration; version unchanged.
- `models/__init__.py` — imports.
- `security/ir.model.access.csv` — review access.
- `tests/__init__.py` — tests.
- `tests/test_integration.py` — obsolete no-earning-model assertion updated;
  settlement absence still asserted.
- `README.md` — completion, historical boundaries, security and limits.

No JavaScript, existing Tailoring files, selling-price calculation, customer
payment handler, report template, accounting method or migration changed.

## Executed verification

| Check | Actual result |
|---|---|
| Fresh isolated install of all three addons | 495 tests, 0 failures/errors |
| Existing isolated database upgrade | 495 tests, 0 failures/errors |
| Latest focused tests after no-auto-follower safeguard | 19 tests, 0 failures/errors |
| Existing JavaScript suite | 20 files passed, 0 failed/skipped |
| Real separate-transaction concurrency | Two simultaneous confirmations and two Done transitions; one cut and one stitch earning; one serialization retry in each pair |
| Chrome owner profile / ledger form | Two operations, totals and unit-rate rounding verified |
| Chrome adjustment approval | -25 appended once, total changed 800.25 → 775.25 |
| Chrome worker self-service | Own signed earnings visible; no adjustment approval menu |
| Chrome 390px profile | No page horizontal overflow |
| Browser console | No SEVERE entries |
| Python AST / XML / manifest / assets / ACL shape | Passed; 13 core Python, 14 bridge Python, 8 XML per addon |
| Whitespace and tracked diff | Passed; existing Tailoring tracked files clean |

New focused coverage includes separate/same workers, multiple lines/quantities,
multiple fabrics, duplicate RPC events, reset/reconfirm, cancellation, old-history
boundaries, frozen-rate revisions/replacement, .004 precision, mixed currencies,
forged events, field/record access, append-only corrections, and authorized order
deletion retaining earnings. Whole-order source deletion leaves immutable source
keys and the retained assignment, rather than removing financial audit records.

One early targeted attempt overlapped a full suite on the same isolated database
and hit a setup deadlock. It was an execution error, not counted as passing. The
full suites and subsequent focused run were completed without competing writers
on their database. One later mistyped class-filter attempt selected zero tests;
it was not counted. The corrected exact-class run executed all 19 focused tests.

Full logs each contain two **expected** unique-invoice violations raised inside
existing constraint/security tests; final Odoo summaries are zero failures/errors.
Both contain 19 warning lines: local nonexistent optional addons path, deliberately
inactive-currency/ambiguous-history fixtures, existing deprecated read_group test
calls and translation-without-language diagnostics. These were not suppressed or
repaired outside scope. Final focused log has only three environment-config
warnings and no ERROR lines. Concurrency logs retain expected serialization errors
followed by successful retry assertions.

## Accounting and production evidence

`test_posted_customer_accounting_fingerprints_unchanged` creates an actual
posted customer invoice and registered partial payment, then captures earnings.
It compares order financial fields; invoice amount/residual/state/currency/payment
status; journal debit/credit/amount_currency/account and reconciliation links;
payment state/amount/currency/move; and total move/payment counts. All are equal.
Other tests compare protected cutting-history snapshots before/after capture and
retain original earnings across reset, cancellation and whole-order deletion.

The real browser fixture used the original Start Stitching validation, with no
skip context. After Done and approved correction: customer order total 4,400,
remaining 4,400, earned 775.25, exactly three earning rows, **zero account moves
and zero payments** in that isolated UI database. No worker payment was created.
Source production history is generated by original actions, never rewritten by
this adapter.

## Evidence location

Outside the module package, under
`/home/sangar/odoo19-docker/artifacts/nx_step5_earnings_20261116/`:

- `fresh_install.log`, `upgrade.log`, `final_focused.log`, `concurrency.log`
- `ui_fixture.log`, `final_ui_check.log`, `browser_results.json`, `browser_console.json`
- `worker_earnings_desktop.png`, `worker_earnings_mobile.png`
- `cutting_earning.png`, `approved_adjustment.png`, `worker_self_service.png`, `worker_earning_list.png`

Historical Step 3/4 `VERIFICATION.md` reports remain intact and are superseded by
this report for the Step 5 scope. Screenshots use labeled isolated test data.

## Repeatable isolated verification

Run from the Docker Compose root, replacing DB names with disposable test names.
Never execute these commands against the production database. Do not run competing
upgrade/test commands against one database simultaneously.

```sh
docker compose exec -T odoo odoo -c /etc/odoo/odoo.conf \
  -d nx_step5_fresh_test -i nx_tailoring_commission --without-demo \
  --test-enable \
  --test-tags /nx_tailoring_management,/nx_sales_commission_management,/nx_tailoring_commission \
  --http-port=8079 --http-interface=127.0.0.1 --max-cron-threads=0 --stop-after-init

# Existing isolated installed copy; fresh installation is not an upgrade substitute.
docker compose exec -T odoo odoo -c /etc/odoo/odoo.conf \
  -d nx_step5_upgrade_test \
  -u nx_sales_commission_management,nx_tailoring_commission --test-enable \
  --test-tags /nx_tailoring_management,/nx_sales_commission_management,/nx_tailoring_commission \
  --http-port=8079 --http-interface=127.0.0.1 --max-cron-threads=0 --stop-after-init

docker compose exec -T odoo odoo shell -c /etc/odoo/odoo.conf \
  -d nx_commission_coexist_test_20261116 --no-http \
  < custom_addons/nx_tailor_managment_system/nx_tailoring_commission/tests/check_earning_concurrency.py

NODE_OPTIONS=--experimental-vm-modules node --test \
  custom_addons/nx_tailor_managment_system/nx_tailoring_management/tests/js/*.test.mjs
```

## Staging checklist and remaining limits

1. Review both entire untracked addon trees, including preserved Step 3/4 changes.
2. Back up matching staging DB/filestore; upgrade core and bridge together and
   restart Odoo. Verify new security groups and the historical activation boundary.
3. Explicitly map workers, configure company policies and approve future assignments
   before completion. Test real role combinations and multiple companies.
4. Review historical/in-flight jobs instead of expecting automatic backfill.
5. Verify reset/cancel/rework expectations with the owner; reviews never silently
   reverse earnings or reset physical production history.
6. Keep company/worker wage access least-privilege. Grant Earning Adjustment
   Approver only to explicitly trusted Managers; no Staff financial access.
7. Validate representative retained paid invoices/measurements/attachments on a
   restored staging copy. Current upgrade coverage is the isolated development
   database, not a newly supplied client production snapshot.

Not implemented: partial allocation, multiple payees per one operation/cycle,
retrospective discretionary earnings, POS commissions, settlements, worker
payments, payroll accounting, vendor bills or exchange conversions. No special
monthly printable report is added; date/operation/currency grouping and month
totals are available. No printing template changed and no new PDF was required
for this ledger phase. External hosting, load-scale performance and a restored
client database still require staging acceptance. No production-ready claim.
