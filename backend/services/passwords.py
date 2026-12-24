"""Hashing and checking of passwords, with Argon2.

Both functions normalise the password first: "é" can arrive as one character or as "e" followed by
an accent, and the two would give different hashes.
"""

from unicodedata import normalize

from pwdlib import PasswordHash

_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Return the hash to save in place of the password."""
    return _hasher.hash(normalize("NFC", password))


def verify_password(password: str, password_hash: str) -> bool:
    """Tell whether the hash was made from this password."""
    return _hasher.verify(normalize("NFC", password), password_hash)
