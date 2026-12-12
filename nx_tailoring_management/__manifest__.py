{
    'name': 'NX Tailoring Management',
    'version': '19.0.2.0.42',
    'category': 'Services',
    'sequence': -900,
    'summary': 'Tailoring Order Management System with Thermal Receipts & Invoicing',
    'description': '''
NX Tailoring Management System
==============================

Comprehensive solution for bespoke tailoring and boutique shops:

- Manage tailoring orders and multi-garment order lines.
- Detailed garment measurements and previous measurement loading.
- Predefined measurement templates (Coat, Pant Coat, Shalwar Kameez, etc.).
- Tailor workshop assignment and job tracking.
- Automatic customer contact linking.
- Payment tracking (Advance payment, Order total, Remaining balance).
- Integrated customer invoicing in account.move.
- Three 80mm thermal receipts:

  * Counter Copy (Internal record)
  * Customer Copy (Collection receipt)
  * Tailor Work Copy (Cutting & Stitching job sheet)

- Browser printing, Print All 3, and PDF reports.
''',
    'author': 'NerithonX Technologies',
    'maintainer': 'Sangar',
    'developer': 'Sangar',
    'website': 'https://nerithonx.com',
    'depends': [
        'base',
        'contacts',
        'account',
        'point_of_sale',
    ],
    'data': [
        # Security
        'security/tailoring_security.xml',
        'security/ir.model.access.csv',
        'security/tailoring_security_rules.xml',

        # Sequence Data
        'data/tailoring_sequence.xml',
        'data/tailoring_cutter_sequence.xml',
        'data/garment_type_data.xml',
        'data/measurement_template_data.xml',
        'data/measurement_selection_data.xml',
        'data/waistcoat_classic.xml',
        'data/coat_classic.xml',
        'data/shirt_classic.xml',
        'data/style_option_data.xml',
        'data/style_translation_data.xml',
        'data/pant_classic.xml',
        'data/fabric_data.xml',
        'data/workshop_staff_data.xml',

        # Thermal Paper Format & Reports
        'report/urdu_typography.xml',
        'report/classic_two_column.xml',
        'report/tailoring_thermal_paperformat.xml',
        'report/tailoring_counter_receipt.xml',
        'report/tailoring_customer_receipt.xml',
        'report/tailoring_tailor_receipt.xml',
        'report/shirt_classic.xml',
        'report/pant_classic.xml',
        'report/tailoring_report_actions.xml',
        'report/customer_measurement_sheet.xml',

        # Wizards
        'wizard/tailoring_receipt_wizard_views.xml',
        'wizard/measurement_history_wizard_views.xml',
        'wizard/order_reset_wizard_views.xml',

        # Model Views
        'views/garment_type_views.xml',
        'views/tailoring_tailor_views.xml',
        'views/tailoring_cutter_views.xml',
        'views/customer_measurement_views.xml',
        'views/tailoring_order_line_views.xml',
        'views/tailoring_order_views.xml',
        'views/res_config_settings_views.xml',
        'views/account_move_views.xml',

        # Actions & Menus
        'views/actions.xml',
        'views/menus.xml',
        'views/style_option_views.xml',
        'views/measurement_template_views.xml',
        'views/fabric_management_views.xml',
        'views/fabric_brand_views.xml',
        'views/tailoring_pos_views.xml',
        'views/customer_history_views.xml',
        'data/customer_history_data.xml',
    ],
    'assets': {
        'point_of_sale._assets_pos': [
            'nx_tailoring_management/static/src/xml/pos_stitching_button.xml',
            'nx_tailoring_management/static/src/scss/pos_stitching_button.scss',
        ],
        'web.assets_backend': [
            'nx_tailoring_management/static/src/js/measurement_display.js',
            'nx_tailoring_management/static/src/js/receive_payment.js',
            'nx_tailoring_management/static/src/scss/receive_payment.scss',
            'nx_tailoring_management/static/src/xml/receive_payment.xml',
            'nx_tailoring_management/static/src/js/tailoring_receipt_print.js',
            'nx_tailoring_management/static/src/js/garment_many2one.js',
            'nx_tailoring_management/static/src/js/garment_quantity.js',
            'nx_tailoring_management/static/src/xml/garment_quantity.xml',
            'nx_tailoring_management/static/src/js/stitching_price.js',
            'nx_tailoring_management/static/src/xml/stitching_price.xml',
            'nx_tailoring_management/static/src/js/order_validation.js',
            'nx_tailoring_management/static/src/js/order_management.js',
            'nx_tailoring_management/static/src/js/order_deletion.js',
            'nx_tailoring_management/static/src/xml/order_validation.xml',
            'nx_tailoring_management/static/src/xml/order_management.xml',
            'nx_tailoring_management/static/src/scss/order_validation.scss',
            'nx_tailoring_management/static/src/js/phone_format_utils.js',
            'nx_tailoring_management/static/src/js/customer_phone_service.js',
            'nx_tailoring_management/static/src/scss/customer_phone.scss',
            'nx_tailoring_management/static/src/js/customer_phone_field.js',
            'nx_tailoring_management/static/src/xml/customer_phone_field.xml',
            'nx_tailoring_management/static/src/js/customer_id_search.js',
            'nx_tailoring_management/static/src/js/customer_profile.js',
            'nx_tailoring_management/static/src/xml/customer_id_search.xml',
            'nx_tailoring_management/static/src/xml/customer_profile.xml',
            'nx_tailoring_management/static/src/scss/customer_id_search.scss',
            'nx_tailoring_management/static/src/scss/customer_history.scss',
            'nx_tailoring_management/static/src/js/fabric_components_field.js',
            'nx_tailoring_management/static/src/js/fabric_popup.js',
            'nx_tailoring_management/static/src/xml/fabric_popup.xml',
            'nx_tailoring_management/static/src/scss/fabric_popup.scss',
            'nx_tailoring_management/static/src/js/style_language.js',
            'nx_tailoring_management/static/src/js/style_editor.js',
            'nx_tailoring_management/static/src/js/gents_inch_parser.js',
            'nx_tailoring_management/static/src/js/full_date_field.js',
            'nx_tailoring_management/static/src/xml/style_editor.xml',
            'nx_tailoring_management/static/src/scss/style_editor.scss',
            'nx_tailoring_management/static/src/scss/order_header.scss',
            'nx_tailoring_management/static/src/js/order_kanban.js',
            'nx_tailoring_management/static/src/xml/order_kanban.xml',
            'nx_tailoring_management/static/src/scss/order_kanban.scss',
            'nx_tailoring_management/static/src/scss/fabric_management.scss',
            'nx_tailoring_management/static/src/css/urdu_typography.css',
            'nx_tailoring_management/static/src/js/tailoring_dashboard.js',
            'nx_tailoring_management/static/src/xml/tailoring_dashboard.xml',
            'nx_tailoring_management/static/src/scss/tailoring_dashboard.scss',
            'nx_tailoring_management/static/src/js/tailoring_navbar.js',
            'nx_tailoring_management/static/src/xml/tailoring_navbar.xml',
            'nx_tailoring_management/static/src/scss/tailoring_navbar.scss',
        ],
    },
    'images': ['static/description/icon.png'],
    'post_init_hook': 'post_init_hook',
    'application': True,
    'installable': True,
    'license': 'LGPL-3',
}

