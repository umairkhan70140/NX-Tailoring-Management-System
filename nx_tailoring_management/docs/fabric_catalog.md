# Fabric Names / Brands and Fabric Types

The supplied starter catalog contains 41 distinct brands and 77 distinct fabric
types. Existing additional types (including Silk, Suiting and Lining Fabric)
remain available. These are configuration records, not frontend options.

Configuration → Fabric Names / Brands and Configuration → Fabric Types provide
search, creation, editing and archiving according to access permissions. Internal
users can read/create both catalogs; existing records can be edited/archived by
administrators. Gender suitability never filters the Add Fabric dropdowns.

Add Fabric uses `brand_id` and the existing `fabric_type_id`. Historical
`product_id` links remain unchanged and are displayed when no brand is selected.
Selecting a brand does not overwrite the type or product link. No historical
product name is automatically inferred to be a brand.

Native Many2one search is read-only and searches names/aliases alphabetically.
Create/Create and Edit are explicit confirmations. Names are whitespace trimmed;
case, punctuation and Unicode-normalized equivalents and configured aliases reuse
an existing record. Archived equivalents require administrator reactivation.
Transaction locks serialize catalog writes, and a unique normalized-name key
protects newly created records against concurrent duplicate names. A competing
transaction may receive the existing-name validation message and should refresh
and select the existing entry. Historical normalized keys remain null until a
name is deliberately edited: legacy duplicates are never deleted or merged.

## Initialization

Fresh installation runs `data/fabric_data.xml` automatically. For an installed
database, an approved module upgrade is required to register the brand model,
new metadata/brand fields, ACLs and views and run the seed functions. This task
does not upgrade any existing database.

After that approved upgrade, an administrator can repeat initialization in an
Odoo shell if needed:

```python
env['tailoring.fabric.brand']._seed_fabric_catalog()
env['tailoring.fabric.type']._seed_fabric_catalog()
env.cr.commit()
```

Seed functions add missing entries and safe missing aliases only. They preserve
existing names, classifications, archived status, products and fabric references.
Do not bypass the required module upgrade by invoking seeds on an old registry.

Focused Odoo coverage: `--test-tags fabric_catalog` (fresh disposable installation).
