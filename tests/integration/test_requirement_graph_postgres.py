import asyncio
import sys
from uuid import uuid4

import pytest

from ai_stack_agents import (
    AnalystRequest,
    InputSanitizer,
    RequirementAnalyst,
)
from ai_stack_domain import (
    CheckpointMatchStatus,
    CriticalFieldPolicy,
    RequirementDetails,
    RunStatus,
    RunTransitionPolicy,
)
from ai_stack_orchestration import RequirementGraph, RequirementGraphRequest
from ai_stack_persistence import (
    PostgresCheckpointStore,
    setup_postgres_checkpointer,
)


@pytest.fixture(scope="module")
def event_loop_policy():
    if sys.platform == "win32":
        return asyncio.WindowsSelectorEventLoopPolicy()
    return asyncio.DefaultEventLoopPolicy()


class CompleteProvider:
    async def extract(self, request: AnalystRequest) -> RequirementDetails:
        return RequirementDetails(
            business_scenario="Enterprise assistant",
            peak_concurrency=30,
            latency_slo_ms=900,
            data_classification="internal",
            deployment_constraints=("private cloud",),
        )


@pytest.mark.integration
async def test_requirement_graph_uses_postgres_checkpoint_contract(
    migrated_database_url: str,
) -> None:
    database_url = migrated_database_url.replace(
        "postgresql+asyncpg://",
        "postgresql://",
    )
    await setup_postgres_checkpointer(database_url)
    run_id = uuid4()
    command_id = uuid4()
    request = RequirementGraphRequest(
        command_id=command_id,
        requirement_version_id=uuid4(),
        base_run_version=4,
        target_run_version=5,
        policy_version="phase1-v1",
        current_status=RunStatus.INTAKE,
        redacted_source_input="Build an internal assistant.",
    )

    async with PostgresCheckpointStore(database_url) as store:
        graph = RequirementGraph(
            analyst=RequirementAnalyst(
                provider=CompleteProvider(),
                sanitizer=InputSanitizer(),
                critical_field_policy=CriticalFieldPolicy(
                    policy_version="phase1-v1"
                ),
            ),
            transition_policy=RunTransitionPolicy(),
            checkpointer=store.checkpointer,
        )
        outcome = await graph.run(request, thread_id=run_id)
        match = await store.match_latest(
            run_id=run_id,
            command_id=command_id,
            target_run_version=5,
        )

    assert outcome.target_status is RunStatus.RESEARCH
    assert match.status is CheckpointMatchStatus.MATCHED
    assert match.outcome is not None
    assert match.outcome.target_requirement_version_id == (
        request.requirement_version_id
    )
