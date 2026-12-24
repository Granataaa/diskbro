"""Hashing and checking of passwords, with Argon2."""

from pwdlib import PasswordHash

_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Return the hash to save in place of the password."""
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Tell whether the hash was made from this password."""
    return _hasher.verify(password, password_hash)
