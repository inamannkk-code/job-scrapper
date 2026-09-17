import datetime
from enum import Enum
from typing import List, Optional
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, JSON, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base


class ScraperType(str, Enum):
    ATS = "ATS"
    GENERIC = "GENERIC"


class ATSType(str, Enum):
    GREENHOUSE = "GREENHOUSE"
    LEVER = "LEVER"
    ASHBY = "ASHBY"
    WORKDAY = "WORKDAY"
    ULTIPRO = "ULTIPRO"
    PAYCOM = "PAYCOM"
    DARWINBOX = "DARWINBOX"
    SMARTRECRUITERS = "SMARTRECRUITERS"
    WORKABLE = "WORKABLE"
    BAMBOOHR = "BAMBOOHR"
    EAZERECRUIT = "EAZERECRUIT"
    NEXTJS = "NEXTJS"
    HASH_SPA = "HASH_SPA"
    AGGREGATOR = "AGGREGATOR"
    JOBLEADS = "JOBLEADS"
    FINANCEJOBS = "FINANCEJOBS"
    FIND_REMOTE_ACCOUNTING_JOBS = "FIND_REMOTE_ACCOUNTING_JOBS"
    ACCA = "ACCA"
    SINGLE_PAGE = "SINGLE_PAGE"
    GENERIC = "GENERIC"
    UNKNOWN = "UNKNOWN"


class ScheduleType(str, Enum):
    NEVER = "NEVER"
    EVERY_6_HOURS = "EVERY_6_HOURS"
    EVERY_12_HOURS = "EVERY_12_HOURS"
    DAILY = "DAILY"
    WEEKLY = "WEEKLY"


class HealthStatus(str, Enum):
    HEALTHY = "HEALTHY"
    WARNING = "WARNING"
    ERROR = "ERROR"
    PAUSED = "PAUSED"


class SourceCurrentStatus(str, Enum):
    IDLE = "IDLE"
    RUNNING = "RUNNING"
    QUEUED = "QUEUED"
    WARNING = "WARNING"
    ERROR = "ERROR"
    PAUSED = "PAUSED"


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    custom_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    url: Mapped[str] = mapped_column(String(1024), unique=True, index=True, nullable=False)
    scraper_type: Mapped[ScraperType] = mapped_column(
        SAEnum(ScraperType, native_enum=False, length=64, create_constraint=False), default=ScraperType.ATS, nullable=False
    )
    ats_type: Mapped[ATSType] = mapped_column(
        SAEnum(ATSType, native_enum=False, length=64, create_constraint=False), default=ATSType.UNKNOWN, nullable=False
    )
    target_categories: Mapped[Optional[list]] = mapped_column(JSON, default=list, nullable=True)
    target_keywords: Mapped[Optional[dict]] = mapped_column(JSON, default=dict, nullable=True)
    current_status: Mapped[SourceCurrentStatus] = mapped_column(
        SAEnum(SourceCurrentStatus, native_enum=False, length=64, create_constraint=False), default=SourceCurrentStatus.IDLE, nullable=False
    )
    schedule_type: Mapped[ScheduleType] = mapped_column(
        SAEnum(ScheduleType, native_enum=False, length=64, create_constraint=False), default=ScheduleType.NEVER, nullable=False
    )
    is_auto_fetch_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    schedule_cron: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_ai_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rate_limit_delay_seconds: Mapped[float] = mapped_column(Float, default=2.0, nullable=False)
    job_limit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, default=None)
    health_status: Mapped[HealthStatus] = mapped_column(
        SAEnum(HealthStatus, native_enum=False, length=64, create_constraint=False), default=HealthStatus.HEALTHY, nullable=False
    )
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), default="00000000-0000-0000-0000-000000000001", nullable=False, index=True
    )
    domain: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    favicon_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    last_run_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        nullable=False
    )

    # Relationships
    workspace = relationship("Workspace", back_populates="sources")
    job_sources: Mapped[List["JobSource"]] = relationship("JobSource", back_populates="source", cascade="all, delete-orphan")
    scrape_runs: Mapped[List["ScrapeRun"]] = relationship("ScrapeRun", back_populates="source", cascade="all, delete-orphan")
