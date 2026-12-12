# Staging deployment checklist — candidate 19.0.2.0.42

Prepared 2026-11-15. Authorization: preparation for **staging only**. No deployment, commit, push, merge, production-data change or production backup was performed for this checklist. Commands below are instructions for a later approved operation.

## 1. Reviewed candidate and change boundaries

Repository: `/home/sangar/odoo19-docker/custom_addons/nx_tailor_managment_system`.
Baseline: `dev`, `a7c376d410d2411ecc9f9f4c1345036701758bff`; manifest `19.0.2.0.42`. Candidate remains a dirty working tree: HEAD alone does not identify its contents. Preserve untracked migrations/tests/docs when packaging it.

Reviewed changes comprise 30 tracked files plus eight previously untracked files (before adding this checklist/README link). Exact prior inventory and test evidence: [release report](RELEASE_BLOCKER_INVESTIGATION.md). Every original test failure: [failure matrix](RELEASE_FAILURE_MATRIX.md).

| Approved repair | Included implementation | Review outcome |
|---|---|---|
| Currency/history preservation | `__init__.py`, `models/res_config_settings.py`, `models/tailoring_order.py`, settings view | Removed bulk historical currency rewriting and company-currency mutation. New orders use company-scoped defaults; saved order company/currency cannot be reassigned. Removing the currency compute is intentional, preserving its existing stored column. |
| Customer financial summaries / invoice company | `models/customer_history.py`, `models/tailoring_order.py` | Explicit currency conversion; company-correct invoice creation; repeat orders retain company and convert new prices. No posted amounts rewritten. |
| Explicit history loading | `models/measurement_value.py`, `static/src/js/style_editor.js` | Flush local drafts, enable filled optional rows only on explicit history application, preserve current entered values. |
| Scoped customer history/profile discovery | `models/customer_history.py`, `models/customer_measurements.py` | Rule-filtered source searches; no cross-company sudo scan creating hidden revisions. |
| Invoice uniqueness | `models/account_move.py`, migration `.42/pre-migrate.py` | Partial unique index; cancellation flushed before replacement; duplicate preflight SELECTs and stops, never repairs invoices. |
| Audit company isolation | security rule and `.42/post-migrate.py` | Unknown-company orphan logs retained but hidden; no guessed reassignment. |
| Append-only cutting history | fabric model and ACLs | Direct edits/deletes/forged creation blocked; legitimate actions append entries; authorized order deletion retains snapshot. |
| Audited reset | order/fabric models, wizard warning | Eligible Stitching/Cancelled resets retain history and append reopening; reconfirmation required; Staff/forged flags denied; financial/stock/Done/Delivered protections retained. |
| Release blockers | fabric applicable-row filter, garment related-field assessment, archived deletion wizard relation | Fix false blockers without deleting configuration, real cutting rows or archived orders implicitly. |
| Dependency repair | `controllers/main.py` | lxml replaces undeclared BeautifulSoup; page extraction retained with regression coverage. |
| Tests/docs/version | tests/imports, audit docs, manifest | Fixtures reflect approved business rules; negative security/accounting checks retained; `.42` version and migrations included. |

No tracked files, print templates, measurement definitions, phone/payment handlers, pricing implementation, POS assets or SCSS were deleted/rewritten in this candidate. The large test diff changes obsolete deletion prohibitions to confirmed deletion with audit retention, supplies actual cutting confirmations and explicit accounting fixtures, and corrects default-price/configuration expectations. It is not permission to bypass production validations. No unrelated functionality removal was identified by this review; target-data acceptance remains necessary.

## 2. Evidence already obtained versus outstanding gates

- [x] Actual Odoo 19 Community `19.0-20261015` and PostgreSQL 15: fresh installation **430/430**, restored v34 upgrade **430/430**, zero failures/errors.
- [x] Final order-fixture correction on restored upgrade: 10/10; JavaScript 20 files passed; static Python/XML/JS/assets/ACL and whitespace checks passed.
- [x] Browser checks: five Gents garments, Classic/Modern × Urdu/English, stable fractions; cutting/reset/reconfirmation; automatic payments; Pakistani phone editing; archived deletion confirmation and evidence retention.
- [x] 28 PDF previews generated; embedded Noto Nastaliq Urdu verified.
- [ ] Independently approve and identify the exact candidate commit and target staging platform.
- [ ] Restore an approved recent real-world snapshot, including historical payments and matching filestore, in a separate staging environment.
- [ ] Complete target Enterprise/Odoo.sh, role/company, physical printer and business-owner acceptance.

Existing logs/PDFs/scripts in `/tmp` are temporary evidence. Copy them to restricted durable release storage with checksums before cleanup; do not commit customer dumps, secrets or PDFs containing personal data to Git.

## 3. Source, database and filestore backup procedure

Assign an operator, owner, secure backup destination and rollback decision-maker. Record source DB/version, snapshot UTC time, company IDs/currencies, PostgreSQL/Odoo/Python/wkhtmltopdf versions, image digest, installed addons/revisions and config fingerprint. Protect credentials separately; never print them into logs or put them in Git.

**Current infrastructure finding:** `compose.yaml` declares a PostgreSQL data volume but no explicit Odoo `/var/lib/odoo` volume. Do not rely on container writable layers or unnamed-volume retention. Capture the actual configured `data_dir` and filestore before container recreation. Provision persistent staging storage and demonstrate restore. No Compose configuration was changed here.

Source backup example (run only after choosing an existing secure destination; keep it outside the repository):

```sh
cd /home/sangar/odoo19-docker/custom_addons/nx_tailor_managment_system
umask 077
NX_BACKUP_DIR='/secure/approved/nx-release-backup'
mkdir -p "$NX_BACKUP_DIR"
git status --porcelain=v1 > "$NX_BACKUP_DIR/git-status.txt"
git rev-parse HEAD > "$NX_BACKUP_DIR/base-sha.txt"
git bundle create "$NX_BACKUP_DIR/repository.bundle" --all
git bundle verify "$NX_BACKUP_DIR/repository.bundle"
git diff --binary HEAD > "$NX_BACKUP_DIR/tracked-working-tree.patch"
git ls-files --others --exclude-standard > "$NX_BACKUP_DIR/untracked-files.txt"
tar --exclude='./.git' --exclude='*/__pycache__' -czf "$NX_BACKUP_DIR/source-working-tree.tar.gz" .
sha256sum "$NX_BACKUP_DIR/repository.bundle" "$NX_BACKUP_DIR/source-working-tree.tar.gz" "$NX_BACKUP_DIR/tracked-working-tree.patch" > "$NX_BACKUP_DIR/source.sha256"
```

The bundle contains committed refs; the tar is necessary for the actual dirty/untracked candidate. Also preserve all dependency addon sources, the exact runtime image and configuration/secrets through secure operations storage. After an approved release commit, record its SHA and tree ID as the deployment identity. Verify tar contents and extract into a new scratch directory; compare checksums, run syntax checks there and validate the Git bundle. Do not restore over the current checkout.

Use a pre-existing approved DB/filestore export for this preparation. Any live-production write freeze or backup operation needs separate scheduling/authorization. For a consistent future snapshot, stop all writers (HTTP workers, cron, queue workers and external integrations), take a custom-format database dump AND matching filestore in the same freeze, verify both, then resume. `pg_dump` alone cannot make a separately changing filestore consistent.

Commands below assume an **isolated staging Compose stack**, not the current production service. Set the approved source-clone DB explicitly; do not infer it from a familiar name:

```sh
NX_STAGE_COMPOSE='/absolute/path/to/isolated-staging/compose.yaml'
NX_SNAPSHOT_DB='nx_staging_source_clone'
NX_STAGE_DB='nx_staging_upgrade_20261115'
# NX_BACKUP_DIR remains the restricted off-repository destination above.
docker compose -p nx-staging -f "$NX_STAGE_COMPOSE" exec -T db pg_dump -U odoo -Fc "$NX_SNAPSHOT_DB" > "$NX_BACKUP_DIR/database.dump"
# Confirm this path from the staging Odoo configuration before using it.
docker compose -p nx-staging -f "$NX_STAGE_COMPOSE" exec -T odoo tar -C /var/lib/odoo/.local/share/Odoo/filestore -czf - "$NX_SNAPSHOT_DB" > "$NX_BACKUP_DIR/filestore.tar.gz"
sha256sum "$NX_BACKUP_DIR/database.dump" "$NX_BACKUP_DIR/filestore.tar.gz" > "$NX_BACKUP_DIR/data.sha256"
sha256sum -c "$NX_BACKUP_DIR/data.sha256"
pg_restore --list "$NX_BACKUP_DIR/database.dump" > "$NX_BACKUP_DIR/dump-contents.txt"
tar -tzf "$NX_BACKUP_DIR/filestore.tar.gz" > "$NX_BACKUP_DIR/filestore-contents.txt"
```

Execute only against the identified isolated clone. If its DB user/data directory differ, resolve those values first. A successful listing/checksum is not a demonstrated restore. Create a **new empty** database with `createdb`, restore using `pg_restore --exit-on-error --no-owner --no-acl`, and extract the filestore into scratch storage, then copy the source DB directory to the configured filestore directory named **exactly** after the restored DB. Set the Odoo runtime UID/GID, count/hash files, and start only the isolated server. Never replace an existing DB or use `--clean` as a shortcut.

## 4. Production-like staging upgrade sequence

1. [ ] Use a separate host/project, DB role, DB server/volume, Odoo data volume, domain and secrets. No production DB connection, filestore mount or writable production addon mount. Restrict network access.
2. [ ] Match the intended Odoo 19 build/edition, PostgreSQL, Python, localization, Enterprise addons, dependency versions, wkhtmltopdf and resource limits. Pin runtime image digest, not only `odoo:19.0`.
3. [ ] Restore a recent approved DB plus matching filestore. Neutralize the restored copy before opening access: block outgoing mail/SMS/webhooks, external payment terminals/providers, delivery integrations, bank synchronization and fiscal services; pause cron/queues until reviewed. Neutralization must not write back to production.
4. [ ] Retain a pristine restored baseline and take a separate pre-upgrade staging backup. Record original installed module version. Check all intervening migrations, not just `.42`; same-version `-u` is not evidence that migration scripts reran.
5. [ ] Capture the pre-upgrade historical manifests in section 5 using read-only queries/export. Identify duplicate active `account_move.tailoring_order_id` links and null-company audit logs. Duplicates stop rollout for authorized manual review; no automated invoice deletion/correction.
6. [ ] Install the approved candidate SHA and complete addon dependency set. Verify manifest dependencies `base`, `contacts`, `account`, `point_of_sale`. lxml comes from Odoo's runtime; BeautifulSoup is no longer required by this module.
7. [ ] Stop staging workers/cron and run one upgrade worker. Preserve its full log and exit status. Investigate every unexpected ERROR/traceback, migration warning and disabled index; do not suppress them.
8. [ ] Repeat manifests **before** browser logins, customer profile reads or new fixtures can legitimately create revisions. Compare by original IDs; distinguish expected backup attachments/rule changes from unexplained historical changes.
9. [ ] Verify `.42` installed version, partial unique index definition/validity, strict audit company rule, immutable cutting history, and absence of the obsolete Fabric Component field/column. Verify its backup attachment when upgrading an affected older source.
10. [ ] Restart staging workers with updated Python/assets. Hard refresh browsers; test fresh login and assets without debug mode as well as debug. Re-enable only approved staging jobs/integrations with test credentials.
11. [ ] Run full suites on disposable siblings of this restored staging snapshot, including one empty fresh-install database. Do not pollute the historical-comparison clone with tests before its comparison.
12. [ ] Execute the functional/role/printer acceptance below. Document operator, date, expected/actual result, screenshots/logs and sign-off. Any unexplained monetary, measurement or attachment difference blocks acceptance.

Example upgrade command **inside the isolated staging stack**:

```sh
docker compose -p nx-staging -f "$NX_STAGE_COMPOSE" exec -T odoo /usr/bin/odoo -c /etc/odoo/odoo.conf -d "$NX_STAGE_DB" -u nx_tailoring_management --stop-after-init --max-cron-threads=0 --no-http
```

For disposable regression databases add `--test-enable --test-tags /nx_tailoring_management`; use `-i` only on a new empty fresh-test database. Execute JS from the repo root: `NODE_OPTIONS=--experimental-vm-modules node --test nx_tailoring_management/tests/js/*.test.mjs`. Expected current local baseline is 430 Python tests and 20 JS files; explain different target counts, failures or skips.

## 5. Historical-data verification and missing payment coverage

Take stable, sorted ID-keyed exports and SHA256 hashes, plus human-readable samples. Use a read-only DB transaction/connection; no ORM read that implicitly synchronizes customer profiles during baseline capture. Keep full comparison data encrypted, outside Git. Global sums alone are insufficient: compare every original row and its relationships, per company and currency.

| Dataset | Before/after fields and acceptance |
|---|---|
| Companies/orders | Company accounting currency unchanged; order ID/reference/company/currency/prices/advance/total, dates, state, customer and invoice links retained. New settings apply only to new orders. |
| Invoices/credit notes | Original move IDs, number, company, journal, partner, currency, dates, state, totals/residuals, reversal/origin/order links; no original posted move removed/relabelled. Separate declared computed-field changes from unexplained edits. |
| Payments | Original IDs, amount/currency/date, company, journal, state, partner, move IDs, receipt idempotency token and invoice/reconciliation links. Original payments must not duplicate or disappear. |
| Ledger/reconciliations | All original `account_move_line` IDs, move/account/partner/company/currency, debit, credit, amount_currency, residuals, full-reconcile link; `account_partial_reconcile` debit/credit IDs, amounts/foreign amounts/date and full-reconcile references. Trial balance and receivable balances per company/account/currency must agree. |
| Measurements/styles | Original garment/order/profile/revision IDs and links, definition/group IDs, sequence, selected/required flags, unit, numeric value, exact input text, second/third notation, mode/language, Classic-only slots, notes and style selections. Preserve quotes, punctuation, decimals and fractions byte-for-byte where stored as text. Compare profile revision count/content before explicit user actions. |
| Fabric/workshop/audit | Original fabric/garment links, assignments, status, cutting confirmations and immutable history actors/timestamps/notes retained. Only documented migration changes allowed; no historical confirmation invented. |
| Attachments | ID/name/model/res_id, mimetype, checksum, storage filename, company/access flags; verify each original physical file's SHA1 against stored checksum, including empty/missing cases. Check database-stored binaries too. Open actual customer images, guides, logos and archived/deletion evidence. New migration backup attachment must be separately identified. |

Prior restored audit coverage: 20 orders, 11 moves, 26 ledger lines and **zero historical payment records**; all financial fingerprints unchanged, 550 original stored attachments valid, one expected backup attachment added. This is a **coverage gap**, not proof that legacy payments are preserved. Synthetic payment/reconciliation tests and browser payments pass, but do not replace a real historical-payment restore.

Require a real approved snapshot containing initial advances, multiple partial/final payments, reconciled and outstanding invoices, refunds/credits, cancelled/draft payments, foreign-currency payments and multiple companies where those exist. First compare those records unchanged after upgrade. Then use new staging-only orders for blur/Enter registration, double-click/retry/idempotency, failure rollback, journal/company mismatch and overpayment tests. Never alter original snapshot payments merely to obtain a passing result. If no representative data exists, record the omitted scenario and require financial-owner acceptance of that limitation.

## 6. Functional and permission acceptance

- [ ] Staff, Manager, Administrator and restricted-company users each log in separately. Verify contacts permitted, fabric configuration restricted, history edit/delete restrictions, no cross-company orders/payments/profiles/logs and no unauthorized reset/deletion/RPC bypass. Accounting authorization is separate from tailoring manager status.
- [ ] All five Gents: required Classic versus Modern validation, optional empty fields, configuration changes, independent Urdu/English, values above 99, decimals and fractions; free-text secondary notation; save/reopen, history/repeat/templates without overwriting current values. Check existing Ladies configurations remain intact.
- [ ] New pricing default 2200; all presets/custom price and quantities; historical saved prices unchanged. Test invoice synchronization and successful/failed/retried payments; totals change only after accounting confirmation, advances retain historical meaning.
- [ ] Multi-line cutting: pending/in-progress blocks stitching; all confirmed allows it without mandatory material details. Audited reset appends reopening/history, retains assignments and finance, and requires reconfirmation. Done/Delivered/financial/stock reset blockers remain enforced.
- [ ] Authorized all-stage deletion on disposable orders: confirmation, cancel, audit/attachments retained, safe accounting reversal/credit, rollback on financial failure, no shared-customer/template loss. Do not delete historical acceptance samples.
- [ ] Search/autofill, Pakistani phone typing/paste/edit, customer profile/history, POS navigation, direct/batch print and modal close behavior work.

## 7. Physical printer and PDF acceptance

Existing known issues: long Modern Coat, Waistcoat and Shalwar Kameez examples produce two pages, with signatures/footer on page two; Classic fixed-height roll PDFs retain unused lower space. These were documented rather than redesigned. Obtain business/printer-owner acceptance or a separately scoped repair before production.

- [ ] Record printer model/firmware, driver/version, operating system, browser, actual roll width, margins, scaling and cutter settings. Verify selected Odoo paper format against the physical device; do not rely on stale README paper-size claims.
- [ ] Print Counter, Customer and Tailor copies in Classic and Modern, Urdu and English, covering every implemented Gents garment and representative Ladies garments; include shortest and longest orders/design notes and batch printing.
- [ ] Correct company logo/identity for each company; aspect ratio and Urdu font readable. Noto Nastaliq Urdu is the approved licensed fallback; licensed Jameel remains unavailable.
- [ ] Tailor measurements/designs visible; customer/counter measurement privacy respected; one combined box, no printed `in`, stacked numerator/bar/denominator for halves/quarters, quotes/apostrophes/secondary text preserved, no clipping or overlap.
- [ ] Financial/date/garment information matches saved records; language controls labels without changing values. Signatures, footer, page breaks and cutter feed/cut position usable; no unintended blank sheets or waste accepted silently.
- [ ] One click/duplicate-click prints/downloads once; cancel/retry and browser/PDF/physical paths tested. Attach representative physical scans/photos and PDFs to restricted acceptance evidence.

Physical printing has not been executed in this environment. PDF generation success does not certify thermal output.

## 8. Odoo 19 / Enterprise / Odoo.sh limits

Actual compatibility evidence is Community Odoo 19.0-20261015 + PostgreSQL 15 with real registry/install/upgrade, ORM, unique-index, assets, browser and QWeb/PDF checks. No runtime patch or new external Python package is required by the lxml replacement. The current manifest requires POS. Pin and retest the exact target Odoo 19 revision; do not use the README's generic Python minimum as a verified runtime requirement.

Enterprise addons/localization may add accounting lock dates, secured hashes, payment/credit behavior, report inheritance, permissions and assets. Verify those on the licensed target; the Community result is not Enterprise certification. Docker commands/volumes/ports are not Odoo.sh deployment instructions. On Odoo.sh, confirm branch stage/build settings, supported backup/restore and neutralization, module discovery in this nested repository, dependencies, build logs, workers/resources and PDF/font availability. Do not assume local `/tmp` scripts/artifacts or local containers exist there. Never classify the branch as production or promote/merge it to main as part of this task.

Other outstanding risks: actual target snapshot/version unknown; old inconsistent currency data needs manual financial review; duplicate invoices intentionally stop migration; strict rules hide unknown-company legacy audit logs without deleting them; residual nonfinancial exception handlers and privileged delivery overrides require operational review; PKR captions remain misleading for foreign-currency price choices; durable offline ERP writes/synchronization are absent. All-role manual acceptance and target-volume performance remain outstanding.

## 9. Separate staging Git branch — after explicit commit/push approval only

The commands below have **not** been executed. Approval to prepare staging is not approval to commit/push. Confirm the Odoo.sh/GitHub branch policy before push because CI/builds may start automatically.

```sh
cd /home/sangar/odoo19-docker/custom_addons/nx_tailor_managment_system
git status --short
git branch --show-current
git rev-parse HEAD
git diff --check
git fetch origin
git log --oneline --left-right dev...origin/dev
git branch --list 'staging/nx-tailoring-19.0.2.0.42'
git ls-remote --heads origin 'refs/heads/staging/nx-tailoring-19.0.2.0.42'
# Stop if dev moved/diverged, unexpected changes exist, or that branch exists.
# Do not pull/reset/rebase/overwrite to make the checks pass.
git switch -c staging/nx-tailoring-19.0.2.0.42
git add -- nx_tailoring_management
git diff --cached --name-status
git diff --cached --check
git diff --cached
# Confirm staged paths are only the reviewed module and contain no data/secrets.
git commit -m "Prepare NX Tailoring 19.0.2.0.42 for staging"
git status --short
git rev-parse HEAD
git push --set-upstream origin HEAD:refs/heads/staging/nx-tailoring-19.0.2.0.42
```

Use the reviewed base above; if remote dev has advanced, reconcile and re-review separately rather than silently omitting it. Keep dev/main unchanged by this sequence. Never force-push, merge into main or promote a production build. Creating a staging-targeted PR is a separate action; do not repurpose dev→main PR #6 as deployment approval.

## 10. Rollback and sign-off

For staging rollback, stop all staging writers/workers, preserve the failed-upgrade log and data snapshot, and restore the **paired** pre-upgrade DB and filestore into a new staging instance with the original code/runtime/dependencies. Do not run old code against an upgraded schema or downgrade the version string to rerun migrations. Verify hashes, registry and original financial/measurement samples before reopening staging.

Production rollback requires a separately approved maintenance plan, paired verified backups and reconciliation of any transactions accepted after the backup. No production rollback/deployment is authorized here.

Staging acceptance owners: technical lead (upgrade/logs/security), finance owner (historical payments/ledger/currencies), workshop owner (cutting/history/measurements), cashier (payments/search), printer owner (physical copies), and release owner (artifact identity/backup restore). Record all open issues and explicit accepted limitations. **Current decision: candidate suitable for controlled staging validation; staging deployment has not occurred and production approval remains withheld.**
