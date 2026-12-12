# Client installation guide — First Official Client Release

Technical version **19.0.2.0.42**, Odoo 19 Community Edition. Author NerithonX Technologies; Developer/Maintainer Sangar; company NerithonX Technologies (Pvt.) Ltd.; LGPL-3. No deployment is performed by this guide.

1. Verify package checksum and extract the top-level `nx_tailoring_management` directory into the approved custom addons path. Keep all assets, fonts/licenses, tests, data, security and migrations. Do not rename the module directory.
2. Use the target Odoo19-supported Python/PostgreSQL stack and working PDF renderer; tested baseline is Community 19.0-20261015/PostgreSQL15. Verify the actual target build; generic older README Python minimums are not runtime certification.
3. Required Odoo apps: base, contacts, account, point_of_sale. lxml is supplied by Odoo. BeautifulSoup is no longer required by this module. No international phone library is required by the Pakistan-only input.
4. Provision separate DB credentials and persistent filestore; configure addons_path and data_dir. The development Compose file has no explicit persistent Odoo data volume; do not reuse that limitation for client deployment.
5. Test first on a NEW empty isolated database:

```sh
odoo -c /path/to/odoo.conf -d nx_client_fresh_test -i nx_tailoring_management --test-enable --test-tags /nx_tailoring_management --stop-after-init
```

6. Configure company name/logo/country/accounting currency, accounting chart/taxes, company-specific new-order tailoring currency/rates, sales journal and a valid cash/bank Automatic Receipt Journal with one manual incoming method and receipt account. Do not change company accounting currency through tailoring settings.
7. Assign Tailoring User/Manager roles and separate required Accounting/POS roles. Register tailors/cutters, review nine seeded garment types, measurements/groups/profiles, styles/translations and garment guide images. Do not assume customer additions or a configured guide already exist.
8. Check customer registration and Pakistani mobile typing/paste, prices/custom amount, measurements/fractions/history, style persistence, cutting-before-stitching, payments, safe reset/deletion and all receipt copies. Use actual role/company accounts and physical printer.
9. Complete the deployment checklist and acceptance sign-off before any client production operation. No staging approval substitutes for production authorization.

The first release retains internal upgrade history. Its technical version must not be lowered to 19.0.1.0.0 on an installed higher-version database. Customer/counter copies exclude measurements/designs; Tailor Copy contains them. PDF paper is 80×350mm; browser content-height handling is separate.
