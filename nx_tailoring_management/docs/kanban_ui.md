# Tailoring Orders Kanban

The existing `state` grouping and four technical values are retained. Empty groups are expanded through Odoo's selection `group_expand=True`. There is no Cancelled order state. A board-specific renderer displays `done` as **Stitched Suits** in expanded and folded headers; the card uses the same label. Form/list labels and workflow methods retain their existing behavior.

Cards have white backgrounds, subtle borders/shadows, 10px rounded corners, 14px inner padding, a practical minimum height, 14px vertical separation and 16px column gaps (12px on narrower screens). Tablet columns retain readable widths and native horizontal scrolling. All styling is scoped to `nx_tailoring_kanban`; no global Kanban patch is used.

The reference, customer, garment summary, existing total quantity, assigned tailor summary, full numeric delivery date, overdue status, stage and order balance are displayed. Two read-only, nonstored presentation fields provide the garment summary and linked invoice state. The existing accounting payment state drives payment badges. Draft/cancelled/missing invoices are identified explicitly; zero order balance alone never produces a Paid badge. No financial computation changes.

Card and column dragging are disabled on this board. Staff open the existing form and use its validated workflow buttons. The existing ORM transition validation is unchanged.

## Files

Modified:

- `__manifest__.py` — register three Kanban assets.
- `models/tailoring_order.py` — read-only card summaries and empty state expansion.
- `views/tailoring_order_views.xml` — scoped Kanban/card layout; disable dragging.
- `tests/__init__.py` — import the new tests.

Added:

- `static/src/js/order_kanban.js`
- `static/src/xml/order_kanban.xml`
- `static/src/scss/order_kanban.scss`
- `tests/test_order_kanban.py`
- `docs/kanban_ui.md`

## Verification — 2026-11-01

Final isolated Odoo 19 run: **56 tests, 0 failures, 0 errors**, including five new Kanban tests and the 51 existing garment/style/measurement tests. Module upgrade, Python/XML parsing, JavaScript syntax and Git whitespace checks passed.

| Requested check | Result | Evidence |
|---|---|---|
| 1 Visible card gaps | Passed | Browser geometry measured 14px vertical and 16px horizontal gaps |
| 2 Important card details | Passed | Browser inspection plus multi-garment/quantity/tailor test |
| 3 Pending | Passed | ORM grouping and actual browser cards |
| 4 Stitching | Passed | Existing workflow button and actual browser cards |
| 5 Stitched Suits maps to done | Passed | Existing Mark Done method, group membership and browser heading/card |
| 6 Delivered | Passed | Existing delivery method, group membership and browser cards |
| 7 Empty stages | Passed | Browser before adding review fixtures; automated empty-domain and zero-count grouping |
| 8 Existing status buttons | Passed | Sequential transitions succeed; skipped/backward transitions rejected |
| 9 Customer/financial preservation | Passed | Isolated fixture snapshots and invoice/receipt regressions; client database untouched |
| 10 Desktop/tablet | Passed | Actual browser checks/screenshots at 1536px and 900px |
| 11 Other Kanbans unaffected | Passed | Contacts board retains native renderer, square cards and normal column gap |

A browser fixture with advance equal to the order total had `remaining_balance=0`, accounting `payment_state=not_paid` and invoice state `draft`; its card correctly displayed Draft Invoice. Review fixtures were advanced using the existing methods rather than direct stage writes.

Concurrent, unrelated fabric development appeared in the shared workspace during this task. The initial whole-workspace upgrade failed on an unregistered fabric model. Validation therefore used an isolated snapshot with committed model imports/garment configuration plus the Kanban changes, excluding that work. Fabric files, ACL edits and configuration were left untouched. Combined fabric/Kanban integration and hosted deployment have not been verified. No changes were pushed by this task.
