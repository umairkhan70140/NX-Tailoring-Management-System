"""Stable, non-production phone numbers for existing named-customer fixtures."""
from hashlib import sha256


def fixture_phone(customer_name):
    suffix = int.from_bytes(sha256(str(customer_name).encode()).digest()[:4], 'big') % 10_000_000
    return f'0300-{suffix:07d}'
