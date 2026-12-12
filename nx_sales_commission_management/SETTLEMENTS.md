# Monthly settlements and internal worker payouts — Step 7

This extends the existing central application. There is no new application, worker
identity, earning ledger, customer payment system or accounting integration.
Versions remain unchanged.

## Approved financial rules

- Each worker/company/currency/month has one active settlement. Cancelled historical
  settlements and snapshots remain visible; an unpaid cancelled period may be rebuilt.
- Older unpaid settlements remain separate. Their outstanding total is informational,
  excluded from this month's payable. The Older Unpaid Settlements action lists oldest
  months first. Choose a specific settlement for every payment; there is no silent
  carry-forward, cross-period allocation or cross-currency conversion.
- Only posted immutable central earnings are allocated. Completed work is broken down
  into POS, cutting and stitching. Posted approved adjustments/reversals are a separate
  signed subtotal. Draft adjustment requests and estimated costs are excluded.
- Total payable = POS work + cutting work + stitching work + signed approved corrections.
  Sum `earning.amount` once; never add `net_amount` and its corrections together.
- Amounts use source currency and final currency rounding. Monetary pivot aggregation
  is disabled; the pivot counts settlements, and the central dashboard separates currencies.
- Review reserves each earning using a database-unique active allocation and saves its
  original values. Reviewed/approved snapshots cannot be edited. Late unallocated entries
  go to the earliest open eligible draft period; an older open draft must first be reviewed
  or cancelled. No approved settlement or historical earning is rewritten.
- Negative settlement totals create an Owner review and cannot be approved or paid.
  Owner acknowledgement does not invent recovery, debt netting or an accounting entry.
- Internal payout confirmation records the fact that a cashier/owner made a payment.
  It does not execute a cash/bank transaction, register `account.payment`, create a bill,
  journal entry or reconciliation. An accounting design requires separate approval.

## Models

| Model | Principal data |
|---|---|
| `nx.commission.settlement` | Worker/company/currency, canonical month/end date, reference, state, frozen allocation revision, POS/cutting/stitching/correction totals, paid/remaining, informational older outstanding, reviewer/approver/time, notes and reason |
| `nx.commission.settlement.line` | Original earning, company/worker/currency, revision, active allocation, original signed amount/operation/kind/date, late flag and immutable JSON source snapshot |
| `nx.commission.worker.payment` | Selected settlement and derived identity/currency, reference, date, amount, method, external reference, stable request UUID, draft/confirmed/cancelled state, creator and confirmer/time, notes and correction-review reason |
| `nx.commission.payment.method` | Company-specific active Cash/Bank transfer/Other labels; no journals or bank credentials |
| `nx.commission.settlement.review` | Negative-balance, cancellation or confirmed-payout review, source settlement/payment, reason, Owner resolution, actor and time |

Reused: `nx.commission.worker`, `nx.commission.earning`, approved adjustment entries,
company policy/currency allow-list, original rate snapshots, central menus and dashboard.
No original earning fields or records are changed when allocating or paying.

## Workflow and configuration

1. Owner: Company Policies → explicitly choose **Separate monthly settlements — internal
   payouts only**. Installation leaves existing policies undecided.
2. Owner: Configuration → Worker Payout Methods. Create company-specific labels such as
   Cash or Bank Transfer; archive used methods rather than deleting them.
3. Manager: Monthly Settlements → select worker, company, currency and month. Review
   Earnings allocates eligible posted entries and freezes their source values.
4. Owner or delegated **Settlement Approver** approves a reviewed non-negative period.
   Zero-net periods become Paid without manufacturing a payment.
5. Owner or delegated **Worker Payment Confirmer**: Payment History → select one
   approved unpaid settlement, amount, method,
   date and reference. The native form retains the request UUID across retries.
6. Owner or delegated **Worker Payment Confirmer** confirms the actual payout.
   Draft → Reviewed → Approved → Partially Paid → Paid is the normal settlement sequence.
   Paid totals change only after confirmation. Reconfirming the same record is idempotent.
7. Print Worker Monthly Statement on an approved settlement and Payment Receipt on a
   confirmed payout. They use the document company/logo and one black NerithonX credit.

Workers cannot authorize their own settlements or payouts, even if they otherwise
have Owner/delegated permissions. A different authorized person must approve.
Rate-approval delegation does not confer settlement or payment authority.

## Exceptions and audit

- Draft settlements can be cancelled with a reason. Reviewed/approved unpaid
  cancellations require Owner review; cancellation releases allocation without deleting
  the old snapshots. New payments cannot target cancelled settlements.
- Any confirmed payout prevents automatic settlement cancellation. A correction request
  preserves the original payment and creates a unique Owner review. Owner resolution
  records an audit decision; it does not pretend that cash was returned or change paid totals.
- Confirmed amounts, dates, method, identity and confirmation evidence are immutable.
  Only the audited correction-request reason can be added afterward.
- Payments must be finite, positive and within the selected period's remaining balance.
  The normalized request UUID is unique per company. API clients must reuse it for retries.
  Confirmation rejects an existing confirmed reference for the same company and payment
  method. A payment without an external reference relies on the request UUID for retries.
- Company-policy serialization, settlement/payment row locks and database uniqueness guard
  concurrent confirmations, duplicate requests, duplicate periods and allocation races.
  Odoo's normal transaction retry handles serialization conflicts; validators are not bypassed.
- All five models have company isolation. Workers can read their own settlements,
  allocations and payout history only. Managers can prepare settlement drafts and reviews.
  Settlement approval and payment registration each require separate delegation or
  Owner authority. Only Owners resolve negative/payout/cancellation reviews.

## Worker and dashboard UI

The existing worker profile shows confirmed payouts, earned less paid, approved
settlement outstanding and last payment date, plus My Settlements, Previous Unpaid
Settlements and Payment History navigation. Outstanding Balances lists approved and
partially paid periods. Existing POS/cutting/stitching earnings remain separate.
Mixed currencies do not produce a fabricated consolidated total.

The existing central dashboard adds real ledger totals, confirmed internal payouts,
approved outstanding and pending/partial/paid counts, separated by currency. Monthly
Settlements supports month/year, worker, role, company, currency and payment-status
filters and grouping. No demonstration financial values are installed.

## Isolated installation and upgrade

Dependencies include Tailoring Management and Point of Sale. See the [consolidation upgrade](README.md#upgrading-from-separately-installed-commission-bridges) for existing installations.
The embedded Tailoring and POS integrations load with the central addon.
The central addon includes a bridge consolidation migration. Tailoring versions and historical migrations remain unchanged. Back up a real database and matching filestore before
any separately approved staging rollout. Never downgrade an installed version.

From the Docker Compose root, substitute only a new/disposable test database:

```sh
# Fresh all-module backend regression
 docker compose exec -T odoo odoo -c /etc/odoo/odoo.conf \
 -d nx_commission_step7_new_test -i nx_sales_commission_management \
 --without-demo --test-enable \
 --test-tags /nx_tailoring_management,/nx_sales_commission_management \
 --http-port=8091 --http-interface=127.0.0.1 --max-cron-threads=0 --stop-after-init

# Upgrade, after those modules are installed in that isolated DB
 docker compose exec -T odoo odoo -c /etc/odoo/odoo.conf \
 -d nx_commission_step7_new_test \
 -u nx_sales_commission_management \
 --test-enable \
 --test-tags /nx_tailoring_management,/nx_sales_commission_management \
 --http-port=8091 --http-interface=127.0.0.1 --max-cron-threads=0 --stop-after-init

# Focused settlement backend tests
 docker compose exec -T odoo odoo -c /etc/odoo/odoo.conf \
 -d nx_commission_step7_new_test -u nx_sales_commission_management \
 --test-enable --test-tags /nx_sales_commission_management:TestMonthlySettlements \
 --http-port=8091 --http-interface=127.0.0.1 --max-cron-threads=0 --stop-after-init

# Standalone real concurrent transactions; no upgrade/test process on this same DB
 docker compose exec -T odoo odoo shell -c /etc/odoo/odoo.conf \
 -d nx_commission_step7_test_NEW --no-http <<'PY'
from odoo.addons.nx_sales_commission_management.tests.check_settlement_concurrency import check
check(env)
PY
```

Concurrency checks retain uniquely labelled fixtures and intentionally provoke serialization,
unique-constraint and overpayment rejections. Those expected log errors are not suppressed.
No automated browser runs or new screenshots are required in this phase. Comprehensive
browser/mobile/functional and physical printing acceptance is deferred until Steps 7 and 8.

## Limits

No payroll, payroll taxes, worker advance-loan system, automatic bank execution,
accounting reconciliation, automatic payout reversal or debt collection is included.
Those require approved policies and accounting design. Payout corrections remain Owner
reviews; original paid history is never rewritten. Backend verification does not replace
final browser, bank-process and printer acceptance or authorize deployment.
