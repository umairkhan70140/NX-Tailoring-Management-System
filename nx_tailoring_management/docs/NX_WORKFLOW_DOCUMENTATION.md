# Workflow Documentation

Candidate `19.0.2.0.42`, Odoo 19 Community. Documentation-only audit on 2026-11-15; approved uncommitted source repairs preserved. No production access, commit or push.

## Normal order lifecycle and actual dependencies

Customer selection/creation → pending order → garment lines → measurements/styles → optional material details and assignments → cutting confirmation → Stitching → Done → payment-compliant Delivered.

Accounting is not necessarily the final step after production: order create/write can automatically create a **draft invoice** when garment lines are included, and receiving payment posts/uses that invoice before delivery. Do not document “final payment then invoice” as the only actual order of operations. Fabric material entries are optional; cutting confirmation, assigned tailor, complete active-category required measurements and delivery date remain stitching prerequisites.

| Workflow | Models/methods | UI/configuration | Guard/outcome |
|---|---|---|---|
| Register/find customer | `customer_history.py`: `_find_customer_partner`, partner synchronization; `customer_phone.py`, `phone_utils.py` | customer profile/order views, customer search/phone widgets | String Pakistani phone, normalized matching, explicit ambiguity handling; not unique phone equals unique customer |
| Create/edit order | `tailoring_order.py`: `create`, `write`; `tailoring_order_line.py` | order/line views, sequence XML | Sequence, totals, partner link; draft invoice when applicable; immutable saved company/currency |
| Enter/reuse measurements | `measurement_value.py`; `classic_interface.py`: `_category_validation_errors`, `web_save`; customer measurement revisions | style editor, template/profile configuration, history wizard | Active category required list; optional values can be empty; explicit history flushes drafts and preserves existing values |
| Record design | `style_order.py`, `style_option.py`, Classic garment extensions | style editor and configuration views | Choice/answer association, language-independent persistent values |
| Cutting | `fabric_management.py`: `action_confirm_cutting_completed`, `action_revoke_cutting`, `_cutting_blocking_issues` | fabric popup and cutter views | Cutter/company/source access, applicable cutting records; append-only history; material details not mandatory |
| Start Stitching | `tailoring_order.py`: `action_start_stitching`, `_validate_stitching_cutting`, `write` | order buttons/workshop board | One pending garment blocks the whole order; backend state changes validated |
| Done/Delivered | order `action_mark_done`, `action_mark_delivered`, delivery/payment checks; `delivered_protection.py` | order/kanban | Forward workflow and delivery payment protections; delivered data locked through backend |
| Initial/later receipt | `receive_payment.py`: `action_auto_receive_payment`, `action_receive_payment`, payment register `_create_payments` | receive-payment widget blur/Enter; company receipt journal setting | Positive finite amount, UUID reuse checks, allowed company, journal/method/accounting ACL, residual/reconciliation; failure rolls back and UI retains amount |
| Invoice | order `action_create_invoice`, `_sync_draft_invoice`; account move constraints/index | automatic create/write or invoice actions | Accessible order/company, one active linked invoice, company journal; chart errors returned rather than false success |

## Exceptional workflows

| Flow | Responsible methods | Result and retained evidence |
|---|---|---|
| Cancel pending/stitching | `_check_cancel_access`, `_cancel_order`; reset wizard cancel action | Reason/stale-state guard; financial/stock/delivery restrictions; audit retained. Stitching cancellation needs elevated role. Done/Delivered cancellation blocked. |
| Reset to Pending | `_check_admin_reset_access`, `_reset_blocking_reasons`, `_reset_to_pending`; wizard reset action | Authorized Manager/Admin only; eligible Stitching/Cancelled; locks/savepoint/reason. Preserves old history, appends reopening and reset snapshot; requires fresh cutting confirmation. Already Pending, Done/Delivered, unresolved finance/stock protected. |
| Delete unpaid/part-paid/paid/delivered | `_check_order_deletion_access`, `action_open_deletion_wizard`, `unlink`, `_unlink_eligible_orders`, `_deletion_snapshot` | Production/payment status alone does not prohibit authorized request. Explicit confirmation, company/accounting rights, safe dependency cleanup and retained audit/attachments; no shared customer/master deletion. |
| Reverse posted invoice on deletion | `_prepare_accounting_for_deletion` | Uses standard reversal; retained original invoice/payment; customer credit can result. Not a cash refund. Accounting constraints can block deletion; atomic rollback, not silent ledger deletion. |
| Failed payment | receive-payment savepoints and register guard | No paid-balance success unless residual decreases through reconciliation; retain UI amount/error; retry token prevents duplicate posting. |
| Failed invoice creation | order create/write and invoice method transaction | Accounting ACL/journal/config/index errors propagate; no claimed invoice or successful order transaction when its required creation fails. |
| Failed deletion | unlink savepoint and accounting checks | Record remains with transaction rolled back; exact financial blocker returned. |
| Unauthorized operation | backend ACL/record rules, Python role checks/private capabilities | Staff cannot forge reset/delete/history edits through RPC; payment requires Accounting access; authenticated controllers still check records. |

Notes: no new workflow repair was made in this documentation pass. Historical-data and role tests do not cover every third-party fiscal module or every automated action. See security and staging checklists for target acceptance.
