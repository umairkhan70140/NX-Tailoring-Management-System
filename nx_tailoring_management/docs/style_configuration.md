# Suit details and style configuration

## Using the order form

1. Choose Gents, Ladies, or Both. Gents/Ladies offer that department's garments
   plus Both; Both offers all active garments. Existing conflicting lines are
   retained and a warning is displayed.
2. Add a garment through the existing Garment Order Lines table.
3. Open Suit Details / Style Notes and select the existing garment line. The
   selector also works with unsaved lines; it never creates an additional line.
4. Configure its style answers and measurement values, then save the order.
   Additional Style Instructions uses the original `suit_details` field.

Configured measurement definitions initialize at zero; zero means unentered,
not a confirmed customer measurement. No body values are inferred automatically.

Load Last Measurements saves the current order, then shows historical values
before applying anything. Apply fills only zero/empty inputs. A source-order
notice remains visible after saving. The most recent marked customer template is
preferred; when none exists, compatible earlier order history is used. Same-order,
later-created, other-customer, and incompatible garment records are excluded.

Save as Customer Measurement Template marks the existing garment line for reuse.
There is no second template table, and repeated saves do not duplicate templates.

## Configuration

System administrators maintain Configuration > Style Options. Internal order
users can read definitions/choices and save answers, without configuration CRUD
access. Existing garment configuration access is unchanged.

Each question supports a label, applicable garment records, department, ordered
choices, optional default, sequence, required flag, and archive status. Save a new
question and its choices before selecting a default. Required questions must be
answered when saving new/edited style configuration. Existing unrelated legacy
operations are not retroactively blocked by newly added questions.

The 17 starter questions and 37 choices for Gents Shalwar Kameez, Coat, and Ladies
Shalwar Kameez are editable examples, not universal standards. Other garments can
receive their own questions through this same configuration form. Existing
measurement templates remain the source of measurement definitions, including the
existing shared Shalwar Kameez template for the Gents/Ladies variants.

## Architecture and preservation

- `tailoring.style.option`: questions, garment applicability, default and flags.
- `tailoring.style.choice`: relational choice records; no dynamic selection fields.
- `tailoring.style.answer`: one answer per question per garment line, with saved
  question/choice labels for historical readability after configuration renames.
- `tailoring.measurement.history.wizard`: previews existing measurement records;
  it does not create a parallel measurement system.
- Order-line fields hold answers, the customer-template flag, and history source.
  Nonstored fields support configuration loading and display.
- An OWL field widget edits the existing Odoo relational form records. Unsaved
  edits are committed through the regular order save, not separate financial RPCs.
- Native radio controls, SCSS, and responsive panels provide the visual design.

Upgrades do not backfill or rewrite historical orders, notes, measurements,
invoices, or garment configuration. Opening an old line in the editor appends
missing definitions locally; defaults never replace existing answers. Saved style
labels and links survive archiving. Used definitions/choices are protected by
restricted relations. Cross-line reassignment and invalid question/choice pairs
are rejected. No additional sudo operations are introduced.

Order duplication copies style answers into independent answer records.
Measurements follow the existing order-line duplication behavior: new definition
rows initialize without silently confirming copied body values. Template flags
and historical-source links are not copied.

Starter records have stable XML IDs and `noupdate` protection. Repeated loading
retains administrator-edited questions, choices, defaults, and custom additions.
The only change to the existing order department selection is the additive Both
value. Pricing, invoice creation/numbering, financial calculations, receipts, and
printing methods are unchanged.

## Validation

Executed on Odoo 19.0-20261015 in isolated validation databases:

- Fresh installation and repeated full upgrades.
- 32 targeted Python tests: 19 garment tests and 13 style/workflow tests,
  including legacy Both/Pant adoption and repeated XML initialization.
- Native Odoo Form test covering department and unsaved-line onchange behavior.
- Live headless Chrome checks: editable dropdowns/numeric inputs; independent line
  values; persisted edits; historical preview/application; department warning and
  Both; Ladies-specific questions; new question/choices/default created through
  Configuration; empty-state navigation; unsaved order configuration and normal
  invoice creation; four receipt HTTP routes.
- Actual desktop (1536px) and tablet (900px) screenshots. Standard native Odoo
  navigation/layout remains; longer configured measurement lists require scrolling.

Physical printer output, touch-device interaction, and client-production deployment
are not verified. Review data and screenshots use isolated test records.

## Files in this change

```text
__manifest__.py
models/__init__.py
models/tailoring_order.py
models/style_option.py
models/style_order.py
security/ir.model.access.csv
data/style_option_data.xml
views/tailoring_order_views.xml
views/tailoring_order_line_views.xml
views/customer_measurement_views.xml
views/style_option_views.xml
wizard/__init__.py
wizard/measurement_history_wizard.py
wizard/measurement_history_wizard_views.xml
static/src/js/style_editor.js
static/src/xml/style_editor.xml
static/src/scss/style_editor.scss
tests/__init__.py
tests/test_style_configuration.py
docs/style_configuration.md
```
