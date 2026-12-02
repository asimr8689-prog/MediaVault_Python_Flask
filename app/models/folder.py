from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Folder(Base):
    """A folder (collection) that assets can be organized into.

    Folders are hierarchical (self-referential parent_id) and always
    scoped to one organization.
    """
    __tablename__ = "folders"

    organization_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parent_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("folders.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    organization = relationship("Organization", back_populates="folders")
    parent = relationship("Folder", remote_side="Folder.id", backref="children")
    assets = relationship("Asset", back_populates="folder")
