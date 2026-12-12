# Step 4 verification — NX Tailoring Commission

Local Docker, Odoo 19 Community (`19.0-20261015`), 2026-11-16.
Branch: `dev`. Baseline HEAD: `16b4f2d90f912aec4746288c1ca9a853b4db5c54`.
New bridge version: `19.0.1.0.0`.

**Final result: YES for Step 4 staging review. Final combined suite: 476 passed;
final clean installation: 24 integration tests passed; JavaScript: 20 files passed.**

## Implementation and integration points

This phase adds two models and extends three existing models through inheritance.
It implements assignments and estimated costs only.

| Model | Fields / integration |
|---|---|
| `nx.tailoring.worker.link` | `company_id`, `worker_id`, `cutter_id`, `tailor_id`, `active`, `notes`; standard mail/audit metadata. Explicit company-specific identity mapping, no name/phone merging. |
| `nx.tailoring.work.assignment` | `reference`, `order_id`, `line_id`, `order_reference`, `original_line_id`, `garment_type_id`, `garment_name`, `company_id`, `currency_id`, `operation`, `worker_link_id`, related `worker_id`, `quantity`, `work_cycle`, `rate_mode`, `custom_unit_rate`, `custom_reason`, `rate_rule_id`, `unit_rate`, `rate_snapshot`, `estimated_total`, `custom_estimate_preview`, `state`, `authorized_by_id`, `authorized_at`, `cancel_reason`, `cancelled_by_id`, `cancelled_at`, `review_message`, `can_authorize`; standard mail/audit metadata. |
| `nx.commission.rate.rule` | Adds `garment_type_id`; extends `_scope_fields`, `_specificity`, `resolve_rate` and validation. Reuses core approval/versioning/overlap controls. |
| `tailoring.order` | Adds technical `nx_work_cycle`, confidential `nx_assignment_ids`, `nx_labor_currency_id`, `nx_total_labor_cost`, `nx_estimated_shop_margin`, `nx_cost_ready`, `nx_cost_message`; explicit Prepare action and a post-validation private reset hook. |
| `tailoring.order.line` | Adds confidential assignments, currency, cutter/tailor, cutting/stitching rates/costs, labor total, estimated margin, margin availability and estimate status. Guards reparenting when estimate history exists. |

Order and garment cost summaries are nonstored. Only the technical cycle is
stored on the existing order model. No customer monetary field is overwritten.
The old Tailoring and central addon source files are not edited.

### Calculation and authorization

- One live estimate per **line + operation + work cycle**, protected by a partial
  unique database index. Multiple fabrics do not multiply the cutting quantity.
- Quantity must equal the positive whole garment-line quantity. Partial payee
  allocations are rejected in this phase.
- Worker-specific approved garment rates precede company/garment defaults. Exact
  garment scope is required; generic core rules are not silently substituted.
- Fixed per-unit PKR only. Missing rates require review or explicit custom job
  approval. They are never implicit zero. Explicit zero requires custom mode,
  justification and the required approving authority.
- Default estimates use currently applicable approved rule/version data.
  Custom rates require Owner approval or explicit Manager delegation through the
  existing company policy. Authorization freezes worker/quantity/rate snapshots.
- Unit rates preserve four decimals, matching the core. Only extended cost
  (quantity × unit rate) is PKR-rounded; sub-paisa unit rates are not lost. Estimated Shop Margin =
  garment selling subtotal minus authorized labor, **before unallocated material
  costs and overheads**. There is no verified allocated material-cost amount in
  the current source. No final net profit is advertised.
- Incomplete, changed or cancelled estimates do not present a complete margin.
  A different selling currency makes margin unavailable; no conversion or
  historical-currency relabeling is guessed.

### Workshop and historical data

Legacy cutter/tailor suggestions come only from explicit same-company mappings.
The optional Apply Worker action is explicit, Pending-only and refuses any
cutting history, confirmation or non-pending cutting status. It never completes
cutting. Existing mixed-cutter assignments require review, not automatic splitting.

Quantity/garment/legacy-worker changes flag authorized estimates for review.
Cancellation preserves the original snapshot and authorized amount; replacement
uses a new record, never overwrites the old agreement. Referenced identity maps
cannot be reassigned or deleted. Archive is available for stopping new use.

A successful original audited reset advances the bridge's technical cycle after
all original checks. Cache dependencies are notified through `modified()`.
Old estimates and cutting history remain intact; new stitching still requires
fresh cutting confirmation. Cycle 1 is the integration's initial cycle, not a
claim about the number of physical cutting passes before installation. No
historical costing or production-cycle backfill runs.

Original order deletion keeps its existing accounting/reversal authorization.
Estimate records survive with null order/line links, captured job identity,
company ownership, worker/rate snapshots and approval metadata. Shared master
records are retained. Confidential cost records are not copied into the existing
widely visible order deletion audit.

## Security verification

The new **Tailoring Cost Manager** group implies central Manager and ordinary
Tailoring User. Central Owner inherits it. It does not grant Tailoring Manager,
Settings or Accounting rights to a Manager. Existing administrators retain their
original access through existing group inheritance.

Both new models have manager-only ACLs and global selected-company rules.
Confidential order/line fields use backend field groups, not CSS hiding.
Ordinary Tailoring Staff and workshop self-service users cannot read costs or
invoke assignment actions. Actual Staff browser verification confirmed the tab
is absent and a direct `read(['nx_total_labor_cost'])` RPC raises AccessError.
Other-company mappings are rejected; company-owned records are not shared.

Authorization/state/snapshot metadata cannot be supplied through ordinary create
or write calls, including forged boolean context flags. Authorized/cancelled
snapshots cannot be edited/deleted. The core approval policy governs custom job
approval. No new unrestricted `sudo()` discovery or public controller is added.
Narrow SQL handles technical locking, cycle metadata and dependency checks only.

## Executed testing

Only isolated databases were used:

- `nx_tailoring_commission_test_20261116`: install/upgrade and regression tests.
- `nx_tailoring_commission_fresh_final_20261116`: complete clean installation.
- `nx_commission_coexist_test_20261116`: separate, previously isolated Step 3
  database, used for actual UI examples and populated upgrade testing.

The final-version clean install also used `nx_tailoring_commission_release_test_20261116`.
No `odoo19`, production VPS or Odoo.sh database was modified.

| Check | Actual result |
|---|---|
| Initial fresh module registry/views/assets installation | Succeeded; four new test-code errors were subsequently corrected. |
| Corrected integration suite | 20 passed, 0 failures/errors. |
| First combined upgrade (all three addons) | 472 passed, 0 failures/errors. |
| Expanded integration suite with native-form and safe Apply Worker checks | 22 passed, 0 failures/errors. |
| Final clean installation, all three suites then present | 474 passed, 0 failures/errors (434 Tailoring + 18 core + 22 integration). |
| Populated upgrade with additional posted-invoice/payment invariant test | 23 passed, 0 failures/errors. |
| Combined upgrade with all 23 integration tests and reset-cache check | **475 passed, 0 failures/errors** (434 Tailoring + 18 core + 23 integration). |
| Final precision-safe clean installation | **24 integration tests passed, 0 failures/errors**. |
| Final precision-safe combined upgrade | **476 passed, 0 failures/errors** (434 Tailoring + 18 core + 24 integration). |
| Existing JavaScript suite | 20 files passed, 0 failed, 0 skipped. |
| Real committed concurrent Prepare check | Both requests succeeded after one serialization retry; exactly one cutting and one stitching draft. No worker/rate/earning invented. |
| Actual browser default/custom cost examples | Passed: correct totals and margins. |
| Actual assignment modal and draft worker mapping | Passed; existing order UI remains intact and drafts are editable. |
| Repeat Prepare action | Passed; no duplicate assignment rows. |
| 390 px mobile order | Passed; document width equals viewport width, with table scrolling contained. |
| Actual Staff UI and direct confidential-field RPC | Tab absent; backend AccessError confirmed. |
| Python/XML syntax, manifest data/assets, field declarations, whitespace | Passed. |

The initial four errors were in new tests: two used exception tuples unsupported
by Odoo's assertion wrapper, one read a scalar JSON field on multiple records,
and one tried changing an already saved order currency. The fixtures were
corrected; the historical-currency safeguard and all existing tests were retained.

Browser inspection caught the existing Tailoring view modifier making computed
cost fields appear editable. Explicit readonly modifiers were added **only to the
new bridge view**, together with a readable cost note and scoped gold styling.
No change was made to Tailoring's generic view code. A final precision check also
confirmed that Monetary unit fields rounded approved four-decimal rates before
quantity multiplication. The new bridge's unit-rate fields now match the core's
four-decimal Float precision; only extended costs are rounded to PKR. Regression
coverage verifies 0.004 × 3 = 0.01 PKR, exact rate snapshots and custom replacements.
No existing customer field type or historical record is changed. Missing draft unit rates are
hidden rather than presented as authorized zero amounts.

The integration suite covers all nine shipped garments plus configured
Both/custom garments: Coat, Ghagra, Ladies Trouser, Pant, Plain Ladies Shirt,
Shalwar Kameez (Gents), Shalwar Kameez (Ladies), Shirt and Waistcoat. It tests same
and different workers, custom/default rates, overlap/versioning, multiple
fabrics/garments, quantities, forged metadata, companies, roles, reset/history,
order deletion and original invoice/payment/ledger preservation.

### Accounting evidence

A dedicated rolled-back test first posted a customer invoice and registered a
partial customer payment, then authorized labor estimates. Invoice totals/status,
ledger debits/credits/currency amounts, reconciliation links, payment records and
customer paid/remaining balances remained identical. No extra accounting move or
payment was created by costing.

The separately committed UI examples also retain zero invoices/payments and
Pending/unconfirmed cutting. Authorization did not count as production completion.

### Concrete UI examples

| Example | Selling subtotal | Cutting | Stitching | Labor | Estimated Shop Margin |
|---|---:|---:|---:|---:|---:|
| Pant ×2, defaults 100 / 350 PKR | 4,400 | 200 | 700 | 900 | 3,500 |
| Ladies Shalwar Kameez ×1, defaults 150 / 450 PKR | 2,400 | 150 | 450 | 600 | 1,800 |
| Combined default order | 6,800 | 350 | 1,150 | 1,500 | 5,300 |
| Shirt ×1, custom 175 / 500 PKR, same worker in both roles | 2,200 | 175 | 500 | 675 | 1,525 |

These are explicitly labeled isolated examples, not client price changes or
configured wages distributed as module data.

## Screenshots and logs

Evidence is outside the Git repository at:
`/home/sangar/odoo19-docker/artifacts/nx_tailoring_commission_20261116/`.

- `default_order_desktop.png`, `custom_order_desktop.png`.
- `default_order_mobile.png`, `assignment_from_order.png`.
- `custom_assignment_form.png`, `draft_assignment_editable.png`.
- `staff_order_no_cost_access.png`.
- `browser_results.json`, `browser_console.json`, `staff_browser_results.json`.
- `javascript.log`, `concurrency.log`, `financial_invariants.log`.
- Complete Odoo fresh/upgrade/final logs copied from the isolated container.

The concurrency log intentionally retains the PostgreSQL serialization exception
that caused the successful retry. It is not an installation failure. Existing
configuration/test warnings are retained in full logs, not suppressed globally.
No manual thermal-printer test or separate new report acceptance is claimed;
this addon introduces no report/printing changes.

## New file inventory

```text
nx_tailoring_commission/
├── __init__.py
├── __manifest__.py
├── README.md
├── VERIFICATION.md
├── models/
│   ├── __init__.py
│   ├── common.py
│   ├── worker_link.py
│   ├── rate_rule.py
│   ├── assignment.py
│   └── tailoring_order.py
├── security/
│   ├── security.xml
│   └── ir.model.access.csv
├── views/
│   ├── link_views.xml
│   ├── rate_views.xml
│   ├── assignment_views.xml
│   ├── order_views.xml
│   └── menus.xml
├── static/src/scss/production_costs.scss
└── tests/
    ├── __init__.py
    ├── test_integration.py
    └── check_concurrent_prepare.py
```

Exactly **21 new files**. No existing source file was edited. The existing central
addon was already untracked at the start of this task and remains preserved;
the new bridge is also untracked. A later approved handover/commit must include
the central addon dependency as well as this bridge. Nothing was staged,
committed, pushed, merged or deployed.

## Remaining scope and staging prerequisites

- Confirm company policies, PKR compatibility, human worker identity mappings,
  approval delegation and effective rates on the staging copy.
- One legacy cutter and one legacy tailor per company/worker mapping are
  supported. Referenced map replacement/alias consolidation requires controlled
  review; no silent historical identity correction is implemented.
- Rates/estimates are not earnings. Future generation must verify actual
  confirmed work, use line/operation/cycle idempotency, and append adjustments for
  cancelled/replaced estimates rather than paying every retained row.
- Monthly settlements, payouts, payroll/accounting, POS attribution, split payees,
  foreign-currency margin conversion and verified other-direct-cost allocation
  remain separate phases and require their policies/acceptance tests.
- Existing Done/Delivered/Cancelled orders cannot receive retroactive estimate
  changes. There is no historical earnings/cost backfill.
- Install all three addon directories on the staging addons path; back up and
  restore-test a complete database plus matching filestore first. Do not copy
  disposable test fixtures into a client database.
- Source versions remain Tailoring **19.0.2.0.42**, core **19.0.1.0.0**, bridge
  **19.0.1.0.0**. All 18 Tailoring migration scripts are unchanged.

**Recommendation: YES for Step 4 staging review. This is not a production
payroll/earnings release.**


## Final reproduction commands

From the Docker Compose root, on disposable databases only:

```sh
# Complete fresh install and all three suites
 docker compose exec -T odoo odoo -c /etc/odoo/odoo.conf \
  -d nx_tailoring_commission_new_test -i nx_tailoring_commission --without-demo \
  --test-enable \
  --test-tags /nx_sales_commission_management,/nx_tailoring_management,/nx_tailoring_commission \
  --http-port=8079 --http-interface=127.0.0.1 --stop-after-init

# Complete existing isolated upgrade and all suites
 docker compose exec -T odoo odoo -c /etc/odoo/odoo.conf \
  -d nx_tailoring_commission_test_20261116 \
  -u nx_sales_commission_management,nx_tailoring_management,nx_tailoring_commission \
  --test-enable \
  --test-tags /nx_sales_commission_management,/nx_tailoring_management,/nx_tailoring_commission \
  --http-port=8079 --http-interface=127.0.0.1 --stop-after-init

# Real transaction check; explicitly configure PKR in the isolated DB first
 docker compose exec -T odoo odoo shell -c /etc/odoo/odoo.conf \
  -d nx_tailoring_commission_new_test --no-http \
  < custom_addons/nx_tailor_managment_system/nx_tailoring_commission/tests/check_concurrent_prepare.py
```

From the Git repository root:

```sh
NODE_OPTIONS=--experimental-vm-modules node --test nx_tailoring_management/tests/js/*.test.mjs
```

Remove the Apps filter when searching the UI for this integration addon; its
manifest deliberately has `application=False`.
