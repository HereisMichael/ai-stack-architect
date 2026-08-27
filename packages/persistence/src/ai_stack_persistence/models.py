from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ProjectRow(Base):
    __tablename__ = "projects"
    __table_args__ = (
        Index("ix_projects_tenant_id", "tenant_id"),
        UniqueConstraint(
            "project_id",
            "tenant_id",
            name="uq_projects_project_id_tenant_id",
        ),
    )

    project_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AgentRunRow(Base):
    __tablename__ = "agent_runs"
    __table_args__ = (
        Index("ix_agent_runs_tenant_id", "tenant_id"),
        ForeignKeyConstraint(
            ["project_id", "tenant_id"],
            ["projects.project_id", "projects.tenant_id"],
            name="fk_agent_runs_project_tenant",
        ),
        ForeignKeyConstraint(
            ["requirement_version_id", "tenant_id", "project_id"],
            [
                "requirement_versions.requirement_version_id",
                "requirement_versions.tenant_id",
                "requirement_versions.project_id",
            ],
            name="fk_agent_runs_requirement_tenant_project",
        ),
        UniqueConstraint(
            "run_id",
            "project_id",
            "tenant_id",
            name="uq_agent_runs_run_project_tenant",
        ),
        CheckConstraint(
            "status IN ('INTAKE','CLARIFY','RESEARCH','SIZE','DESIGN','VALIDATE',"
            "'HUMAN_REVIEW','DELIVERED','PARTIAL','BLOCKED','REJECTED')",
            name="ck_agent_runs_status",
        ),
    )

    run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    project_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    requirement_version_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


from .phase_one_models import (  # noqa: E402
    ClarificationAnswerRow,
    ClarifyingQuestionRow,
    RequirementVersionRow,
    RunErrorRow,
    TransitionCommandRow,
)

__all__ = [
    "AgentRunRow",
    "Base",
    "ClarificationAnswerRow",
    "ClarifyingQuestionRow",
    "ProjectRow",
    "RequirementVersionRow",
    "RunErrorRow",
    "TransitionCommandRow",
]
