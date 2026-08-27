from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from .models import Base


class RequirementVersionRow(Base):
    __tablename__ = "requirement_versions"
    __table_args__ = (
        Index(
            "ix_requirement_versions_tenant_project",
            "tenant_id",
            "project_id",
            "version",
        ),
        UniqueConstraint(
            "project_id",
            "version",
            name="uq_requirement_versions_project_version",
        ),
        UniqueConstraint(
            "requirement_version_id",
            "tenant_id",
            "project_id",
            name="uq_requirement_versions_id_tenant_project",
        ),
        ForeignKeyConstraint(
            ["project_id", "tenant_id"],
            ["projects.project_id", "projects.tenant_id"],
            name="fk_requirement_versions_project_tenant",
        ),
        ForeignKeyConstraint(
            ["parent_version_id", "tenant_id", "project_id"],
            [
                "requirement_versions.requirement_version_id",
                "requirement_versions.tenant_id",
                "requirement_versions.project_id",
            ],
            name="fk_requirement_versions_parent_tenant_project",
        ),
        ForeignKeyConstraint(
            ["source_answer_id", "tenant_id", "project_id"],
            [
                "clarification_answers.answer_id",
                "clarification_answers.tenant_id",
                "clarification_answers.project_id",
            ],
            name="fk_requirement_versions_source_answer",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("version >= 1", name="ck_requirement_versions_version"),
        CheckConstraint(
            "source_kind IN ('ORIGINAL_INPUT','CLARIFICATION')",
            name="ck_requirement_versions_source_kind",
        ),
    )

    requirement_version_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    project_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    parent_version_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True))
    source_answer_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True))
    source_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    business_scenario: Mapped[str | None] = mapped_column(Text)
    user_count: Mapped[int | None] = mapped_column(Integer)
    peak_concurrency: Mapped[int | None] = mapped_column(Integer)
    latency_slo_ms: Mapped[int | None] = mapped_column(Integer)
    availability_target: Mapped[float | None] = mapped_column(Float)
    model_preferences: Mapped[list[str]] = mapped_column(JSONB, default=list)
    min_context_tokens: Mapped[int | None] = mapped_column(Integer)
    knowledge_volume: Mapped[str | None] = mapped_column(String(200))
    daily_query_volume: Mapped[int | None] = mapped_column(Integer)
    data_classification: Mapped[str | None] = mapped_column(String(64))
    data_residency: Mapped[str | None] = mapped_column(String(200))
    deployment_constraints: Mapped[list[str]] = mapped_column(JSONB, default=list)
    domestic_stack_required: Mapped[bool | None] = mapped_column(Boolean)
    budget_range: Mapped[str | None] = mapped_column(String(200))
    budget_period: Mapped[str | None] = mapped_column(String(64))
    hard_constraints: Mapped[list[str]] = mapped_column(JSONB, default=list)
    soft_preferences: Mapped[list[str]] = mapped_column(JSONB, default=list)
    assumptions: Mapped[list[str]] = mapped_column(JSONB, default=list)
    missing_critical_fields: Mapped[list[str]] = mapped_column(JSONB, default=list)
    redacted_source_input: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ClarifyingQuestionRow(Base):
    __tablename__ = "clarifying_questions"
    __table_args__ = (
        Index(
            "ix_clarifying_questions_tenant_requirement",
            "tenant_id",
            "requirement_version_id",
        ),
        UniqueConstraint(
            "requirement_version_id",
            "question_id",
            "tenant_id",
            "project_id",
            name="uq_clarifying_questions_identity_tenant_project",
        ),
        ForeignKeyConstraint(
            ["requirement_version_id", "tenant_id", "project_id"],
            [
                "requirement_versions.requirement_version_id",
                "requirement_versions.tenant_id",
                "requirement_versions.project_id",
            ],
            name="fk_clarifying_questions_requirement_tenant_project",
        ),
    )

    requirement_version_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True
    )
    question_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False)
    project_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    missing_field_keys: Mapped[list[str]] = mapped_column(JSONB, default=list)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    decision_impact: Mapped[str] = mapped_column(Text, nullable=False)


class TransitionCommandRow(Base):
    __tablename__ = "transition_commands"
    __table_args__ = (
        Index(
            "ix_transition_commands_run_status",
            "tenant_id",
            "run_id",
            "status",
        ),
        CheckConstraint(
            "status IN ('PENDING','CHECKPOINTED','COMMITTED','FAILED')",
            name="ck_transition_commands_status",
        ),
        CheckConstraint(
            "command_kind IN ('SUBMIT_REQUIREMENT','SUBMIT_CLARIFICATION')",
            name="ck_transition_commands_kind",
        ),
        ForeignKeyConstraint(
            ["run_id", "project_id", "tenant_id"],
            ["agent_runs.run_id", "agent_runs.project_id", "agent_runs.tenant_id"],
            name="fk_transition_commands_run_project_tenant",
        ),
        ForeignKeyConstraint(
            ["base_requirement_version_id", "tenant_id", "project_id"],
            [
                "requirement_versions.requirement_version_id",
                "requirement_versions.tenant_id",
                "requirement_versions.project_id",
            ],
            name="fk_transition_commands_base_requirement",
        ),
        ForeignKeyConstraint(
            ["target_requirement_version_id", "tenant_id", "project_id"],
            [
                "requirement_versions.requirement_version_id",
                "requirement_versions.tenant_id",
                "requirement_versions.project_id",
            ],
            name="fk_transition_commands_target_requirement",
        ),
    )

    tenant_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    command_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    project_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    command_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    payload_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    expected_run_version: Mapped[int] = mapped_column(Integer, nullable=False)
    base_requirement_version: Mapped[int | None] = mapped_column(Integer)
    base_requirement_version_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True))
    target_run_version: Mapped[int | None] = mapped_column(Integer)
    target_requirement_version_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True))
    checkpoint_id: Mapped[str | None] = mapped_column(String(255))
    result_payload: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    error_code: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ClarificationAnswerRow(Base):
    __tablename__ = "clarification_answers"
    __table_args__ = (
        Index(
            "ix_clarification_answers_tenant_run",
            "tenant_id",
            "run_id",
            "created_at",
        ),
        UniqueConstraint(
            "answer_id",
            "tenant_id",
            "project_id",
            name="uq_clarification_answers_id_tenant_project",
        ),
        UniqueConstraint(
            "tenant_id",
            "run_id",
            "command_id",
            name="uq_clarification_answers_command",
        ),
        CheckConstraint(
            "identity_trust = 'DEMO_UNVERIFIED'",
            name="ck_clarification_answers_identity_trust",
        ),
        ForeignKeyConstraint(
            ["question_requirement_version_id", "question_id", "tenant_id", "project_id"],
            [
                "clarifying_questions.requirement_version_id",
                "clarifying_questions.question_id",
                "clarifying_questions.tenant_id",
                "clarifying_questions.project_id",
            ],
            name="fk_clarification_answers_question_tenant_project",
        ),
        ForeignKeyConstraint(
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
        ForeignKeyConstraint(
            ["run_id", "project_id", "tenant_id"],
            ["agent_runs.run_id", "agent_runs.project_id", "agent_runs.tenant_id"],
            name="fk_clarification_answers_run_project_tenant",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "run_id", "command_id"],
            [
                "transition_commands.tenant_id",
                "transition_commands.run_id",
                "transition_commands.command_id",
            ],
            name="fk_clarification_answers_command",
        ),
    )

    answer_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    question_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    question_requirement_version_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), nullable=False
    )
    result_requirement_version_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), nullable=False
    )
    run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    command_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    project_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False)
    base_requirement_version: Mapped[int] = mapped_column(Integer, nullable=False)
    redacted_answer: Mapped[str] = mapped_column(Text, nullable=False)
    identity_trust: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RunErrorRow(Base):
    __tablename__ = "run_errors"
    __table_args__ = (
        Index(
            "ix_run_errors_tenant_run_created",
            "tenant_id",
            "run_id",
            "created_at",
        ),
        ForeignKeyConstraint(
            ["run_id", "project_id", "tenant_id"],
            ["agent_runs.run_id", "agent_runs.project_id", "agent_runs.tenant_id"],
            name="fk_run_errors_run_project_tenant",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "run_id", "command_id"],
            [
                "transition_commands.tenant_id",
                "transition_commands.run_id",
                "transition_commands.command_id",
            ],
            name="fk_run_errors_command",
        ),
    )

    error_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    command_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True))
    project_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    details: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
