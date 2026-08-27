"""添加阶段 1 的需求版本、澄清与命令 journal。"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql
revision: str = "0003_phase1_requirements"
down_revision: str | None = "0002_tenant_project_fk"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None
def json_list_column(name: str) -> sa.Column:
    return sa.Column(
        name,
        postgresql.JSONB(astext_type=sa.Text()),
        nullable=False,
        server_default=sa.text("'[]'::jsonb"),
    )
def upgrade() -> None:
    op.add_column(
        "agent_runs",
        sa.Column(
            "requirement_version_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
    )
    op.create_unique_constraint(
        "uq_agent_runs_run_project_tenant",
        "agent_runs",
        ["run_id", "project_id", "tenant_id"],
    )

    op.create_table(
        "requirement_versions",
        sa.Column(
            "requirement_version_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=128), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("parent_version_id", postgresql.UUID(as_uuid=True)),
        sa.Column("source_answer_id", postgresql.UUID(as_uuid=True)),
        sa.Column("source_kind", sa.String(length=32), nullable=False),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column("business_scenario", sa.Text()),
        sa.Column("user_count", sa.Integer()),
        sa.Column("peak_concurrency", sa.Integer()),
        sa.Column("latency_slo_ms", sa.Integer()),
        sa.Column("availability_target", sa.Float()),
        json_list_column("model_preferences"),
        sa.Column("min_context_tokens", sa.Integer()),
        sa.Column("knowledge_volume", sa.String(length=200)),
        sa.Column("daily_query_volume", sa.Integer()),
        sa.Column("data_classification", sa.String(length=64)),
        sa.Column("data_residency", sa.String(length=200)),
        json_list_column("deployment_constraints"),
        sa.Column("domestic_stack_required", sa.Boolean()),
        sa.Column("budget_range", sa.String(length=200)),
        sa.Column("budget_period", sa.String(length=64)),
        json_list_column("hard_constraints"),
        json_list_column("soft_preferences"),
        json_list_column("assumptions"),
        json_list_column("missing_critical_fields"),
        sa.Column("redacted_source_input", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("version >= 1", name="ck_requirement_versions_version"),
        sa.CheckConstraint(
            "source_kind IN ('ORIGINAL_INPUT','CLARIFICATION')",
            name="ck_requirement_versions_source_kind",
        ),
        sa.ForeignKeyConstraint(
            ["project_id", "tenant_id"],
            ["projects.project_id", "projects.tenant_id"],
            name="fk_requirement_versions_project_tenant",
        ),
        sa.ForeignKeyConstraint(
            ["parent_version_id", "tenant_id", "project_id"],
            [
                "requirement_versions.requirement_version_id",
                "requirement_versions.tenant_id",
                "requirement_versions.project_id",
            ],
            name="fk_requirement_versions_parent_tenant_project",
        ),
        sa.PrimaryKeyConstraint("requirement_version_id"),
        sa.UniqueConstraint(
            "project_id",
            "version",
            name="uq_requirement_versions_project_version",
        ),
        sa.UniqueConstraint(
            "requirement_version_id",
            "tenant_id",
            "project_id",
            name="uq_requirement_versions_id_tenant_project",
        ),
    )
    op.create_index(
        "ix_requirement_versions_tenant_project",
        "requirement_versions",
        ["tenant_id", "project_id", "version"],
    )
    op.create_foreign_key(
        "fk_agent_runs_requirement_tenant_project",
        "agent_runs",
        "requirement_versions",
        ["requirement_version_id", "tenant_id", "project_id"],
        ["requirement_version_id", "tenant_id", "project_id"],
    )

    op.create_table(
        "clarifying_questions",
        sa.Column("requirement_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("question_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=128), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        json_list_column("missing_field_keys"),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("decision_impact", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["requirement_version_id", "tenant_id", "project_id"],
            [
                "requirement_versions.requirement_version_id",
                "requirement_versions.tenant_id",
                "requirement_versions.project_id",
            ],
            name="fk_clarifying_questions_requirement_tenant_project",
        ),
        sa.PrimaryKeyConstraint("requirement_version_id", "question_id"),
        sa.UniqueConstraint(
            "requirement_version_id",
            "question_id",
            "tenant_id",
            "project_id",
            name="uq_clarifying_questions_identity_tenant_project",
        ),
    )
    op.create_index(
        "ix_clarifying_questions_tenant_requirement",
        "clarifying_questions",
        ["tenant_id", "requirement_version_id"],
    )

    op.create_table(
        "transition_commands",
        sa.Column("tenant_id", sa.String(length=128), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("command_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("command_kind", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("payload_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("expected_run_version", sa.Integer(), nullable=False),
        sa.Column("base_requirement_version", sa.Integer()),
        sa.Column("base_requirement_version_id", postgresql.UUID(as_uuid=True)),
        sa.Column("target_run_version", sa.Integer()),
        sa.Column("target_requirement_version_id", postgresql.UUID(as_uuid=True)),
        sa.Column("checkpoint_id", sa.String(length=255)),
        sa.Column("result_payload", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("error_code", sa.String(length=64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('PENDING','CHECKPOINTED','COMMITTED','FAILED')",
            name="ck_transition_commands_status",
        ),
        sa.CheckConstraint(
            "command_kind IN ('SUBMIT_REQUIREMENT','SUBMIT_CLARIFICATION')",
            name="ck_transition_commands_kind",
        ),
        sa.ForeignKeyConstraint(
            ["run_id", "project_id", "tenant_id"],
            ["agent_runs.run_id", "agent_runs.project_id", "agent_runs.tenant_id"],
            name="fk_transition_commands_run_project_tenant",
        ),
        sa.ForeignKeyConstraint(
            ["base_requirement_version_id", "tenant_id", "project_id"],
            [
                "requirement_versions.requirement_version_id",
                "requirement_versions.tenant_id",
                "requirement_versions.project_id",
            ],
            name="fk_transition_commands_base_requirement",
        ),
        sa.ForeignKeyConstraint(
            ["target_requirement_version_id", "tenant_id", "project_id"],
            [
                "requirement_versions.requirement_version_id",
                "requirement_versions.tenant_id",
                "requirement_versions.project_id",
            ],
            name="fk_transition_commands_target_requirement",
        ),
        sa.PrimaryKeyConstraint("tenant_id", "run_id", "command_id"),
    )
    op.create_index(
        "ix_transition_commands_run_status",
        "transition_commands",
        ["tenant_id", "run_id", "status"],
    )

    op.create_table(
        "clarification_answers",
        sa.Column("answer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("question_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "question_requirement_version_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("result_requirement_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("command_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=128), nullable=False),
        sa.Column("base_requirement_version", sa.Integer(), nullable=False),
        sa.Column("redacted_answer", sa.Text(), nullable=False),
        sa.Column("identity_trust", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "identity_trust = 'DEMO_UNVERIFIED'",
            name="ck_clarification_answers_identity_trust",
        ),
        sa.ForeignKeyConstraint(
            [
                "question_requirement_version_id",
                "question_id",
                "tenant_id",
                "project_id",
            ],
            [
                "clarifying_questions.requirement_version_id",
                "clarifying_questions.question_id",
                "clarifying_questions.tenant_id",
                "clarifying_questions.project_id",
            ],
            name="fk_clarification_answers_question_tenant_project",
        ),
        sa.ForeignKeyConstraint(
            ["result_requirement_version_id", "tenant_id", "project_id"],
            [
                "requirement_versions.requirement_version_id",
                "requirement_versions.tenant_id",
                "requirement_versions.project_id",
            ],
            name="fk_clarification_answers_result_requirement",
            deferrable=True,
            initially="DEFERRED",
        ),
        sa.ForeignKeyConstraint(
            ["run_id", "project_id", "tenant_id"],
            ["agent_runs.run_id", "agent_runs.project_id", "agent_runs.tenant_id"],
            name="fk_clarification_answers_run_project_tenant",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id", "command_id"],
            [
                "transition_commands.tenant_id",
                "transition_commands.run_id",
                "transition_commands.command_id",
            ],
            name="fk_clarification_answers_command",
        ),
        sa.PrimaryKeyConstraint("answer_id"),
        sa.UniqueConstraint(
            "answer_id",
            "tenant_id",
            "project_id",
            name="uq_clarification_answers_id_tenant_project",
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "run_id",
            "command_id",
            name="uq_clarification_answers_command",
        ),
    )
    op.create_index(
        "ix_clarification_answers_tenant_run",
        "clarification_answers",
        ["tenant_id", "run_id", "created_at"],
    )
    op.create_foreign_key(
        "fk_requirement_versions_source_answer",
        "requirement_versions",
        "clarification_answers",
        ["source_answer_id", "tenant_id", "project_id"],
        ["answer_id", "tenant_id", "project_id"],
        deferrable=True,
        initially="DEFERRED",
    )

    op.create_table(
        "run_errors",
        sa.Column("error_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("command_id", postgresql.UUID(as_uuid=True)),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=128), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id", "project_id", "tenant_id"],
            ["agent_runs.run_id", "agent_runs.project_id", "agent_runs.tenant_id"],
            name="fk_run_errors_run_project_tenant",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id", "command_id"],
            [
                "transition_commands.tenant_id",
                "transition_commands.run_id",
                "transition_commands.command_id",
            ],
            name="fk_run_errors_command",
        ),
        sa.PrimaryKeyConstraint("error_id"),
    )
    op.create_index(
        "ix_run_errors_tenant_run_created",
        "run_errors",
        ["tenant_id", "run_id", "created_at"],
    )
def downgrade() -> None:
    op.drop_constraint(
        "fk_requirement_versions_source_answer",
        "requirement_versions",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_agent_runs_requirement_tenant_project",
        "agent_runs",
        type_="foreignkey",
    )
    op.drop_table("run_errors")
    op.drop_table("clarification_answers")
    op.drop_table("transition_commands")
    op.drop_table("clarifying_questions")
    op.drop_table("requirement_versions")
    op.drop_constraint(
        "uq_agent_runs_run_project_tenant",
        "agent_runs",
        type_="unique",
    )
    op.drop_column("agent_runs", "requirement_version_id")
