from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class RunStatus(StrEnum):
    INTAKE = "INTAKE"
    CLARIFY = "CLARIFY"
    RESEARCH = "RESEARCH"
    SIZE = "SIZE"
    DESIGN = "DESIGN"
    VALIDATE = "VALIDATE"
    HUMAN_REVIEW = "HUMAN_REVIEW"
    DELIVERED = "DELIVERED"
    PARTIAL = "PARTIAL"
    BLOCKED = "BLOCKED"
    REJECTED = "REJECTED"


class AgentRun(BaseModel):
    model_config = ConfigDict(frozen=True)

    run_id: UUID
    project_id: UUID
    tenant_id: str
    status: RunStatus
    version: int = Field(ge=1)
    requirement_version_id: UUID | None = None
    created_at: datetime
    updated_at: datetime


def new_run(
    project_id: UUID,
    *,
    tenant_id: str,
    now: datetime | None = None,
) -> AgentRun:
    timestamp = now or datetime.now(UTC)
    return AgentRun(
        run_id=uuid4(),
        project_id=project_id,
        tenant_id=tenant_id,
        status=RunStatus.INTAKE,
        version=1,
        requirement_version_id=None,
        created_at=timestamp,
        updated_at=timestamp,
    )
