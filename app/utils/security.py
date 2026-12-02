"""Password hashing, JWT issuance, and API-key hashing.

Uses werkzeug's hashing helpers (a Flask dependency, so always present
alongside Flask) and PyJWT. Nothing here touches the database directly,
so the functions can be unit tested with plain strings.
"""
from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from werkzeug.security import check_password_hash, generate_password_hash

JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_TTL_MINUTES = 30
REFRESH_TOKEN_TTL_DAYS = 14


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="pbkdf2:sha256", salt_length=16)


def verify_password(password: str, password_hash: str) -> bool:
    if not password_hash:
        return False
    return check_password_hash(password_hash, password)


def hash_api_key(raw_key: str) -> str:
    """API keys are long random strings (high entropy), so a fast SHA-256
    digest is sufficient and lets lookups use an indexed equality query,
    unlike a slow, salted password hash which cannot be looked up by value.
    """
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def issue_access_token(secret_key: str, user_id: str, organization_id: str,
                        role: str, ttl_minutes: int = ACCESS_TOKEN_TTL_MINUTES) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": user_id,
        "org": organization_id,
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=ttl_minutes),
    }
    return jwt.encode(payload, secret_key, algorithm=JWT_ALGORITHM)


def issue_refresh_token(secret_key: str, user_id: str,
                         ttl_days: int = REFRESH_TOKEN_TTL_DAYS) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": user_id,
        "type": "refresh",
        "iat": now,
        "exp": now + timedelta(days=ttl_days),
    }
    return jwt.encode(payload, secret_key, algorithm=JWT_ALGORITHM)


def decode_token(secret_key: str, token: str) -> dict[str, Any]:
    """Raises jwt.PyJWTError subclasses (ExpiredSignatureError, InvalidTokenError)
    on failure; callers map those to HTTP 401.
    """
    return jwt.decode(token, secret_key, algorithms=[JWT_ALGORITHM])
