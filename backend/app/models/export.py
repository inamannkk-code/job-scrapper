import datetime
from enum import Enum
from typing import Any, Dict, Optional
from sqlalchemy import DateTime, Integer, String, Text, JSON, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base


class ExportFormat(str, Enum):
    XLSX = "XLSX"
    CSV = "CSV"


class ExportStatus(str, Enum):
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ExportPreset(Base):
    __tablename__ = "export_presets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    format: Mapped[ExportFormat] = mapped_column(
        SAEnum(ExportFormat, native_enum=False), default=ExportFormat.XLSX, nullable=False
    )
    selected_fields: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    filter_criteria: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        nullable=False
    )


class ExportHistory(Base):
    __tablename__ = "export_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    format: Mapped[ExportFormat] = mapped_column(
        SAEnum(ExportFormat, native_enum=False), default=ExportFormat.XLSX, nullable=False
    )
    status: Mapped[ExportStatus] = mapped_column(
        SAEnum(ExportStatus, native_enum=False), default=ExportStatus.PENDING, nullable=False
    )
    record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        nullable=False
    )
