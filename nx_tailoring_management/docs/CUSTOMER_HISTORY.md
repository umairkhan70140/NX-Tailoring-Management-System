# Customer master and repeat orders (19.0.1.7.0)

## Architecture and use

Customer masters are existing `res.partner` records linked by the existing
`tailoring.order.partner_id`. There is no separate customer catalog. Customers
is directly in the Tailoring Management header, beside Orders. Its action opens
the customer form first, with the list second. No customer is selected arbitrarily:
without an explicit record, the form is a new customer profile. The profile contains native
archive/unarchive, address, department preference, lifetime statistics, all
orders (including archived/cancelled), measurements, invoices and payments.
All Orders, Latest Order, Customer Profile and customer search use standard
Odoo actions and permissions.

Customer IDs on contacts and orders are last-four-digit lookup codes, not unique
identities. Matching new orders uses normalized **full** phone plus normalized
name, or an explicitly selected existing profile. Whitespace/case and customer
mobile `03`, `+923` and `00923` representations are normalized. Families may share
phones. Ambiguous contacts require explicit selection; nothing is automatically
merged. An advisory transaction lock serializes creation for the same full
phone/name without imposing an unsafe unique-phone constraint.

Order name/phone/ID remain stored historical snapshots. Master edits do not
rewrite orders. Existing invoiced-order customer-edit restrictions remain.
For a new order, select a Customer Profile or enter name and phone. If two
contacts match, select the correct profile. A new master requires a valid phone.

Create New Order opens an unsaved Pending order, prefilled from the master.
A new delivery date is required. Delivered orders offer Create Repeat Order.
No garment, fabric, invoice, payment or receipt quantity is copied. The existing
sequence and automatic per-order invoice creation are preserved.

## Measurement safety

The existing `tailoring.measurement.line` remains the order snapshot. The older
Customer Measurements screen already uses `tailoring.order.line`; there was no
independent `customer.measurement` model to reuse.

`tailoring.customer.measurement.profile` is an immutable reusable **revision**,
not a second measurement-entry system. It stores a JSON snapshot (definition,
component, template entry, label, selected flag, numeric value, recorded unit),
customer, garment, effective department, explicit template and source garment
line. Source records are retained through restrictive FKs. Direct profile
creation is unavailable to staff; the publish action reads an access-checked
saved line and creates only that snapshot with scoped elevation. Revisions
cannot be edited or deleted. Re-saving identical latest values is idempotent.

Save Customer Measurements requires UI confirmation. Each changed publication
creates a new revision. Typing new measurements never silently overwrites an
existing revision or delivered order.

Selecting a garment or initializing its configuration fills **empty applicable**
measurements from the latest compatible saved revision. If none exists, the
existing compatible order history supplies values. Customer, garment,
department, template-entry and component identity must match. Units convert via
the existing inch/cm helper. Unsaved rows resolve units from their configured
definition before conversion. Existing nonzero values are never overwritten.
The existing Load Previous Measurements review flow remains available.
Both-department garments still use the existing explicit departmental template
selection when required; conflicting profiles are never combined.

## Counts and accounting

`counts_as_suit` is configurable on Garment Types. Initial Gents and Ladies
Shalwar Kameez defaults count as suit sets; other garments default to false.
Initial setup/migration runs once, preserving later administrator overrides.
Order item count is the sum of line quantities; suit count sums quantities only
for suit-classified garments. Lifetime item/suit/order-value totals exclude
cancelled orders and include archived historical orders. Total Orders and each
state count retain cancellations independently. Active Orders means Pending,
Stitching or Done; archive does not erase their lifetime state history.

Total Ordered is the sum of non-cancelled order totals. Posted accounting
settled and outstanding amounts are calculated separately from actual linked
invoices and credit notes, net of reversals, using signed company-currency
amounts converted to the current company currency. A new immutable order company
field records the pricing currency; migration uses an existing invoice's company
where available. Drafts and manually entered order advances are **not** counted
as posted payments. Total Amount Paid counts reconciled allocations from actual payment moves, net
of refunded payments, without credit-note/write-off amounts. Total Settled is
shown separately and can include credits/write-offs. The Payments smart button
opens the actual payment documents. Advances and the existing
order balance remain visible in the order history and are unchanged. Retained
accounting is included even if an order is cancelled.

Financial information follows native accounting ACLs and record rules. Order
and contact access is unchanged. Normal staff cannot edit/delete delivered order
snapshots, child garments, measurements, styles or fabrics through RPC or forms.
Archive remains allowed. Existing Settings-administrator correction permissions
and independent accounting/payment operations remain available.

## Upgrade and migration — approval required for live environments

1. Back up the target database and filestore; test a staging copy first.
2. Stop the local Odoo service, then run the upgrade in a fresh Odoo process
   against the explicitly approved database, before starting normal service.
   An Apps upgrade in an already-running process does not reload newly added
   Python imports: it can fail resolving `model_tailoring_customer_measurement_profile`.
   Upgrade `nx_tailoring_management` to 19.0.1.7.0; never lower the manifest
   version below the installed version or its migration scripts will be skipped.
   A restart alone is insufficient because new stored columns need upgrading.
   No live upgrade is executed by this patch.
3. `migrations/19.0.1.7.0/post-migrate.py` marks existing linked contacts as
   tailoring customers, initializes company/suit classification, and fills only
   missing customer links when normalized full phone/name has one safe match.
   Existing customer links are never reassigned and contacts are never merged.
4. Ambiguous/inactive matches are left untouched and logged with order references
   for manual review. Contacts missing a valid phone require review. Duplicate
   existing contacts are retained. Do not deduplicate by last-four ID.
5. Review garment suit classification and any incomplete customer information.
6. Rebuild normal Odoo assets, then verify Customers, repeat orders, delivered
   protection, search, measurement reuse and financial history in staging.

Migration is idempotent for customer links. Standard stored-field initialization
may update order write metadata; business snapshots, invoice IDs and values are
retained. Old order lines without explicit customer revisions remain usable as
history. No historical revision records are manufactured automatically.

## Local validation evidence

- Fresh installation tested in newly created `nx_customer_master_test_20261105`.
- Migration and repeated upgrade tested in `nx_customer_history_upgrade_20261105`,
  restored from an earlier agent-created **synthetic** 19.0.1.6.7 test database.
- Backup: `/tmp/nx-customer-history-migration-20261105/baseline.dump`.
- Before/after business hashes cover orders, garments, measurement values,
  fabrics, invoices, payments and original contact fields. They match, excluding
  new fields and standard write metadata. Original links and record IDs remain.
- Repeated upgrade preserves a saved false suit-classification override.
- Focused regression tests are in `tests/test_customer_history.py` and existing
  customer-ID, garment-dropdown, POS-navigation and JS test files.

No running local, production or Odoo.sh database is modified. A real staging
copy still needs review for ambiguous customer identities, missing phones,
company assignments on historical orders without invoices, and financial data
quality. Full-suite validation and deployment approval remain separate.

## Modified and added files

```text
nx_tailoring_management/data/customer_history_data.xml
nx_tailoring_management/docs/CUSTOMER_HISTORY.md
nx_tailoring_management/migrations/19.0.1.7.0/post-migrate.py
nx_tailoring_management/models/customer_history.py
nx_tailoring_management/models/customer_measurements.py
nx_tailoring_management/models/delivered_protection.py
nx_tailoring_management/static/src/scss/customer_history.scss
nx_tailoring_management/tests/test_customer_history.py
nx_tailoring_management/views/customer_history_views.xml
nx_tailoring_management/__manifest__.py
nx_tailoring_management/models/__init__.py
nx_tailoring_management/models/tailoring_order.py
nx_tailoring_management/security/ir.model.access.csv
nx_tailoring_management/static/src/js/customer_id_search.js
nx_tailoring_management/static/src/js/style_editor.js
nx_tailoring_management/static/src/scss/order_header.scss
nx_tailoring_management/static/src/xml/customer_id_search.xml
nx_tailoring_management/static/src/xml/style_editor.xml
nx_tailoring_management/tests/__init__.py
nx_tailoring_management/tests/js/customer_id_search.test.mjs
nx_tailoring_management/tests/test_customer_id.py
nx_tailoring_management/tests/test_department_measurement.py
nx_tailoring_management/views/tailoring_order_views.xml
```

## Executed focused checks

45 Odoo checks passed (17 customer-history tests plus existing Customer ID,
departmental measurement, garment-dropdown and POS-navigation checks).
The three existing receipt templates rendered as QWeb HTML. Posted invoice and
payment allocation tests passed. 19 focused JavaScript tests passed. Python/XML
syntax and Git whitespace checks passed. No full suite was run.

Browser verification on the disposable database confirmed the Customers list,
customer profile, history/KPIs, a fresh prefilled order with no copied invoice
or fabrics, automatic Coat measurement values before save, and the Delivered
Create Repeat Order action. Screenshots: `/tmp/nx-customer-profile.png` and
`/tmp/nx-repeat-order.png`. These are local diagnostic artifacts.

Existing environment warnings about an absent shared addons path, existing
fabric duplicate labels, and the existing module-description RST formatting
remain outside this enhancement. The ambiguous-contact test intentionally logs
a review warning. Production staging, full-suite tests and PDF printing in the
target deployment have not been verified.
