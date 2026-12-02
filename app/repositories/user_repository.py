from app.extensions import db
from app.models.user import User


def get_by_id(user_id):
    return User.query.get(user_id)


def get_by_email(email: str):
    return User.query.filter_by(email=email.lower()).first()


def list_by_organization(organization_id):
    return User.query.filter_by(organization_id=organization_id).all()


def save(user: User) -> User:
    db.session.add(user)
    db.session.commit()
    return user
