# Step 3 implementation and verification

Date: 2026-11-16. Local Docker, Odoo Community **19.0-20261015**.
Repository branch: **dev**. Baseline commit: `16b4f2d90f912aec4746288c1ca9a853b4db5c54`.
New addon version: **19.0.1.0.0**. Existing Tailoring version: **19.0.2.0.42**, unchanged.
No commit, push, merge, Odoo.sh operation or production operation was performed.

## Scope and structure

```text
nx_sales_commission_management/
├── __init__.py
├── __manifest__.py
├── README.md
├── VERIFICATION.md
├── models/
│   ├── __init__.py
│   ├── common.py
│   ├── policy.py
│   ├── worker.py
│   └── rate.py
├── security/
│   ├── security.xml
│   └── ir.model.access.csv
├── views/
│   ├── menus.xml
│   ├── policy_views.xml
│   ├── worker_views.xml
│   └── rate_views.xml
└── tests/
    ├── __init__.py
    ├── test_foundation.py
    └── check_concurrent_approval.py
```

These **18 new files** are the entire addon change. No existing tracked file was
modified. `nx_tailoring_management`, its manifest and all 18 migration scripts
match HEAD. Runtime dependencies are `base`, `mail`, `account`, `product` only.
No runtime Python/JavaScript package was added. No seed data is necessary.
Generated test logs and screenshots are outside the Git repository, under
`/home/sangar/odoo19-docker/artifacts/nx_commission_core_20261116/`.

## Models and fields

All three business models inherit standard mail thread/activity support and Odoo
creation/modification users and timestamps.

| Model | Custom fields |
|---|---|
| `nx.commission.worker` | `partner_id`, stored related `name`, `company_id`, generated `reference`, `active`, `is_salesperson`, `is_cutter`, `is_tailor`, optional `user_id`, related `phone`/`email`, `approved_rate_ids`, Manager-only `notes` |
| `nx.commission.company.policy` | `company_id`, related `currency_id`, mandatory `require_rate_approval`, `manager_can_approve`, `enable_salesperson`, `enable_cutter`, `enable_tailor`, `currency_mode`, `allowed_currency_ids`, `default_fixed_basis`, `default_percentage_basis`, deferred `earning_policy`/`settlement_policy`, `worker_count`, `draft_rate_count`, `approved_rate_count`, `notes`, internal `rate_lock_version` |
| `nx.commission.rate.rule` | `name`, `company_id`, `currency_id`, `operation`, `method`, `value`, `basis`, `product_id`, `category_id`, `worker_id`, `date_start`, `date_end`, computed `effective_date_end`, `state`, `version`, `previous_version_id`, `next_version_ids`, `approved_by_id`, `approved_at`, `revision_note`, computed `can_approve` |

Database uniqueness protects worker/contact/company, worker/user/company,
worker references, company policies and the sole successor per rate version.
Ordinary users cannot supply approval/version/reference metadata through RPC.
Approved rules are immutable, including for Owners using normal application APIs.
Worker identity/company cannot be replaced; referenced workers are archived.

## UI and security

- Owner/Manager dashboard: real configuration counts only; no invented revenue,
  commissions, profits or payables.
- Workers and Rate Rules: list, form, search and company/user/operation/status
  grouping as appropriate. Worker profiles show all roles and approved rates.
- Configuration → Company Policies: Owner access only.
- Salesperson and Cutter/Tailor inherit own-record read access only. They have no
  Dashboard/Configuration menus, no create/edit rights and no access to company
  defaults, drafts or other workers' rates.
- Managers maintain workers/drafts; Owners approve, or explicitly delegate
  approval to Managers through each company policy.
- Settings Administrators inherit Owner. Owner does not inherit Settings or
  Accounting permissions. Global company rules constrain all role-specific rules.
- No `sudo()` record discovery, no controllers, no automatic accounting actions.

## Rate and version behavior

Worker-specific rules precede company defaults. Within each, exact product
precedes the closest ancestor category, then company-wide applicability. Only
approved, date-applicable rules resolve. Missing rules return `status=missing`,
not zero. An explicit zero rate is distinct from a missing rate.

Approved successor dates logically close the predecessor without rewriting its
original date/value/currency fields. Draft successors do not affect lookup.
Retroactive successor cutovers are rejected. Explicit fixed/per-unit or
percentage/net-sale basis is required before approval. Foreign currencies require
an explicit active-currency allow-list; the foundation performs no conversion.

The first simultaneous-approval experiment exposed a real race: an advisory lock
alone did not refresh Odoo's REPEATABLE READ snapshot, and both conflicting rules
approved. The final implementation updates an internal company-policy counter so
a stale concurrent transaction receives PostgreSQL serialization failure. Odoo's
normal RPC transaction retry then sees and rejects the overlap. The standalone
check verified exactly **one approval and one rejected overlap** after retry.
No financial values or policy choices are modified by that counter.

## Actual test results

| Executed check | Actual result |
|---|---|
| Final fresh core installation, `nx_commission_fresh_final_20261116` | **18 passed, 0 failures, 0 errors** |
| Final populated core upgrade, `nx_commission_core_test_20261116` | **18 passed, 0 failures, 0 errors** |
| Initial fresh combined installation, `nx_commission_coexist_test_20261116` | **451 passed**, including the then-current 17 core tests and unchanged Tailoring tests |
| Final upgrade of both addons, same isolated coexistence database | **452 passed, 0 failures, 0 errors**: 18 core and 434 Tailoring tests |
| Standard uninstall then reinstall, disposable fresh-core database | Uninstall completed; reinstall **18 passed, 0 failures, 0 errors** |
| Existing Tailoring JavaScript tests | **20 files passed**, 0 failed, 0 skipped |
| Separate real-transaction concurrent approval check | One approved; one overlap rejected after serialization retry |
| Existing UI worker/rate after repeated core upgrades | Name, roles, approved amount, version, worker link and approval metadata preserved |
| Accounting side effects in core-only isolated database | **0 invoices and 0 payments** |
| Python syntax; XML parsing; manifest assets; duplicate XML IDs; ACL IDs; whitespace | Passed |
| Final browser Owner screens | Dashboard, workers/list/form, rates/list/form, policy list and new-rate controls loaded |
| New-rate editable controls | Unique IDs and associated labels verified, including an accessible hidden heading label |
| Mobile worker form | 390 px viewport, document width 390 px; no page overflow |
| Actual mapped worker login | Own worker and own approved rate only; read-only, no Dashboard/Configuration menus |

The first development run had 3 errors: non-finite float conversion before
validation, a category fixture missing its category, and an outdated view-response
key in a new test. These were corrected; no existing Tailoring test expectations
were changed. A later new-test company context included an unauthorized company;
that fixture was corrected to scope the user environment properly. The final
runs above passed. Negative constraint tests still assert duplicate rejection;
only their expected SQL-error logging is muted.

Final standalone core install/upgrade/reinstall logs contain two configuration
warnings each for the **pre-existing missing `/mnt/extra-addons/shared` addons
path**. They contain no addon warnings or errors. The concurrency probe's expected
serialization error is retained in its separate log. Final browser capture has
no severe console messages. Full Tailoring logs are retained without filtering.

No custom JavaScript or PDF/report rendering was added to this foundation. The
existing full Tailoring suite, including its report/security/accounting tests,
was executed; this does not constitute fresh manual acceptance of every legacy
PDF or a physical-printer test.

## Evidence

Review the local artifact directory for:

- `dashboard.png`, `workers.png`, `worker_form.png`, `worker_mobile.png`.
- `rates.png`, `rate_form.png`, `new_rate.png`, `policy.png`.
- `worker_selfservice.png`, `rates_selfservice.png`.
- `browser_results.json`, `selfservice_results.json`, `browser_console.json`.
- `nx_commission_fresh_final.log`, `nx_commission_core_final.log`,
  `nx_commission_coexist.log`, `nx_commission_both_upgrade.log`,
  `nx_commission_reinstall.log`.
- `concurrency.log`, `retention.log`, `uninstall.log`, `tailoring_js.log`.

Test databases contain explicitly labeled development fixtures, including the
initial failed concurrency probe. They are **not** client deployment databases or
release data and must not be copied into a client installation.

## Repeatable commands

From `/home/sangar/odoo19-docker`, use new/disposable database names:

```sh
# Fresh core install
 docker compose exec -T odoo odoo -c /etc/odoo/odoo.conf \
  -d nx_commission_new_test -i nx_sales_commission_management --without-demo \
  --test-enable --test-tags /nx_sales_commission_management \
  --http-port=8079 --http-interface=127.0.0.1 --stop-after-init

# Upgrade core in its isolated database
 docker compose exec -T odoo odoo -c /etc/odoo/odoo.conf \
  -d nx_commission_new_test -u nx_sales_commission_management \
  --test-enable --test-tags /nx_sales_commission_management \
  --http-port=8079 --http-interface=127.0.0.1 --stop-after-init

# Both addons, when both are already installed in a disposable database
 docker compose exec -T odoo odoo -c /etc/odoo/odoo.conf \
  -d nx_commission_coexist_test_20261116 \
  -u nx_sales_commission_management,nx_tailoring_management \
  --test-enable --test-tags /nx_sales_commission_management,/nx_tailoring_management \
  --http-port=8079 --http-interface=127.0.0.1 --stop-after-init

# Committed-transaction check: test database only
 docker compose exec -T odoo odoo shell -c /etc/odoo/odoo.conf \
  -d nx_commission_new_test --no-http \
  < custom_addons/nx_tailor_managment_system/nx_sales_commission_management/tests/check_concurrent_approval.py
```

JavaScript regression command, from the Git repository root:

```sh
NODE_OPTIONS=--experimental-vm-modules node --test nx_tailoring_management/tests/js/*.test.mjs
```

## Remaining scope and readiness

**YES — ready for Step 3 review and local/staging foundation use.** This is not
approval for a complete commission/payroll product or a production deployment.

Remaining work: `nx_tailoring_commission` worker mappings, garment scopes,
custom-assignment approval, cutting/stitching economic identity and confirmation
hooks; `nx_pos_commission` attribution and returns; immutable earnings and
adjustments; settlement/payment accounting; monthly reports and shop contribution
margin. Each needs its separately approved rules and acceptance tests.

Earning/settlement policy choices remain undecided. Rate lookup is configuration
only. No customer price, payment, balance, production history, measurement, print
layout, existing security rule or migration was changed. Existing contact access
is governed by standard Odoo Contacts permissions. Stage/production installation
and business acceptance remain future authorized actions.
