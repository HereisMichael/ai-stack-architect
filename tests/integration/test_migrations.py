import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from testcontainers.postgres import PostgresContainer


def migration_config(database_url: str) -> Config:
    config = Config("packages/persistence/alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def has_composite_tenant_relationship(database_url: str) -> bool:
    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        project_unique_constraints = inspector.get_unique_constraints("projects")
        run_foreign_keys = inspector.get_foreign_keys("agent_runs")
        return any(
            constraint["column_names"] == ["project_id", "tenant_id"]
            for constraint in project_unique_constraints
        ) and any(
            foreign_key["constrained_columns"] == ["project_id", "tenant_id"]
            and foreign_key["referred_columns"] == ["project_id", "tenant_id"]
            for foreign_key in run_foreign_keys
        )
    finally:
        engine.dispose()


@pytest.mark.integration
def test_existing_phase_zero_database_upgrades_tenant_relationship() -> None:
    with PostgresContainer("pgvector/pgvector:pg16", driver="psycopg") as postgres:
        database_url = postgres.get_connection_url()
        config = migration_config(database_url)

        command.upgrade(config, "0001_phase0")
        assert not has_composite_tenant_relationship(database_url)

        command.upgrade(config, "head")
        assert has_composite_tenant_relationship(database_url)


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

        project_unique_constraints = inspector.get_unique_constraints("projects")
        assert any(
            constraint["column_names"] == ["project_id", "tenant_id"]
            for constraint in project_unique_constraints
        )

        run_foreign_keys = inspector.get_foreign_keys("agent_runs")
        assert any(
            foreign_key["constrained_columns"] == ["project_id", "tenant_id"]
            and foreign_key["referred_columns"] == ["project_id", "tenant_id"]
            for foreign_key in run_foreign_keys
        )
    finally:
        engine.dispose()
