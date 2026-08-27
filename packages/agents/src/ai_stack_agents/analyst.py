from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from ai_stack_domain import (
    CriticalFieldEvaluation,
    CriticalFieldPolicy,
    RequirementDetails,
    RunStatus,
)

from .sanitizer import InputSanitizer, SanitizedInput


class AnalystRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    redacted_source_input: str
    previous_details: RequirementDetails | None = None


class RequirementAnalysisProvider(Protocol):
    async def extract(self, request: AnalystRequest) -> RequirementDetails:
        raise NotImplementedError


class RequirementAnalysis(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    sanitized_input: SanitizedInput
    details: RequirementDetails
    critical_fields: CriticalFieldEvaluation
    target_status: RunStatus


class RequirementAnalyst:
    def __init__(
        self,
        *,
        provider: RequirementAnalysisProvider,
        sanitizer: InputSanitizer,
        critical_field_policy: CriticalFieldPolicy,
    ) -> None:
        self._provider = provider
        self._sanitizer = sanitizer
        self._critical_field_policy = critical_field_policy

    async def analyze(
        self,
        source_input: str,
        *,
        requirement_version_id: UUID,
        previous_details: RequirementDetails | None = None,
    ) -> RequirementAnalysis:
        sanitized = self._sanitizer.sanitize(source_input)
        details = await self._provider.extract(
            AnalystRequest(
                redacted_source_input=sanitized.redacted_text,
                previous_details=previous_details,
            )
        )
        critical_fields = self._critical_field_policy.evaluate(
            details,
            requirement_version_id=requirement_version_id,
        )
        target_status = (
            RunStatus.CLARIFY
            if critical_fields.missing_critical_fields
            else RunStatus.RESEARCH
        )
        return RequirementAnalysis(
            sanitized_input=sanitized,
            details=details,
            critical_fields=critical_fields,
            target_status=target_status,
        )
