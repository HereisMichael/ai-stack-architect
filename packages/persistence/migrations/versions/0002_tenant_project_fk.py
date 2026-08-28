"""让运行记录与项目共享同一个租户边界。"""

from collections.abc import Sequence

from alembic import op
from sqlalchemy import text


revision: str = "0002_tenant_project_fk"
down_revision: str | None = "0001_phase0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _legacy_project_foreign_key_name() -> str:
    names = (
        op.get_bind()
        .execute(
            text(
                """
                SELECT fk.conname
                FROM pg_constraint AS fk
                JOIN pg_class AS source_table
                  ON source_table.oid = fk.conrelid
                JOIN pg_namespace AS source_schema
                  ON source_schema.oid = source_table.relnamespace
                JOIN pg_class AS target_table
                  ON target_table.oid = fk.confrelid
                JOIN pg_namespace AS target_schema
                  ON target_schema.oid = target_table.relnamespace
                WHERE fk.contype = 'f'
                  AND source_schema.nspname = current_schema()
                  AND source_table.relname = 'agent_runs'
                  AND target_schema.nspname = current_schema()
                  AND target_table.relname = 'projects'
                  AND fk.conkey = ARRAY[
                      (
                          SELECT source_column.attnum
                          FROM pg_attribute AS source_column
                          WHERE source_column.attrelid = source_table.oid
                            AND source_column.attname = 'project_id'
                            AND NOT source_column.attisdropped
                      )
                  ]
                  AND fk.confkey = ARRAY[
                      (
                          SELECT target_column.attnum
                          FROM pg_attribute AS target_column
                          WHERE target_column.attrelid = target_table.oid
                            AND target_column.attname = 'project_id'
                            AND NOT target_column.attisdropped
                      )
                  ]
                """
            )
        )
        .scalars()
        .all()
    )
    if len(names) != 1:
        raise RuntimeError(
            "Expected exactly one agent_runs(project_id) foreign key to "
            f"projects(project_id), found {len(names)}."
        )
    return names[0]


def upgrade() -> None:
    op.drop_constraint(
        _legacy_project_foreign_key_name(),
        "agent_runs",
        type_="foreignkey",
    )
    op.create_unique_constraint(
        "uq_projects_project_id_tenant_id",
        "projects",
        ["project_id", "tenant_id"],
    )
    op.create_foreign_key(
        "fk_agent_runs_project_tenant",
        "agent_runs",
        "projects",
        ["project_id", "tenant_id"],
        ["project_id", "tenant_id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_agent_runs_project_tenant",
        "agent_runs",
        type_="foreignkey",
    )
    op.drop_constraint(
        "uq_projects_project_id_tenant_id",
        "projects",
        type_="unique",
    )
    op.create_foreign_key(
        "agent_runs_project_id_fkey",
        "agent_runs",
        "projects",
        ["project_id"],
        ["project_id"],
    )
