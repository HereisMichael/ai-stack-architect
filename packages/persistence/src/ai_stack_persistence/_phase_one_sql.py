from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ai_stack_domain import (
    CheckpointOutcome,
    CommandKind,
    IdempotencyKeyReused,
    IllegalRunTransition,
    RecoveryInconsistent,
    RequirementSourceKind,
    RequirementVersionConflict,
    RunStatus,
    RunVersionConflict,
    TransitionCommand,
    TransitionCommit,
)

from .mappers import command_from_row
from .models import (
    AgentRunRow,
    ProjectRow,
    RequirementVersionRow,
    TransitionCommandRow,
)


async def get_command(
    session: AsyncSession,
    *,
    tenant_id: str,
    run_id: UUID,
    command_id: UUID,
) -> TransitionCommandRow | None:
    return await session.scalar(
        select(TransitionCommandRow).where(
            TransitionCommandRow.tenant_id == tenant_id,
            TransitionCommandRow.run_id == run_id,
            TransitionCommandRow.command_id == command_id,
        )
    )


async def locked_command(
    session: AsyncSession,
    *,
    tenant_id: str,
    run_id: UUID,
    command_id: UUID,
) -> TransitionCommandRow:
    row = await session.scalar(
        select(TransitionCommandRow)
        .where(
            TransitionCommandRow.tenant_id == tenant_id,
            TransitionCommandRow.run_id == run_id,
            TransitionCommandRow.command_id == command_id,
        )
        .with_for_update()
    )
    if row is None:
        raise RecoveryInconsistent("transition has no command journal")
    return row


async def get_run(
    session: AsyncSession,
    *,
    tenant_id: str,
    run_id: UUID,
) -> AgentRunRow:
    row = await session.scalar(
        select(AgentRunRow).where(
            AgentRunRow.tenant_id == tenant_id,
            AgentRunRow.run_id == run_id,
        )
    )
    if row is None:
        raise RecoveryInconsistent("run is outside the command scope")
    return row


async def bound_requirement_version(
    session: AsyncSession,
    run: AgentRunRow,
) -> int | None:
    if run.requirement_version_id is None:
        return None
    return await session.scalar(
        select(RequirementVersionRow.version).where(
            RequirementVersionRow.requirement_version_id
            == run.requirement_version_id,
            RequirementVersionRow.tenant_id == run.tenant_id,
        )
    )


async def validate_command_base(
    session: AsyncSession,
    command: TransitionCommand,
    run: AgentRunRow,
) -> None:
    if run.project_id != command.project_id:
        raise RecoveryInconsistent("command project does not match run")
    if run.version != command.expected_run_version:
        raise await run_conflict(
            session,
            command.tenant_id,
            command.run_id,
            "run version changed",
        )
    current_requirement_version = await bound_requirement_version(session, run)
    if (
        run.requirement_version_id != command.base_requirement_version_id
        or current_requirement_version != command.base_requirement_version
    ):
        raise RequirementVersionConflict(
            "run requirement binding changed",
            current_run_version=run.version,
            current_requirement_version=current_requirement_version,
        )
    allowed_status = (
        RunStatus.INTAKE.value
        if command.command_kind is CommandKind.SUBMIT_REQUIREMENT
        else RunStatus.CLARIFY.value
    )
    if run.status != allowed_status:
        raise IllegalRunTransition(
            f"{command.command_kind.value} is not valid from {run.status}"
        )


async def run_conflict(
    session: AsyncSession,
    tenant_id: str,
    run_id: UUID,
    message: str,
) -> RunVersionConflict:
    run = await get_run(session, tenant_id=tenant_id, run_id=run_id)
    return RunVersionConflict(
        message,
        current_run_version=run.version,
        current_requirement_version=await bound_requirement_version(session, run),
    )


def idempotent_result(
    row: TransitionCommandRow,
    fingerprint: str,
) -> TransitionCommand:
    if row.payload_fingerprint != fingerprint:
        raise IdempotencyKeyReused("command ID has a different payload")
    return command_from_row(row)


def checkpoint_payload(outcome: CheckpointOutcome) -> dict[str, object]:
    return {
        "checkpoint": {
            "command_id": str(outcome.command_id),
            "checkpoint_id": outcome.checkpoint_id,
            "base_run_version": outcome.base_run_version,
            "target_run_version": outcome.target_run_version,
            "target_requirement_version_id": str(
                outcome.target_requirement_version_id
            ),
            "policy_version": outcome.policy_version,
        }
    }


def validate_transition(
    command: TransitionCommandRow,
    transition: TransitionCommit,
    tenant_id: str,
    run_id: UUID,
) -> None:
    checkpoint = (command.result_payload or {}).get("checkpoint", {})
    requirement = transition.requirement
    run = transition.updated_run
    if (
        command.command_id != transition.command_id
        or command.tenant_id != tenant_id
        or command.run_id != run_id
        or run.tenant_id != tenant_id
        or run.run_id != run_id
        or run.project_id != command.project_id
        or run.version != command.expected_run_version + 1
        or run.version != command.target_run_version
        or str(requirement.requirement_version_id)
        != checkpoint.get("target_requirement_version_id")
        or requirement.parent_version_id != command.base_requirement_version_id
    ):
        raise RecoveryInconsistent("transition does not match checkpointed command")
    expects_answer = command.command_kind == CommandKind.SUBMIT_CLARIFICATION.value
    if expects_answer != (transition.answer is not None):
        raise RecoveryInconsistent("command kind and answer do not match")
    expected_source = (
        RequirementSourceKind.CLARIFICATION
        if expects_answer
        else RequirementSourceKind.ORIGINAL_INPUT
    )
    expected_status = (
        RunStatus.CLARIFY
        if requirement.missing_critical_fields
        else RunStatus.RESEARCH
    )
    if (
        requirement.source_kind is not expected_source
        or run.status is not expected_status
    ):
        raise RecoveryInconsistent("transition outcome violates domain policy")


async def validate_project_version(
    session: AsyncSession,
    transition: TransitionCommit,
    command: TransitionCommandRow,
) -> None:
    requirement = transition.requirement
    await session.scalar(
        select(ProjectRow.project_id)
        .where(
            ProjectRow.project_id == requirement.project_id,
            ProjectRow.tenant_id == requirement.tenant_id,
        )
        .with_for_update()
    )
    latest = await session.scalar(
        select(func.max(RequirementVersionRow.version)).where(
            RequirementVersionRow.project_id == requirement.project_id,
            RequirementVersionRow.tenant_id == requirement.tenant_id,
        )
    )
    if requirement.version != (latest or 0) + 1:
        raise RequirementVersionConflict(
            "requirement project version changed",
            current_run_version=command.expected_run_version,
            current_requirement_version=command.base_requirement_version,
        )
