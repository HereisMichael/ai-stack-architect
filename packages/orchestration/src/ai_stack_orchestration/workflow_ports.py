from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from ai_stack_domain import CheckpointMatch

from .results import TransitionOutcome
from .state import RequirementGraphRequest


class SubmitRequirement(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    command_id: UUID
    run_id: UUID
    tenant_id: str = Field(min_length=1)
    expected_run_version: int = Field(ge=1)
    source_input: str = Field(min_length=1)


class SubmitClarification(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    command_id: UUID
    run_id: UUID
    tenant_id: str = Field(min_length=1)
    expected_run_version: int = Field(ge=1)
    base_requirement_version: int = Field(ge=1)
    question_id: UUID
    answer: str = Field(min_length=1)


class GraphPort(Protocol):
    async def run(
        self,
        request: RequirementGraphRequest,
        *,
        thread_id: UUID,
    ) -> TransitionOutcome:
        raise NotImplementedError

    async def load_outcome(
        self,
        *,
        thread_id: UUID,
    ) -> TransitionOutcome | None:
        raise NotImplementedError


class CheckpointPort(Protocol):
    async def match_latest(
        self,
        *,
        run_id: UUID,
        command_id: UUID,
        target_run_version: int,
    ) -> CheckpointMatch:
        raise NotImplementedError
