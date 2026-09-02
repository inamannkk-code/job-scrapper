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
    UNVIEWED = "UNVIEWED"
    VIEWED = "VIEWED"
    NOT_RELEVANT = "NOT_RELEVANT"
    FAVORITE = "FAVORITE"
    TRASH = "TRASH"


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
    title: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    company: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    location: Mapped[Optional[str]] = mapped_column(String(255), index=True, nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    
    remote_type: Mapped[RemoteType] = mapped_column(
        SAEnum(RemoteType, native_enum=False), default=RemoteType.UNKNOWN, index=True, nullable=False
    )
    employment_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    experience_level: Mapped[ExperienceLevel] = mapped_column(
        SAEnum(ExperienceLevel, native_enum=False), default=ExperienceLevel.UNKNOWN, index=True, nullable=False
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
    apply_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    
    status: Mapped[JobStatus] = mapped_column(
        SAEnum(JobStatus, native_enum=False), default=JobStatus.UNVIEWED, index=True, nullable=False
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
    category: Mapped[Optional["Category"]] = relationship("Category", back_populates="jobs", foreign_keys=[category_id])
    subcategory: Mapped[Optional["Subcategory"]] = relationship("Subcategory", back_populates="jobs", foreign_keys=[subcategory_id])
    folders: Mapped[List["Folder"]] = relationship("Folder", secondary=job_folders, back_populates="jobs")
    tags: Mapped[List["Tag"]] = relationship("Tag", secondary=job_tags, back_populates="jobs")
    job_sources: Mapped[List["JobSource"]] = relationship("JobSource", back_populates="job", cascade="all, delete-orphan")


# Composite search index
Index("ix_jobs_title_company_location", Job.title, Job.company, Job.location)
