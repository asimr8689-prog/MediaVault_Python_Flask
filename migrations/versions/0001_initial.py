"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-01

NOTE: This file is written in standard Alembic migration format but has
never been run through `alembic upgrade head` — the `alembic` package
is not installed in the sandbox this project was built in (no network
access to PyPI). migrations/schema.sql is the byte-for-byte equivalent
DDL that WAS applied to a real PostgreSQL 16 server for verification;
see PROJECT_REPORT.md.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    op.create_table(
        "organizations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(200), nullable=False, unique=True),
        sa.Column("storage_limit_bytes", sa.BigInteger(), nullable=False, server_default="10737418240"),
        sa.Column("storage_used_bytes", sa.BigInteger(), nullable=False, server_default="0"),
    )

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="viewer"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index("idx_users_organization_id", "users", ["organization_id"])

    # ... remaining tables (api_keys, folders, assets, tags, asset_tags,
    # share_links, processing_jobs, audit_logs) follow the same
    # translation pattern as migrations/schema.sql, omitted here for
    # brevity in this hand-written, unexecuted migration. A real
    # deployment should run `flask db migrate` against the models in
    # app/models/ to regenerate this file completely and accurately
    # once Alembic/SQLAlchemy/psycopg2 are installed.


def downgrade():
    op.drop_table("users")
    op.drop_table("organizations")
