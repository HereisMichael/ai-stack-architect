from typing import Any

import pytest

from scripts import smoke


def test_workbench_marker_distinguishes_the_real_page_from_a_generic_200() -> None:
    assert smoke.is_workbench_page("<title>AI Stack Architect · 架构工作台</title>")
    assert not smoke.is_workbench_page("<html><body>OK</body></html>")


def test_smoke_validates_web_and_full_api_slice(
    monkeypatch: Any,
    capsys: Any,
) -> None:
    calls: list[str] = []
    project = {
        "project_id": "11111111-1111-4111-8111-111111111111",
        "tenant_id": smoke.TENANT_ID,
        "version": 1,
    }
    run = {
        "run_id": "22222222-2222-4222-8222-222222222222",
        "project_id": project["project_id"],
        "tenant_id": smoke.TENANT_ID,
        "status": "INTAKE",
        "version": 1,
    }

    def fake_request(path: str, **_: Any) -> dict[str, Any]:
        calls.append(path)
        responses = {
            "/api/projects": project,
            f"/api/projects/{project['project_id']}/runs": run,
            f"/api/runs/{run['run_id']}": run,
        }
        return responses[path]

    monkeypatch.setattr(smoke, "wait_until_ready", lambda: calls.append("api=ok"))
    monkeypatch.setattr(smoke, "wait_until_web", lambda: calls.append("web=ok"))
    monkeypatch.setattr(smoke, "request_json", fake_request)

    smoke.main()

    assert calls == [
        "api=ok",
        "web=ok",
        "/api/projects",
        f"/api/projects/{project['project_id']}/runs",
        f"/api/runs/{run['run_id']}",
    ]
    assert capsys.readouterr().out.strip() == (
        "阶段 0 Smoke 通过：web=ok project=created run=INTAKE"
    )


def test_smoke_rejects_a_run_version_other_than_one(monkeypatch: Any) -> None:
    project = {
        "project_id": "11111111-1111-4111-8111-111111111111",
        "tenant_id": smoke.TENANT_ID,
        "version": 1,
    }
    unexpected_run = {
        "run_id": "22222222-2222-4222-8222-222222222222",
        "project_id": project["project_id"],
        "tenant_id": smoke.TENANT_ID,
        "status": "INTAKE",
        "version": 2,
    }

    def fake_request(path: str, **_: Any) -> dict[str, Any]:
        responses = {
            "/api/projects": project,
            f"/api/projects/{project['project_id']}/runs": unexpected_run,
            f"/api/runs/{unexpected_run['run_id']}": unexpected_run,
        }
        return responses[path]

    monkeypatch.setattr(smoke, "wait_until_ready", lambda: None)
    monkeypatch.setattr(smoke, "wait_until_web", lambda: None)
    monkeypatch.setattr(smoke, "request_json", fake_request)

    with pytest.raises(AssertionError, match="Run version must be 1"):
        smoke.main()
