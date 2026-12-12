# NX Tailoring Management System (Odoo 19 Community)

[![Odoo Version](https://img.shields.io/badge/Odoo-19.0-purple.svg)](https://www.odoo.com/)
[![License](https://img.shields.io/badge/License-LGPL--3-blue.svg)](https://www.gnu.org/licenses/lgpl-3.0.html)
[![Author](https://img.shields.io/badge/Author-NerithonX%20Technologies-orange.svg)](#)

A comprehensive, production-ready Tailoring & Boutique Order Management System engineered specifically for **Odoo 19 Community Edition**. Built for high-volume tailoring houses and bespoke clothiers (featuring the **Jinnah Fabrics** brand suite).

---
# NX Tailoring Management System

**A Tailoring & Boutique Management Solution Built on Odoo 19 Community Edition**

NX Tailoring Management System is a custom Odoo application designed to streamline tailoring operations, garment order management, customer measurements, workshop workflows, fabric handling, and financial tracking.

Developed as a business management solution by **NerithonX Technologies**, the system provides an integrated platform for tailoring businesses, boutiques, and garment workshops.

## Key Features

### 1. Tailoring Order Management
- **Centralized Order Lifecycle**: Manage tailoring orders with automated sequence generation (`TAIL/00001`).
- **Automatic Garment Type & Price Fetching**: Selecting a quick garment type and stitching price automatically populates new and existing garment lines.
- **Auto-Linked Stitching Service Products**: Automatically creates and links dedicated Odoo service products for each garment type.
- **Financial Balance Tracking**:
  - Auto-calculates Order Total from garment line subtotals.
  - Advance payment recording with strict validation (cannot exceed total).
  - Automatically computed Remaining Balance.

### 2. CRM-Style Workshop Progress Tracking (Kanban Board)
- **Interactive Visual Pipeline**: 
  $$\text{Pending} \longrightarrow \text{Stitching} \longrightarrow \text{Done} \longrightarrow \text{Delivered}$$
- **Drag-and-Drop Workflow**: Move cards between stages with strict server-side stage skipping prevention.
- **Order Information Cards**: Shows Order Number, Customer Name, Garment Type, Total Quantity, Assigned Tailor, Delivery Date, and overdue status.

### 3. Comprehensive Measurement System
- **Preset Measurement Templates**: Standardized parameters for Waistcoats, Shalwar Kameez, Pant Coats, Shirts, Trousers, Kurta, and Safari Suits.
- **Customer Measurement History**: Automatically saves customer body measurements and pre-loads them into subsequent orders.
- **Inches & Centimeters Support**: Flexible unit selection with clean formatting.

### 4. 80mm Thermal Receipt Printing System
- **Direct Browser Print Dialog**: Opens native browser print without forcing automatic file downloads.
- **Dynamic Content Height Fitting**: Automatically measures rendered receipt content height and fits the page dynamically, eliminating oversized margins, trailing blank pages, and content clipping.
- **Three Receipt Types**:
  1. **Counter Copy**: Complete financial summary, customer info, tailor assignment, and special instructions.
  2. **Customer Copy**: Elegant collection voucher with advance/balance details and collection instructions.
  3. **Tailor Work Copy**: Production job sheet showing exact garment measurements, cutting notes, and tailor signature line (excludes customer personal/billing details).
  4. **Print All 3**: Sequentially renders all 3 receipts with individual page boundaries.

### 5. Automated Customer Invoicing
- **One-Click Invoice Generation**: Creates draft customer invoices directly from tailoring orders with detailed stitching line items.
- **Automatic Sequential Numbering**: Automatically assigns sequential invoice numbers (`INV/00023`, `INV/00024`, etc.) in the standard **Number** column.
- **Smart Jump Buttons**: Bi-directional navigation between Tailoring Orders and Customer Invoices.

---

## Technical Specifications

| Property | Value |
|---|---|
| **Module Name** | `nx_tailoring_management` |
| **Category** | Services |
| **Odoo Compatibility** | Odoo 19.0 Community Edition |
| **Dependencies** | `base`, `contacts`, `account` |
| **Paper Format** | 80 mm Thermal (`report.paperformat`) |
| **License** | LGPL-3 |

---

## Installation & Setup

1. **Clone or Copy Module**:
   Place `nx_tailoring_management` inside your Odoo `custom_addons` directory:
   ```bash
   cd /home/umair-khan/Documents/odoo19/custom_addons
   ```

2. **Update Addons List & Install**:
   Run Odoo with module update flags:
   ```bash
   /path/to/odoo-bin -c /path/to/odoo.conf -d <database_name> -u nx_tailoring_management --stop-after-init
   ```

3. **Verify Installation**:
   - Navigate to **Apps** in Odoo.
   - Remove the `Apps` filter, search for `NX Tailoring Management`, and confirm it is installed.

---

## Running Automated Tests

Run the full automated test suite containing 9 test cases:

```bash
/home/umair-khan/Documents/odoo19/.venv/bin/python3 \
  /home/umair-khan/Documents/odoo19/odoo/odoo-bin \
  -c /home/umair-khan/Documents/odoo19/odoo.conf \
  -d nx_tailor_managment \
  --test-enable \
  --stop-after-init \
  --test-tags nx_tailoring_management
```

### Verified Test Suite:
- `test_01_create_tailoring_order`: Order sequence and customer linkage.
- `test_02_advance_payment_validation`: Validation against over-advances.
- `test_03_order_workflow_transitions`: Strict Pending $\rightarrow$ Stitching $\rightarrow$ Done $\rightarrow$ Delivered validation.
- `test_04_customer_measurements_copy`: Historical measurement duplication.
- `test_05_reports_rendering`: QWeb HTML rendering of all 3 receipts.
- `test_06_kanban_fields_and_stage_skipping_prevention`: Drag-and-drop validation.
- `test_07_auto_fetch_garment_type_and_price`: Automatic field population.
- `test_08_browser_print_actions`: Browser print client action responses.
- `test_09_invoice_sequential_numbering`: Sequential `INV/000XX` invoice numbering.

---
- Centralized tailoring order creation and management.
- Automatic order reference generation.
- Multiple garment lines per order.
- Automatic garment type and stitching price selection.
- Customer information and order history.
- Advance payment and remaining balance tracking.

### 2. Garment & Measurement Management
- Configurable garment types.
- Garment-specific measurement templates.
- Customer measurement history.
- Measurement guide images.
- Inches and centimeters support.
- Reusable customer measurements for future orders.

### 3. Workshop Management
- Visual Kanban workflow for production tracking.
- Order progress monitoring.
- Tailor assignment.
- Cutter assignment.
- Delivery date tracking.
- Controlled order status transitions.

### 4. Fabric Management
- Fabric catalog and fabric type configuration.
- Fabric selection and order association.
- Fabric cutting records and tracking.
- Fabric-related production information.

### 5. Customer Management
- Centralized customer profiles.
- Customer tailoring history.
- Previous order references.
- Saved measurement profiles.
- Customer-specific order information.

### 6. Accounting & Invoicing
- Customer invoice generation from tailoring orders.
- Automatic invoice numbering through Odoo accounting.
- Order and invoice integration.
- Advance payment and outstanding balance tracking.
- Navigation between tailoring orders and invoices.

### 7. Receipt & Printing System
- 80mm thermal receipt format.
- Counter receipt.
- Customer collection receipt.
- Tailor production receipt.
- Print-all receipt functionality.
- Dynamic receipt content sizing.

## Technology Stack

| Technology | Purpose |
|---|---|
| Odoo 19 Community | ERP framework |
| Python | Backend business logic |
| PostgreSQL | Database |
| XML | Views, menus and configuration |
| JavaScript | Frontend functionality |
| SCSS / CSS | Interface styling |
| QWeb | Receipt and report templates |

## Installation

### Requirements

- Odoo 19.0 Community Edition.
- Python environment compatible with Odoo 19.
- PostgreSQL.
- Required Odoo Python dependencies.

### Installation Steps

**1. Clone the repository**

```bash
git clone <repository-url>
```

**2. Place the module in your custom addons directory**

```text
custom_addons/
└── nx_tailoring_management/
```

**3. Configure the Odoo addons path**

Add the parent directory containing `nx_tailoring_management` to your Odoo configuration:

```ini
addons_path = /path/to/odoo/addons,/path/to/custom_addons
```

**4. Restart Odoo**

**5. Update the Apps List**

Enable Developer Mode, open Apps and update the application list.

**6. Install NX Tailoring Management**

Search for `NX Tailoring Management` and install the module.

For detailed configuration, development and troubleshooting instructions, refer to the developer documentation.

## Project Structure

```text
nx_tailoring_management/
├── __init__.py
├── __manifest__.py
├── controllers/
│   ├── __init__.py
│   └── main.py                     # Browser print router & dynamic 80mm page builder
├── data/
│   └── tailoring_sequence.xml       # TAIL/ sequence definitions
├── models/
│   ├── __init__.py
│   ├── account_move.py              # Invoicing sequence & tailoring order links
│   ├── garment_measurement_line.py  # Measurement values & types
│   ├── garment_type.py              # Garment types & service product auto-generation
│   ├── tailoring_order.py           # Core order logic, calculations, & stage transitions
│   ├── tailoring_order_line.py      # Order lines & auto-fetch price logic
│   └── tailoring_tailor.py          # Tailor master data & specializations
├── report/
│   ├── tailoring_counter_receipt.xml
│   ├── tailoring_customer_receipt.xml
│   ├── tailoring_report_actions.xml
│   ├── tailoring_tailor_receipt.xml
│   └── tailoring_thermal_paperformat.xml # 80mm thermal paperformat
├── security/
│   └── ir.model.access.csv
├── static/
│   ├── description/
│   │   └── icon.png
│   ├── src/
│   │   ├── img/
│   │   │   └── jinah_fabrics_logo.png
│   │   └── js/
│   │       └── tailoring_receipt_print.js # Hidden iframe print trigger
├── tests/
│   ├── __init__.py
│   └── test_tailoring_order.py
├── views/
│   ├── account_move_views.xml
│   ├── actions.xml
│   ├── customer_measurement_views.xml
│   ├── garment_type_views.xml
│   ├── menus.xml
│   ├── tailoring_order_line_views.xml
│   ├── tailoring_order_views.xml
│   └── tailoring_tailor_views.xml
└── wizard/
    ├── __init__.py
    ├── tailoring_receipt_wizard.py
    └── tailoring_receipt_wizard_views.xml
```

---

## Author & Support

- **Author**: NerithonX Technologies
- **System**: Jinnah Fabrics Bespoke Tailoring
- **License**: LGPL-3
├── controllers/
├── data/
├── models/
├── report/
├── security/
├── static/
├── tests/
├── views/
├── wizard/
├── __init__.py
└── __manifest__.py
```

## Documentation

For additional technical information, installation guidance and development procedures, refer to the documentation included in the repository.

- Developer Documentation
- Installation and Configuration Guide
- Module Architecture
- Security and Access Control
- Testing and Quality Assurance
- Changelog

## Compatibility

| Property | Details |
|---|---|
| Application | NX Tailoring Management |
| Technical Module | `nx_tailoring_management` |
| ERP Platform | Odoo 19 Community Edition |
| Category | Services |
| License | LGPL-3 |

## Licensing

This project uses the LGPL-3 license as declared in the module manifest.

Refer to the repository's LICENSE file and applicable third-party notices for licensing terms.

---

**NerithonX Technologies**

Odoo Solutions | ERP Development | Business Automation
