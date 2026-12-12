# Complete feature inventory

Audit date: 2026-11-15. Candidate `19.0.2.0.42`, uncommitted approved repairs over `a7c376d`. Documentation audit only: no business logic/test expectations changed. Source locations are relative to module root. Source inspection is not runtime proof; test evidence and limits are stated separately.

| Feature | Implemented | Tested | Source location | Issues |
|---|---|---|---|---|
| Customer identity, normalized phone/name matching, collision handling | Fully implemented and verified | Customer ID/history/phone suites; browser phone checks | models/customer_history.py; models/customer_phone.py; models/phone_utils.py; static/src/js/customer_phone_field.js | Pakistani 03xxxxxxxxx only; not international input |
| Order numbering, lines, quantities, dates, states | Fully implemented and verified | Order/kanban/line suites | models/tailoring_order.py; models/tailoring_order_line.py; data/tailoring_sequence.xml | Delivery/payment/cutting guards apply |
| Classic and Modern Gents layouts / independent language | Fully implemented and verified | Classic/selection suites; prior five-garment browser checks | models/classic_interface.py; models/shirt_classic.py; models/pant_classic.py; static/src/xml/style_editor.xml | Functional Classic for five Gents types only; other toggles are not Classic implementations |
| Configured measurements, templates/groups, optional/required category validation | Fully implemented and verified | Classic/selection/department suites | models/measurement_template.py; models/measurement_value.py; models/department_measurement.py | Configuration and Classic positional schema cooperate; not arbitrary fully dynamic Classic layouts |
| Explicit previous measurements and revision profiles | Fully implemented and verified | History/currency/JS tests | models/customer_measurements.py; models/measurement_value.py; static/src/js/style_editor.js | Explicit load preserves filled current values; profile read may create accessible revisions |
| Fractions, decimals, compact halves, free-text notation | Fully implemented and verified | Formatting/Classic/JS tests; prior browser and PDFs | models/measurement_value.py; models/classic_interface.py; static/src/js/gents_inch_parser.js; static/src/js/measurement_display.js | Focused typing remains text; stacked display on idle/blur/report; first numeric validation remains |
| Measurement guide configuration and image preview | Implemented but partially tested | Guide mapping/configuration suites | models/garment_type.py; static/src/js/style_editor.js | Each target database must contain correct garment image; no unrelated fallback |
| Style categories/choices/answers, translations and images | Fully implemented and verified | Style/Classic suites | models/style_option.py; models/style_order.py; data/style_option_data.xml | Reference image availability depends on configuration |
| Fabric catalogs, source, dimensions, allocation and summaries | Implemented but partially tested | Fabric catalog/management/summary suites | models/fabric_management.py; models/fabric_catalog.py; models/fabric_summary.py | Fabric information optional for stitching; not a complete stock procurement system |
| Tailors/cutters, assignments/workload, cutting audit | Fully implemented and verified | Workshop/cutting/reset/security suites | models/tailoring_tailor.py; models/tailoring_cutter.py; models/fabric_management.py | Staff catalog management restricted; confirmation actions retain history |
| Stitching/done/delivery, cancellation, audited reset | Fully implemented and verified | Workflow/reset/deletion suites; prior UI reset checks | models/tailoring_order.py; wizard/order_reset_wizard.py | Eligible reset only; Done/Delivered and financial/stock blockers retained |
| Authorized deletion, confirmation, snapshots, invoice reversal | Implemented but partially tested | Deletion-stage/archive/security suites; prior archived UI check | models/tailoring_order.py; static/src/js/order_deletion.js; wizard/order_reset_wizard.py | Real historical payments and target fiscal/localization restrictions still require acceptance |
| Price presets/custom/quantity subtotal | Fully implemented and verified | Line/Classic suites; prior payment browser | models/tailoring_order_line.py; static/src/js/stitching_price.js | 2200 default; PKR captions can mislead on foreign currency orders |
| Advance, auto receive on blur/Enter, UUID retries and reconciliation | Implemented but partially tested | Payment/deletion/accounting suites; prior browser receipts | models/receive_payment.py; static/src/js/receive_payment.js | Zero historical payments in restored source; actual receipt journal setup required |
| Currency defaults, conversion and historical preservation | Implemented but partially tested | Currency integrity multi-company tests | models/res_config_settings.py; models/customer_history.py; models/account_move.py | Synthetic currencies tested; target historical rates/data not certified |
| Invoice generation/sync/uniqueness | Fully implemented and verified | Currency/security/order suites | models/tailoring_order.py; models/account_move.py; migrations/19.0.2.0.42/pre-migrate.py | No chart/journal means genuine accounting failure; duplicates stop upgrade |
| POS and Stitching navigation / existing sessions | Fully implemented and verified | POS navigation/assets/consolidation suites | pos_integration/tailoring_order.py; controllers/pos_navigation.py; static/src/xml/pos_stitching_button.xml | Navigation creates neither POS session nor tailoring order |
| Tailoring sales/measurement/payment synchronization into POS | Not implemented | Source inspection | pos_integration/tailoring_order.py | No offline tailoring database or POS-order synchronization |
| Three copies, print all/browser/PDF, logo and privacy | Implemented but partially tested | Receipt tests and prior 28 generated PDFs | controllers/main.py; models/receipt_logo.py; report/; wizard/tailoring_receipt_wizard.py | Physical printer not tested; PDF fixed 80×350 mm; pagination issues remain |
| Durable offline tailoring CRUD/payments | Not implemented | Source inspection | static/src/js/; controllers/ | Server RPC required; POS offline capability does not extend ERP writes |
| Odoo.sh / Enterprise deployment | Requires environment verification | Community-only execution | __manifest__.py; docs/STAGING_DEPLOYMENT_CHECKLIST.md | Target edition/build/localization/fonts/runtime not validated |
| Company rules and protected server entry points | Implemented but partially tested | Security/currency/deletion suites | security/; models/customer_history.py; models/receive_payment.py | Shared contacts/master catalogs are not all company-private; legacy null-company rules need review |

## Shipped garment configuration

These are distinct seeded XML IDs defining named garment types, not a live database count. Upgrades preserve customer-added/archived configurations.

| XML ID | Name | Gender |
|---|---|---|
| garment_coat | Coat | gents |
| garment_ghagra | Ghagra | ladies |
| garment_ladies_trouser | Ladies Trouser | ladies |
| garment_pant | Pant | gents |
| garment_plain_ladies_shirt | Plain Ladies Shirt | ladies |
| garment_shalwar_kameez_gents | Shalwar Kameez (Gents) | gents |
| garment_shalwar_kameez_ladies | Shalwar Kameez (Ladies) | ladies |
| garment_shirt | Shirt | gents |
| garment_waistcoat | Waistcoat | gents |

## Shipped named measurement definitions

Classic Shalwar Kameez has nine positional rows/19 boxes; Waistcoat eight/two boxes; Coat nine/two boxes; Shirt seven named rows plus an unlabeled persisted slot; Pant six/two boxes. Actual primary values use configured measurement records. Secondary notation is separate text; no inferred meaning for blank slots. The following definitions are extracted from the XML initialization function arguments; runtime initialization can add/reuse definitions, and customer configuration may extend them.

| XML ID | Name | Urdu | Unit |
|---|---|---|---|
| across_back | Across Back | پشت کی چوڑائی | template default (inch/cm) |
| across_chest | Across Chest | سینے کی چوڑائی | template default (inch/cm) |
| ankle_opening | Ankle Opening | پائنچے کا کھلاؤ | template default (inch/cm) |
| armhole | Armhole | بغل کا گھیر | template default (inch/cm) |
| back_length | Back Length | پچھلی لمبائی | template default (inch/cm) |
| back_neck | Back Neck Depth | پچھلے گلے کی گہرائی | template default (inch/cm) |
| back_rise | Back Rise | پچھلی کروچ | template default (inch/cm) |
| belly | Stomach / Belly | پیٹ | template default (inch/cm) |
| bicep | Bicep | بازو کا گھیر | template default (inch/cm) |
| border | Border Width | کنارے کی چوڑائی | template default (inch/cm) |
| bottom_ankle | Bottom / Ankle | پائنچہ | template default (inch/cm) |
| bottom_opening | Bottom Opening | نچلے حصے کا کھلاؤ | template default (inch/cm) |
| bust | Bust / Chest | سینے کا گھیر | template default (inch/cm) |
| button_position | Button Position | بٹن کی جگہ | template default (inch/cm) |
| chest | Chest | چھاتی | template default (inch/cm) |
| collar | Collar | کالر | template default (inch/cm) |
| crotch | Crotch / Rise | بیٹھنے کی پیمائش | template default (inch/cm) |
| cuff | Cuff | کف | template default (inch/cm) |
| flare | Bottom Width / Flare | گھیر / پھیلاؤ | template default (inch/cm) |
| front_length | Front Length | سامنے کی لمبائی | template default (inch/cm) |
| front_neck | Front Neck Depth | اگلے گلے کی گہرائی | template default (inch/cm) |
| front_rise | Front Rise | اگلی کروچ | template default (inch/cm) |
| hem | Daman / Hem | دامن | template default (inch/cm) |
| hem_circumference | Hem Circumference | نچلے حصے کا مکمل گھیر | template default (inch/cm) |
| hip | Hip / Seat | کولہے | template default (inch/cm) |
| inseam | Inseam | اندرونی لمبائی | template default (inch/cm) |
| joint | Joint Circumference | جوڑ کا گھیر | template default (inch/cm) |
| knee | Knee | گھٹنا | template default (inch/cm) |
| knee_position | Knee Position | گھٹنے کی جگہ | template default (inch/cm) |
| length_blouse | Blouse Length | بلاؤز کی لمبائی | template default (inch/cm) |
| length_coat | Coat Length | کوٹ کی لمبائی | template default (inch/cm) |
| length_dupatta | Dupatta Length | دوپٹے کی لمبائی | template default (inch/cm) |
| length_ghagra | Ghagra Length | گھگھرے کی لمبائی | template default (inch/cm) |
| length_gharara | Gharara Length | غرارے کی لمبائی | template default (inch/cm) |
| length_kameez | Kameez Length | قمیض کی لمبائی | template default (inch/cm) |
| length_shalwar | Shalwar Length | شلوار کی لمبائی | template default (inch/cm) |
| length_shirt | Shirt Length | شرٹ کی لمبائی | template default (inch/cm) |
| length_waistcoat | Waistcoat Length | ویسٹ کوٹ کی لمبائی | template default (inch/cm) |
| lining_length | Inner Lining Length | اندرونی استر کی لمبائی | template default (inch/cm) |
| neck | Neck | گلا | template default (inch/cm) |
| neck_width | Neck Width | گلے کی چوڑائی | template default (inch/cm) |
| outseam | Outseam | بیرونی لمبائی | template default (inch/cm) |
| shoulder | Shoulder | کندھے | template default (inch/cm) |
| shoulder_waist | Shoulder to Waist | کندھے سے کمر تک | template default (inch/cm) |
| sleeve | Sleeve Length | بازو کی لمبائی | template default (inch/cm) |
| sleeve_opening | Sleeve Opening | بازو کا پائنچہ | template default (inch/cm) |
| slit | Side Slit Length | چاک کی لمبائی | template default (inch/cm) |
| thigh | Thigh | ران | template default (inch/cm) |
| under_bust | Under Bust | سینے کے نیچے کا گھیر | template default (inch/cm) |
| waist | Waist | کمر | template default (inch/cm) |
| waist_floor | Waist to Floor | کمر سے زمین تک | template default (inch/cm) |
| waist_knee | Waist to Knee | کمر سے گھٹنے تک | template default (inch/cm) |
| waistband | Waistband | کمر بند | template default (inch/cm) |
| waistband_height | Waistband Height | کمر بند کی چوڑائی | template default (inch/cm) |
| width_dupatta | Dupatta Width | دوپٹے کی چوڑائی | template default (inch/cm) |
| wrist | Wrist | کلائی | template default (inch/cm) |

## Additional garment initializer dimensions

The base 56-definition seed is not the live total. `models/measurement_template.py` additionally ensures garment-specific profiles, including Waistcoat Moora, Coat Half Back/Moora, Pant Gidri (گیدری), and Shirt-specific dimensions. Classic schemas and loader methods are authoritative for those additions; customer-added definitions remain available in Modern. The inspected method index links every `_ensure_*`/default-profile loader; no live-database definition count is asserted.

ZIP receipt archive download: **Not implemented** in the active actions/controller. The former manifest marketing description was corrected during first-client-release preparation; unused zipfile import is not feature evidence. Print All 3 produces combined browser HTML. No implementation added.
