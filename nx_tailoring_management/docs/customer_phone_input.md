# Pakistani customer mobile numbers

Version 19.0.2.0.36 replaces the international selector with one telephone input.
Placeholder/storage: `0300-0000000`. Valid numbers have exactly 11 ASCII digits,
start with `03`, and have one dash after digit four. The dash appears when the
fifth digit is typed. Paste is formatted, input is limited to 11 digits, and
cursor position follows the digit position during edits. Invalid/incomplete
numbers cannot be saved through either UI or direct ORM/RPC calls.

The existing order/customer Char fields are reused. Buffered typing and serialized
commits protect drafts from asynchronous onchange responses. Customer profile,
order entry and customer search share the same local formatting/identity helpers.
Existing final-four-digit Customer IDs and normalized search keys remain stable.
Ordinary non-tailoring contacts are unaffected.

No libphonenumber-js or Python phonenumbers runtime dependency remains. Country
selectors, flags, country metadata fields and configuration RPC were removed.
Obsolete database country columns are left untouched as historical data; no
country metadata is used by the application.

Migration 36 backs up scoped customer/order phone strings to a private attachment
linked to a System-only configuration parameter before changing any values. Valid
historical Pakistani `+92`/`0092` numbers are localized. Foreign or invalid old
numbers remain unchanged for explicit correction, rather than being truncated or
assigned an invented Pakistani number. Existing migration 34's international
normalization is superseded when upgrading directly from an older version.

Upgrade the module with `-u nx_tailoring_management` after deployment and restart
Odoo to load the new Python code and assets. Verification uses an isolated test
database; production is not changed automatically.

Verification: isolated module upgrade completed successfully; 32 focused Odoo
phone/customer identity/history tests and all 17 JavaScript test files passed.
Chrome verified continuous typing, fifth-digit dash insertion, the 11-digit cap,
middle editing and save/reopen. No production upgrade or Git push was performed.
