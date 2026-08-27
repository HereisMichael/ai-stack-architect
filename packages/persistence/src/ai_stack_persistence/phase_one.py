from datetime import UTC, datetime
from uuid import UUID, uuid5

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ai_stack_domain import (
    CheckpointOutcome,
    CommandStatus,
    IllegalRunTransition,
    RecoveryInconsistent,
    RunError,
    RequirementVersionConflict,
    TransitionCommand,
    TransitionCommit,
)

from ._phase_one_sql import (
    bound_requirement_version,
    checkpoint_payload,
    get_command,
    get_run,
    idempotent_result,
    locked_command,
    run_conflict,
    validate_command_base,
    validate_project_version,
    validate_transition,
)
from .database import Database
from .mappers import (
    answer_to_row,
    command_from_row,
    command_to_row,
    question_to_row,
    requirement_to_row,
    run_error_to_row,
)
from .models import AgentRunRow, RunErrorRow, TransitionCommandRow
from .phase_one_repository import (
    SqlAlchemyPhaseOneContextReader,
    SqlAlchemyRequirementRepository,
)


_ERROR_NAMESPACE = UUID("b417d0f3-46bb-4bad-af61-890ce7b64079")


class SqlAlchemyPhaseOneUnitOfWork:
    """Owns journal progression and every ordered Phase 1 business write."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def begin_command(
        self,
        command: TransitionCommand,
    ) -> TransitionCommand:
        async with self._database.session() as session:
            try:
                async with session.begin():
                    existing = await get_command(
                        session,
                        tenant_id=command.tenant_id,
                        run_id=command.run_id,
                        command_id=command.command_id,
                    )
                    if existing is not None:
                        return idempotent_result(
                            existing,
                            command.payload_fingerprint,
                        )
                    if command.status is not CommandStatus.PENDING:
                        raise IllegalRunTransition(
                            "new commands must start PENDING"
                        )
                    run = await get_run(
                        session,
                        tenant_id=command.tenant_id,
                        run_id=command.run_id,
                    )
                    await validate_command_base(session, command, run)
                    session.add(command_to_row(command))
            except IntegrityError:
                return await self._resolve_begin_race(command)
        return command

    async def mark_checkpointed(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        outcome: CheckpointOutcome,
    ) -> TransitionCommand:
        async with self._database.session() as session, session.begin():
            row = await session.scalar(
                select(TransitionCommandRow)
                .where(
                    TransitionCommandRow.tenant_id == tenant_id,
                    TransitionCommandRow.run_id == run_id,
                    TransitionCommandRow.command_id == outcome.command_id,
                )
                .with_for_update()
            )
            if row is None:
                raise RecoveryInconsistent("checkpoint has no command journal")
            payload = checkpoint_payload(outcome)
            if row.status == CommandStatus.CHECKPOINTED.value:
                if row.result_payload != payload:
                    raise RecoveryInconsistent("checkpoint outcome changed")
                return command_from_row(row)
            if row.status != CommandStatus.PENDING.value:
                raise IllegalRunTransition(
                    f"cannot checkpoint command in {row.status}"
                )
            if (
                outcome.base_run_version != row.expected_run_version
                or outcome.target_run_version != row.expected_run_version + 1
            ):
                raise RecoveryInconsistent("checkpoint versions do not match command")
            row.status = CommandStatus.CHECKPOINTED.value
            row.target_run_version = outcome.target_run_version
            row.checkpoint_id = outcome.checkpoint_id
            row.result_payload = payload
            row.updated_at = datetime.now(UTC)
            await session.flush()
            return command_from_row(row)

    async def commit_transition(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        transition: TransitionCommit,
    ) -> TransitionCommand:
        try:
            return await self._commit_transition(
                tenant_id=tenant_id,
                run_id=run_id,
                transition=transition,
            )
        except IntegrityError as error:
            constraint = getattr(getattr(error, "orig", None), "diag", None)
            if getattr(constraint, "constraint_name", None) == (
                "uq_requirement_versions_project_version"
            ):
                raise await self._requirement_conflict(
                    tenant_id,
                    run_id,
                    "requirement project version changed",
                ) from error
            raise RecoveryInconsistent("phase one transaction was rejected") from error

    async def fail_command(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        command_id: UUID,
        code: str,
        details: dict[str, object],
    ) -> TransitionCommand:
        async with self._database.session() as session, session.begin():
            command = await locked_command(
                session,
                tenant_id=tenant_id,
                run_id=run_id,
                command_id=command_id,
            )
            if command.status == CommandStatus.FAILED.value:
                return command_from_row(command)
            if command.status == CommandStatus.COMMITTED.value:
                raise IllegalRunTransition("committed command cannot fail")
            now = datetime.now(UTC)
            command.status = CommandStatus.FAILED.value
            command.error_code = code
            command.result_payload = {"error": {"code": code, **details}}
            command.updated_at = now
            error = RunError(
                error_id=uuid5(
                    _ERROR_NAMESPACE,
                    f"command:{tenant_id}:{run_id}:{command_id}:{code}",
                ),
                run_id=run_id,
                command_id=command_id,
                project_id=command.project_id,
                tenant_id=tenant_id,
                code=code,
                details=details,
                created_at=now,
            )
            if await session.get(RunErrorRow, error.error_id) is None:
                session.add(run_error_to_row(error))
            await session.flush()
            return command_from_row(command)

    async def record_error(self, error: RunError) -> None:
        async with self._database.session() as session, session.begin():
            if await session.get(RunErrorRow, error.error_id) is None:
                session.add(run_error_to_row(error))

    async def _commit_transition(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        transition: TransitionCommit,
    ) -> TransitionCommand:
        async with self._database.session() as session, session.begin():
            command = await locked_command(
                session,
                tenant_id=tenant_id,
                run_id=run_id,
                command_id=transition.command_id,
            )
            if command.status == CommandStatus.COMMITTED.value:
                return command_from_row(command)
            if command.status != CommandStatus.CHECKPOINTED.value:
                raise IllegalRunTransition(
                    f"cannot commit command in {command.status}"
                )
            validate_transition(command, transition, tenant_id, run_id)
            await validate_project_version(session, transition, command)
            await self._append_business_rows(session, command, transition)

            result = await session.execute(
                update(AgentRunRow)
                .where(
                    AgentRunRow.tenant_id == tenant_id,
                    AgentRunRow.run_id == run_id,
                    AgentRunRow.version == command.expected_run_version,
                    AgentRunRow.requirement_version_id.is_not_distinct_from(
                        command.base_requirement_version_id
                    ),
                )
                .values(
                    status=transition.updated_run.status.value,
                    version=transition.updated_run.version,
                    requirement_version_id=(
                        transition.requirement.requirement_version_id
                    ),
                    updated_at=transition.updated_run.updated_at,
                )
                .execution_options(synchronize_session=False)
            )
            if result.rowcount != 1:
                raise await run_conflict(
                    session,
                    tenant_id,
                    run_id,
                    "run version changed before commit",
                )

            command.status = CommandStatus.COMMITTED.value
            command.target_requirement_version_id = (
                transition.requirement.requirement_version_id
            )
            command.result_payload = transition.result_payload
            command.updated_at = transition.updated_run.updated_at
            await session.flush()
            return command_from_row(command)

    async def _append_business_rows(
        self,
        session: AsyncSession,
        command: TransitionCommandRow,
        transition: TransitionCommit,
    ) -> None:
        requirement = transition.requirement
        session.add(requirement_to_row(requirement))
        await session.flush()
        session.add_all(
            question_to_row(
                question,
                tenant_id=requirement.tenant_id,
                project_id=requirement.project_id,
                position=position,
            )
            for position, question in enumerate(requirement.clarifying_questions)
        )
        if transition.answer is not None:
            session.add(
                answer_to_row(
                    transition.answer,
                    project_id=requirement.project_id,
                    question_requirement_version_id=(
                        command.base_requirement_version_id
                    ),
                )
            )

    async def _resolve_begin_race(
        self,
        command: TransitionCommand,
    ) -> TransitionCommand:
        async with self._database.session() as session:
            existing = await get_command(
                session,
                tenant_id=command.tenant_id,
                run_id=command.run_id,
                command_id=command.command_id,
            )
        if existing is None:
            raise RecoveryInconsistent("command insert failed without journal row")
        return idempotent_result(existing, command.payload_fingerprint)

    async def _requirement_conflict(
        self,
        tenant_id: str,
        run_id: UUID,
        message: str,
    ) -> RequirementVersionConflict:
        async with self._database.session() as session:
            run = await get_run(session, tenant_id=tenant_id, run_id=run_id)
            requirement_version = await bound_requirement_version(session, run)
        return RequirementVersionConflict(
            message,
            current_run_version=run.version,
            current_requirement_version=requirement_version,
        )


__all__ = [
    "SqlAlchemyPhaseOneUnitOfWork",
    "SqlAlchemyRequirementRepository",
]
