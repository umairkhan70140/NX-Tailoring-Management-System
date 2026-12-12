# NX Sales & Commission Management

Worker configuration, internal earnings and monthly settlements for Odoo 19 Community. Version **19.0.2.0.0**.

Author: NerithonX Technologies · Developer / Maintainer: Sangar · License: LGPL-3.

This independent addon stores worker identities, company policies, approved
versioned rates and an append-only earnings ledger. The embedded Tailoring and POS integrations supply validated work events.
The central application also records approved monthly settlements and internal
worker payout history. It does **not** execute bank transfers, create accounting
entries or calculate customer balances. POS commission capture uses the embedded POS integration.
This addon depends on the unchanged `nx_tailoring_management` addon.

## Installation

Dependencies: `base`, `mail`, `account`, `product`, `point_of_sale` and
`nx_tailoring_management`. The repository Python requirements include Odoo Upgrade
Utils for the legacy bridge migration. Place this directory on an Odoo 19
addons path, update the Apps list, and install **NX Sales & Commission Management**. Back up a real database and its
filestore before installing any addon; test on a restored staging database first.

From this project's Docker Compose directory, using a **new isolated database**:

```sh
docker compose exec -T odoo odoo -c /etc/odoo/odoo.conf \
  -d nx_commission_core_test -i nx_sales_commission_management \
  --without-demo --test-enable \
  --test-tags /nx_sales_commission_management \
  --http-port=8079 --stop-after-init
```

For an installation with the two-addon structure already in place, replace
`-i` with `-u`. For a database with the legacy bridge addons, follow the
[consolidation upgrade procedure](#upgrading-from-separately-installed-commission-bridges).
Use a free HTTP port when another Odoo server is running.

## First configuration

1. Assign **Sales & Commission / Owner / Administrator** to a trusted owner.
   Odoo Settings Administrators inherit this role; Managers do not gain Settings
   or Accounting permissions.
2. Open **Sales & Commission → Configuration → Company Policies**. Create one
   policy for each authorized company. No policies or financial defaults are
   silently activated during installation.
3. Keep mandatory approval. Manager approval is **off** until an Owner explicitly
   permits it. Enable applicable identity roles and select currency compatibility.
4. A rate requires an explicit compatible calculation basis before approval.
   Automatic earning rules are supplied by installed source integrations.
   Settlement policy defaults to **Not decided**. An Owner must explicitly enable
   **Separate monthly settlements — internal payouts only** before creating settlements.
   See [monthly settlements and internal payouts](SETTLEMENTS.md) for configuration.
5. Create contacts through normal Contacts permissions, then select them under
   **Workers**. Assign one or more roles and optionally an internal user.
6. Create draft rules and approve them as an Owner (or explicitly authorized
   Manager). Dashboard counts are configuration counts, not financial totals.

## Models and identity

| Model | Purpose |
|---|---|
| `nx.commission.worker` | Contact, company, generated reference, active flag, salesperson/cutter/tailor capabilities, optional self-service user, contact details and mail/audit information |
| `nx.commission.company.policy` | One policy per company, enabled roles, approval delegation, currency allow-list, explicit basis defaults and deferred policies |
| `nx.commission.earning` | Immutable completed-work entries and approved signed corrections; source snapshots, operation, cycle, quantity, four-decimal approved rate, rounded amount and date |
| `nx.commission.earning.adjustment` | Audited draft request, reason, authorized approval/rejection and resulting correction entry |
| `nx.commission.rate.rule` | Company, currency, operation, method/value/basis, optional product/category/worker, dates, approval metadata and version chain |

A contact has at most one worker profile per company, including archived profiles.
A user also maps to at most one worker per company. Names and telephone numbers
never merge identities. Identity and company cannot be replaced after creation.
Archive referenced workers instead of deleting them. Standard Odoo creation and
modification users/timestamps and chatter provide audit information.

## Rates and lookup

Operations: POS Sale, Cutting, Stitching. Fixed values must be non-negative and
finite; percentages are between 0 and 100 inclusive. Zero is an **explicit** rate,
not a substitute for a missing rule. Fixed basis is per unit; percentage basis is
discounted tax-exclusive sales. Earnings calculate the final rounded quantity × frozen rate only through a validated source adapter.
A Manager must explicitly select an appropriate basis, or an Owner must have
configured that method's default. Currency defaults to the rule company's currency;
foreign active currencies require explicit policy permission. No conversion occurs.

Approved lookup precedence:

1. Approved custom assignment override: supplied by the embedded Tailoring integration.
2. Worker-specific rule, most specific matching product/category first.
3. Company default, most specific matching product/category first.
4. Explicit **missing-rate review**, never implicit zero.

Within worker/default scope: exact product > closest ancestor category >
company-wide. A product and category cannot both be set. Approved rules at the
same scope cannot overlap, including at inclusive date boundaries. Drafts are
ignored. A company-policy serialization counter protects approval under Odoo's
REPEATABLE READ isolation. A concurrent stale transaction is retried by Odoo's
standard RPC layer and then rejected if its rule overlaps. This technical counter
changes no financial values or policy choices.

`resolve_rate(company_id, operation, product_id=False, worker_id=False, date=False)`
is restricted to Managers/Owners and respects company/record permissions. It
returns a rule snapshot (`status=found`, rule/version/method/value/basis/currency
and effective dates) or `status=missing`. It does not calculate or persist earnings.
Inactive workers and workers lacking the operation role are rejected. Ambiguity
raises an error.

## Approval and versioning

Approved rates cannot be edited, deleted or directly changed back to Draft,
including by RPC. Use **New Version** to create the sole successor draft. Scope
(company, operation, worker, product/category) stays fixed. An approved successor
logically ends its predecessor the day before the successor starts, without
rewriting original rates or dates. Past lookups continue using the old version.
Successors cannot retrospectively shorten history; start dates must be later than
the predecessor and at least today. Original rules may cover historical dates.
Deleting a draft successor leaves approved history untouched. Independent Copy
creates a new root draft subject to the same overlap and approval rules.

Approval is a backend action; browser-supplied context cannot manufacture approval
or revision metadata. Approved records preserve approver and timestamp. Chatter is
operational audit information, not a cryptographically tamper-proof archive.

## Roles and isolation

| Role | Access |
|---|---|
| Owner / Administrator | Allowed-company policies, workers and rates; approval |
| Manager | Allowed-company workers and draft rules; approved reads; approval only if explicitly delegated |
| Salesperson | Own mapped worker profile and own approved worker-specific rates, read only |
| Cutter / Tailor | Own mapped worker profile and own approved worker-specific rates, read only |

Global company rules combine with own-record rules. Workers cannot read other
workers, draft rates, company defaults or configuration. Roles do not grant access
to invoices, payments or Accounting menus. Contact visibility follows standard
Odoo Contacts security; this addon does not broaden those permissions. No sudo
record discovery is used. Existing superuser capabilities remain standard Odoo.

## Integration contract

- The embedded Tailoring integration uses company-scoped mappings for existing cutter/tailor identities, garment rates and authorized completion hooks.
- Extend `_scope_fields()` for new applicability dimensions and `_specificity()`
  for matching/ranking. Extend the public resolver signature/domain as necessary
  when garment-specific fields are introduced. Do not bypass overlap checks.
- Custom assignment rates need their own explicit approval and snapshot contract;
  no override bypass is provided here.
- The embedded POS integration supplies salesperson attribution, validated POS earnings and approved refund reviews.
- Earnings now snapshot approved work and protect economic identity with database
  uniqueness. Other adapters must validate their own source completion before
  calling the private posting contract; there is no public arbitrary-post action.
- Monthly settlements allocate posted earnings once and preserve frozen snapshots.
  Older unpaid periods remain separate. Internal payouts require authorized
  confirmation and never create accounting entries. Late corrections and payout
  review rules are documented in [SETTLEMENTS.md](SETTLEMENTS.md).
  Tailoring cancellation/reset reviews continue preserving existing money.
- This addon neither extends legacy cutter/tailor models nor assigns workers by
  matching names/phone numbers. Shared partner contacts remain reusable.

## Maintenance and limitations

Company policy changes cannot invalidate existing approved rule currencies or
operations. Archive workers to end availability; time-limit rules in their draft
configuration or publish a properly dated successor. Approved-history withdrawal
and settlement accounting are future scope and require separate design approval.
Currency totals are never combined across currencies; automatic conversion is not implemented.
Uninstalling an addon can remove its configuration through standard Odoo behavior;
back up first. Upgrade/restart with `-u` after changing source or views. No legacy
migration is needed for this new addon. Do not downgrade an installed version.

Tests are in `tests/test_foundation.py`. The separate real-transaction concurrency
check is deliberately restricted to `nx_commission_*` test databases and retains
labeled test fixtures:

```sh
docker compose exec -T odoo odoo shell -c /etc/odoo/odoo.conf \
  -d nx_commission_core_test --no-http \
  < custom_addons/nx_tailor_managment_system/nx_sales_commission_management/tests/check_concurrent_approval.py
```

Run that command from the Docker Compose root as a test administrator. It simulates
Odoo's serialization retry and asserts one approval and one rejected overlap. See `VERIFICATION.md` for actual execution
results, browser evidence and remaining integration work.

## Confirmed earnings (Step 5)

Use **Earnings** for completed-work entries and **Workers → Confirmed Earnings**
for cutting, stitching, current-month and total earned amounts. Completed garments
count stitched units per source line/cycle; cutting units are shown separately.
These amounts are not a paid/unpaid balance. Mixed currencies show a warning and
currency-separated ledger entries instead of an invented consolidated total.

Managers may request signed adjustments or a full remaining reversal. Only Owners
or users explicitly granted **Earning Adjustment Approver** can approve/reject.
Approval appends a new entry; original entries and approved requests cannot be
edited or deleted. A correction cannot reduce its source net below zero. One full
reversal is allowed per source; later corrections require signed adjustments.

Workers can read only earnings mapped to their own user within authorized
companies. Production staff do not gain wage access. Audit JSON and adjustment
request details are Manager-only. Ledger entries cannot be manually created,
edited, copied or deleted through RPC, including by Owners. POS earnings are
supplied by the embedded POS integration. Monthly settlements and internal payout
records are implemented centrally; vendor bills, bank execution and worker
accounting entries are not implemented.

See [Step 5 implementation and verification](docs/integration-history/STEP5_EARNINGS_REPORT.md).
Earlier `VERIFICATION.md` describes the Step 3 milestone; it is not the current
Step 5 feature/test inventory. New regression coverage is in `tests/test_earnings.py`.

## Monthly settlements and internal worker payments (Step 7)

See [SETTLEMENTS.md](SETTLEMENTS.md) for approved rules, allocation identity,
separate-month balances, late corrections, permissions, receipts and exact isolated
upgrade/testing commands. Comprehensive browser acceptance is deferred until
Steps 7 and 8 are complete. No release deployment is authorized by these documents.

## Upgrading from separately installed commission bridges

Use a backup and a matching filestore on an isolated clone first. Never uninstall
the old bridge modules. The migration transfers ownership and keeps their existing
model and record IDs. The historical ledger source keys stay unchanged.

Odoo.sh installs the official `odoo_upgrade` package from the repository-root
`requirements.txt`. The central module's versioned pre-migration runs during
the module upgrade. Check the build log for both the dependency install and
the module upgrade.

For a manual upgrade on an isolated clone, install the same
`requirements.txt` into the Python environment that runs Odoo. Use the
two-addon source and pass the merge script as a pre-upgrade script so that
ownership is transferred before Odoo loads the registry:

```sh
odoo-bin -d <cloned-database> --addons-path=<odoo-addons>,<project> \
  --pre-upgrade-scripts=<project>/nx_sales_commission_management/migrations/19.0.2.0.0/pre-merge-commission-bridges.py \
  -u nx_sales_commission_management --stop-after-init
```

The script stops on other installed addons that still require a bridge and
unexpected XML ID collisions. Bridge XML IDs now use the central module
namespace. The former POS worker summary view becomes
`nx_sales_commission_management.pos_worker_summary_form`. Update any custom
references before upgrading. This procedure does not migrate any live database
automatically.

### Profit Details

The Owner Dashboard Profit card opens a read-only, company-scoped report. An
Owner reporting role is required for every report, detail, and export request.
The report also honours the user's native POS, Accounting, and Tailoring read
access, so a user can see one source without seeing the other.

- POS recognizes fully validated sales and returns on the POS order date in the
  reporting user's time zone. Revenue prefers the central ledger's validated
  tax-exclusive basis when present and otherwise uses the stored POS line
  subtotal. Positive product cost uses Odoo's computed historical line
  snapshot. Returns use the original line's proportional cost in the same
  currency and the approved, posted refund deduction. The central ledger's
  commission is counted once. An unapproved return correction, missing
  commission record, or missing/zero unverified product cost remains unknown.
- Tailoring recognizes posted garment invoice lines and linked credit notes on
  their accounting date. Unlinked items on a customer invoice are excluded.
  Garment lines use posted cutting and stitching earnings snapshots
  for the billed quantity. Customer-provided fabric can have zero company
  material cost. Shop-supplied material without a verified historical cost,
  credits without a cost reversal allocation, and partial or duplicate
  billing without an allocation remain unknown. An invoice linked to a native
  POS order is reported through POS once. Separate, unlinked invoices cannot
  be matched to POS by name or amount.
- POS Profit and Tailoring Profit show recorded contribution per currency, with
  a count of incomplete transactions. Net Profit stays unavailable because
  this addon has no complete, reconciled operating expense and salary allocation.
  Cost corrections are included as of the report end date and attributed to
  their source sale, return, or garment line. Payments and settlements are not
  deducted again. No historical rates, costs,
  or financial records are generated or altered by this report.

### Loss Details

The existing dashboard Loss card opens the same read-only report in loss mode.
Only rows with a verified negative recorded contribution appear in Loss
History, details, counts, and CSV. The history and CSV use signed negative loss
amounts. The POS and Tailoring cards show positive loss magnitudes by currency.
Incomplete transactions are counted as exclusions in the cards and are not
classified as either profit or loss. A source with complete, known transactions
and no losses can display zero loss in that currency.

Net Loss would be the magnitude of a negative overall net result after all
expenses. It is not the sum of the two transaction-loss cards. Without a
reconciled company-wide operating expense and salary allocation, the dashboard
and Loss Details both display Net Loss as unavailable. Comparisons are shown
only with a nonzero baseline and known transaction costs in both periods.
Loss CSV includes the historical product, commission, cutting, stitching, and
material components where applicable. Other direct costs have no verified
per-transaction allocation in the current report.

### Manager Settings

Use **Settings** on the dashboard. The main sidebar stays focused on daily work.
Settings loads the existing authorized window actions directly. The original
menu XML IDs are retired with `active=False` on upgrade so the native Settings
and Reports dropdowns do not duplicate navigation.

| Settings section | Why the underlying actions and views remain |
| --- | --- |
| Sales & Commission | Owners enable commission per POS register and maintain company policies. Rate Rules remains available for exceptions and advanced configuration. |
| Workshop | Worker mappings, assignments, and earning reviews support workshop authorization and exception resolution. |
| Payments & Approvals | Authorized users review refunds and adjustments, maintain salary schedules and payout methods, and manage settlements and payments. |

Use a Salesman profile’s **Commission** tab to save and approve fixed per-unit
or percentage rates. Rules can cover all eligible POS products, a category, or
one specific variant. Changes to approved rules create a new version. Saving
the first Salesman or enabling commission on a POS register initializes a
missing company policy for an authorized Owner. An existing policy is reused.

Workers and the three earnings lists are no longer Settings shortcuts. The
Salesman and Workshop pages show their corresponding records. Outstanding
Balances and Payment History are available through settlement and profile
history flows. Their legacy actions and views retain stable XML IDs for
existing report methods, inherited views, and integrations. The old policy
kanban and report actions are no longer in normal navigation. They remain
available to existing direct references. No financial models, permissions or
records are changed.
