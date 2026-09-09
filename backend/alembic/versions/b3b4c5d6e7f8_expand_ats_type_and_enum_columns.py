"""expand ats_type and enum columns

Revision ID: b3b4c5d6e7f8
Revises: a2adfd3e2121
Create Date: 2026-09-09 18:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b3b4c5d6e7f8'
down_revision: Union[str, None] = 'a2adfd3e2121'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    dialect_name = conn.dialect.name
    inspector = sa.inspect(conn)

    # 1. Expand columns and drop legacy constraints on PostgreSQL
    if dialect_name == "postgresql":
        source_constraints = [
            "ck_sources_ats_type", "sources_ats_type_check",
            "ck_sources_scraper_type", "sources_scraper_type_check",
            "ck_sources_current_status", "sources_current_status_check",
            "ck_sources_health_status", "sources_health_status_check",
            "ck_sources_schedule_type", "sources_schedule_type_check",
        ]
        for constraint in source_constraints:
            try:
                conn.execute(sa.text(f"ALTER TABLE sources DROP CONSTRAINT IF EXISTS {constraint}"))
            except Exception:
                pass

        try:
            conn.execute(sa.text("ALTER TABLE sources ALTER COLUMN ats_type TYPE VARCHAR(64)"))
            conn.execute(sa.text("ALTER TABLE sources ALTER COLUMN scraper_type TYPE VARCHAR(64)"))
            conn.execute(sa.text("ALTER TABLE sources ALTER COLUMN current_status TYPE VARCHAR(64)"))
            conn.execute(sa.text("ALTER TABLE sources ALTER COLUMN health_status TYPE VARCHAR(64)"))
        except Exception:
            pass

        job_constraints = [
            "ck_jobs_remote_type", "jobs_remote_type_check",
            "ck_jobs_experience_level", "jobs_experience_level_check",
            "ck_jobs_status", "jobs_status_check",
        ]
        for constraint in job_constraints:
            try:
                conn.execute(sa.text(f"ALTER TABLE jobs DROP CONSTRAINT IF EXISTS {constraint}"))
            except Exception:
                pass

        try:
            conn.execute(sa.text("ALTER TABLE jobs ALTER COLUMN remote_type TYPE VARCHAR(64)"))
            conn.execute(sa.text("ALTER TABLE jobs ALTER COLUMN experience_level TYPE VARCHAR(64)"))
            conn.execute(sa.text("ALTER TABLE jobs ALTER COLUMN status TYPE VARCHAR(64)"))
        except Exception:
            pass

    # 2. Add any missing columns and perform batch alter for SQLite
    existing_source_cols = [col["name"] for col in inspector.get_columns("sources")]
    with op.batch_alter_table("sources") as batch_op:
        if "schedule_type" not in existing_source_cols:
            batch_op.add_column(sa.Column("schedule_type", sa.String(length=64), nullable=False, server_default="NEVER"))
        if "is_auto_fetch_enabled" not in existing_source_cols:
            batch_op.add_column(sa.Column(
                "is_auto_fetch_enabled",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false" if dialect_name == "postgresql" else "0")
            ))
        if "job_limit" not in existing_source_cols:
            batch_op.add_column(sa.Column("job_limit", sa.Integer(), nullable=True))
        if dialect_name != "postgresql":
            batch_op.alter_column("ats_type", type_=sa.String(length=64), existing_type=sa.String(length=10), nullable=False)


def downgrade() -> None:
    pass
