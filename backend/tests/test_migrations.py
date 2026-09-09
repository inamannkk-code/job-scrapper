import os
import pytest
from alembic.config import Config
from alembic import command
import sqlalchemy as sa


def test_alembic_upgrade_head(tmp_path):
    """Verify that Alembic upgrade head runs cleanly from an empty database and creates all tables."""
    db_file = tmp_path / "test_migration_run.db"
    db_url = f"sqlite:///{db_file}"

    # Prepare Alembic Config pointing to backend/alembic.ini
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ini_path = os.path.join(backend_dir, "alembic.ini")
    
    alembic_cfg = Config(ini_path)
    alembic_cfg.set_main_option("script_location", os.path.join(backend_dir, "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    # Run upgrade head
    command.upgrade(alembic_cfg, "head")

    # Connect and verify all key tables exist
    engine = sa.create_engine(db_url)
    inspector = sa.inspect(engine)
    tables = inspector.get_table_names()

    expected_tables = [
        "alembic_version",
        "workspaces",
        "app_settings",
        "users",
        "sources",
        "categories",
        "subcategories",
        "folders",
        "smart_rules",
        "jobs",
        "job_sources",
        "tags",
        "job_tags",
        "job_folders",
        "scrape_runs",
        "export_presets",
        "export_history",
    ]

    for table in expected_tables:
        assert table in tables, f"Expected table '{table}' was not created by migration"

    # Verify sources table columns widened and added in b3b4c5d6e7f8
    source_columns = [col["name"] for col in inspector.get_columns("sources")]
    assert "ats_type" in source_columns
    assert "schedule_type" in source_columns
    assert "is_auto_fetch_enabled" in source_columns
    assert "job_limit" in source_columns

    with engine.connect() as conn:
        version_row = conn.execute(sa.text("SELECT version_num FROM alembic_version")).fetchone()
        assert version_row is not None
        assert version_row[0] == "b3b4c5d6e7f8"

    engine.dispose()
