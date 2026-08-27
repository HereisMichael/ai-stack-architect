from datetime import datetime
from uuid import UUID, uuid5

from ai_stack_domain import (
    ClarificationAnswer,
    CommandKind,
    IdentityTrust,
    PhaseOneContext,
    RequirementDetails,
    RequirementSourceKind,
    RequirementSpec,
    TransitionCommit,
)

from .results import TransitionOutcome
from .state import RequirementGraphRequest
from .workflow_ports import SubmitClarification, SubmitRequirement


ID_NAMESPACE = UUID("d59d02fd-eed8-4dc2-bd02-1d758f46ee28")


def build_graph_request(
    request: SubmitRequirement | SubmitClarification,
    context: PhaseOneContext,
    redacted_input: str,
    *,
    policy_version: str,
) -> RequirementGraphRequest:
    requirement_id = uuid5(
        ID_NAMESPACE,
        f"requirement:{request.tenant_id}:{request.run_id}:{request.command_id}",
    )
    previous_details = None
    if context.requirement is not None:
        previous_details = RequirementDetails.model_validate(
            context.requirement.model_dump(
                include=set(RequirementDetails.model_fields)
            )
        )
    return RequirementGraphRequest(
        command_id=request.command_id,
        requirement_version_id=requirement_id,
        base_run_version=request.expected_run_version,
        target_run_version=request.expected_run_version + 1,
        policy_version=policy_version,
        current_status=context.run.status,
        redacted_source_input=redacted_input,
        previous_details=previous_details,
    )


def materialize_transition(
    request: SubmitRequirement | SubmitClarification,
    kind: CommandKind,
    context: PhaseOneContext,
    outcome: TransitionOutcome,
    *,
    now: datetime,
) -> tuple[TransitionCommit, PhaseOneContext]:
    answer = None
    answer_id = None
    if isinstance(request, SubmitClarification):
        answer_id = uuid5(
            ID_NAMESPACE,
            f"answer:{request.tenant_id}:{request.run_id}:{request.command_id}",
        )
        answer = ClarificationAnswer(
            answer_id=answer_id,
            question_id=request.question_id,
            run_id=request.run_id,
            command_id=request.command_id,
            tenant_id=request.tenant_id,
            base_requirement_version=request.base_requirement_version,
            result_requirement_version_id=outcome.requirement_version_id,
            redacted_answer=outcome.redacted_source_input,
            identity_trust=IdentityTrust.DEMO_UNVERIFIED,
            created_at=now,
        )
    requirement = RequirementSpec(
        **outcome.details.model_dump(),
        requirement_version_id=outcome.requirement_version_id,
        project_id=context.run.project_id,
        tenant_id=context.run.tenant_id,
        version=context.next_requirement_version,
        parent_version_id=(
            None
            if context.requirement is None
            else context.requirement.requirement_version_id
        ),
        source_answer_id=answer_id,
        source_kind=(
            RequirementSourceKind.ORIGINAL_INPUT
            if kind is CommandKind.SUBMIT_REQUIREMENT
            else RequirementSourceKind.CLARIFICATION
        ),
        policy_version=outcome.policy_version,
        missing_critical_fields=outcome.missing_critical_fields,
        clarifying_questions=outcome.clarifying_questions,
        redacted_source_input=outcome.redacted_source_input,
        created_at=now,
    )
    updated_run = context.run.model_copy(
        update={
            "status": outcome.target_status,
            "version": outcome.target_run_version,
            "requirement_version_id": requirement.requirement_version_id,
            "updated_at": now,
        }
    )
    transition = TransitionCommit(
        command_id=request.command_id,
        updated_run=updated_run,
        requirement=requirement,
        answer=answer,
        result_payload={"outcome": outcome.model_dump(mode="json")},
    )
    return transition, PhaseOneContext(
        run=updated_run,
        requirement=requirement,
        next_requirement_version=context.next_requirement_version + 1,
        recent_errors=context.recent_errors,
    )
