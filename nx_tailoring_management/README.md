# NX Tailoring Management System — First Official Client Release

NerithonX Technologies (Pvt.) Ltd. Tailoring orders, garment measurements/designs, workshop cutting/stitching, customer histories and standard Odoo Accounting receipts/invoices.

**First Official Client Release — technical version 19.0.2.0.42.** Version and migration retention approved by the owner. Technical acceptance remains READY FOR STAGING; production approval is withheld. No commit, push or deployment is performed by release preparation.

## Project Information

| Item | Value |
|---|---|
| Product | NX Tailoring Management System |
| Company | NerithonX Technologies (Pvt.) Ltd. |
| Author (unchanged) | NerithonX Technologies |
| Developer | Sangar |
| Maintainer | Sangar |
| Platform | Odoo 19 Community Edition |
| Module version | 19.0.2.0.42 |
| License | LGPL-3 |
| Website | https://nerithonx.com |

## Client handover guides

- [Installation and configuration](docs/CLIENT_INSTALLATION_GUIDE.md)
- [Upgrade, backup, rollback and support](docs/CLIENT_UPGRADE_MAINTENANCE_GUIDE.md)
- [Approved versioning decision](docs/FIRST_CLIENT_VERSIONING_DECISION.md)
- [Every migration and retention decision](docs/FIRST_CLIENT_MIGRATION_REVIEW.md)
- [Package cleanup and final verification](docs/FIRST_CLIENT_RELEASE_VERIFICATION.md)
- [Client deployment acceptance checklist](docs/FIRST_CLIENT_DEPLOYMENT_CHECKLIST.md)

## Documentation

1. [Complete feature inventory and status matrix](docs/NX_MODULE_COMPLETE_FEATURE_INVENTORY.md)
2. [Functional/technical architecture, full inspected tree, migration and method indexes](docs/NX_TECHNICAL_ARCHITECTURE.md)
3. [Database models, every custom field declaration and relationships](docs/NX_DATABASE_MODEL_REFERENCE.md)
4. [User roles, ACLs, company rules and backend security audit](docs/NX_SECURITY_AUDIT.md)
5. [Normal and exceptional business workflows](docs/NX_WORKFLOW_DOCUMENTATION.md)
6. [Testing and regression report](docs/NX_TESTING_AND_REGRESSION_REPORT.md)
7. [Known issues and limitations](docs/NX_KNOWN_ISSUES_AND_LIMITATIONS.md)
8. [Installation, configuration, upgrade and production acceptance checklist](docs/NX_PRODUCTION_DEPLOYMENT_CHECKLIST.md)
9. [Detailed staging backup/restore, historical comparison, printer tests and Git commands](docs/STAGING_DEPLOYMENT_CHECKLIST.md)

## What is implemented

- Multiple garment lines, sequential order references, customer identity/search and Pakistani `0300-0000000` phone input.
- Nine seeded garment types (five Gents, four Ladies); customer configuration can add more. Classic is functional for Shalwar Kameez Gents, Waistcoat, Coat, Shirt and Pant. Modern remains available; mode/language are independent.
- Configured measurements/groups/templates, active-category required validation, fractions/decimals, separate free-text notation, explicit history loading and customer measurement revisions.
- Garment-specific style choices, Urdu/English labels, reference images and configurable measurement guides.
- Fabric source/catalog/dimensions and workshop assignments; material information optional, cutting confirmation mandatory before stitching; append-only cutting audit.
- 2200 new-line stitching default, presets/custom prices, quantities, automatic blur/Enter receipts using Accounting, UUID duplicate prevention and company-scoped new-order currency defaults.
- Guarded cancellation/reset/deletion with accounting reversal and audit retention. Resetting eligible work requires fresh cutting confirmation.
- Counter/Customer/Tailor receipts, print all/browser/PDF; measurements/designs on Tailor Copy, with logo and licensed Urdu fallback font. PDF paper is **80×350mm**, 2mm margins, 90 DPI; browser content-height handling is separate.
- POS dashboard/Stitching navigation under POS permissions; this does not synchronize tailoring sales/measurements into POS or provide offline ERP writes.

## Installation and testing

Manifest dependencies: `base`, `contacts`, `account`, `point_of_sale`. Use the exact target Odoo19 runtime and declared addon paths. Accounting chart/journal/method/receipt-account setup is required; Tailoring Manager does not automatically grant Accounting permissions.

```sh
# Disposable empty database only:
odoo -c /path/to/odoo.conf -d nx_tailor_fresh_test -i nx_tailoring_management --test-enable --test-tags /nx_tailoring_management --stop-after-init
# Restored previous-version database + matching filestore only:
odoo -c /path/to/odoo.conf -d nx_tailor_upgrade_test -u nx_tailoring_management --test-enable --test-tags /nx_tailoring_management --stop-after-init
# From repository root:
NODE_OPTIONS=--experimental-vm-modules node --test nx_tailoring_management/tests/js/*.test.mjs
```

Physical printer output, historical real payment coverage and any different Enterprise/Odoo.sh environment require acceptance. Review the testing report for current executed results; do not treat feature presence or old summaries as proof of deployment readiness.

Historical [initial audit](docs/PRODUCTION_READINESS_AUDIT.md), [release investigation](docs/RELEASE_BLOCKER_INVESTIGATION.md) and [original failure matrix](docs/RELEASE_FAILURE_MATRIX.md) are retained as dated evidence. Older `doc/`, `docs/` and `MEASUREMENT_SYSTEM.md` notes may describe previous versions; use the source-backed references above for this candidate. Licensing: manifest LGPL-3 plus bundled third-party asset/font notices.

## Release, migration and support policy

This is the first official client release despite its earlier internal development version history. Keep 19.0.2.0.42 for installed databases and retain the complete migration history; do not downgrade to 19.0.1.0.0. Fresh installations receive current schema/data; upgrades run only applicable migration versions. Future releases must preserve historical data and increase technical version where upgrade changes are required.

Developer/Maintainer Sangar provides maintenance through NerithonX Technologies (Pvt.) Ltd. and https://nerithonx.com. Support scope and response commitments are agreed separately; no unverified SLA is advertised. See the client guides for configuration, permissions, backups, troubleshooting and rollback.

## Client configuration and daily workflow

Review company identity/logo, accounting setup, garment products, measurement templates/groups, styles/translations and guide images before use. Configure tailors, cutters and the Automatic Receipt Journal. Gents, Ladies and Both departments are supported; the five implemented Gents Classic layouts and Modern use the same order/garment lines.

Register/select customer → create order and garment lines → enter measurements/designs → assign tailor/cutter and optional fabric details → confirm cutting → start Stitching → mark Done → settle the balance → deliver. Draft invoices may be created earlier automatically; invoicing is not restricted to the last step. Reset and deletion require authorized guarded workflows and retain audit history.

## User roles

Tailoring User supports front-desk order/customer operations under record rules; it does not grant unrestricted master configuration, order deletion or cutting-history edits. Tailoring Manager manages configuration/workshop and eligible reset/deletion actions without becoming a system administrator. System Administrator has broader administration rights. Accounting and POS permissions are separate; protected financial operations require the appropriate standard Odoo access.

## Accounting and payment handling

Financial Breakdown contains Order Total, Total Amount Paid, Advance Received, Amount Received Now and Remaining Balance. A completed positive received amount registers through standard Accounting on blur/Enter, with receipt-token duplicate protection and reconciliation checks. Failed registration retains the entered amount without falsely increasing paid totals. Negative payments and unsupported overpayments are blocked. Initial advances and later partial payments retain their accounting history.

Configured tailoring currency applies to new orders per company; historical order and company accounting currencies are preserved. Authorized deletion reverses eligible posted invoices through Accounting while retaining payments/audit and may create customer credit; it is not a cash refund. Unresolved accounting restrictions block deletion safely.

## Known handover limitations

Production-like historical-payment acceptance and physical printer testing remain required. Long Modern printouts can move signatures/footer to another page, and fixed-height Classic PDFs can leave unused lower space. Noto Nastaliq Urdu is the licensed fallback; Jameel Noori Nastaleeq is not bundled. The receipt wizard's garment selector is not applied by its print action and remains a documented issue pending a separate repair. ZIP receipt export, offline tailoring writes and POS sales synchronization are not advertised as implemented. Full details and acceptance gates are in the linked known-issues and deployment documents.
