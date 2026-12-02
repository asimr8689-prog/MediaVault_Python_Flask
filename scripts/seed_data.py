"""Populate a fresh database with realistic sample data.

Run with: `flask --app wsgi shell < scripts/seed_data.py` or
`python -m scripts.seed_data` inside an app context. Unexecuted in the
sandbox this project was built in (no SQLAlchemy available there) —
see PROJECT_REPORT.md.
"""
from app import create_app
from app.extensions import db
from app.models import Asset, Folder, Organization, Tag, User
from app.services.rbac import Role
from app.utils.security import hash_password
from app.utils.tokens import generate_storage_key


def run():
    app = create_app()
    with app.app_context():
        db.drop_all()
        db.create_all()

        acme = Organization(name="Acme Media Co", slug="acme-media")
        globex = Organization(name="Globex Creative", slug="globex-creative")
        db.session.add_all([acme, globex])
        db.session.flush()

        admin = User(
            organization_id=acme.id, email="admin@acme.test",
            password_hash=hash_password("Password123"), full_name="Ada Admin",
            role=Role.ADMINISTRATOR.value,
        )
        editor = User(
            organization_id=acme.id, email="editor@acme.test",
            password_hash=hash_password("Password123"), full_name="Eli Editor",
            role=Role.EDITOR.value,
        )
        viewer = User(
            organization_id=acme.id, email="viewer@acme.test",
            password_hash=hash_password("Password123"), full_name="Vic Viewer",
            role=Role.VIEWER.value,
        )
        other_admin = User(
            organization_id=globex.id, email="admin@globex.test",
            password_hash=hash_password("Password123"), full_name="Gus Globex",
            role=Role.ADMINISTRATOR.value,
        )
        db.session.add_all([admin, editor, viewer, other_admin])

        marketing = Folder(organization_id=acme.id, name="Marketing")
        db.session.add(marketing)
        db.session.flush()
        social = Folder(organization_id=acme.id, parent_id=marketing.id, name="Social Media")
        db.session.add(social)

        tag_hero = Tag(organization_id=acme.id, name="hero-image")
        tag_draft = Tag(organization_id=acme.id, name="draft")
        db.session.add_all([tag_hero, tag_draft])
        db.session.flush()

        import uuid
        asset_id = uuid.uuid4()
        sample_asset = Asset(
            id=asset_id,
            organization_id=acme.id,
            folder_id=marketing.id,
            uploaded_by_id=editor.id,
            filename="product-launch-banner.jpg",
            original_filename="product-launch-banner.jpg",
            extension="jpg",
            mime_type="image/jpeg",
            storage_key=generate_storage_key(str(acme.id), str(asset_id), "jpg"),
            size_bytes=482_300,
            checksum_sha256="0" * 64,  # placeholder; real uploads compute this from content
            processing_status="ready",
            tags=[tag_hero],
        )
        db.session.add(sample_asset)

        db.session.commit()
        print("Seed data created: 2 organizations, 4 users, 1 folder tree, 2 tags, 1 asset.")


if __name__ == "__main__":
    run()
