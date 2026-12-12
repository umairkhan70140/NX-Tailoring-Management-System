# Stitching prices and automatic receipts

Version 19.0.2.0.39.

New garment lines default to PKR 2,200. The selectable presets are 2,200 / 2,400 /
2,600 / 2,800 / 3,000 plus Custom Price. Selecting Custom Price clears the current
price and shows an empty native numeric input after the onchange finishes. Custom
zero is not replaced by an order price/default. Existing saved prices are not
migrated or rewritten. Quantity × price, totals and draft-invoice synchronization
continue to use the existing calculations.

## Automatic receiving

Enter Amount Received Now and finish by leaving the input or pressing Enter.
Typing does not post payments. Empty/zero input does nothing. Positive completed
input saves pending order edits, then uses the existing account.payment.register
wizard server-side to create/post/reconcile the payment. No payment modal or
Register Payment button is shown in the tailoring order. Paid totals reload only
after server success; the input clears and a success message appears. On failure,
the amount and operation token remain available for retry and no optimistic paid
balance is shown.

Advance Received is editable for the initial advance while no payment/advance has
been recorded. It registers through the same automatic receipt flow on blur or
Enter, including a full-order advance. Once recorded it becomes a historical
display; use Amount Received Now for later receipts. The first partial accounting
receipt through Amount Received Now also fills Advance Received if it was zero.
Later receipts retain that historical amount. Previously entered manual advances
without an accounting payment are not silently converted or backdated: reconcile
those in Accounting before receiving further amounts. Payment dates and references
remain standard Odoo accounting records.

Each automatic receipt has a UUID stored on its resulting account.payment. A
retry with the same token returns the existing payment, including after the
transient wizard has gone. Tokens cannot be supplied through ordinary payment
create/write calls. Order/invoice/wizard row locks serialize confirmations. Negative,
non-finite and excessive amounts fail server-side. Failed reconciliation rolls back
payment creation; company access, invoice permissions and standard accounting
permissions apply without sudo. No separate receipt ledger is introduced.

## Company setup

In Settings → Tailoring Management → Payment Receiving, select the company's
Automatic Receipt Journal. It must belong to that company and have one manual
incoming payment method with valid receipt-account configuration. If no journal is
configured, only one unambiguous eligible journal can be selected automatically;
otherwise the input reports a configuration error and retains the amount. No
production journal has been selected on the user's behalf.

Financial Breakdown shows labels on the left, right-aligned amounts, one editable
receiving input and a prominent remaining balance. Currency comes from the actual
order (PKR under the existing Tailoring Currency setting). Historical foreign
currency amounts are never relabelled PKR or converted by this UI change. Select
PKR in the existing currency setting when configuring new PKR orders.

## Warning correction

`/tmp/nx_auto_pay_edit.py` parses/compiles successfully. The reported `<string>:13`
"Unexpected indentation" and `<string>:16` "Block quote ends without a blank line"
messages were Docutils diagnostics from the manifest description's nested list,
not Python or heredoc syntax errors. Corrected description spacing eliminates both
warnings without rewriting the payment implementation.

## Changed files

All paths are inside nx_tailoring_management:

- __manifest__.py
- models/receive_payment.py
- models/tailoring_order_line.py
- views/tailoring_order_views.xml
- views/res_config_settings_views.xml
- static/src/js/receive_payment.js
- static/src/js/stitching_price.js
- static/src/xml/receive_payment.xml
- static/src/xml/stitching_price.xml
- static/src/scss/receive_payment.scss
- tests/js/receive_payment.test.mjs
- tests/js/stitching_price.test.mjs
- tests/test_delivery_payment.py
- i18n/ur.po
- docs/payment_receiving.md

Verification uses the isolated nx_print_copies_20261113 database. Node tests cover
single completion, duplicate events, token-preserving network retries, invalid
input, price choices and blank custom display. Odoo tests cover automatic and
manual accounting registration, replay, invalid receipts, failed-receipt recovery,
price totals, legacy prices and delivery/payment guards. Chrome checks cover the
new 2,200 default, all choices, an empty custom input, zero/typing without posting,
failed-overpayment retention, 1,000 + 500 + 1,500 receipts via Enter/blur, unchanged
initial advance, paid invoice status and refresh without duplicate payments.
Production was not upgraded. No commit or push has been performed for this change.
