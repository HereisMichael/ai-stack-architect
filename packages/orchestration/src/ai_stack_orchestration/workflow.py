from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from uuid import UUID, uuid5

from ai_stack_agents import InputSanitizer
from ai_stack_domain import (
    AnalystSchemaInvalid,
    CheckpointOutcome,
    CheckpointMatch,
    CheckpointMatchStatus,
    CheckpointMissing,
    CommandKind,
    CommandStatus,
    PhaseOneContext,
    PhaseOneContextReader,
    PhaseOneDomainError,
    PhaseOneUnitOfWork,
    RecoveryInconsistent,
    RunError,
    TransitionCommand,
)

from .graph import RequirementGraph
from .results import TransitionOutcome
from .state import RequirementGraphRequest
from .workflow_materialization import (
    ID_NAMESPACE,
    build_graph_request,
    materialize_transition,
)
from .workflow_ports import (
    CheckpointPort,
    GraphPort,
    SubmitClarification,
    SubmitRequirement,
)
from .workspace import PhaseOneWorkspace, PhaseOneWorkspaceProjector


class PhaseOneWorkflow:
    def __init__(
        self,
        *,
        sanitizer: InputSanitizer,
        unit_of_work: PhaseOneUnitOfWork,
        graph: RequirementGraph | GraphPort,
        checkpoints: CheckpointPort,
        context_reader: PhaseOneContextReader,
        projector: PhaseOneWorkspaceProjector,
        policy_version: str,
        clock: Callable[[], datetime] | None = None,
        failpoint: Callable[[str], None] | None = None,
    ) -> None:
        self._sanitizer = sanitizer
        self._uow = unit_of_work
        self._graph = graph
        self._checkpoints = checkpoints
        self._context_reader = context_reader
        self._projector = projector
        self._policy_version = policy_version
        self._clock = clock or (lambda: datetime.now(UTC))
        self._failpoint = failpoint or (lambda _stage: None)

    async def submit_requirement(
        self,
        command: SubmitRequirement,
    ) -> PhaseOneWorkspace:
        return await self._execute(command, CommandKind.SUBMIT_REQUIREMENT)

    async def submit_clarification(
        self,
        command: SubmitClarification,
    ) -> PhaseOneWorkspace:
        return await self._execute(command, CommandKind.SUBMIT_CLARIFICATION)

    async def get_workspace(
        self,
        run_id: UUID,
        *,
        tenant_id: str,
    ) -> PhaseOneWorkspace | None:
        context = await self._context_reader.load(run_id, tenant_id=tenant_id)
        return None if context is None else self._projector.project(context)

    async def _execute(
        self,
        request: SubmitRequirement | SubmitClarification,
        kind: CommandKind,
    ) -> PhaseOneWorkspace:
        context = await self._context_reader.load(
            request.run_id,
            tenant_id=request.tenant_id,
        )
        if context is None:
            raise LookupError("run not found")
        self._validate_context(request, context)
        source_input = (
            request.source_input
            if isinstance(request, SubmitRequirement)
            else request.answer
        )
        sanitized = self._sanitizer.sanitize(source_input)
        journal = await self._uow.begin_command(
            self._new_journal(request, kind, context, sanitized.normalized_fingerprint)
        )
        if journal.status is CommandStatus.COMMITTED:
            return self._projector.project(context)
        if journal.status is CommandStatus.FAILED:
            self._raise_stored_failure(journal)
        self._failpoint("after_pending")

        graph_request = build_graph_request(
            request,
            context,
            sanitized.redacted_text,
            policy_version=self._policy_version,
        )
        try:
            outcome, checkpoint = await self._resolve_outcome(
                journal,
                graph_request,
            )
        except AnalystSchemaInvalid:
            await self._uow.fail_command(
                tenant_id=journal.tenant_id,
                run_id=journal.run_id,
                command_id=journal.command_id,
                code=AnalystSchemaInvalid.code,
                details={"reason": "provider schema repair exhausted"},
            )
            raise
        except RecoveryInconsistent:
            await self._record_recovery_error(journal)
            raise
        if journal.status is CommandStatus.PENDING:
            journal = await self._uow.mark_checkpointed(
                tenant_id=journal.tenant_id,
                run_id=journal.run_id,
                outcome=checkpoint,
            )
        self._failpoint("after_checkpoint")

        transition, committed_context = materialize_transition(
            request,
            kind,
            context,
            outcome,
            now=self._clock(),
        )
        await self._uow.commit_transition(
            tenant_id=journal.tenant_id,
            run_id=journal.run_id,
            transition=transition,
        )
        self._failpoint("after_commit")
        return self._projector.project(committed_context)

    def _new_journal(
        self,
        request: SubmitRequirement | SubmitClarification,
        kind: CommandKind,
        context: PhaseOneContext,
        input_fingerprint: str,
    ) -> TransitionCommand:
        now = self._clock()
        requirement = context.requirement
        fingerprint_parts = (
            kind.value,
            str(request.run_id),
            str(request.expected_run_version),
            str(getattr(request, "base_requirement_version", "")),
            str(getattr(request, "question_id", "")),
            input_fingerprint,
        )
        fingerprint = sha256("|".join(fingerprint_parts).encode()).hexdigest()
        return TransitionCommand(
            tenant_id=request.tenant_id,
            project_id=context.run.project_id,
            run_id=request.run_id,
            command_id=request.command_id,
            command_kind=kind,
            status=CommandStatus.PENDING,
            payload_fingerprint=fingerprint,
            expected_run_version=request.expected_run_version,
            base_requirement_version=(
                request.base_requirement_version
                if isinstance(request, SubmitClarification)
                else None if requirement is None else requirement.version
            ),
            base_requirement_version_id=(
                None if requirement is None else requirement.requirement_version_id
            ),
            created_at=now,
            updated_at=now,
        )

    async def _resolve_outcome(
        self,
        journal: TransitionCommand,
        request: RequirementGraphRequest,
    ) -> tuple[TransitionOutcome, CheckpointOutcome]:
        outcome = await self._graph.load_outcome(thread_id=journal.run_id)
        if outcome is None or outcome.command_id != journal.command_id:
            if journal.status is CommandStatus.CHECKPOINTED:
                raise CheckpointMissing("checkpointed command has no outcome")
            outcome = await self._graph.run(request, thread_id=journal.run_id)
        self._validate_outcome(outcome, request)
        match = await self._checkpoints.match_latest(
            run_id=journal.run_id,
            command_id=journal.command_id,
            target_run_version=request.target_run_version,
        )
        if match.status is CheckpointMatchStatus.MISSING:
            raise CheckpointMissing("terminal checkpoint is missing")
        if match.status is not CheckpointMatchStatus.MATCHED or match.outcome is None:
            raise RecoveryInconsistent(
                f"checkpoint validation failed: {match.status.value}"
            )
        return outcome, match.outcome

    async def _record_recovery_error(
        self,
        journal: TransitionCommand,
    ) -> None:
        await self._uow.record_error(
            RunError(
                error_id=uuid5(
                    ID_NAMESPACE,
                    (
                        f"recovery:{journal.tenant_id}:{journal.run_id}:"
                        f"{journal.command_id}"
                    ),
                ),
                run_id=journal.run_id,
                command_id=journal.command_id,
                project_id=journal.project_id,
                tenant_id=journal.tenant_id,
                code=RecoveryInconsistent.code,
                details={"reason": "checkpoint and journal disagree"},
                created_at=self._clock(),
            )
        )

    @staticmethod
    def _validate_context(request, context) -> None:
        if (
            context.run.run_id != request.run_id
            or context.run.tenant_id != request.tenant_id
        ):
            raise LookupError("run not found")

    @staticmethod
    def _validate_outcome(
        outcome: TransitionOutcome,
        request: RequirementGraphRequest,
    ) -> None:
        if (
            outcome.command_id != request.command_id
            or outcome.requirement_version_id != request.requirement_version_id
            or outcome.base_run_version != request.base_run_version
            or outcome.target_run_version != request.target_run_version
            or outcome.policy_version != request.policy_version
        ):
            raise RecoveryInconsistent("graph outcome changed")

    @staticmethod
    def _raise_stored_failure(command: TransitionCommand) -> None:
        if command.error_code == AnalystSchemaInvalid.code:
            raise AnalystSchemaInvalid("stored analyst failure")
        raise PhaseOneDomainError(
            f"stored command failed: {command.error_code or 'unknown'}"
        )
