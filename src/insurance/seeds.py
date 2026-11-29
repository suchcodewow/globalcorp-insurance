"""Per-customer seeds, identical to every other Globalcorp service.

The seed is the most significant 64 bits of a type-3 (MD5) UUID of ``"<domain>:<username>"``,
which is Java's ``UUID.nameUUIDFromBytes(...).getMostSignificantBits()``. Python's ``uuid.uuid3``
can't be used: it hashes a namespace too.
"""

import hashlib

DOMAIN = "insurance"


def for_user(username: str, domain: str = DOMAIN) -> int:
    # MD5 only derives a stable demo seed; it is not used for security.
    digest = bytearray(hashlib.md5(f"{domain}:{username}".encode(), usedforsecurity=False).digest())
    digest[6] = (digest[6] & 0x0F) | 0x30  # version 3
    digest[8] = (digest[8] & 0x3F) | 0x80  # IETF variant
    return int.from_bytes(digest[:8], "big", signed=True)
