from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from ai_stack_api.dependencies import phase_one_workflow
from ai_stack_api.main import create_app
from ai_stack_domain import (
    AgentRun,
    AnalystSchemaInvalid,
    CheckpointMissing,
    IdempotencyKeyReused,
    IllegalRunTransition,
    RecoveryInconsistent,
    RequirementVersionConflict,
    RunStatus,
    RunVersionConflict,
)
from ai_stack_orchestration import (
    PhaseOneWorkspace,
    SubmitClarification,
    SubmitRequirement,
)


NOW = datetime(2026, 8, 28, 15, 0, tzinfo=UTC)


def workspace(*, tenant_id: str = "tenant-a") -> PhaseOneWorkspace:
    return PhaseOneWorkspace(
        run=AgentRun(
            run_id=uuid4(),
            project_id=uuid4(),
            tenant_id=tenant_id,
            status=RunStatus.INTAKE,
            version=1,
            created_at=NOW,
            updated_at=NOW,
        ),
        requirement=None,
        pending_questions=(),
        recent_errors=(),
        clarification_identity_trust=None,
    )


class FakePhaseOneWorkflow:
    def __init__(
        self,
        projected: PhaseOneWorkspace,
        *,
        failure: Exception | None = None,
    ) -> None:
        self.projected = projected
        self.failure = failure
        self.calls: list[object] = []

    async def submit_requirement(self, command: SubmitRequirement):
        self.calls.append(command)
        if self.failure is not None:
            raise self.failure
        return self.projected

    async def submit_clarification(self, command: SubmitClarification):
        self.calls.append(command)
        if self.failure is not None:
            raise self.failure
        return self.projected

    async def get_workspace(self, run_id, *, tenant_id):
        self.calls.append((run_id, tenant_id))
        if self.failure is not None:
            raise self.failure
        if tenant_id != self.projected.run.tenant_id:
            return None
        return self.projected


def client_for(workflow: FakePhaseOneWorkflow) -> TestClient:
    app = create_app()
    app.dependency_overrides[phase_one_workflow] = lambda: workflow
    return TestClient(app)


def test_phase_one_routes_delegate_three_business_capabilities() -> None:
    projected = workspace()
    workflow = FakePhaseOneWorkflow(projected)
    command_id = uuid4()
    question_id = uuid4()

    with client_for(workflow) as client:
        submitted = client.post(
            f"/api/runs/{projected.run.run_id}/requirements",
            headers={"X-Tenant-ID": "tenant-a"},
            json={
                "command_id": str(command_id),
                "expected_run_version": 1,
                "source_input": "Build an internal assistant.",
            },
        )
        loaded = client.get(
            f"/api/runs/{projected.run.run_id}/workspace",
            headers={"X-Tenant-ID": "tenant-a"},
        )
        resumed = client.post(
            f"/api/runs/{projected.run.run_id}/resume",
            headers={"X-Tenant-ID": "tenant-a"},
            json={
                "command_id": str(uuid4()),
                "expected_run_version": 2,
                "base_requirement_version": 1,
                "question_id": str(question_id),
                "answer": "The latency target is 700 ms.",
            },
        )

    assert submitted.status_code == 200
    assert loaded.status_code == 200
    assert resumed.status_code == 200
    assert submitted.json() == loaded.json() == resumed.json()
    requirement_command = workflow.calls[0]
    assert isinstance(requirement_command, SubmitRequirement)
    assert requirement_command.command_id == command_id
    assert requirement_command.run_id == projected.run.run_id
    assert requirement_command.tenant_id == "tenant-a"
    clarification_command = workflow.calls[2]
    assert isinstance(clarification_command, SubmitClarification)
    assert clarification_command.question_id == question_id
    assert clarification_command.base_requirement_version == 1


@pytest.mark.parametrize(
    ("failure", "status_code"),
    [
        (
            RunVersionConflict(
                "sensitive raw input",
                current_run_version=3,
                current_requirement_version=2,
            ),
            409,
        ),
        (
            RequirementVersionConflict(
                "sensitive raw input",
                current_run_version=3,
                current_requirement_version=2,
            ),
            409,
        ),
        (IdempotencyKeyReused("sensitive raw input"), 409),
        (IllegalRunTransition("sensitive raw input"), 409),
        (CheckpointMissing("sensitive raw input"), 409),
        (RecoveryInconsistent("sensitive raw input"), 409),
        (AnalystSchemaInvalid("sensitive raw input"), 502),
    ],
)
def test_domain_errors_have_stable_safe_envelopes(
    failure,
    status_code: int,
    caplog,
) -> None:
    projected = workspace()
    workflow = FakePhaseOneWorkflow(projected, failure=failure)

    with client_for(workflow) as client:
        response = client.post(
            f"/api/runs/{projected.run.run_id}/requirements",
            headers={"X-Tenant-ID": "tenant-a"},
            json={
                "command_id": str(uuid4()),
                "expected_run_version": 1,
                "source_input": "sensitive raw input",
            },
        )

    assert response.status_code == status_code
    assert response.json()["code"] == failure.code
    assert response.json()["message"]
    assert "sensitive raw input" not in response.text
    assert "sensitive raw input" not in caplog.text
    if isinstance(failure, (RunVersionConflict, RequirementVersionConflict)):
        assert response.json()["current_run_version"] == 3
        assert response.json()["current_requirement_version"] == 2


def test_cross_tenant_and_invalid_body_do_not_disclose_request_data(
    caplog,
) -> None:
    projected = workspace()
    workflow = FakePhaseOneWorkflow(projected)
    secret = "sk-proj-abcdefghijklmnopqrstuvwxyz"

    with client_for(workflow) as client:
        hidden = client.get(
            f"/api/runs/{projected.run.run_id}/workspace",
            headers={"X-Tenant-ID": "tenant-b"},
        )
        invalid = client.post(
            f"/api/runs/{projected.run.run_id}/requirements",
            headers={"X-Tenant-ID": "tenant-a"},
            json={
                "command_id": str(uuid4()),
                "expected_run_version": 0,
                "source_input": secret,
            },
        )

    assert hidden.status_code == 404
    assert hidden.json() == {"code": "NOT_FOUND", "message": "Run not found."}
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "REQUEST_VALIDATION_ERROR"
    assert secret not in invalid.text
    assert secret not in caplog.text


def test_phase_zero_validation_contract_is_unchanged() -> None:
    workflow = FakePhaseOneWorkflow(workspace())

    with client_for(workflow) as client:
        response = client.post(
            "/api/projects",
            headers={"X-Tenant-ID": "tenant-a"},
            json={"name": ""},
        )

    assert response.status_code == 422
    assert "detail" in response.json()
    assert "code" not in response.json()
