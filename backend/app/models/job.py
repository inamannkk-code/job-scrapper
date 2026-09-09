import datetime
from enum import Enum
from typing import List, Optional
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
from app.models.folder import job_folders
from app.models.tag import job_tags


class RemoteType(str, Enum):
    REMOTE = "REMOTE"
    HYBRID = "HYBRID"
    ONSITE = "ONSITE"
    UNKNOWN = "UNKNOWN"


class JobStatus(str, Enum):
    INBOX = "INBOX"
    SHORTLISTED = "SHORTLISTED"
    IN_REVIEW = "IN_REVIEW"
    APPLIED = "APPLIED"
    ARCHIVED = "ARCHIVED"
    NOT_RELEVANT = "NOT_RELEVANT"
    TRASH = "TRASH"
    FAVORITE = "FAVORITE"
    UNVIEWED = "UNVIEWED"
    VIEWED = "VIEWED"


class EmploymentType(str, Enum):
    FULL_TIME = "FULL_TIME"
    PART_TIME = "PART_TIME"
    CONTRACT = "CONTRACT"
    INTERNSHIP = "INTERNSHIP"
    TEMPORARY = "TEMPORARY"
    OTHER = "OTHER"


class ExperienceLevel(str, Enum):
    ENTRY = "ENTRY"
    MID = "MID"
    SENIOR = "SENIOR"
    LEAD = "LEAD"
    EXECUTIVE = "EXECUTIVE"
    UNKNOWN = "UNKNOWN"


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), default="00000000-0000-0000-0000-000000000001", nullable=False, index=True
    )
    
    title: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    # Hiring Company (employer offering the role)
    hiring_company: Mapped[Optional[str]] = mapped_column(String(255), index=True, nullable=True)
    company: Mapped[str] = mapped_column(String(255), index=True, nullable=False)

    # Origin Website Attribution
    source_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_name_cached: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    source_url: Mapped[Optional[str]] = mapped_column(String(2048), nullable=True)
    apply_url: Mapped[str] = mapped_column(String(2048), nullable=False)

    location: Mapped[Optional[str]] = mapped_column(String(255), index=True, nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    
    remote_type: Mapped[RemoteType] = mapped_column(
        SAEnum(RemoteType, native_enum=False, length=64, create_constraint=False), default=RemoteType.UNKNOWN, index=True, nullable=False
    )
    employment_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    experience_level: Mapped[ExperienceLevel] = mapped_column(
        SAEnum(ExperienceLevel, native_enum=False, length=64, create_constraint=False), default=ExperienceLevel.UNKNOWN, index=True, nullable=False
    )

    # Salary Data
    salary_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    salary_max: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    salary_currency: Mapped[Optional[str]] = mapped_column(String(10), default="USD", nullable=True)
    salary_raw: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Categorization
    category_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    subcategory_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("subcategories.id", ondelete="SET NULL"), nullable=True, index=True
    )

    description_markdown: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    status: Mapped[JobStatus] = mapped_column(
        SAEnum(JobStatus, native_enum=False, length=64, create_constraint=False), default=JobStatus.INBOX, index=True, nullable=False
    )
    
    is_ai_enriched: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    dedup_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)

    first_seen_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        nullable=False,
        index=True
    )
    last_updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        onupdate=lambda: datetime.datetime.now(datetime.timezone.utc),
        nullable=False,
        index=True
    )

    # Relationships
    workspace = relationship("Workspace", back_populates="jobs")
    source = relationship("Source")
    category: Mapped[Optional["Category"]] = relationship("Category", back_populates="jobs", foreign_keys=[category_id])
    subcategory: Mapped[Optional["Subcategory"]] = relationship("Subcategory", back_populates="jobs", foreign_keys=[subcategory_id])
    folders: Mapped[List["Folder"]] = relationship("Folder", secondary=job_folders, back_populates="jobs")
    tags: Mapped[List["Tag"]] = relationship("Tag", secondary=job_tags, back_populates="jobs")
    job_sources: Mapped[List["JobSource"]] = relationship("JobSource", back_populates="job", cascade="all, delete-orphan")

    @property
    def source_name(self) -> Optional[str]:
        if self.source:
            return self.source.custom_name or self.source.name
        if self.source_name_cached:
            return self.source_name_cached
        if self.job_sources and len(self.job_sources) > 0 and self.job_sources[0].source:
            return self.job_sources[0].source.custom_name or self.job_sources[0].source.name
        return None


# Composite search index
Index("ix_jobs_title_company_location", Job.title, Job.company, Job.location)
Index("ix_jobs_workspace_source", Job.workspace_id, Job.source_id)
Index("ix_jobs_workspace_status", Job.workspace_id, Job.status)
