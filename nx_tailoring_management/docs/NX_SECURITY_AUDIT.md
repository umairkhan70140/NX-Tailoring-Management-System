# Security audit

Audit date: 2026-11-15. Candidate `19.0.2.0.42`, uncommitted approved repairs over `a7c376d`. Documentation audit only: no business logic/test expectations changed. Source locations are relative to module root. Source inspection is not runtime proof; test evidence and limits are stated separately.

Ordinary Tailoring User implies internal user and contact manager. Manager implies Tailoring User, not system administrator. System administrator implies Tailoring Manager; Accounting permissions must be granted independently. ACL grants combine additively; Python checks and company rules still apply even where wizard ACLs allow CRUD. Superuser behavior is not evidence of ordinary-user access.

## Backend control matrix

| Operation | Actual protection | Evidence |
|---|---|---|
| Cutting history edit/delete/create | write always denied; unlink private whole-order token; create private action token and accessible company/source | models/fabric_management.py; test_currency_integrity.py |
| Start stitching | Every applicable garment cutting row must be confirmed/completed with cutter; direct state writes validate too | models/tailoring_order.py; test_stitching_fabric.py |
| Reset Pending | Manager/admin access, locks, reason, stale-state guard, savepoint; new cutting confirmation | models/tailoring_order.py; test_reset_cutting_history.py |
| Delete order | Manager/admin, explicit wizard/token, normal company/accounting checks, snapshots/reversal/atomicity | models/tailoring_order.py; test_order_deletion_stages.py |
| Payment RPC | Write/access/company checks, amount/UUID validation, locks, journal/method checks, standard accounting ACL/reconciliation, no client-written receipt token | models/receive_payment.py |
| Invoice duplicate | Order lock + Python check + PostgreSQL partial unique index; migration preflight | models/account_move.py |
| Profile/customer history | Accessible source lines; latest-order SQL built with rule-filtered ORM query; no hidden-company revision discovery | models/customer_history.py; models/customer_measurements.py |
| Receipt controller | auth=user and order read check; no public anonymous receipt | controllers/main.py |
| POS routes | auth=user, tailoring read and POS group/config read checks | controllers/pos_navigation.py; pos_integration/tailoring_order.py |

## Actual ACL rows

| ACL | Model XML ID | Group | Read | Write | Create | Unlink |
|---|---|---|---|---|---|---|
| access_tailoring_order_user | model_tailoring_order | nx_tailoring_management.group_tailoring_user | 1 | 1 | 1 | 0 |
| access_tailoring_order_manager | model_tailoring_order | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_tailoring_order_admin | model_tailoring_order | base.group_system | 1 | 1 | 1 | 1 |
| access_order_reset_wizard_user | model_tailoring_order_reset_wizard | nx_tailoring_management.group_tailoring_user | 1 | 1 | 1 | 1 |
| access_order_reset_wizard_manager | model_tailoring_order_reset_wizard | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_order_reset_wizard_admin | model_tailoring_order_reset_wizard | base.group_system | 1 | 1 | 1 | 1 |
| access_order_reset_log_manager | model_tailoring_order_reset_log | nx_tailoring_management.group_tailoring_manager | 1 | 0 | 0 | 0 |
| access_order_reset_log_admin | model_tailoring_order_reset_log | base.group_system | 1 | 0 | 0 | 0 |
| access_garment_type_user | model_tailoring_garment_type | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_garment_type_manager | model_tailoring_garment_type | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_tailoring_order_line_user | model_tailoring_order_line | nx_tailoring_management.group_tailoring_user | 1 | 1 | 1 | 1 |
| access_tailoring_order_line_manager | model_tailoring_order_line | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_measurement_type_user | model_tailoring_measurement_type | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_measurement_type_manager | model_tailoring_measurement_type | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_measurement_line_user | model_tailoring_measurement_line | nx_tailoring_management.group_tailoring_user | 1 | 1 | 1 | 1 |
| access_measurement_line_manager | model_tailoring_measurement_line | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_tailoring_tailor_user | model_tailoring_tailor | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_tailoring_tailor_manager | model_tailoring_tailor | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_tailoring_cutter_user | model_tailoring_cutter | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_tailoring_cutter_manager | model_tailoring_cutter | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_tailoring_fabric_cutting_history_user | model_tailoring_fabric_cutting_history | nx_tailoring_management.group_tailoring_user | 1 | 0 | 1 | 0 |
| access_tailoring_fabric_cutting_history_manager | model_tailoring_fabric_cutting_history | nx_tailoring_management.group_tailoring_manager | 1 | 0 | 1 | 0 |
| access_tailoring_receipt_wizard_user | model_tailoring_receipt_wizard | nx_tailoring_management.group_tailoring_user | 1 | 1 | 1 | 1 |
| access_tailoring_receipt_wizard_manager | model_tailoring_receipt_wizard | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_style_option_user | model_tailoring_style_option | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_style_option_manager | model_tailoring_style_option | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_style_choice_user | model_tailoring_style_choice | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_style_choice_manager | model_tailoring_style_choice | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_style_answer_user | model_tailoring_style_answer | nx_tailoring_management.group_tailoring_user | 1 | 1 | 1 | 1 |
| access_style_answer_manager | model_tailoring_style_answer | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_measurement_history_wizard_user | model_tailoring_measurement_history_wizard | nx_tailoring_management.group_tailoring_user | 1 | 1 | 1 | 1 |
| access_measurement_history_wizard_manager | model_tailoring_measurement_history_wizard | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_measurement_group_user | model_tailoring_measurement_group | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_measurement_group_manager | model_tailoring_measurement_group | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_measurement_template_user | model_tailoring_measurement_template | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_measurement_template_manager | model_tailoring_measurement_template | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_measurement_template_line_user | model_tailoring_measurement_template_line | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_measurement_template_line_manager | model_tailoring_measurement_template_line | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_fabric_type_user | model_tailoring_fabric_type | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_fabric_type_manager | model_tailoring_fabric_type | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_fabric_brand_user | model_tailoring_fabric_brand | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_fabric_brand_manager | model_tailoring_fabric_brand | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_fabric_color_user | model_tailoring_fabric_color | nx_tailoring_management.group_tailoring_user | 1 | 0 | 1 | 0 |
| access_fabric_color_manager | model_tailoring_fabric_color | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_fabric_pattern_user | model_tailoring_fabric_pattern | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_fabric_pattern_manager | model_tailoring_fabric_pattern | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_fabric_length_preset_user | model_tailoring_fabric_length_preset | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_fabric_length_preset_manager | model_tailoring_fabric_length_preset | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_fabric_width_preset_user | model_tailoring_fabric_width_preset | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_fabric_width_preset_manager | model_tailoring_fabric_width_preset | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_garment_fabric_requirement_user | model_tailoring_garment_fabric_requirement | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_garment_fabric_requirement_manager | model_tailoring_garment_fabric_requirement | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_order_line_fabric_user | model_tailoring_order_line_fabric | nx_tailoring_management.group_tailoring_user | 1 | 1 | 1 | 1 |
| access_order_line_fabric_manager | model_tailoring_order_line_fabric | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |
| access_customer_measurement_profile_user | model_tailoring_customer_measurement_profile | nx_tailoring_management.group_tailoring_user | 1 | 0 | 0 | 0 |
| access_customer_measurement_profile_manager | model_tailoring_customer_measurement_profile | nx_tailoring_management.group_tailoring_manager | 1 | 1 | 1 | 1 |

## Actual record-rule domains

| Source | ID | Name | Domain |
|---|---|---|---|
| security/tailoring_security_rules.xml | tailoring_measurement_line_company_rule | Tailoring Measurements Multi-Company | ['\|', ('order_line_id.order_id.company_id', '=', False), ('order_line_id.order_id.company_id', 'in', company_ids)] |
| security/tailoring_security_rules.xml | tailoring_order_comp_rule | Tailoring Order Multi-Company | ['\|', ('company_id', '=', False), ('company_id', 'in', company_ids)] |
| security/tailoring_security_rules.xml | tailoring_order_line_comp_rule | Tailoring Order Line Multi-Company | ['\|', ('order_id.company_id', '=', False), ('order_id.company_id', 'in', company_ids)] |
| security/tailoring_security_rules.xml | tailoring_order_line_fabric_comp_rule | Tailoring Order Line Fabric Multi-Company | ['\|', ('order_id.company_id', '=', False), ('order_id.company_id', 'in', company_ids)] |
| security/tailoring_security_rules.xml | tailoring_fabric_cutting_history_comp_rule | Tailoring Fabric Cutting History Multi-Company | ['\|', ('order_id', '=', False), '\|', ('order_id.company_id', '=', False), ('order_id.company_id', 'in', company_ids)] |
| security/tailoring_security_rules.xml | tailoring_order_reset_log_comp_rule | Tailoring Order Reset Log Multi-Company | [('company_id', 'in', company_ids)] |
| security/tailoring_security_rules.xml | tailoring_customer_measurement_profile_comp_rule | Tailoring Customer Measurement Profile Multi-Company | [('company_id', 'in', company_ids)] |

## Findings and limits

Approved invoice/company/immutable-history fixes are retained. Strict reset-log/profile domains hide unknown-company orphan logs without deleting or assigning them. Some other rules permit null-company legacy rows and some master catalogs/contacts are shared; do not claim every customer/contact/master field is tenant-private. Review legacy records and intended shared contact policy on target data. Residual sudo calls exist for bounded bookkeeping/initialization/history snapshots; not all elevated paths have independent penetration testing. Runtime role/company tests cover selected scenarios, not every arbitrary RPC sequence. No new repair applied in this documentation pass. Potential defects require separate approval.
