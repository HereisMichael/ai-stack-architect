from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)


NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]
class RequirementSourceKind(StrEnum):
    ORIGINAL_INPUT = "ORIGINAL_INPUT"
    CLARIFICATION = "CLARIFICATION"


class IdentityTrust(StrEnum):
    DEMO_UNVERIFIED = "DEMO_UNVERIFIED"


class RequirementDetails(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    business_scenario: NonEmptyText | None = None
    user_count: int | None = Field(default=None, ge=1)
    peak_concurrency: int | None = Field(default=None, ge=1)
    latency_slo_ms: int | None = Field(default=None, ge=1)
    availability_target: float | None = Field(default=None, gt=0, le=100)
    model_preferences: tuple[NonEmptyText, ...] = ()
    min_context_tokens: int | None = Field(default=None, ge=1)
    knowledge_volume: NonEmptyText | None = None
    daily_query_volume: int | None = Field(default=None, ge=1)
    data_classification: NonEmptyText | None = None
    data_residency: NonEmptyText | None = None
    deployment_constraints: tuple[NonEmptyText, ...] = ()
    domestic_stack_required: bool | None = None
    budget_range: NonEmptyText | None = None
    budget_period: NonEmptyText | None = None
    hard_constraints: tuple[NonEmptyText, ...] = ()
    soft_preferences: tuple[NonEmptyText, ...] = ()
    assumptions: tuple[NonEmptyText, ...] = ()


class ClarifyingQuestion(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    question_id: UUID
    requirement_version_id: UUID
    missing_field_keys: tuple[NonEmptyText, ...] = Field(min_length=1)
    text: NonEmptyText
    decision_impact: NonEmptyText


class CriticalFieldEvaluation(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    policy_version: NonEmptyText
    missing_critical_fields: tuple[NonEmptyText, ...]
    clarifying_questions: tuple[ClarifyingQuestion, ...]


class RequirementSpec(RequirementDetails):
    requirement_version_id: UUID
    project_id: UUID
    tenant_id: NonEmptyText
    version: int = Field(ge=1)
    parent_version_id: UUID | None = None
    source_answer_id: UUID | None = None
    source_kind: RequirementSourceKind
    policy_version: NonEmptyText
    missing_critical_fields: tuple[NonEmptyText, ...]
    clarifying_questions: tuple[ClarifyingQuestion, ...]
    redacted_source_input: NonEmptyText
    created_at: datetime

    @model_validator(mode="after")
    def validate_source_link(self) -> "RequirementSpec":
        has_answer = self.source_answer_id is not None
        if self.source_kind is RequirementSourceKind.CLARIFICATION and not has_answer:
            raise ValueError("clarification requirements must link their source answer")
        if self.source_kind is RequirementSourceKind.ORIGINAL_INPUT and has_answer:
            raise ValueError("original requirements cannot link a clarification answer")
        if any(
            question.requirement_version_id != self.requirement_version_id
            for question in self.clarifying_questions
        ):
            raise ValueError("question requirement version must match its owner")
        return self


class ClarificationAnswer(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    answer_id: UUID
    question_id: UUID
    run_id: UUID
    command_id: UUID
    tenant_id: NonEmptyText
    base_requirement_version: int = Field(ge=1)
    result_requirement_version_id: UUID
    redacted_answer: NonEmptyText
    identity_trust: Literal[IdentityTrust.DEMO_UNVERIFIED] = (
        IdentityTrust.DEMO_UNVERIFIED
    )
    created_at: datetime
