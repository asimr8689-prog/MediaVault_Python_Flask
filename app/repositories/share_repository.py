from app.extensions import db
from app.models.share_link import ShareLink


def get_by_token(token: str):
    return ShareLink.query.filter_by(token=token).first()


def list_by_asset(asset_id):
    return ShareLink.query.filter_by(asset_id=asset_id).all()


def save(link: ShareLink) -> ShareLink:
    db.session.add(link)
    db.session.commit()
    return link
