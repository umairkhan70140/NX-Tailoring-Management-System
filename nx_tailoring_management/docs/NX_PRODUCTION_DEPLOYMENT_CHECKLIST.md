# Production Deployment Checklist

Candidate `19.0.2.0.42`, Odoo 19 Community. Documentation-only audit on 2026-11-15; approved uncommitted source repairs preserved. No production access, commit or push.

## Current decision and authorization

**READY FOR STAGING. Production deployment is withheld.** This document is a future acceptance gate, not deployment authorization. No commit/push/merge, production upgrade or production data operation is performed.

Use [the detailed staging runbook](STAGING_DEPLOYMENT_CHECKLIST.md) for exact source backup, paired database/filestore snapshot/restore, checksums, isolated upgrade, data comparison, Git staging-branch commands and rollback procedures. Do not execute placeholder commands against production.

- [ ] Approve a reviewed immutable candidate commit/tree; include untracked `.42` migrations/tests/docs; preserve source bundle plus dirty working-tree archive before commit.
- [ ] Confirm actual target database/version, Odoo19 Community build, PostgreSQL/Python/wkhtmltopdf/localization/addons and persistent filestore path. Pin image/build.
- [ ] Obtain a consistent authorized database + matching filestore backup while writes are controlled; store encrypted off-container with checksums; prove restoration under a new isolated name.
- [ ] Neutralize restored mail/SMS/webhooks/payment-provider/bank integrations and cron; separate DB credentials, storage and domains. No write path back to production.
- [ ] Upgrade from the real previous version, exercising every intervening migration; stop on duplicate invoices, missing field/index/XML errors or unexplained logs. Same-version -u is not old-version migration proof.
- [ ] Compare every original invoice/payment/ledger/reconciliation, order company/currency/price, measurement/profile/style, cutting history and attachment before user reads/new fixtures. No unexplained changes/deletions.
- [ ] Close the historical-payment coverage gap using a representative approved snapshot; obtain finance-owner sign-off.
- [ ] Configure correct company currencies/rates, receipt journals/accounts/manual incoming methods and separate Accounting permissions. Never change company accounting currency through tailoring settings.
- [ ] Run fresh and restored suites, JS, static/asset/ACL checks and actual role/company browser workflows. Record pass/fail/skip/not-tested counts.
- [ ] Test Classic/Modern × Urdu/English for five Gents and representative Ladies; save/reopen/history/repeat/fractions/free-text notation; no overwritten values.
- [ ] Test cutting prerequisites/direct RPC, audited reset/reconfirmation, permitted cancellation, and authorized all-stage deletion on disposable orders, with financial rollback/retention.
- [ ] Physically print all copies and modes/languages on the actual printer, longest lists/notes, logo/font/fractions/privacy/signature/cutter/page breaks; accept or repair the known PDF pagination/waste issues.
- [ ] Validate target POS navigation permissions/session behavior; do not claim POS accounting/offline synchronization.
- [ ] Obtain technical, finance, workshop, cashier, security, printer-owner and release-owner sign-off on all remaining limitations.
- [ ] Approve a separate maintenance/rollback window and transaction reconciliation plan before any production operation.

## Rollback

Stop staging writers, preserve failed-upgrade evidence, restore the paired pre-upgrade DB and filestore into a new instance with matching old code/runtime/addons. Validate hashes/registry/accounts/attachments before reopening. Do not downgrade code against an upgraded schema or reset version strings. A future production rollback must reconcile any transactions accepted after the backup and requires separate authorization.

## Installation/configuration and troubleshooting

Install dependencies from manifest (`base`, `contacts`, `account`, `point_of_sale`), correct addons path and the module package; fresh -i and upgrade -u are distinct. lxml is supplied by the Odoo runtime; no undeclared BeautifulSoup dependency remains. Configure customers/garments/measurement templates/groups/guide images/styles, workshop staff, receipt journals and language through existing configuration menus. New orders default to Classic only for implemented Gents types; compatible Modern values share the same line data.

Missing measurements: inspect selected garment/profile/definitions, RPC response, category rules and asset cache; never hide configuration errors. Invoice/payment failure: inspect Accounting roles, company/journal/accounts/methods/rates and actual residual/reconciliation; do not fake paid totals. Cutting block: inspect every garment cutting record/cutter/confirmation, not material brand/source completeness. Migration block: preserve error and original data; no automatic history cleanup. PDF issue: verify report.url/access, font assets, company logo and actual 80×350mm format; browser measured-height output is distinct from PDF paper settings.
