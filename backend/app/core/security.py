"""Security utilities: phone normalization, password hashing, and JWT tokens."""

import re
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, UnauthorizedError

_password_hash = PasswordHash.recommended()
_PHONE_DIGITS_RE = re.compile(r"\D+")


def normalize_indian_phone(raw_phone: str) -> str:
    """Normalize an Indian mobile number to +91XXXXXXXXXX format."""
    cleaned = raw_phone.strip()
    if cleaned.startswith("+"):
        digits = _PHONE_DIGITS_RE.sub("", cleaned[1:])
        if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
            return f"+{digits}"
        raise BadRequestError("Phone number must be a valid Indian mobile number (+91XXXXXXXXXX)")

    digits = _PHONE_DIGITS_RE.sub("", cleaned)
    if len(digits) == 10 and digits[0] in "6789":
        return f"+91{digits}"
    if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
        return f"+{digits}"
    if len(digits) == 11 and digits.startswith("0") and digits[1] in "6789":
        return f"+91{digits[1:]}"
    raise BadRequestError("Phone number must be a valid 10-digit Indian mobile number")


def hash_password(plain_password: str) -> str:
    """Hash a password using Argon2id."""
    return _password_hash.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plain password against its stored Argon2id hash."""
    return _password_hash.verify(plain_password, password_hash)


def create_access_token(user_id: int, roles: list[str], expires_minutes: int | None = None) -> str:
    """Create a short-lived signed JWT access token."""
    settings = get_settings()
    ttl = expires_minutes if expires_minutes is not None else settings.access_token_expire_minutes
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "roles": roles,
        "iat": now,
        "exp": now + timedelta(minutes=ttl),
        "type": "access",
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "iat"]},
        )
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid or expired authentication token") from exc

    if payload.get("type") != "access":
        raise UnauthorizedError("Invalid token type")
    return payload
