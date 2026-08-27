from typing import TypedDict
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ai_stack_domain import RequirementDetails, RunStatus


class RequirementGraphRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    command_id: UUID
    requirement_version_id: UUID
    base_run_version: int = Field(ge=1)
    target_run_version: int = Field(ge=1)
    policy_version: str = Field(min_length=1)
    current_status: RunStatus
    redacted_source_input: str = Field(min_length=1)
    previous_details: RequirementDetails | None = None

    @model_validator(mode="after")
    def validate_target_version(self) -> "RequirementGraphRequest":
        if self.target_run_version != self.base_run_version + 1:
            raise ValueError("target Run version must be base version plus one")
        return self

    def to_state(self) -> "RequirementGraphState":
        return {
            "command_id": str(self.command_id),
            "requirement_version_id": str(self.requirement_version_id),
            "base_run_version": self.base_run_version,
            "target_run_version": self.target_run_version,
            "policy_version": self.policy_version,
            "current_status": self.current_status.value,
            "redacted_source_input": self.redacted_source_input,
            "previous_details": (
                None
                if self.previous_details is None
                else self.previous_details.model_dump(mode="json")
            ),
        }

    def checkpoint_metadata(self) -> dict[str, str | int]:
        return {
            "command_id": str(self.command_id),
            "base_run_version": self.base_run_version,
            "target_run_version": self.target_run_version,
            "policy_version": self.policy_version,
            "target_requirement_version_id": str(self.requirement_version_id),
        }


class RequirementGraphState(TypedDict, total=False):
    command_id: str
    requirement_version_id: str
    base_run_version: int
    target_run_version: int
    policy_version: str
    current_status: str
    redacted_source_input: str
    previous_details: dict[str, object] | None
    details: dict[str, object]
    missing_critical_fields: list[str]
    clarifying_questions: list[dict[str, object]]
    target_status: str
    outcome: dict[str, object]


class RequirementGraphOutput(TypedDict):
    outcome: dict[str, object]
