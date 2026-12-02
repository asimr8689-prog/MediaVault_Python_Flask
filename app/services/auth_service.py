"""Registration, login, and token issuance."""
from __future__ import annotations

from app.extensions import db
from app.models.organization import Organization
from app.models.user import User
from app.services.rbac import Role
from app.utils.security import hash_password, issue_access_token, issue_refresh_token, verify_password
from app.utils.validators import ValidationError, is_valid_email, is_valid_password, is_valid_slug


class AuthError(Exception):
    pass


class EmailAlreadyRegisteredError(AuthError):
    pass


class InvalidCredentialsError(AuthError):
    pass


class AccountDisabledError(AuthError):
    pass


def register_organization_and_admin(org_name: str, org_slug: str, email: str,
                                     password: str, full_name: str) -> tuple[Organization, User]:
    """First user of a new organization/workspace is always an administrator."""
    if not is_valid_slug(org_slug):
        raise ValidationError("Organization slug must be lowercase, alphanumeric, hyphen-separated.")
    if not is_valid_email(email):
        raise ValidationError("Invalid email address.")
    if not is_valid_password(password):
        raise ValidationError("Password must be at least 8 characters and include a letter and a digit.")

    if User.query.filter_by(email=email.lower()).first() is not None:
        raise EmailAlreadyRegisteredError(f"Email '{email}' is already registered.")
    if Organization.query.filter_by(slug=org_slug).first() is not None:
        raise ValidationError(f"Organization slug '{org_slug}' is already taken.")

    organization = Organization(name=org_name, slug=org_slug)
    db.session.add(organization)
    db.session.flush()  # obtain organization.id before creating the user

    user = User(
        organization_id=organization.id,
        email=email.lower(),
        password_hash=hash_password(password),
        full_name=full_name,
        role=Role.ADMINISTRATOR.value,
        is_active=True,
    )
    db.session.add(user)
    db.session.commit()
    return organization, user


def invite_user(organization_id, email: str, password: str, full_name: str,
                 role: str = Role.VIEWER.value) -> User:
    if not is_valid_email(email):
        raise ValidationError("Invalid email address.")
    if User.query.filter_by(email=email.lower()).first() is not None:
        raise EmailAlreadyRegisteredError(f"Email '{email}' is already registered.")

    user = User(
        organization_id=organization_id,
        email=email.lower(),
        password_hash=hash_password(password),
        full_name=full_name,
        role=role,
        is_active=True,
    )
    db.session.add(user)
    db.session.commit()
    return user


def authenticate(email: str, password: str) -> User:
    user = User.query.filter_by(email=email.lower()).first()
    if user is None or not verify_password(password, user.password_hash):
        raise InvalidCredentialsError("Invalid email or password.")
    if not user.is_active:
        raise AccountDisabledError("This account has been disabled.")
    return user


def issue_tokens(secret_key: str, user: User) -> dict:
    return {
        "access_token": issue_access_token(secret_key, str(user.id), str(user.organization_id), user.role),
        "refresh_token": issue_refresh_token(secret_key, str(user.id)),
        "token_type": "Bearer",
    }
