"""Request-scoped authentication: JWT bearer tokens and API keys.

Populates `flask.g.current_user` (or `g.current_api_key` for machine
clients) so downstream code has a single place to read "who is making
this request" without re-parsing headers.
"""
from __future__ import annotations

from datetime import UTC
from functools import wraps

from flask import current_app, g, request

from app.models.api_key import ApiKey
from app.models.user import User
from app.services.rbac import require_permission
from app.utils.security import decode_token, hash_api_key


class AuthenticationError(Exception):
    pass


def _authenticate_jwt(token: str):
    payload = decode_token(current_app.config["SECRET_KEY"], token)
    if payload.get("type") != "access":
        raise AuthenticationError("Not an access token.")
    user = User.query.get(payload["sub"])
    if user is None or not user.is_active:
        raise AuthenticationError("User not found or inactive.")
    return user


def _authenticate_api_key(raw_key: str):
    key_hash = hash_api_key(raw_key)
    api_key = ApiKey.query.filter_by(key_hash=key_hash).first()
    if api_key is None or not api_key.is_active:
        raise AuthenticationError("Invalid or revoked API key.")
    from datetime import datetime
    api_key.last_used_at = datetime.now(UTC)
    from app.extensions import db
    db.session.add(api_key)
    db.session.commit()
    return api_key.user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        api_key_header = request.headers.get("X-API-Key")

        if api_key_header:
            user = _authenticate_api_key(api_key_header)
        elif auth_header.startswith("Bearer "):
            user = _authenticate_jwt(auth_header.removeprefix("Bearer ").strip())
        else:
            raise AuthenticationError("Missing Authorization header or X-API-Key.")

        g.current_user = user
        return view(*args, **kwargs)
    return wrapped


def permission_required(permission: str):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            require_permission(g.current_user.role, permission)
            return view(*args, **kwargs)
        return wrapped
    return decorator
