# Fabric Component selector removal

Module version: `19.0.2.0.31`.

The removed selector was `tailoring.order.line.fabric.requirement_id`, stored in
`tailoring_order_line_fabric.requirement_id`. It is no longer a Python field,
view control, hidden field, frontend picker, repeat-order value, or validation
input. Its exclusive related fields (`requirement_notes`, the fabric-level
`compatible_fabric_type_ids`, and their two order-level proxies) were removed.

Fabric Selection retains Garment, Fabric Brand, Fabric Type, and Fabric Source.
The existing conditional Custom Source Name remains available for Custom sources.
Customer Provided, Shop Provided and Custom source choices are unchanged.
The existing required color/source and protected cutting/history rules remain.

## Preserved configuration and data

Garment fabric-requirement configuration is separate from the removed selector.
It still supplies lengths, units, widths and compatible fabric defaults.
Existing fabric names, quantities, receipt/return history, brand/type/source,
images, cutter/tailor assignments and garment/order associations remain stored.
No replacement selector field or hidden foreign-key column was added.

A unique garment configuration can supply automatic defaults. Quantity updates
match only an exact, unique existing fabric reference within its own garment.
Multiple or ambiguous configurations are never assigned arbitrarily. Stored
amounts remain intact when no unique configuration matches; custom-named legacy
records may require review of quantity defaults if their configuration changes.
Actual receipts are never merged with each other, and unused generated slots
are suppressed only when the same garment/reference has a saved fabric record.

## Backed-up migration

`pre-migrate.py` reads the old column before registry/schema cleanup. It stores
all original fabric rows and garment requirement rows in a JSON attachment linked
to System-only configuration, with a SHA-256 digest. The removed selector values
remain recoverable in that backup, not in an active model field.

`post-migrate.py` verifies the backup before dropping exactly the obsolete
column. There is no CASCADE and no fabric-table or fabric-record deletion.
Unexpected external definitions/dependencies stop the upgrade. Standard Odoo
upgrade cleanup removes the obsolete field metadata. Backup creation and column
removal share the upgrade transaction; no migration commits independently.
A separate full database/filestore backup must precede live deployment.

## Modified files

- `__manifest__.py`
- `models/fabric_management.py`
- `models/customer_history.py`
- `views/fabric_management_views.xml`
- `static/src/js/fabric_popup.js`
- `static/src/xml/fabric_popup.xml`
- `static/src/scss/fabric_popup.scss`
- `migrations/19.0.2.0.31/pre-migrate.py`
- `migrations/19.0.2.0.31/post-migrate.py`
- `tests/test_fabric_management.py`
- `tests/test_fabric_summary_sync.py`
- `tests/test_garment_order_lines.py`
- `tests/js/fabric_popup.test.mjs`
- `docs/fabric_component_removal.md`

Reports and print designs did not reference the obsolete selector and were not
changed. References to its exact technical name remain only in migration backup/
removal code, absence assertions and this document. General fabric-record and
measurement-component terminology refers to other retained functionality.

## Actual verification

Tests used `nx_fabric_remove_20261113`, restored from an existing isolated test
database. No live database was upgraded or restarted.

- Full pre-upgrade database dump: `/tmp/nx_fabric_remove_before_20261113.dump`.
- Before migration: 7 fabric rows, all 7 containing selector values.
- After migration: obsolete database column count 0; obsolete field metadata
  count 0. All 7 original rows and every other stored field matched exactly.
- Migration JSON backup checksum verified; all 7 old selector values recoverable.
- A second module upgrade passed; the column stayed absent and the migration
  backup was not duplicated.
- Final focused Odoo run: 100 tests passed, 0 failures and 0 errors.
- All 17 JavaScript test files passed.
- Actual restarted Odoo browser: old order opened; four-field Fabric Selection
  verified; brand/type/source saved; double-click save closed the modal and
  produced one registered fabric; reopening retained the exact saved values.
- Customer, Counter and Tailor HTML receipts and Chrome-generated PDFs passed.
- Only browser console error: unrelated `/favicon.ico` 404.
- First registry validation detected two remaining related helpers; they were
  removed. The first focused run found preset-width behavior and a repeat-order
  test precondition; both were corrected before the final passing run.
- The native OS print dialog, physical printing and live deployment were not tested.

Browser evidence and PDFs: `/tmp/nx-component-browser/`.
Final Odoo log: `/tmp/nx-remove-component-tests-final.log` in the Odoo container.

Run focused checks from the repository:

```sh
node --experimental-vm-modules --test nx_tailoring_management/tests/js/*.test.mjs
```

Run the upgrade only against the intended, backed-up database:

```sh
docker compose exec -T odoo odoo -c /etc/odoo/odoo.conf \
  -d DATABASE_NAME -u nx_tailoring_management --no-http --stop-after-init
```

The live database name must be supplied before applying this migration to a live
database or restarting its service.
