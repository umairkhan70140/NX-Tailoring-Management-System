# Disposable tailoring test-record cleanup — administrator runbook

This is a separately authorized manual procedure, not a Cancel Order side
effect, uninstall hook, RPC shortcut or production cleanup action. No new
cleanup button or automatic permission bypass is introduced.

## Authorization and evidence gate (before any write)

1. Obtain explicit approval naming the disposable database, local/container
   endpoint, exact order/invoice IDs, backup path and administrator. Database
   naming alone is not proof of isolation. Verify its server/port and Docker
   database connection against the approved copy; exclude live local, production
   and Odoo.sh databases. Take and verify its database/filestore backup.
2. Require `base.group_system` plus normal write/unlink ACLs. Show the order,
   invoices, stages, every discovered dependency and intended operations. Require
   a separate explicit confirmation of those IDs. Do not proceed from a search
   result or wildcard match. Stop on any uncertain classification.
3. Inspect both `order.invoice_id` and every `account.move.tailoring_order_id`.
   State `cancel` is insufficient: require `posted_before=False`, state draft or
   cancel, an invoice document (not a journal entry), no inalterable hash/secure
   sequence, no payment/reconciliation, no originating payment, bank statement,
   POS, stock valuation, opening balance, reversal or cash-basis relationships.
   Check payment transactions, journal items and partial/full reconciliations,
   including inbound references to the invoice's journal items.
4. Run Odoo's `_check_fiscal_lock_dates()` and all installed module guards under
   the acting administrator. Reject fiscal, tax, hard-locked or exception-dependent
   periods even if an administrator could normally override a lock. Do not use
   lock overrides, sequence-gap bypasses or `force_delete` contexts. Review the
   actual company lock fields and their effective dates in this registry.
5. Verify it was never issued, sent, reported, exported, sealed or included in an
   accounting/audit process. Inspect chatter/attachments, sending/EDI evidence,
   report execution/audit records and any installed accounting addon extensions.
   Missing evidence of reporting is not proof it was unreported. If this cannot
   be established from the approved fixture provenance, retain/archive it.
6. Review `_deletion_blocking_reasons()` on the order. Only the links to the
   specifically approved disposable invoices may be resolved by this procedure.
   No advances, delivery history, fabric receipt/cutting/consumption/returns,
   workshop work, POS/stock references, saved/shared measurement history or other
   protected dependencies are permitted. Assignment of a tailor alone is not work.
7. **Any `tailoring.order.reset.log` stops cleanup.** Its required order FK is
   RESTRICT and the audit record is retained. This includes normal successful
   cancellations and resets. Do not detach, anonymize, delete or rewrite these
   logs. Archive the order. A cancelled legacy fixture without a management log
   still needs verified fixture provenance and every other check above.

## Inventory every reference, not only restrictive ones

Run this read-only query on the approved copy, first for the order and invoice,
then recursively for their dependent journal items and garment lines:

```sql
SELECT conrelid::regclass AS referencing_table, conname,
       pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE contype = 'f'
  AND confrelid IN ('tailoring_order'::regclass, 'account_move'::regclass,
                   'account_move_line'::regclass, 'tailoring_order_line'::regclass)
ORDER BY conrelid::regclass::text, conname;
```

For every returned FK, inspect the referencing rows for the exact target IDs.
This includes CASCADE and SET NULL references: they can otherwise silently lose
history. Classify each against explicit approval; unknown references stop cleanup.
Also inspect ORM Reference fields and generic `res_model/res_id` links (mail,
attachments, activities, audit/report evidence), which PostgreSQL FKs do not list.

Verified main-only Odoo 19 schema includes:

- `tailoring_order.invoice_id -> account_move`: RESTRICT.
- `account_move.tailoring_order_id -> tailoring_order`: RESTRICT.
- `tailoring_order_reset_log.order_id -> tailoring_order`: RESTRICT.
- order lines and transient wizards: CASCADE; fabric's related order link: SET NULL.
- invoice lines/statement lines and payment relation tables: CASCADE.
- payment, POS, stock, reversal/cash-basis and company-opening links: SET NULL or
  CASCADE. These must be reviewed as business references, never treated as harmless
  because their SQL deletion behavior would permit deletion.

This inventory must be repeated in the actual authorized environment: additional
accounting modules can add constraints, evidence and unlink hooks.

## Transactional ORM sequence — only after all gates pass

Use a fresh administrator-owned ORM transaction. Lock and revalidate the exact
order, garment/fabric records, invoices and dependent rows before changing links.
No other process may mutate the approved copy during this controlled operation.
Keep all steps in one transaction/savepoint, never commit between them:

1. Retain the exact approved invoice recordset in memory. Snapshot the identifiers
   for the external cleanup report; do not create a deletable order audit log.
2. `order.write({'invoice_id': False})` — clear only the forward reference on this
   proven disposable order. Do not clear `account.move.tailoring_order_id` or
   alter any other order that references an invoice. Such an additional order is
   a blocker unless separately reviewed and authorized.
3. `approved_invoices.unlink()` — normal Odoo ORM, no sudo/uninstall/force flags.
   Its supported unlink hooks remove eligible draft invoice lines and the reverse
   order reference disappears with the eligible invoice. Do not run SQL DELETE.
4. Re-run order deletion blockers. If any remain, raise and roll back the entire
   transaction, restoring the forward link and invoices as well.
5. `order.unlink()` — normal administrator ORM guards remain active.
6. Verify exact approved records alone were removed; required audit/payment/
   posted accounting records are unchanged. Commit once only after verification.
   On any exception roll back everything; never catch and commit partial cleanup.

Do not change invoice state just to make unlink succeed. Do not enable a cleanup
context flag that bypasses production protections. Archive is the fallback.

## Audit design and approval

No schema/FK change is required for the conservative procedure above. Deleting an
order with mandatory audit history is deliberately unsupported. A future design
could retain an immutable audit snapshot (original order ID/reference, company,
actor, timestamps, reason and prior state) independently of a nullable live-order
link. This requires separately approved retention/security policy, a backfill and
migration tests before changing the required RESTRICT relationship. It is not
implemented or approved by this runbook.
