from typing import Any
from uuid import UUID

import pytest

from scripts import smoke


PROJECT_ID = "11111111-1111-4111-8111-111111111111"
RUN_ID = "22222222-2222-4222-8222-222222222222"
REQUIREMENT_V1_ID = "33333333-3333-4333-8333-333333333333"
REQUIREMENT_V2_ID = "44444444-4444-4444-8444-444444444444"
QUESTION_ID = "55555555-5555-4555-8555-555555555555"
ANSWER_ID = "66666666-6666-4666-8666-666666666666"


def phase_one_responses() -> tuple[dict[str, Any], ...]:
    project = {
        "project_id": PROJECT_ID,
        "tenant_id": smoke.TENANT_ID,
        "version": 1,
    }
    run_v1 = {
        "run_id": RUN_ID,
        "project_id": PROJECT_ID,
        "tenant_id": smoke.TENANT_ID,
        "status": "INTAKE",
        "version": 1,
    }
    question = {
        "question_id": QUESTION_ID,
        "missing_field_keys": ["latency_slo_ms"],
    }
    clarify = {
        "run": {
            **run_v1,
            "status": "CLARIFY",
            "version": 2,
            "requirement_version_id": REQUIREMENT_V1_ID,
        },
        "requirement": {
            "requirement_version_id": REQUIREMENT_V1_ID,
            "version": 1,
            "source_kind": "ORIGINAL_INPUT",
            "source_answer_id": None,
        },
        "pending_questions": [question],
        "recent_errors": [],
        "clarification_identity_trust": None,
    }
    research = {
        "run": {
            **run_v1,
            "status": "RESEARCH",
            "version": 3,
            "requirement_version_id": REQUIREMENT_V2_ID,
        },
        "requirement": {
            "requirement_version_id": REQUIREMENT_V2_ID,
            "parent_version_id": REQUIREMENT_V1_ID,
            "version": 2,
            "source_kind": "CLARIFICATION",
            "source_answer_id": ANSWER_ID,
        },
        "pending_questions": [],
        "recent_errors": [],
        "clarification_identity_trust": "DEMO_UNVERIFIED",
    }
    return project, run_v1, clarify, research


def test_workbench_marker_distinguishes_the_real_page_from_a_generic_200() -> None:
    assert smoke.is_workbench_page("<title>AI Stack Architect · 架构工作台</title>")
    assert not smoke.is_workbench_page("<html><body>OK</body></html>")


def test_smoke_validates_phase_one_clarification_and_stops_at_research(
    monkeypatch: Any,
    capsys: Any,
) -> None:
    project, run_v1, clarify, research = phase_one_responses()
    calls: list[tuple[str, str, dict[str, Any] | None]] = []
    workspace_reads = iter((clarify, research))

    def fake_request(
        path: str,
        *,
        method: str = "GET",
        body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        calls.append((path, method, body))
        if path == "/api/projects":
            return project
        if path == f"/api/projects/{PROJECT_ID}/runs":
            return run_v1
        if path == f"/api/runs/{RUN_ID}/requirements":
            assert body is not None
            UUID(body["command_id"])
            assert body["expected_run_version"] == 1
            assert body["source_input"] == smoke.MISSING_REQUIREMENT
            return clarify
        if path == f"/api/runs/{RUN_ID}/resume":
            assert body is not None
            UUID(body["command_id"])
            assert body["expected_run_version"] == 2
            assert body["base_requirement_version"] == 1
            assert body["question_id"] == QUESTION_ID
            assert body["answer"] == smoke.CLARIFICATION_ANSWER
            return research
        if path == f"/api/runs/{RUN_ID}/workspace":
            return next(workspace_reads)
        raise AssertionError(f"Phase 2 or unknown API call: {path}")

    monkeypatch.setattr(smoke, "wait_until_ready", lambda: None)
    monkeypatch.setattr(smoke, "wait_until_web", lambda: None)
    monkeypatch.setattr(smoke, "request_json", fake_request)

    smoke.main()

    assert [call[0] for call in calls] == [
        "/api/projects",
        f"/api/projects/{PROJECT_ID}/runs",
        f"/api/runs/{RUN_ID}/requirements",
        f"/api/runs/{RUN_ID}/workspace",
        f"/api/runs/{RUN_ID}/resume",
        f"/api/runs/{RUN_ID}/workspace",
    ]
    command_ids = [
        call[2]["command_id"]
        for call in calls
        if call[2] is not None and "command_id" in call[2]
    ]
    assert len(set(command_ids)) == 2
    assert capsys.readouterr().out.strip() == (
        "阶段 1 Smoke 通过：web=ok INTAKE→CLARIFY→RESEARCH "
        "Run v3 Requirement v2 identity=DEMO_UNVERIFIED phase2_calls=0"
    )


def test_smoke_rejects_an_unexpected_final_run_version(monkeypatch: Any) -> None:
    project, run_v1, clarify, research = phase_one_responses()
    research["run"]["version"] = 4
    responses = iter((project, run_v1, clarify, clarify, research, research))

    monkeypatch.setattr(smoke, "wait_until_ready", lambda: None)
    monkeypatch.setattr(smoke, "wait_until_web", lambda: None)
    monkeypatch.setattr(smoke, "request_json", lambda *args, **kwargs: next(responses))

    with pytest.raises(AssertionError, match="Run version must be 3"):
        smoke.main()
