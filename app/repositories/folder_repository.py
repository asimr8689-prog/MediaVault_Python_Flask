from app.extensions import db
from app.models.folder import Folder


def get_by_id(folder_id):
    return Folder.query.get(folder_id)


def list_by_organization(organization_id, parent_id=None):
    return Folder.query.filter_by(organization_id=organization_id, parent_id=parent_id).all()


def save(folder: Folder) -> Folder:
    db.session.add(folder)
    db.session.commit()
    return folder


def delete(folder: Folder) -> None:
    db.session.delete(folder)
    db.session.commit()
