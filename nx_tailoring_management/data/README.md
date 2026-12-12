# Default garment initialization

`garment_type_data.xml` runs on installation and every upgrade. It declares nine
default names, departments, stable external IDs, and exact legacy aliases.

The loader first reuses an existing external ID. Otherwise it looks for a single
matching name/alias and department, including archived garments. It registers the
existing record without writing any of its fields. Missing records are created
with their name and department; the normal garment creation automation supplies
their service product and recognized measurements. All external IDs use
`noupdate=True`, so later
upgrades preserve names, departments, service products, measurement configuration,
and intentional archives. No orders or garment references are migrated.

Before upgrading an existing client database:

1. Review Configuration > Garment Types, including archived records.
2. The XML aliases cover common spelling/name variants. For any other equivalent
   name, explicitly map the appropriate `nx_tailoring_management.garment_*`
   external ID to the existing record before upgrading, or add its reviewed alias
   to the XML definition. Do not rename or merge historical records blindly.
3. A unique compatible Both record is reused without changing its department or
   configuration. Exact departments take precedence over Both, then canonical
   names take precedence over aliases. Each record is adopted by at most one new
   default, so a shared Pant cannot also become the Ladies Trouser default.
   Equally ranked duplicates still require explicit external-ID mapping; the
   loader does not delete or merge them.
4. Upgrade the module. Repeating the upgrade must retain the same external IDs and
   record IDs. Customized or archived defaults intentionally retain their current
   names and visibility rather than being reset to the original defaults.

New garments automatically link or create a stitching service product, and load
recognized measurements only when none are configured. Existing garments are not
backfilled on upgrade. Renaming a garment leaves its product link/name unchanged.
Existing product prices, taxes, and accounts are not changed. Generated product
creation alone uses elevated access when the garment user lacks product-create
rights; existing-product searches and garment writes use normal access checks.

Measurements remain configurable through the existing form. The existing Load
Default Measurements button recognizes exact template names and explicit aliases,
and leaves already configured measurements unchanged.
Both Shalwar Kameez defaults use the existing Shalwar Kameez template; Ladies
Trouser uses the existing pant template; Ghagra uses the existing gaagra template.
No new client-specific measurement fields are introduced. Custom names without an
explicit template/alias require manual measurement configuration.

The existing internal-user ACL is retained. No new groups, menu permissions, or
access grants are added. Order department domains affect dropdown choices only;
they neither rewrite historical selections nor enforce a new ORM constraint.
