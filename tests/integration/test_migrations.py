import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import make_url
from testcontainers.postgres import PostgresContainer


PHASE_ONE_TABLES = {
    "requirement_versions",
    "clarifying_questions",
    "clarification_answers",
    "transition_commands",
    "run_errors",
}


def migration_config(database_url: str) -> Config:
    config = Config("packages/persistence/alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


def database_url_with_search_path(database_url: str, search_path: str) -> str:
    return make_url(database_url).update_query_dict(
        {"options": f"-csearch_path={search_path}"}
    ).render_as_string(hide_password=False)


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


def has_phase_one_schema(database_url: str) -> bool:
    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        run_columns = {
            column["name"] for column in inspector.get_columns("agent_runs")
        }
        return PHASE_ONE_TABLES <= tables and "requirement_version_id" in run_columns
    finally:
        engine.dispose()


def current_migration_revision(database_url: str) -> str:
    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            return connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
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
def test_upgrade_discovers_non_default_project_foreign_key_name() -> None:
    with PostgresContainer("pgvector/pgvector:pg16", driver="psycopg") as postgres:
        database_url = postgres.get_connection_url()
        config = migration_config(database_url)

        command.upgrade(config, "0001_phase0")
        engine = create_engine(database_url)
        try:
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "ALTER TABLE agent_runs RENAME CONSTRAINT "
                        "agent_runs_project_id_fkey TO legacy_runs_project_fk"
                    )
                )
        finally:
            engine.dispose()

        command.upgrade(config, "head")
        assert has_composite_tenant_relationship(database_url)


@pytest.mark.integration
def test_upgrade_resolves_phase_zero_tables_across_search_path() -> None:
    with PostgresContainer("pgvector/pgvector:pg16", driver="psycopg") as postgres:
        database_url = postgres.get_connection_url()
        command.upgrade(migration_config(database_url), "0001_phase0")

        engine = create_engine(database_url)
        try:
            with engine.begin() as connection:
                connection.execute(text("CREATE SCHEMA app"))
        finally:
            engine.dispose()

        command.upgrade(
            migration_config(
                database_url_with_search_path(database_url, "app,public")
            ),
            "head",
        )
        assert has_composite_tenant_relationship(database_url)


@pytest.mark.integration
def test_tenant_relationship_upgrade_rejects_missing_legacy_foreign_key() -> None:
    with PostgresContainer("pgvector/pgvector:pg16", driver="psycopg") as postgres:
        database_url = postgres.get_connection_url()
        config = migration_config(database_url)

        command.upgrade(config, "0001_phase0")
        engine = create_engine(database_url)
        try:
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "ALTER TABLE agent_runs DROP CONSTRAINT "
                        "agent_runs_project_id_fkey"
                    )
                )
        finally:
            engine.dispose()

        with pytest.raises(
            RuntimeError,
            match=r"Expected exactly one .* found 0",
        ):
            command.upgrade(config, "head")
        assert current_migration_revision(database_url) == "0001_phase0"


@pytest.mark.integration
def test_tenant_relationship_upgrade_rejects_multiple_legacy_foreign_keys() -> None:
    with PostgresContainer("pgvector/pgvector:pg16", driver="psycopg") as postgres:
        database_url = postgres.get_connection_url()
        config = migration_config(database_url)

        command.upgrade(config, "0001_phase0")
        engine = create_engine(database_url)
        try:
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "ALTER TABLE agent_runs ADD CONSTRAINT "
                        "duplicate_runs_project_fk FOREIGN KEY (project_id) "
                        "REFERENCES projects(project_id)"
                    )
                )
        finally:
            engine.dispose()

        with pytest.raises(
            RuntimeError,
            match=r"Expected exactly one .* found 2",
        ):
            command.upgrade(config, "head")

        assert current_migration_revision(database_url) == "0001_phase0"
        engine = create_engine(database_url)
        try:
            foreign_key_names = {
                foreign_key["name"]
                for foreign_key in inspect(engine).get_foreign_keys("agent_runs")
            }
        finally:
            engine.dispose()
        assert {
            "agent_runs_project_id_fkey",
            "duplicate_runs_project_fk",
        } <= foreign_key_names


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

    assert has_composite_tenant_relationship(sync_url)


@pytest.mark.integration
def test_phase_one_migration_creates_constrained_schema(
    migrated_database_url: str,
) -> None:
    sync_url = migrated_database_url.replace("+asyncpg", "+psycopg")
    engine = create_engine(sync_url)
    try:
        inspector = inspect(engine)
        assert PHASE_ONE_TABLES <= set(inspector.get_table_names())

        run_columns = {
            column["name"] for column in inspector.get_columns("agent_runs")
        }
        assert "requirement_version_id" in run_columns

        requirement_columns = {
            column["name"]: column
            for column in inspector.get_columns("requirement_versions")
        }
        assert {
            "requirement_version_id",
            "project_id",
            "tenant_id",
            "version",
            "parent_version_id",
            "source_answer_id",
            "business_scenario",
            "peak_concurrency",
            "latency_slo_ms",
            "data_classification",
            "redacted_source_input",
            "policy_version",
        } <= set(requirement_columns)
        for json_column in {
            "model_preferences",
            "deployment_constraints",
            "hard_constraints",
            "soft_preferences",
            "assumptions",
            "missing_critical_fields",
        }:
            assert isinstance(requirement_columns[json_column]["type"], JSONB)

        requirement_uniques = {
            tuple(constraint["column_names"])
            for constraint in inspector.get_unique_constraints(
                "requirement_versions"
            )
        }
        assert ("project_id", "version") in requirement_uniques
        assert (
            "requirement_version_id",
            "tenant_id",
            "project_id",
        ) in requirement_uniques

        run_foreign_keys = {
            foreign_key["name"]: foreign_key
            for foreign_key in inspector.get_foreign_keys("agent_runs")
        }
        requirement_fk = run_foreign_keys["fk_agent_runs_requirement_tenant_project"]
        assert requirement_fk["constrained_columns"] == [
            "requirement_version_id",
            "tenant_id",
            "project_id",
        ]

        command_pk = inspector.get_pk_constraint("transition_commands")
        assert command_pk["constrained_columns"] == [
            "tenant_id",
            "run_id",
            "command_id",
        ]
        command_checks = " ".join(
            str(check["sqltext"])
            for check in inspector.get_check_constraints("transition_commands")
        )
        assert all(
            status in command_checks
            for status in ("PENDING", "CHECKPOINTED", "COMMITTED", "FAILED")
        )
        assert "ANALYZE" not in command_checks

        answer_checks = " ".join(
            str(check["sqltext"])
            for check in inspector.get_check_constraints("clarification_answers")
        )
        assert "DEMO_UNVERIFIED" in answer_checks

        expected_indexes = {
            "requirement_versions": "ix_requirement_versions_tenant_project",
            "clarifying_questions": "ix_clarifying_questions_tenant_requirement",
            "clarification_answers": "ix_clarification_answers_tenant_run",
            "transition_commands": "ix_transition_commands_run_status",
            "run_errors": "ix_run_errors_tenant_run_created",
        }
        for table, index_name in expected_indexes.items():
            indexes = {
                index["name"] for index in inspector.get_indexes(table)
            }
            assert index_name in indexes
    finally:
        engine.dispose()


@pytest.mark.integration
def test_phase_one_migration_round_trip() -> None:
    with PostgresContainer("pgvector/pgvector:pg16", driver="psycopg") as postgres:
        database_url = postgres.get_connection_url()
        config = migration_config(database_url)

        command.upgrade(config, "head")
        assert has_phase_one_schema(database_url)

        command.downgrade(config, "0002_tenant_project_fk")
        assert not has_phase_one_schema(database_url)

        command.upgrade(config, "head")
        assert has_phase_one_schema(database_url)
