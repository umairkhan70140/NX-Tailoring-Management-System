"""Pakistani mobile validation and compatible historical phone identity."""
import re
import unicodedata
from odoo import _
from odoo.exceptions import ValidationError


def phone_digits(value):
    return ''.join(str(unicodedata.decimal(c)) for c in str(value or '') if c.isdecimal())


def legacy_local_phone(value):
    text = str(value or '').strip()
    digits = phone_digits(text)
    if text.startswith(('+92', '0092')):
        digits = '0' + digits[(4 if text.startswith('00') else 2):]
    if re.fullmatch(r'03[0-9]{9}', digits):
        return digits[:4] + '-' + digits[4:]
    return str(value or '')


def normalize_customer_phone(value, country=None):
    if not value:
        return value
    text = str(value).strip()
    if not re.fullmatch(r'03[0-9]{2}-?[0-9]{7}', text):
        raise ValidationError(_('Enter a Pakistani mobile number with exactly 11 digits starting with 03, such as 0300-0000000.'))
    return text[:4] + '-' + text.replace('-', '')[4:]


def phone_identity(value, country=None):
    local = legacy_local_phone(value)
    digits = phone_digits(local)
    # Keep existing search keys/customer identity stable across representation changes.
    return '92' + digits[1:] if re.fullmatch(r'03[0-9]{9}', digits) else phone_digits(value)


def display_phone(value, country=None):
    return legacy_local_phone(value)
