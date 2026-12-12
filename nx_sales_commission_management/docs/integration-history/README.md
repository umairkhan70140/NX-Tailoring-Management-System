# NX Tailoring Commission

Odoo 19 Community · Version **19.0.1.0.0** · LGPL-3.
Author: NerithonX Technologies. Developer / Maintainer: Sangar.

This separate bridge connects existing garments and workshop staff with the
central commission system. It produces **authorized labor cost estimates** and,
after valid cutting/stitching completion, **confirmed worker earnings**. It does
not produce payroll, settlements, worker payments or accounting entries.

## Dependencies and installation

Install `nx_sales_commission_management` and `nx_tailoring_management`, then this
addon. Neither dependency is modified or depends on this bridge. Their source
versions remain 19.0.1.0.0 and 19.0.2.0.42 respectively. No external packages,
JavaScript components, seed wages or historical migrations are added.

Place all three addon directories on the Odoo addons path. Update the Apps list
and install **NX Tailoring Commission**. Restart after Python changes; upgrade
this addon after view/schema changes. Test a restored staging copy before a real
installation. Keep matching database and filestore backups.

From the Docker Compose root, using a disposable database only:

```sh
docker compose exec -T odoo odoo -c /etc/odoo/odoo.conf \
  -d nx_tailoring_commission_new_test -i nx_tailoring_commission --without-demo \
  --test-enable --test-tags /nx_tailoring_commission \
  --http-port=8079 --http-interface=127.0.0.1 --stop-after-init
```

Use `-u nx_tailoring_commission` for an existing isolated installation. Use a free
HTTP port while another server is running. See `VERIFICATION.md` for actual test
runs, UI screenshots, source inventory and limitations.

## Configuration and daily use

1. Give authorized staff **Sales & Commission / Tailoring Cost Manager**. This
   grants central Manager and ordinary Tailoring User access, not Tailoring
   Manager deletion/reset rights or Accounting access. Central Owners inherit
   this integration role; Settings Administrators already inherit central Owner.
2. An Owner creates a company commission policy. Activate **PKR** through normal
   currency configuration if necessary. If company currency is different,
   explicitly allow PKR in that company's commission currency policy. This addon
   never activates currencies or changes accounting currency automatically.
3. Create central worker profiles with Cutter and/or Tailor roles. Under
   **Sales & Commission → Tailoring Worker Mappings**, explicitly select the
   existing cutter and/or tailor for each worker/company. Names and phone numbers
   never merge identities. A dual-role person has one central worker and one
   mapping containing both legacy records. Different people use different maps.
4. In **Rate Rules**, select **Tailoring Garment**, Cutting or Stitching, Fixed
   amount, PKR and Per unit. Approve through the central approval policy. A worker
   selection makes a worker-specific rate; otherwise it is a company/garment
   default. Product/category scope is separate and cannot be combined with a
   garment scope. Rates are never taken from customer `price_unit`.
5. Open a saved Pending/Stitching tailoring order. Its new **Production Costs &
   Worker Assignments** tab contains current cost summaries and retained
   assignment history. Click **Prepare Assignments**. It creates at most one
   cutting draft and one stitching draft per garment/current cycle. Existing
   explicit legacy mappings are suggested; unmatched/ambiguous workers stay
   unresolved. It creates no fabric records and no zero-rate defaults.
6. Open an assignment from the order. Select a company-specific mapping, then
   **Load Approved Rate** or choose Custom job rate with a justification.
   **Authorize Estimate** freezes the worker, whole-line quantity, PKR rate,
   source version and approval snapshot. Custom rates require Owner approval or
   explicit company-policy delegation to Managers. Selecting Custom, entering a
   reason and approving an explicit zero are distinct from a missing default.
7. If legacy workshop fields disagree, review the existing workflow. The optional
   **Apply Worker to Workshop** action is explicit and limited to Pending orders
   with no cutting history/confirmation and pending fabric rows. It assigns the
   mapped cutter/tailor without completing cutting. It never changes confirmations
   or rewrites history. Multiple distinct cutters on one garment require review;
   splitting wages among them is outside this phase.
8. For a changed agreement, enter a cancellation reason, cancel the estimate and
   prepare its replacement. Authorized/cancelled snapshots cannot be edited or
   deleted. Cancelled authorized costs remain visible in history but do not count
   toward current totals. This is not a worker payment reversal.

## Data and calculation contract

- `nx.tailoring.worker.link`: company, central worker, existing cutter/tailor,
  active flag, notes and standard audit/chatter. Uniqueness per company protects
  worker, cutter and tailor mappings, including archived maps. Referenced mapping
  identities cannot be replaced. Existing legacy staff remain untouched.
- `nx.tailoring.work.assignment`: order/line links, captured reference and original
  line ID, garment identity/name, company/currency, operation, mapping/worker,
  quantity, work cycle, default/custom mode, custom reason/rate, source rule,
  frozen rate/snapshot, estimated cost, state and authorization/cancellation audit.
- `nx.commission.rate.rule.garment_type_id`: garment scope extends core overlap,
  versioning and immutable approval checks. Ordinary core/POS lookups ignore
  garment rates; tailoring lookup requires an exact garment. The resolver accepts
  `garment_type_id=` as an additional optional keyword.
- `tailoring.order.nx_work_cycle`: technical reset cycle, initially 1. A successful
  existing authorized reset advances it after every original reset safeguard.
  Ordinary RPC writes cannot change it. The existing cutting reset still requires
  fresh confirmation before stitching. Old estimates and all cutting history
  remain intact. No custom reset or production status bypass is introduced.
- Order/line `nx_*` computed fields provide confidential current summaries. They
  are nonstored, read-only in the new view and restricted by backend field groups.

Unit rates retain the central rule’s four-decimal precision. Only extended costs
are rounded to PKR precision, so a small approved rate never silently becomes a
zero unit rate before quantity multiplication. For a whole garment-line quantity `q`:

```text
Cutting cost   = PKR.round(q × authorized cutting unit rate)
Stitching cost = PKR.round(q × authorized stitching unit rate)
Labor cost     = Cutting cost + Stitching cost
Estimated Shop Margin = garment selling subtotal − authorized labor cost
```

There is no verified fabric/direct-cost allocation amount in the current source.
The displayed margin is therefore explicitly **before unallocated materials and
overheads**, not final net profit. A future verified cost allocation can extend
this estimate. Unknown costs are not invented or represented as actual zero.

A summary is complete only when both current-cycle operations are authorized,
quantities/garment/workshop assignments still agree, and the order is not
cancelled. Missing/pending/stale values are visibly unavailable, not valid zero
costs. An explicit approved zero remains valid. PKR labor totals are never
subtracted from another selling currency: margin is unavailable until a separately
approved conversion design exists. Historical order currencies are not changed.

Quantity means the **whole garment-line quantity**, not fabric count, fabric
length or partial worker allocation. Multiple fabric rows never multiply cutting
cost. There is one live assignment per line/operation/cycle, protected by a unique
partial index. Customer quantity changes remain permitted: old authorized
snapshots become review-required and must be replaced; they are never rewritten.
Central rate revisions affect new authorizations, not existing job snapshots.

## Security, audit and integration boundaries

Only Cost Managers/Owners can see assignments, mappings or labor/margin fields.
Ordinary Tailoring Users, Salespeople and workshop self-service users receive no
confidential-cost access from this bridge. Global company rules constrain both
new models. Rate approval uses the existing central authority; custom job rate
approval enforces that authority on the backend, including direct RPC calls.
Browser-supplied context cannot manufacture snapshot/authorization metadata.

Parent/line/assignment locks and the core company-policy serialization counter
protect estimates against concurrent operations/rate approval. Identity-row locks
protect first assignment versus mapping edits. Concurrent Prepare uses a no-op
technical parent update so Odoo's normal transaction retry sees existing rows.
Estimate configuration uses normal access rules. Completion capture uses narrowly
scoped elevated access to the already-authorized source line/company/cycle, so
production staff need not receive confidential wage permissions. The originating
user is retained and is not automatically subscribed to financial chatter. SQL
locks and uniqueness guards never write accounting records.

Existing order deletion remains authorized by the original Tailoring workflow.
The bridge retains estimate snapshots with company ownership and captured job
identity; order/line foreign keys become null rather than deleting cost history.
Shared workers/rules/legacy records are retained. Moving an order to another
company, or a garment to another order, is blocked once it has estimate history;
ordinary quantity edits and existing production operations remain available.

The existing customer selling prices, subtotals, invoices, advance/additional
payments, paid totals and remaining balances are not written by costing actions.
Measurement modes/languages, fractions, fabric records, cutting history, delivery,
printing, security and the existing 18 Tailoring migrations are unchanged.

## Earnings and limitations (Step 5)

Authorization is **not proof of completion**. The protected cutting-history create
path and the successful transition to Done invoke the ledger adapter, after all
original workflow validation. Cutting waits until all applicable fabric rows have
valid confirmation history matching the authorized cutter. Stitching validates
Done, cutting evidence and the frozen tailor agreement. Full garment-line quantity
is earned once per operation/cycle; partial completions are not inferred.

Database uniqueness protects both source line/operation/cycle and assignment/
operation/cycle. Fabric count and repeated confirmation do not multiply earnings.
Retries use Odoo transaction retry and company serialization. Rate changes after
authorization never rewrite snapshots. Missing/stale agreements create **Earning
Reviews**, not zero earnings or silently selected rates.

Installation/upgrade establishes a one-time historical cutting boundary. No old
completion is backfilled. Authorization records its own evidence boundary;
pre-authorization cutting is flagged for review. Install this addon and authorize
jobs before completing their work. Closed historical jobs require an approved
manual/backfill policy, which is not implemented by this phase.

Cancel/reset preserves all ledger records and flags relevant entries for review.
A successful original audited reset advances the work cycle; newly authorized
work can earn in the new cycle. Revoke/reconfirm in the same cycle cannot earn a
second full amount. Authorized financial corrections use the central append-only
adjustment workflow. Acknowledging a review posts no money. No settlements,
worker payments, POS commissions or accounting entries are implemented.

Custom rates are approved snapshots for one job, not reusable central defaults.
Only fixed per-unit PKR garment rates are supported here. Mixed-currency margin,
multiple payees per operation, retroactive closed-order costing, legacy aliases
beyond one cutter/one tailor per company-worker mapping, final profit and payroll
accounting require separate policy/design approval.

Closed Done/Delivered/Cancelled orders accept no new estimates or estimate edits.
Their historical estimates remain readable. Reset follows the original controlled
workflow and permissions; the bridge does not broaden eligibility for reset.
No module version or dependency migration was rewritten. Do not downgrade an
installed addon or uninstall a real costing system to upgrade it.


See [Step 5 implementation and verification](STEP5_EARNINGS_REPORT.md) for exact
models, files, test results, concurrency checks and screenshots. `VERIFICATION.md`
is retained as the historical Step 4 report, not the current feature inventory.
