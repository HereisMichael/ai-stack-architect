from datetime import UTC, datetime
from uuid import uuid4

import pytest

from ai_stack_agents import InputSanitizer
from ai_stack_domain import (
    AgentRun,
    AnalystSchemaInvalid,
    CheckpointMatch,
    CheckpointMatchStatus,
    CheckpointOutcome,
    CommandKind,
    CommandStatus,
    PhaseOneContext,
    RequirementDetails,
    RunStatus,
    RunTransitionEvent,
    TransitionCommand,
)
from ai_stack_orchestration import (
    PhaseOneWorkspaceProjector,
    PhaseOneWorkflow,
    RequirementGraphRequest,
    SubmitRequirement,
    TransitionOutcome,
)


NOW = datetime(2026, 8, 28, 12, 0, tzinfo=UTC)


class RecordingSanitizer(InputSanitizer):
    def __init__(self, events):
        self.events = events

    def sanitize(self, source_input):
        self.events.append("sanitize")
        return super().sanitize(source_input)


class FakeContextReader:
    def __init__(self, context):
        self.context = context

    async def load(self, run_id, *, tenant_id):
        if self.context.run.run_id != run_id or self.context.run.tenant_id != tenant_id:
            return None
        return self.context


class FakeUnitOfWork:
    def __init__(self, events):
        self.events = events
        self.command = None
        self.transition = None

    async def begin_command(self, command):
        self.events.append("begin")
        if self.command is None:
            self.command = command
        return self.command

    async def mark_checkpointed(self, *, tenant_id, run_id, outcome):
        self.events.append("mark")
        self.command = self.command.model_copy(
            update={
                "status": CommandStatus.CHECKPOINTED,
                "checkpoint_id": outcome.checkpoint_id,
                "target_run_version": outcome.target_run_version,
            }
        )
        return self.command

    async def commit_transition(self, *, tenant_id, run_id, transition):
        self.events.append("commit")
        self.transition = transition
        self.command = self.command.model_copy(
            update={"status": CommandStatus.COMMITTED}
        )
        return self.command

    async def fail_command(self, **kwargs):
        self.events.append("fail")
        self.command = self.command.model_copy(
            update={
                "status": CommandStatus.FAILED,
                "error_code": kwargs["code"],
            }
        )
        return self.command


class FakeGraph:
    def __init__(self, events):
        self.events = events
        self.request = None
        self.outcome = None

    async def load_outcome(self, *, thread_id):
        return self.outcome

    async def run(self, request: RequirementGraphRequest, *, thread_id):
        self.events.append("graph")
        self.request = request
        self.outcome = TransitionOutcome(
            command_id=request.command_id,
            requirement_version_id=request.requirement_version_id,
            base_run_version=request.base_run_version,
            target_run_version=request.target_run_version,
            policy_version=request.policy_version,
            event=RunTransitionEvent.REQUIREMENT_COMPLETE,
            target_status=RunStatus.RESEARCH,
            details=RequirementDetails(
                business_scenario="Internal assistant",
                peak_concurrency=20,
                latency_slo_ms=800,
                data_classification="internal",
                deployment_constraints=("private cloud",),
            ),
            missing_critical_fields=(),
            clarifying_questions=(),
            redacted_source_input=request.redacted_source_input,
        )
        return self.outcome


class FakeCheckpoints:
    def __init__(self, events, graph):
        self.events = events
        self.graph = graph

    async def match_latest(self, *, run_id, command_id, target_run_version):
        self.events.append("checkpoint")
        outcome = self.graph.outcome
        return CheckpointMatch(
            status=CheckpointMatchStatus.MATCHED,
            outcome=CheckpointOutcome(
                command_id=command_id,
                checkpoint_id="checkpoint-1",
                base_run_version=outcome.base_run_version,
                target_run_version=target_run_version,
                target_requirement_version_id=outcome.requirement_version_id,
                policy_version=outcome.policy_version,
            ),
        )


class RecordingProjector(PhaseOneWorkspaceProjector):
    def __init__(self, events):
        self.events = events

    def project(self, context):
        self.events.append("project")
        return super().project(context)


def make_context() -> PhaseOneContext:
    run = AgentRun(
        run_id=uuid4(),
        project_id=uuid4(),
        tenant_id="tenant-a",
        status=RunStatus.INTAKE,
        version=1,
        created_at=NOW,
        updated_at=NOW,
    )
    return PhaseOneContext(
        run=run,
        requirement=None,
        next_requirement_version=1,
    )


def make_workflow(events, context, uow=None, graph=None):
    graph = graph or FakeGraph(events)
    uow = uow or FakeUnitOfWork(events)
    return (
        PhaseOneWorkflow(
            sanitizer=RecordingSanitizer(events),
            unit_of_work=uow,
            graph=graph,
            checkpoints=FakeCheckpoints(events, graph),
            context_reader=FakeContextReader(context),
            projector=RecordingProjector(events),
            policy_version="phase1-v1",
            clock=lambda: NOW,
        ),
        uow,
        graph,
    )


async def test_submit_requirement_hides_ordering_and_raw_input() -> None:
    events = []
    context = make_context()
    workflow, uow, graph = make_workflow(events, context)
    raw_secret = "Contact alice@example.com about the internal assistant"

    workspace = await workflow.submit_requirement(
        SubmitRequirement(
            command_id=uuid4(),
            run_id=context.run.run_id,
            tenant_id=context.run.tenant_id,
            expected_run_version=1,
            source_input=raw_secret,
        )
    )

    assert events == [
        "sanitize",
        "begin",
        "graph",
        "checkpoint",
        "mark",
        "commit",
        "project",
    ]
    assert workspace.run.status is RunStatus.RESEARCH
    assert raw_secret not in repr(graph.request)
    assert raw_secret not in repr(uow.command)
    assert uow.command.command_kind is CommandKind.SUBMIT_REQUIREMENT
    assert uow.transition.updated_run.version == 2


async def test_committed_replay_projects_current_context_without_side_effects() -> None:
    events = []
    context = make_context()
    uow = FakeUnitOfWork(events)
    stored = TransitionCommand(
        tenant_id=context.run.tenant_id,
        project_id=context.run.project_id,
        run_id=context.run.run_id,
        command_id=uuid4(),
        command_kind=CommandKind.SUBMIT_REQUIREMENT,
        status=CommandStatus.COMMITTED,
        payload_fingerprint="a" * 64,
        expected_run_version=1,
        target_run_version=2,
        created_at=NOW,
        updated_at=NOW,
    )
    uow.command = stored
    workflow, _, _ = make_workflow(events, context, uow=uow)

    await workflow.submit_requirement(
        SubmitRequirement(
            command_id=stored.command_id,
            run_id=stored.run_id,
            tenant_id=stored.tenant_id,
            expected_run_version=1,
            source_input="same payload",
        )
    )

    assert events == ["sanitize", "begin", "project"]


async def test_failed_replay_raises_stored_domain_error() -> None:
    events = []
    context = make_context()
    uow = FakeUnitOfWork(events)
    uow.command = TransitionCommand(
        tenant_id=context.run.tenant_id,
        project_id=context.run.project_id,
        run_id=context.run.run_id,
        command_id=uuid4(),
        command_kind=CommandKind.SUBMIT_REQUIREMENT,
        status=CommandStatus.FAILED,
        payload_fingerprint="a" * 64,
        expected_run_version=1,
        error_code="ANALYST_SCHEMA_INVALID",
        created_at=NOW,
        updated_at=NOW,
    )
    workflow, _, _ = make_workflow(events, context, uow=uow)

    with pytest.raises(AnalystSchemaInvalid):
        await workflow.submit_requirement(
            SubmitRequirement(
                command_id=uow.command.command_id,
                run_id=context.run.run_id,
                tenant_id=context.run.tenant_id,
                expected_run_version=1,
                source_input="same payload",
            )
        )

    assert events == ["sanitize", "begin"]
