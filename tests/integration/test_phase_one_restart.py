import asyncio
import sys
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from ai_stack_agents import AnalystRequest, InputSanitizer, RequirementAnalyst
from ai_stack_domain import (
    AnalystSchemaInvalid,
    CheckpointMatchStatus,
    CriticalFieldPolicy,
    IdempotencyKeyReused,
    ProjectCreate,
    RequirementDetails,
    RunStatus,
    RunTransitionPolicy,
    new_project,
    new_run,
)
from ai_stack_orchestration import (
    PhaseOneWorkspaceProjector,
    PhaseOneWorkflow,
    RequirementGraph,
    SubmitRequirement,
)
from ai_stack_persistence import (
    Database,
    PostgresCheckpointStore,
    SqlAlchemyPhaseOneContextReader,
    SqlAlchemyPhaseOneUnitOfWork,
    SqlAlchemyProjectRepository,
    SqlAlchemyRunRepository,
    setup_postgres_checkpointer,
)
from ai_stack_persistence.models import (
    AgentRunRow,
    RequirementVersionRow,
    RunErrorRow,
    TransitionCommandRow,
)


@pytest.fixture(scope="module")
def event_loop_policy():
    if sys.platform == "win32":
        return asyncio.WindowsSelectorEventLoopPolicy()
    return asyncio.DefaultEventLoopPolicy()


class InjectedCrash(RuntimeError):
    pass


class CompleteProvider:
    def __init__(self) -> None:
        self.calls = 0

    async def extract(self, request: AnalystRequest) -> RequirementDetails:
        self.calls += 1
        return RequirementDetails(
            business_scenario="Internal assistant",
            peak_concurrency=30,
            latency_slo_ms=900,
            data_classification="internal",
            deployment_constraints=("private cloud",),
        )


class FailingProvider:
    def __init__(self) -> None:
        self.calls = 0

    async def extract(self, request: AnalystRequest) -> RequirementDetails:
        self.calls += 1
        raise AnalystSchemaInvalid("schema repair exhausted")


def checkpoint_url(database_url: str) -> str:
    return database_url.replace("postgresql+asyncpg://", "postgresql://")


def crash_at(expected_stage: str):
    def failpoint(stage: str) -> None:
        if stage == expected_stage:
            raise InjectedCrash(stage)

    return failpoint


def make_workflow(database, store, provider, *, failpoint=None):
    graph = RequirementGraph(
        analyst=RequirementAnalyst(
            provider=provider,
            sanitizer=InputSanitizer(),
            critical_field_policy=CriticalFieldPolicy(
                policy_version="phase1-v1"
            ),
        ),
        transition_policy=RunTransitionPolicy(),
        checkpointer=store.checkpointer,
    )
    return PhaseOneWorkflow(
        sanitizer=InputSanitizer(),
        unit_of_work=SqlAlchemyPhaseOneUnitOfWork(database),
        graph=graph,
        checkpoints=store,
        context_reader=SqlAlchemyPhaseOneContextReader(database),
        projector=PhaseOneWorkspaceProjector(),
        policy_version="phase1-v1",
        failpoint=failpoint,
    )


async def create_run(database: Database, tenant_id: str):
    project = new_project(ProjectCreate(tenant_id=tenant_id, name="Restart"))
    run = new_run(project.project_id, tenant_id=tenant_id)
    async with database.session() as session:
        await SqlAlchemyProjectRepository(session).add(project)
        await SqlAlchemyRunRepository(session).add(run)
        await session.commit()
    return run


@pytest.mark.integration
@pytest.mark.parametrize(
    "stage",
    ["after_pending", "after_checkpoint", "after_commit"],
)
async def test_restart_commits_each_command_exactly_once(
    database: Database,
    migrated_database_url: str,
    stage: str,
) -> None:
    url = checkpoint_url(migrated_database_url)
    await setup_postgres_checkpointer(url)
    run = await create_run(database, tenant_id=f"tenant-{uuid4()}")
    provider = CompleteProvider()
    command = SubmitRequirement(
        command_id=uuid4(),
        run_id=run.run_id,
        tenant_id=run.tenant_id,
        expected_run_version=1,
        source_input="Build an internal assistant.",
    )

    async with PostgresCheckpointStore(url) as first_store:
        first = make_workflow(
            database,
            first_store,
            provider,
            failpoint=crash_at(stage),
        )
        with pytest.raises(InjectedCrash, match=stage):
            await first.submit_requirement(command)

    async with PostgresCheckpointStore(url) as second_store:
        recovered = make_workflow(database, second_store, provider)
        workspace = await recovered.submit_requirement(command)
        match = await second_store.match_latest(
            run_id=run.run_id,
            command_id=command.command_id,
            target_run_version=2,
        )

    async with database.session() as session:
        stored_run = await session.scalar(
            select(AgentRunRow).where(AgentRunRow.run_id == run.run_id)
        )
        requirement_count = await session.scalar(
            select(func.count()).select_from(RequirementVersionRow).where(
                RequirementVersionRow.project_id == run.project_id
            )
        )
        journal = await session.scalar(
            select(TransitionCommandRow).where(
                TransitionCommandRow.command_id == command.command_id
            )
        )

    assert workspace.run.status is RunStatus.RESEARCH
    assert workspace.run.version == 2
    assert stored_run.version == 2
    assert requirement_count == 1
    assert journal.status == "COMMITTED"
    assert journal.target_run_version == 2
    assert match.status is CheckpointMatchStatus.MATCHED
    assert provider.calls == 1

    async with PostgresCheckpointStore(url) as replay_store:
        replayed = await make_workflow(
            database,
            replay_store,
            provider,
        ).submit_requirement(command)
    assert replayed == workspace
    assert provider.calls == 1


@pytest.mark.integration
async def test_pending_command_rejects_same_key_with_different_payload(
    database: Database,
    migrated_database_url: str,
) -> None:
    url = checkpoint_url(migrated_database_url)
    await setup_postgres_checkpointer(url)
    run = await create_run(database, tenant_id=f"tenant-{uuid4()}")
    provider = CompleteProvider()
    command = SubmitRequirement(
        command_id=uuid4(),
        run_id=run.run_id,
        tenant_id=run.tenant_id,
        expected_run_version=1,
        source_input="first payload",
    )
    async with PostgresCheckpointStore(url) as store:
        workflow = make_workflow(
            database,
            store,
            provider,
            failpoint=crash_at("after_pending"),
        )
        with pytest.raises(InjectedCrash):
            await workflow.submit_requirement(command)

    changed = command.model_copy(update={"source_input": "different payload"})
    async with PostgresCheckpointStore(url) as store:
        with pytest.raises(IdempotencyKeyReused):
            await make_workflow(
                database,
                store,
                provider,
            ).submit_requirement(changed)


@pytest.mark.integration
async def test_failed_command_replay_preserves_failure_without_rerunning_graph(
    database: Database,
    migrated_database_url: str,
) -> None:
    url = checkpoint_url(migrated_database_url)
    await setup_postgres_checkpointer(url)
    run = await create_run(database, tenant_id=f"tenant-{uuid4()}")
    failing = FailingProvider()
    command = SubmitRequirement(
        command_id=uuid4(),
        run_id=run.run_id,
        tenant_id=run.tenant_id,
        expected_run_version=1,
        source_input="invalid provider output",
    )
    async with PostgresCheckpointStore(url) as store:
        with pytest.raises(AnalystSchemaInvalid):
            await make_workflow(
                database,
                store,
                failing,
            ).submit_requirement(command)

    replacement = CompleteProvider()
    async with PostgresCheckpointStore(url) as store:
        with pytest.raises(AnalystSchemaInvalid, match="stored"):
            await make_workflow(
                database,
                store,
                replacement,
            ).submit_requirement(command)

    async with database.session() as session:
        journal = await session.scalar(
            select(TransitionCommandRow).where(
                TransitionCommandRow.command_id == command.command_id
            )
        )
        error_count = await session.scalar(
            select(func.count()).select_from(RunErrorRow).where(
                RunErrorRow.command_id == command.command_id
            )
        )

    assert journal.status == "FAILED"
    assert journal.error_code == "ANALYST_SCHEMA_INVALID"
    assert error_count == 1
    assert failing.calls == 1
    assert replacement.calls == 0
