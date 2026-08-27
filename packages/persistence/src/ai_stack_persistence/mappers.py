from collections.abc import Iterable
from uuid import UUID

from ai_stack_domain import (
    AgentRun,
    ClarificationAnswer,
    ClarifyingQuestion,
    CommandKind,
    CommandStatus,
    IdentityTrust,
    Project,
    RequirementSourceKind,
    RequirementSpec,
    RunError,
    TransitionCommand,
)

from .models import (
    AgentRunRow,
    ClarificationAnswerRow,
    ClarifyingQuestionRow,
    ProjectRow,
    RequirementVersionRow,
    RunErrorRow,
    TransitionCommandRow,
)


def project_to_row(project: Project) -> ProjectRow:
    return ProjectRow(
        project_id=project.project_id,
        tenant_id=project.tenant_id,
        name=project.name,
        version=project.version,
        created_at=project.created_at,
    )


def project_from_row(row: ProjectRow) -> Project:
    return Project(
        project_id=row.project_id,
        tenant_id=row.tenant_id,
        name=row.name,
        version=row.version,
        created_at=row.created_at,
    )


def run_to_row(run: AgentRun) -> AgentRunRow:
    return AgentRunRow(
        run_id=run.run_id,
        project_id=run.project_id,
        tenant_id=run.tenant_id,
        status=run.status.value,
        version=run.version,
        requirement_version_id=run.requirement_version_id,
        created_at=run.created_at,
        updated_at=run.updated_at,
    )


def run_from_row(row: AgentRunRow) -> AgentRun:
    return AgentRun(
        run_id=row.run_id,
        project_id=row.project_id,
        tenant_id=row.tenant_id,
        status=row.status,
        version=row.version,
        requirement_version_id=row.requirement_version_id,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def requirement_to_row(requirement: RequirementSpec) -> RequirementVersionRow:
    return RequirementVersionRow(
        requirement_version_id=requirement.requirement_version_id,
        project_id=requirement.project_id,
        tenant_id=requirement.tenant_id,
        version=requirement.version,
        parent_version_id=requirement.parent_version_id,
        source_answer_id=requirement.source_answer_id,
        source_kind=requirement.source_kind.value,
        policy_version=requirement.policy_version,
        business_scenario=requirement.business_scenario,
        user_count=requirement.user_count,
        peak_concurrency=requirement.peak_concurrency,
        latency_slo_ms=requirement.latency_slo_ms,
        availability_target=requirement.availability_target,
        model_preferences=list(requirement.model_preferences),
        min_context_tokens=requirement.min_context_tokens,
        knowledge_volume=requirement.knowledge_volume,
        daily_query_volume=requirement.daily_query_volume,
        data_classification=requirement.data_classification,
        data_residency=requirement.data_residency,
        deployment_constraints=list(requirement.deployment_constraints),
        domestic_stack_required=requirement.domestic_stack_required,
        budget_range=requirement.budget_range,
        budget_period=requirement.budget_period,
        hard_constraints=list(requirement.hard_constraints),
        soft_preferences=list(requirement.soft_preferences),
        assumptions=list(requirement.assumptions),
        missing_critical_fields=list(requirement.missing_critical_fields),
        redacted_source_input=requirement.redacted_source_input,
        created_at=requirement.created_at,
    )


def requirement_from_row(
    row: RequirementVersionRow,
    question_rows: Iterable[ClarifyingQuestionRow],
) -> RequirementSpec:
    questions = tuple(
        question_from_row(question_row)
        for question_row in sorted(question_rows, key=lambda item: item.position)
    )
    return RequirementSpec(
        requirement_version_id=row.requirement_version_id,
        project_id=row.project_id,
        tenant_id=row.tenant_id,
        version=row.version,
        parent_version_id=row.parent_version_id,
        source_answer_id=row.source_answer_id,
        source_kind=RequirementSourceKind(row.source_kind),
        policy_version=row.policy_version,
        business_scenario=row.business_scenario,
        user_count=row.user_count,
        peak_concurrency=row.peak_concurrency,
        latency_slo_ms=row.latency_slo_ms,
        availability_target=row.availability_target,
        model_preferences=tuple(row.model_preferences),
        min_context_tokens=row.min_context_tokens,
        knowledge_volume=row.knowledge_volume,
        daily_query_volume=row.daily_query_volume,
        data_classification=row.data_classification,
        data_residency=row.data_residency,
        deployment_constraints=tuple(row.deployment_constraints),
        domestic_stack_required=row.domestic_stack_required,
        budget_range=row.budget_range,
        budget_period=row.budget_period,
        hard_constraints=tuple(row.hard_constraints),
        soft_preferences=tuple(row.soft_preferences),
        assumptions=tuple(row.assumptions),
        missing_critical_fields=tuple(row.missing_critical_fields),
        clarifying_questions=questions,
        redacted_source_input=row.redacted_source_input,
        created_at=row.created_at,
    )


def question_to_row(
    question: ClarifyingQuestion,
    *,
    tenant_id: str,
    project_id: UUID,
    position: int,
) -> ClarifyingQuestionRow:
    return ClarifyingQuestionRow(
        requirement_version_id=question.requirement_version_id,
        question_id=question.question_id,
        tenant_id=tenant_id,
        project_id=project_id,
        position=position,
        missing_field_keys=list(question.missing_field_keys),
        text=question.text,
        decision_impact=question.decision_impact,
    )


def question_from_row(row: ClarifyingQuestionRow) -> ClarifyingQuestion:
    return ClarifyingQuestion(
        question_id=row.question_id,
        requirement_version_id=row.requirement_version_id,
        missing_field_keys=tuple(row.missing_field_keys),
        text=row.text,
        decision_impact=row.decision_impact,
    )


def answer_to_row(
    answer: ClarificationAnswer,
    *,
    project_id: UUID,
    question_requirement_version_id: UUID,
) -> ClarificationAnswerRow:
    return ClarificationAnswerRow(
        answer_id=answer.answer_id,
        question_id=answer.question_id,
        question_requirement_version_id=question_requirement_version_id,
        result_requirement_version_id=answer.result_requirement_version_id,
        run_id=answer.run_id,
        command_id=answer.command_id,
        project_id=project_id,
        tenant_id=answer.tenant_id,
        base_requirement_version=answer.base_requirement_version,
        redacted_answer=answer.redacted_answer,
        identity_trust=answer.identity_trust.value,
        created_at=answer.created_at,
    )


def answer_from_row(row: ClarificationAnswerRow) -> ClarificationAnswer:
    return ClarificationAnswer(
        answer_id=row.answer_id,
        question_id=row.question_id,
        run_id=row.run_id,
        command_id=row.command_id,
        tenant_id=row.tenant_id,
        base_requirement_version=row.base_requirement_version,
        result_requirement_version_id=row.result_requirement_version_id,
        redacted_answer=row.redacted_answer,
        identity_trust=IdentityTrust(row.identity_trust),
        created_at=row.created_at,
    )


def command_to_row(command: TransitionCommand) -> TransitionCommandRow:
    return TransitionCommandRow(
        tenant_id=command.tenant_id,
        run_id=command.run_id,
        command_id=command.command_id,
        project_id=command.project_id,
        command_kind=command.command_kind.value,
        status=command.status.value,
        payload_fingerprint=command.payload_fingerprint,
        expected_run_version=command.expected_run_version,
        base_requirement_version=command.base_requirement_version,
        base_requirement_version_id=command.base_requirement_version_id,
        target_run_version=command.target_run_version,
        target_requirement_version_id=command.target_requirement_version_id,
        checkpoint_id=command.checkpoint_id,
        result_payload=command.result_payload,
        error_code=command.error_code,
        created_at=command.created_at,
        updated_at=command.updated_at,
    )


def command_from_row(row: TransitionCommandRow) -> TransitionCommand:
    return TransitionCommand(
        tenant_id=row.tenant_id,
        run_id=row.run_id,
        command_id=row.command_id,
        project_id=row.project_id,
        command_kind=CommandKind(row.command_kind),
        status=CommandStatus(row.status),
        payload_fingerprint=row.payload_fingerprint,
        expected_run_version=row.expected_run_version,
        base_requirement_version=row.base_requirement_version,
        base_requirement_version_id=row.base_requirement_version_id,
        target_run_version=row.target_run_version,
        target_requirement_version_id=row.target_requirement_version_id,
        checkpoint_id=row.checkpoint_id,
        result_payload=row.result_payload,
        error_code=row.error_code,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def run_error_to_row(error: RunError) -> RunErrorRow:
    return RunErrorRow(
        error_id=error.error_id,
        run_id=error.run_id,
        command_id=error.command_id,
        project_id=error.project_id,
        tenant_id=error.tenant_id,
        code=error.code,
        details=error.details,
        created_at=error.created_at,
    )


def run_error_from_row(row: RunErrorRow) -> RunError:
    return RunError(
        error_id=row.error_id,
        run_id=row.run_id,
        command_id=row.command_id,
        project_id=row.project_id,
        tenant_id=row.tenant_id,
        code=row.code,
        details=row.details,
        created_at=row.created_at,
    )
