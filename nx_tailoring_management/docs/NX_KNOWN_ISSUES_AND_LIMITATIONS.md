# Known Issues And Limitations

Candidate `19.0.2.0.42`, Odoo 19 Community. Documentation-only audit on 2026-11-15; approved uncommitted source repairs preserved. No production access, commit or push.

## Deployment recommendation

**READY FOR STAGING**, subject to controlled isolated restoration and acceptance; **not approved for production**. Passing tests do not establish that a different target database, printer, localization or runtime is safe.

| Priority | Confirmed issue or risk | Evidence/location | Recommended action |
|---|---|---|---|
| Critical deployment gate | Target production-like snapshot/backup restore not accepted | staging checklist; no production DB identified | Demonstrate paired DB/filestore restore in isolated staging before rollout |
| High coverage gap | Restored source has zero historical payment records | release report: 20 orders/11 moves/26 ledger lines; payment count 0 | Restore representative real historical payments/reconciliations; compare original IDs/amounts/links |
| High infrastructure risk | Compose has no explicit Odoo data/filestore volume | parent workspace `compose.yaml` (outside module) | Capture filestore before recreate; provision persistent staging volume, restore-test; separate approved infrastructure change |
| High migration gate | Duplicate active invoices stop `.42` upgrade by design | `.42/pre-migrate.py`, account_move unique index | Review duplicates with accounting owner; never delete historical invoices automatically |
| Medium confirmed wizard defect | `garment_line_id` is exposed but not used by `action_print_receipt`; selected garment can be ignored and all garments printed | `wizard/tailoring_receipt_wizard.py`, `models/tailoring_order.py:action_print_tailor_receipt` | Separately approve passing the selected authorized line to printing and add a wizard regression; no repair applied |
| Medium print acceptance | Modern long lists can put signatures/footer on page two; Classic roll has unused lower space | actual prior PDF inspection; report paperformat 80×350 mm | Physical-device and business acceptance, or separately approved layout repair |
| Medium documentation/runtime distinction | PDF paper height is fixed 350 mm; browser print uses content measurement | report paperformat versus controllers/main.py | Do not promise universal dynamic-height PDF printing |
| Medium financial presentation | PKR preset captions on foreign-currency orders | stitching price widget | Currency-aware caption repair requires approval; historical amounts remain untouched |
| Medium legacy access risk | Null-company permissive legacy rules; shared contacts/catalogs | security rule domains; customer history/profile access | Review source data and shared-contact policy; strict audit/profile rules do not make all master records private |
| Medium operations risk | Residual nonfinancial broad exception handlers and privileged delivery overrides | measurement_template.py, fabric_management.py, tailoring_tailor.py, order workflow | Investigate targeted failure paths; do not change security or business policy in a documentation pass |
| Environment-dependent current rerun | Isolated visual test-server launch approval review timed out twice | Current documentation pass | Fresh browser/PDF rerun remains outstanding; prior evidence retained separately |
| Environment-dependent | Physical printer and Enterprise/Odoo.sh target not executed | local Community 19 evidence only | Follow acceptance checklist and target build tests |
| Not implemented / stale marketing text | The former ZIP claim was removed from the manifest description during release preparation; no ZIP response/action or ZipFile call exists; Print All 3 returns browser HTML | controllers/main.py; tailoring_order.py unused zipfile import | Document actual browser/PDF behavior; do not promise ZIP delivery |
| Not implemented | Durable offline tailoring writes/payments and POS sale synchronization | server RPC architecture; POS navigation only | Separate architecture approval needed; do not infer support from POS offline mode |
| Licensing limitation | Jameel font not bundled/licensed here | typography assets/notices | Approved Noto Nastaliq Urdu fallback used; replace only with verified licensed asset |

No new source repair is applied here. Approved currency/company/history/invoice/reset fixes remain in the candidate; they do not retroactively reconstruct already-corrupted currency data. Historical inconsistencies require authorized financial review. Report confirmed defects with method/file/reproducer before requesting any repair.
