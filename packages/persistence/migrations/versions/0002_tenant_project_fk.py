"""让运行记录与项目共享同一个租户边界。"""

from collections.abc import Sequence

from alembic import op


revision: str = "0002_tenant_project_fk"
down_revision: str | None = "0001_phase0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint(
        "agent_runs_project_id_fkey",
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
