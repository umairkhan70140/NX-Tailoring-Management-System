# Client upgrade and maintenance guide

First Official Client Release: **19.0.2.0.42**. Preserve all migration directories and existing customer/accounting history. Next source releases must use a higher technical version; never reset ir_module_module version fields or downgrade a .42 database.

Before upgrade: identify exact installed version, target company/localization/addon set and immutable source package hash; take a consistent database + matching filestore + source/configuration backup, protected off-container. Verify a restore under a NEW isolated name. Neutralize email/SMS/payment/bank integrations and cron. Detailed commands and rollback: STAGING_DEPLOYMENT_CHECKLIST.md.

Run one upgrade worker with other staging writers stopped:

```sh
odoo -c /path/to/isolated-odoo.conf -d nx_client_upgrade_test -u nx_tailoring_management --test-enable --test-tags /nx_tailoring_management --stop-after-init --max-cron-threads=0
```

Compare all original invoice/payment/ledger/reconciliation IDs and monetary/company/currency fields, order prices/advances, measurement text/notations/revisions, style choices, cutting history and attachment checksums. Review declared migration changes separately: phone formatting/backup, removed selector backup, known-company provenance and stricter rules. Do not accept unexplained historical differences.

Duplicate active invoices cause .42 preflight to stop; do not delete/reassign invoices automatically. .31 requires a valid private backup before its obsolete-column drop. .36 retains unsupported old phone strings rather than guessing. Unknown-company audit logs remain retained but inaccessible until ownership is established by authorized review.

For same-version metadata refresh, applicable old migrations do not replay. Future schema/data changes require a new version and explicitly tested migration. Never drop the database, change company accounting currency or directly delete posted payments/journal entries as maintenance.

Support contact: Sangar (Developer/Maintainer), through NerithonX Technologies (Pvt.) Ltd., https://nerithonx.com. No email, SLA or support entitlement is invented. Provide source/version/hash, Odoo build, sanitized logs and reproducible steps. Protect customer phones, measurements, financial exports and credentials; do not attach raw backups to Git issues.

Rollback uses paired pre-upgrade database/filestore AND matching old code/runtime in an isolated instance, with post-backup transactions accounted for before any separately approved production restoration. Never run old code against an upgraded schema.
