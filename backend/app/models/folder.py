import datetime
from typing import List, Optional
from sqlalchemy import DateTime, ForeignKey, Integer, String, Table, Column
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base

job_folders = Table(
    "job_folders",
    Base.metadata,
    Column("job_id", Integer, ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True),
    Column("folder_id", Integer, ForeignKey("folders.id", ondelete="CASCADE"), primary_key=True),
    Column("added_at", DateTime(timezone=True), default=lambda: datetime.datetime.now(datetime.timezone.utc)),
)


class Folder(Base):
    __tablename__ = "folders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), default="00000000-0000-0000-0000-000000000001", nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    color: Mapped[str] = mapped_column(String(32), default="#3B82F6", nullable=False)  # Hex color code
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        nullable=False
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        onupdate=lambda: datetime.datetime.now(datetime.timezone.utc),
        nullable=False
    )

    # Relationships
    workspace = relationship("Workspace", back_populates="folders")
    jobs: Mapped[List["Job"]] = relationship("Job", secondary=job_folders, back_populates="folders")
