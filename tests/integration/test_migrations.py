import pytest
from sqlalchemy import create_engine, inspect


@pytest.mark.integration
def test_phase_zero_migration_creates_required_tables(
    migrated_database_url: str,
) -> None:
    sync_url = migrated_database_url.replace("+asyncpg", "+psycopg")
    engine = create_engine(sync_url)
    try:
        inspector = inspect(engine)
        assert {"projects", "agent_runs"}.issubset(set(inspector.get_table_names()))

        project_columns = {
            column["name"] for column in inspector.get_columns("projects")
        }
        run_columns = {
            column["name"] for column in inspector.get_columns("agent_runs")
        }
        assert {
            "project_id",
            "tenant_id",
            "name",
            "version",
            "created_at",
        } <= project_columns
        assert {
            "run_id",
            "project_id",
            "tenant_id",
            "status",
            "version",
            "created_at",
            "updated_at",
        } <= run_columns
    finally:
        engine.dispose()
