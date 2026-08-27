import asyncio
import sys
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from ai_stack_agents import AnalystRequest
from ai_stack_domain import RequirementDetails, RunStatus
from ai_stack_orchestration import SubmitClarification, SubmitRequirement
from ai_stack_persistence import (
    Database,
    PostgresCheckpointStore,
    setup_postgres_checkpointer,
)
from ai_stack_persistence.models import (
    ClarificationAnswerRow,
    RequirementVersionRow,
)

from tests.integration.test_phase_one_restart import (
    checkpoint_url,
    create_run,
    make_workflow,
)


@pytest.fixture(scope="module")
def event_loop_policy():
    if sys.platform == "win32":
        return asyncio.WindowsSelectorEventLoopPolicy()
    return asyncio.DefaultEventLoopPolicy()


class ClarificationProvider:
    def __init__(self) -> None:
        self.requests: list[AnalystRequest] = []

    async def extract(self, request: AnalystRequest) -> RequirementDetails:
        self.requests.append(request)
        if request.previous_details is None:
            return RequirementDetails(
                business_scenario="Internal assistant",
                peak_concurrency=30,
                data_classification="internal",
                deployment_constraints=("private cloud",),
            )
        return request.previous_details.model_copy(
            update={"latency_slo_ms": 700}
        )


@pytest.mark.integration
async def test_clarification_creates_one_linked_version_and_replays_exactly_once(
    database: Database,
    migrated_database_url: str,
) -> None:
    url = checkpoint_url(migrated_database_url)
    await setup_postgres_checkpointer(url)
    run = await create_run(database, tenant_id=f"tenant-{uuid4()}")
    provider = ClarificationProvider()
    initial_command = SubmitRequirement(
        command_id=uuid4(),
        run_id=run.run_id,
        tenant_id=run.tenant_id,
        expected_run_version=1,
        source_input="Build an internal assistant.",
    )

    async with PostgresCheckpointStore(url) as store:
        workflow = make_workflow(database, store, provider)
        clarification_workspace = await workflow.submit_requirement(
            initial_command
        )
        question = clarification_workspace.pending_questions[0]
        clarification_command = SubmitClarification(
            command_id=uuid4(),
            run_id=run.run_id,
            tenant_id=run.tenant_id,
            expected_run_version=2,
            base_requirement_version=1,
            question_id=question.question_id,
            answer="The end-to-end latency target is 700 ms.",
        )

        completed = await workflow.submit_clarification(clarification_command)
        replayed = await workflow.submit_clarification(clarification_command)

    async with database.session() as session:
        requirements = tuple(
            (
                await session.scalars(
                    select(RequirementVersionRow)
                    .where(RequirementVersionRow.project_id == run.project_id)
                    .order_by(RequirementVersionRow.version)
                )
            ).all()
        )
        answer = await session.scalar(
            select(ClarificationAnswerRow).where(
                ClarificationAnswerRow.command_id
                == clarification_command.command_id
            )
        )
        answer_count = await session.scalar(
            select(func.count())
            .select_from(ClarificationAnswerRow)
            .where(ClarificationAnswerRow.run_id == run.run_id)
        )

    assert clarification_workspace.run.status is RunStatus.CLARIFY
    assert clarification_workspace.run.version == 2
    assert question.missing_field_keys == ("latency_slo_ms",)
    assert completed.run.status is RunStatus.RESEARCH
    assert completed.run.version == 3
    assert completed.requirement.version == 2
    assert completed.requirement.latency_slo_ms == 700
    assert completed.pending_questions == ()
    assert replayed == completed
    assert len(requirements) == 2
    assert requirements[1].parent_version_id == requirements[0].requirement_version_id
    assert requirements[1].source_answer_id == answer.answer_id
    assert answer.question_id == question.question_id
    assert answer.identity_trust == "DEMO_UNVERIFIED"
    assert answer_count == 1
    assert len(provider.requests) == 2
    assert provider.requests[1].previous_details.latency_slo_ms is None
