"""Small password helpers for ModelWatch's local showcase login."""

import hashlib
import hmac


ITERATIONS = 450_000


def password_hash(password: str, salt_hex: str) -> str:
    """Return a slow PBKDF2 hash; never save the plain password."""
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), ITERATIONS
    ).hex()


def check_login(login_id: str, password: str, config) -> bool:
    """Check an ID and password from Streamlit secrets."""
    if not login_id or not password:
        return False
    expected_id = str(config.get("username", ""))
    salt_hex = str(config.get("salt", ""))
    expected_hash = str(config.get("password_hash", ""))
    if not expected_id or not salt_hex or not expected_hash:
        return False
    try:
        actual_hash = password_hash(password, salt_hex)
    except (ValueError, TypeError):
        return False
    same_id = hmac.compare_digest(login_id.strip().encode(), expected_id.encode())
    same_password = hmac.compare_digest(actual_hash, expected_hash)
    return same_id and same_password
