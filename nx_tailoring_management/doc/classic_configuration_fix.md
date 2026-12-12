# Classic configuration and layout verification

Verified on 12 November 2026 against Odoo 19 in the isolated database
`nx_classic_test_20261110`. Production records were not changed.

## Root causes and changes

Classic rows previously assumed the starter measurement group. A valid selected
profile using the same definition in another configured group therefore produced
missing inputs, despite having applicable measurement records. The schema also
did not depend on the selected profile, so profile switches could retain stale
identities. Repeated error rows made the cards unnecessarily tall.

`models/classic_interface.py` now resolves each existing Classic role against the
line's actual configuration, including its template-entry identity. Known starter
components retain their identity; a different component is used only when the
configured definition matches uniquely. Free-text labels are never used to guess
measurement meanings. Missing or ambiguous definitions produce specific errors.
Historical starter records retain their previous Classic classification.

`models/department_measurement.py` compares persisted origin IDs when validating
profiles on draft/onchange records. Active, assigned, department-eligible profile
requirements remain enforced; unassigned and inactive profiles remain rejected.

`static/src/js/style_editor.js` matches resolved keys and template entries so an
old profile's record cannot supply the new profile's input. The XML distinguishes
loading from genuinely missing configuration. Modern and mode-switch handlers
were not changed. The only CSS adjustment widens Pant's caption column slightly
and allows long captions to wrap, retaining a separate gap before radio controls.
No global layout rewrite, measurement data migration, report edit, or security
bypass was introduced. The module version is `19.0.2.0.25`.

## Executed verification

- Upgraded the isolated database and reloaded browser assets.
- Reproduced six missing Pant rows in Chrome using a valid alternate configured
  group. After the fix, all six rows and twelve inputs loaded. Switched profiles
  through the real form, saved, and checked that values and record IDs survived.
- Inspected actual Chrome screenshots for Shalwar Kameez, Waistcoat, Coat, Shirt,
  and Pant. Their configured guides and respective 19/16/18/8/12 inputs appeared.
- Checked each garment in Urdu and English at widths 1600, 1280, 1024, 430, and
  375 pixels: 50 language/viewport combinations. Desktop cards had aligned tops
  and equal heights; smaller layouts stacked without horizontal overflow. Guides
  preserved their aspect ratios and remained within the 420-pixel height bound.
- Verified Pant's five exact category captions and at least a 15-pixel separation
  from their option areas. Existing English options were retained.
- Switched Classic to Modern and back for all five garments and checked unchanged
  measurement values. Switched all five garments within one order, then returned
  to Pant: correct fields, saved fractions and configured guides loaded each time.
- Browser responsive checks reported no severe console errors.
- Odoo `TestClassicInterface`: **17 passed, 0 failures, 0 errors**. Includes
  selected-profile mapping, rejection of label-based guesses, persistence,
  history/repeat and existing report-rendering coverage.
- Node Classic and measurement-input checks: **11 passed** (7 + 4).
- Python/XML syntax, JavaScript parsing and `git diff --check` passed.

## Reproduction commands

From the Docker workspace, using a disposable test database:

```sh
docker compose exec -T odoo odoo -c /etc/odoo/odoo.conf \
  -d nx_classic_test_20261110 -u nx_tailoring_management --no-http \
  --http-port=8077 --gevent-port=8078 --stop-after-init --test-enable \
  --test-tags /nx_tailoring_management:TestClassicInterface
```

From the addon repository:

```sh
node nx_tailoring_management/tests/js/classic_interface.test.mjs
node nx_tailoring_management/tests/js/measurement_input.test.mjs
```

Before/after browser captures are local artifacts at
`/tmp/pant-config-error-before.png` and `/tmp/pant-config-error-fixed.png`.
Other garment captures use `/tmp/classic-config-fixed-<garment-id>.png`.

## Deployment and limits

Upgrade `nx_tailoring_management` and refresh assets in the target environment.
Its production database was not inspected or upgraded. A genuinely incomplete or
ambiguous profile still requires correcting its configuration; the interface will
not invent a field or conceal the problem. No new PDF visual comparison was made
for this task; QWeb/report source and printing workflows were left unchanged.
