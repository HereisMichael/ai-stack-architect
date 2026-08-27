import asyncio
import sys
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from ai_stack_agents import InputSanitizer, RequirementAnalyst
from ai_stack_domain import (
    CriticalFieldPolicy,
    RecoveryInconsistent,
    RunStatus,
    RunTransitionPolicy,
)
from ai_stack_orchestration import (
    RequirementGraph,
    RequirementGraphRequest,
    SubmitRequirement,
)
from ai_stack_persistence import (
    PostgresCheckpointStore,
    setup_postgres_checkpointer,
)
from ai_stack_persistence.models import (
    AgentRunRow,
    RequirementVersionRow,
    RunErrorRow,
)

from tests.integration.test_phase_one_restart import (
    CompleteProvider,
    checkpoint_url,
    create_run,
    make_workflow,
)


@pytest.fixture(scope="module")
def event_loop_policy():
    if sys.platform == "win32":
        return asyncio.WindowsSelectorEventLoopPolicy()
    return asyncio.DefaultEventLoopPolicy()


@pytest.mark.integration
async def test_unjournaled_version_mismatch_records_one_error_without_rewrite(
    database,
    migrated_database_url: str,
) -> None:
    url = checkpoint_url(migrated_database_url)
    await setup_postgres_checkpointer(url)
    run = await create_run(database, tenant_id=f"tenant-{uuid4()}")
    command_id = uuid4()
    provider = CompleteProvider()

    async with PostgresCheckpointStore(url) as store:
        inconsistent_graph = RequirementGraph(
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
        await inconsistent_graph.run(
            RequirementGraphRequest(
                command_id=command_id,
                requirement_version_id=uuid4(),
                base_run_version=2,
                target_run_version=3,
                policy_version="phase1-v1",
                current_status=RunStatus.INTAKE,
                redacted_source_input="mismatched checkpoint",
            ),
            thread_id=run.run_id,
        )

    command = SubmitRequirement(
        command_id=command_id,
        run_id=run.run_id,
        tenant_id=run.tenant_id,
        expected_run_version=1,
        source_input="mismatched checkpoint",
    )
    for _ in range(2):
        async with PostgresCheckpointStore(url) as store:
            with pytest.raises(RecoveryInconsistent):
                await make_workflow(
                    database,
                    store,
                    provider,
                ).submit_requirement(command)

    async with database.session() as session:
        stored_run = await session.scalar(
            select(AgentRunRow).where(AgentRunRow.run_id == run.run_id)
        )
        requirement_count = await session.scalar(
            select(func.count()).select_from(RequirementVersionRow).where(
                RequirementVersionRow.project_id == run.project_id
            )
        )
        error_count = await session.scalar(
            select(func.count()).select_from(RunErrorRow).where(
                RunErrorRow.run_id == run.run_id,
                RunErrorRow.code == "RECOVERY_INCONSISTENT",
            )
        )

    assert stored_run.version == 1
    assert stored_run.requirement_version_id is None
    assert requirement_count == 0
    assert error_count == 1
