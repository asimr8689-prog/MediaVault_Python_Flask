"""Centralized error handling: every error response shares one JSON envelope
shape, and internal exception types/messages never leak to the client.
"""
from __future__ import annotations

import logging

import jwt
from flask import Blueprint, current_app, jsonify

from app.api.auth_decorators import AuthenticationError
from app.services.asset_service import AssetNotFoundError, CrossOrganizationAccessError
from app.services.auth_service import (
    AccountDisabledError,
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
)
from app.services.rbac import PermissionDenied
from app.services.sharing_service import ShareLinkError
from app.services.storage.base import ObjectNotFoundError
from app.services.storage_quota_service import StorageQuotaExceededError
from app.utils.validators import ValidationError

logger = logging.getLogger("mediavault")

errors_bp = Blueprint("errors", __name__)


def error_response(status_code: int, code: str, message: str, details: dict | None = None):
    payload = {"error": {"code": code, "message": message}}
    if details:
        payload["error"]["details"] = details
    return jsonify(payload), status_code


def register_error_handlers(app):
    @app.errorhandler(ValidationError)
    def handle_validation_error(exc):
        return error_response(400, "validation_error", str(exc))

    @app.errorhandler(InvalidCredentialsError)
    @app.errorhandler(AccountDisabledError)
    @app.errorhandler(AuthenticationError)
    def handle_auth_error(exc):
        return error_response(401, "unauthorized", str(exc))

    @app.errorhandler(jwt.ExpiredSignatureError)
    def handle_expired_token(exc):
        return error_response(401, "token_expired", "Access token has expired.")

    @app.errorhandler(jwt.PyJWTError)
    def handle_bad_token(exc):
        return error_response(401, "invalid_token", "Access token is invalid.")

    @app.errorhandler(PermissionDenied)
    def handle_permission_denied(exc):
        return error_response(403, "forbidden", str(exc))

    @app.errorhandler(EmailAlreadyRegisteredError)
    def handle_conflict(exc):
        return error_response(409, "conflict", str(exc))

    @app.errorhandler(AssetNotFoundError)
    @app.errorhandler(CrossOrganizationAccessError)
    @app.errorhandler(ObjectNotFoundError)
    def handle_not_found(exc):
        # Cross-organization access is deliberately reported as 404, never
        # 403 — this avoids confirming to an attacker that a given asset
        # id exists at all outside their own organization.
        return error_response(404, "not_found", "The requested resource was not found.")

    @app.errorhandler(StorageQuotaExceededError)
    def handle_quota_exceeded(exc):
        return error_response(413, "storage_quota_exceeded", str(exc))

    @app.errorhandler(ShareLinkError)
    def handle_share_link_error(exc):
        return error_response(410, "share_link_error", str(exc))

    @app.errorhandler(404)
    def handle_404(exc):
        return error_response(404, "not_found", "The requested resource was not found.")

    @app.errorhandler(405)
    def handle_405(exc):
        return error_response(405, "method_not_allowed", "This method is not allowed on this endpoint.")

    @app.errorhandler(429)
    def handle_429(exc):
        return error_response(429, "rate_limited", "Too many requests. Please slow down.")

    @app.errorhandler(Exception)
    def handle_unexpected(exc):
        logger.exception("Unhandled exception")
        if current_app.debug:
            raise exc
        return error_response(500, "internal_error", "An unexpected error occurred.")
