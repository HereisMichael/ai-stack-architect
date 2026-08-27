from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .requirement import ClarificationAnswer, NonEmptyText, RequirementSpec
from .run import AgentRun


class CommandKind(StrEnum):
    SUBMIT_REQUIREMENT = "SUBMIT_REQUIREMENT"
    SUBMIT_CLARIFICATION = "SUBMIT_CLARIFICATION"


class CommandStatus(StrEnum):
    PENDING = "PENDING"
    CHECKPOINTED = "CHECKPOINTED"
    COMMITTED = "COMMITTED"
    FAILED = "FAILED"


class TransitionCommand(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    tenant_id: NonEmptyText
    project_id: UUID
    run_id: UUID
    command_id: UUID
    command_kind: CommandKind
    status: CommandStatus
    payload_fingerprint: str = Field(min_length=64, max_length=64)
    expected_run_version: int = Field(ge=1)
    base_requirement_version: int | None = Field(default=None, ge=1)
    base_requirement_version_id: UUID | None = None
    target_run_version: int | None = Field(default=None, ge=1)
    target_requirement_version_id: UUID | None = None
    checkpoint_id: NonEmptyText | None = None
    result_payload: dict[str, object] | None = None
    error_code: NonEmptyText | None = None
    created_at: datetime
    updated_at: datetime


class CheckpointOutcome(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    command_id: UUID
    checkpoint_id: NonEmptyText
    base_run_version: int = Field(ge=1)
    target_run_version: int = Field(ge=1)
    target_requirement_version_id: UUID
    policy_version: NonEmptyText


class CheckpointMatchStatus(StrEnum):
    MATCHED = "MATCHED"
    MISSING = "MISSING"
    INVALID_METADATA = "INVALID_METADATA"
    COMMAND_MISMATCH = "COMMAND_MISMATCH"
    TARGET_VERSION_MISMATCH = "TARGET_VERSION_MISMATCH"


class CheckpointMatch(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: CheckpointMatchStatus
    outcome: CheckpointOutcome | None = None


class TransitionCommit(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    command_id: UUID
    updated_run: AgentRun
    requirement: RequirementSpec
    answer: ClarificationAnswer | None = None
    result_payload: dict[str, object]

    @model_validator(mode="after")
    def validate_shared_identity(self) -> "TransitionCommit":
        run = self.updated_run
        requirement = self.requirement
        if (
            run.tenant_id != requirement.tenant_id
            or run.project_id != requirement.project_id
            or run.requirement_version_id != requirement.requirement_version_id
        ):
            raise ValueError("run and requirement identity must match")
        if self.answer is not None and (
            self.answer.tenant_id != run.tenant_id
            or self.answer.run_id != run.run_id
            or self.answer.command_id != self.command_id
            or self.answer.result_requirement_version_id
            != requirement.requirement_version_id
        ):
            raise ValueError("answer must match the transition identity")
        return self


class RunError(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    error_id: UUID
    run_id: UUID
    command_id: UUID | None = None
    project_id: UUID
    tenant_id: NonEmptyText
    code: NonEmptyText
    details: dict[str, object]
    created_at: datetime
