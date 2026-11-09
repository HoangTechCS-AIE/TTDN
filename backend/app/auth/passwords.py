"""Password hashing with the standard library only (PBKDF2-SHA256), so scripts can import it cheaply."""

import hashlib
import hmac
import secrets
from typing import Optional

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 600_000  # OWASP 2023 recommendation for PBKDF2-SHA256


def _derive(password: str, salt: bytes, iterations: int) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations).hex()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{ALGORITHM}${ITERATIONS}${salt.hex()}${_derive(password, salt, ITERATIONS)}"


def verify_password(password: str, stored_hash: Optional[str]) -> bool:
    """False for accounts without a password: they cannot log in until an admin sets one."""
    if not stored_hash:
        return False
    try:
        algorithm, iterations, salt_hex, digest = stored_hash.split("$")
        if algorithm != ALGORITHM:
            return False
        candidate = _derive(password, bytes.fromhex(salt_hex), int(iterations))
    except ValueError:
        return False
    return hmac.compare_digest(candidate, digest)
