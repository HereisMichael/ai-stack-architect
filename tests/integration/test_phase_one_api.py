import asyncio
import sys
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import func, select

from ai_stack_api.dependencies import (
    build_phase_one_workflow,
    phase_one_workflow,
)
from ai_stack_api.main import create_app
from ai_stack_persistence import (
    Database,
    PostgresCheckpointStore,
    setup_postgres_checkpointer,
)
from ai_stack_persistence.models import (
    ClarificationAnswerRow,
    RequirementVersionRow,
    TransitionCommandRow,
)

from tests.integration.test_phase_one_restart import (
    checkpoint_url,
    create_run,
)


@pytest.fixture(scope="module")
def event_loop_policy():
    if sys.platform == "win32":
        return asyncio.WindowsSelectorEventLoopPolicy()
    return asyncio.DefaultEventLoopPolicy()


@pytest.mark.integration
async def test_phase_one_api_uses_real_workflow_and_persistence_exactly_once(
    database: Database,
    migrated_database_url: str,
) -> None:
    url = checkpoint_url(migrated_database_url)
    await setup_postgres_checkpointer(url)
    run = await create_run(database, tenant_id=f"tenant-{uuid4()}")
    requirement_command_id = uuid4()
    clarification_command_id = uuid4()
    headers = {"X-Tenant-ID": run.tenant_id}
    secret_email = f"owner-{uuid4().hex}@example.com"

    async with PostgresCheckpointStore(url) as checkpoints:
        workflow = build_phase_one_workflow(
            database,
            checkpoints,
            policy_version="phase1-v1",
        )
        app = create_app()
        app.dependency_overrides[phase_one_workflow] = lambda: workflow
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            submitted = await client.post(
                f"/api/runs/{run.run_id}/requirements",
                headers=headers,
                json={
                    "command_id": str(requirement_command_id),
                    "expected_run_version": 1,
                    "source_input": (
                        "业务场景：内部助手；峰值并发：30；"
                        "数据分类：internal；部署边界：private cloud；"
                        f"联系人：{secret_email}"
                    ),
                },
            )
            submitted_body = submitted.json()
            question_id = submitted_body["pending_questions"][0]["question_id"]
            loaded = await client.get(
                f"/api/runs/{run.run_id}/workspace",
                headers=headers,
            )
            clarification_payload = {
                "command_id": str(clarification_command_id),
                "expected_run_version": 2,
                "base_requirement_version": 1,
                "question_id": question_id,
                "answer": "延迟SLO：700",
            }
            resumed = await client.post(
                f"/api/runs/{run.run_id}/resume",
                headers=headers,
                json=clarification_payload,
            )
            replayed = await client.post(
                f"/api/runs/{run.run_id}/resume",
                headers=headers,
                json=clarification_payload,
            )
            reused = await client.post(
                f"/api/runs/{run.run_id}/resume",
                headers=headers,
                json={**clarification_payload, "answer": "延迟SLO：900"},
            )
            stale = await client.post(
                f"/api/runs/{run.run_id}/requirements",
                headers=headers,
                json={
                    "command_id": str(uuid4()),
                    "expected_run_version": 1,
                    "source_input": "业务场景：过期请求",
                },
            )
            hidden = await client.get(
                f"/api/runs/{run.run_id}/workspace",
                headers={"X-Tenant-ID": "another-tenant"},
            )
            hidden_write = await client.post(
                f"/api/runs/{run.run_id}/requirements",
                headers={"X-Tenant-ID": "another-tenant"},
                json={
                    "command_id": str(uuid4()),
                    "expected_run_version": 3,
                    "source_input": "业务场景：不应泄露的跨租户请求",
                },
            )

    async with database.session() as session:
        requirement_count = await session.scalar(
            select(func.count())
            .select_from(RequirementVersionRow)
            .where(RequirementVersionRow.project_id == run.project_id)
        )
        answer_count = await session.scalar(
            select(func.count())
            .select_from(ClarificationAnswerRow)
            .where(ClarificationAnswerRow.run_id == run.run_id)
        )
        command_count = await session.scalar(
            select(func.count())
            .select_from(TransitionCommandRow)
            .where(TransitionCommandRow.run_id == run.run_id)
        )
        stored_inputs = tuple(
            (
                await session.scalars(
                    select(RequirementVersionRow.redacted_source_input).where(
                        RequirementVersionRow.project_id == run.project_id
                    )
                )
            ).all()
        )

    assert submitted.status_code == 200
    assert submitted_body["run"]["status"] == "CLARIFY"
    assert submitted_body["run"]["version"] == 2
    assert submitted_body["requirement"]["version"] == 1
    assert loaded.json() == submitted_body
    assert resumed.status_code == 200
    assert resumed.json()["run"]["status"] == "RESEARCH"
    assert resumed.json()["run"]["version"] == 3
    assert resumed.json()["requirement"]["version"] == 2
    assert resumed.json()["clarification_identity_trust"] == "DEMO_UNVERIFIED"
    assert replayed.json() == resumed.json()
    assert reused.status_code == 409
    assert reused.json()["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert stale.status_code == 409
    assert stale.json()["code"] == "RUN_VERSION_CONFLICT"
    assert stale.json()["current_run_version"] == 3
    assert stale.json()["current_requirement_version"] == 2
    assert hidden.status_code == 404
    assert hidden_write.status_code == 404
    assert hidden_write.json() == hidden.json()
    assert secret_email not in submitted.text
    assert all(secret_email not in value for value in stored_inputs)
    assert requirement_count == 2
    assert answer_count == 1
    assert command_count == 2
