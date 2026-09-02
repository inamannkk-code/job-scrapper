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

    # Verify workspaces table columns
    ws_columns = [col["name"] for col in inspector.get_columns("workspaces")]
    assert "id" in ws_columns
    assert "name" in ws_columns
    assert "description" in ws_columns

    engine.dispose()
