from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from ai_stack_domain import (
    ClarifyingQuestion,
    RequirementDetails,
    RunStatus,
    RunTransitionEvent,
)


class TransitionOutcome(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    command_id: UUID
    requirement_version_id: UUID
    base_run_version: int = Field(ge=1)
    target_run_version: int = Field(ge=1)
    policy_version: str = Field(min_length=1)
    event: RunTransitionEvent
    target_status: RunStatus
    details: RequirementDetails
    missing_critical_fields: tuple[str, ...]
    clarifying_questions: tuple[ClarifyingQuestion, ...]
    redacted_source_input: str = Field(min_length=1)
