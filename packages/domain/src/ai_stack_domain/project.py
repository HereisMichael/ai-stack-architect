from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProjectCreate(BaseModel):
    tenant_id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=200)

    @field_validator("tenant_id", "name")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be blank")
        return stripped


class Project(BaseModel):
    model_config = ConfigDict(frozen=True)

    project_id: UUID
    tenant_id: str
    name: str
    version: int = Field(ge=1)
    created_at: datetime


def new_project(command: ProjectCreate, *, now: datetime | None = None) -> Project:
    return Project(
        project_id=uuid4(),
        tenant_id=command.tenant_id,
        name=command.name,
        version=1,
        created_at=now or datetime.now(UTC),
    )
