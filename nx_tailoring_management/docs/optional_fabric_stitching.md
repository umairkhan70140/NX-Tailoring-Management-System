# Optional fabric details for Start Stitching

Version: `19.0.2.0.33`.

## Confirmed root cause

The browser incorrectly treated `fabric_readiness == 'pending'` as proof that
fabric details were missing. That field also describes stock quantities. The
issue was reproduced with a saved, correctly linked fabric record containing
brand, type, source, color, cutter/tailor and completed cutting history:

- Customer measurements: ready.
- Cutting: ready; saved cutting status completed.
- Fabric detail issues: empty.
- Received stock quantity: zero; fabric readiness pending.

The browser still opened “Fabric Details Required” and claimed details were
missing. There was no wrong order ID or garment-line association in the
reproduced case. Python also maintained a separate mandatory-fabric gate, while
an unused duplicate validator retained the old rule.

## Resulting rule

Fabric records, material completeness, stock quantities, shortage diagnostics
and configured fabric requirements are not prerequisites for Start Stitching.
The browser and Python transition validator enforce the same rule, including
direct `write({'state': 'stitching'})` calls.

- No fabric records: allow when the remaining order requirements are met.
- Only unused generated slots: no cutting operation is required.
- Saved fabric with completed cutting: allow despite pending stock quantities
  or optional fabric-detail diagnostics.
- Existing saved fabric with incomplete cutting: the earlier cutting-before-
  stitching rule remains enforced.
- Customer measurements, garment/order validation, required style choices,
  tailor assignment and delivery date remain mandatory as before.

Fabric quantities/readiness remain available in Fabric Management. They are
informational for stitching. No fake fabric or cutting confirmation is created.
Fabric source/color validation on actual fabric registration, order/garment
relationships, cutter/tailor assignment, cutting history, inventory protections,
accounting and delivery payment guards are retained.

Repeat orders skip copying unused generated slots as real registrations. All
entered fabric records continue to be copied with fresh cutting state; source
records are never deleted or modified by this filtering.

## Component removal

The earlier removed `tailoring.order.line.fabric.requirement_id` remains absent
from the Python registry, active views and database. Its migration and absence
tests are retained. There are no active references to that obsolete selector;
garment fabric-quantity configuration is separate and remains available.

## Files changed for this task

- `__manifest__.py`
- `models/tailoring_order.py`
- `models/fabric_management.py`
- `models/customer_history.py`
- `static/src/js/order_management.js`
- `tests/js/order_management.test.mjs`
- `tests/test_stitching_fabric.py`
- `tests/test_tailoring_order.py`
- `docs/optional_fabric_stitching.md`

The pre-existing uncommitted customer-phone fix is preserved. This task does not
change measurement fields, Classic/Modern views, print templates or other modules.

## Actual verification

All runtime operations used isolated database `nx_fabric_remove_20261113`.

- Final focused Python run: 121 tests, zero failures, zero errors. Coverage:
  stitching with/without fabric, stock-pending saved fabric, real cutting guards,
  direct/combined state writes, required measurements/tailor/date, fabric
  registration and links, cutting history, repeat orders, payments, order
  lifecycle, Classic measurements and report rendering.
- All 17 JavaScript test files passed, including optional fabric and mandatory
  measurement/cutting dialog checks.
- Syntax checks and `git diff --check` passed.
- Actual Chrome Start Stitching succeeded with zero fabric records.
- Actual Chrome Start Stitching succeeded with a saved zero-quantity fabric,
  correct order/line IDs and completed cutting. Reopen retained fabric links,
  quantity, status and cutting history exactly.
- Customer, Counter and Tailor HTML receipts rendered unchanged.
- Only severe browser entry: unrelated `/favicon.ico` 404.
- Registry and SQL checks confirmed no obsolete Component field/column metadata.

The initial regression run had two failures: a core test still expected fabric
to be mandatory, and a print test assumed at least three measurements for a
single-measurement temporary browser configuration. The obsolete workflow
expectation was updated, and only temporary reproduction configurations were
archived in the test database before the final passing run. No print template
or measurement definition was changed to address that test setup issue.

Evidence:

- `/tmp/nx-optional-fabric/before.json` and `before.png`
- `/tmp/nx-optional-fabric/results.json`
- `/tmp/nx-optional-fabric/saved-fabric-stitching.png`
- `/tmp/nx-stitching-before.log` and `/tmp/nx-stitching-after.log`
- `/tmp/nx-optional-fabric-python-final.log`
- `/tmp/nx-optional-fabric-js.log`

No live customer database was upgraded or restarted. Native OS printing and a
full module-wide regression run were not performed for this change. Nothing was
committed or pushed as part of this task.
