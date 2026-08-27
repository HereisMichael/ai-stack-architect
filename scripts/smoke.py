"""验证阶段 1 在已启动隔离环境中的完整用户流程。"""

from __future__ import annotations

import json
import os
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import UUID, uuid4


API_BASE_URL = os.getenv("SMOKE_API_BASE_URL", "http://localhost:8000").rstrip("/")
WEB_BASE_URL = os.getenv("SMOKE_WEB_BASE_URL", "http://localhost:3000").rstrip("/")
TENANT_ID = "smoke-tenant"
WEB_MARKER = "AI Stack Architect"
MISSING_REQUIREMENT = (
    "业务场景：内部助手；峰值并发：30；"
    "数据分类：internal；部署边界：private cloud"
)
CLARIFICATION_ANSWER = "延迟SLO：700"


def is_workbench_page(html: str) -> bool:
    """区分真正的 Workbench 页面和只返回 200 的占位服务。"""
    return WEB_MARKER in html


def request_json(
    path: str,
    *,
    method: str = "GET",
    body: dict[str, Any] | None = None,
) -> Any:
    payload = None if body is None else json.dumps(body).encode("utf-8")
    headers = {"X-Tenant-ID": TENANT_ID}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    request = Request(
        f"{API_BASE_URL}{path}",
        data=payload,
        headers=headers,
        method=method,
    )
    with urlopen(request, timeout=5) as response:
        return json.load(response)


def wait_until_ready(timeout_seconds: int = 90) -> None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            health = request_json("/api/health/ready")
            if health.get("status") == "ready":
                return
        except (HTTPError, URLError, TimeoutError):
            pass
        time.sleep(1)
    raise TimeoutError(f"API 在 {timeout_seconds} 秒内未就绪")


def wait_until_web(timeout_seconds: int = 90) -> None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            with urlopen(WEB_BASE_URL, timeout=5) as response:
                html = response.read().decode("utf-8", errors="replace")
                if response.status == 200 and is_workbench_page(html):
                    return
        except (HTTPError, URLError, TimeoutError):
            pass
        time.sleep(1)
    raise TimeoutError(f"Workbench 在 {timeout_seconds} 秒内未就绪")


def main() -> None:
    wait_until_ready()
    wait_until_web()
    project = request_json(
        "/api/projects",
        method="POST",
        body={"name": "阶段 1 Smoke"},
    )
    run = request_json(
        f"/api/projects/{project['project_id']}/runs",
        method="POST",
    )
    submitted = request_json(
        f"/api/runs/{run['run_id']}/requirements",
        method="POST",
        body={
            "command_id": str(uuid4()),
            "expected_run_version": 1,
            "source_input": MISSING_REQUIREMENT,
        },
    )
    loaded_clarify = request_json(f"/api/runs/{run['run_id']}/workspace")
    questions = submitted["pending_questions"]

    assert project["tenant_id"] == TENANT_ID
    assert project["version"] == 1
    assert run["status"] == "INTAKE"
    assert run["version"] == 1, "Run version must be 1"
    assert submitted == loaded_clarify
    assert submitted["run"]["status"] == "CLARIFY"
    assert submitted["run"]["version"] == 2, "Run version must be 2"
    assert submitted["requirement"]["version"] == 1
    assert len(questions) == 1
    assert questions[0]["missing_field_keys"] == ["latency_slo_ms"]
    question_id = str(UUID(questions[0]["question_id"]))

    resumed = request_json(
        f"/api/runs/{run['run_id']}/resume",
        method="POST",
        body={
            "command_id": str(uuid4()),
            "expected_run_version": 2,
            "base_requirement_version": 1,
            "question_id": question_id,
            "answer": CLARIFICATION_ANSWER,
        },
    )
    loaded_research = request_json(f"/api/runs/{run['run_id']}/workspace")
    requirement = resumed["requirement"]

    assert resumed == loaded_research
    assert resumed["run"]["status"] == "RESEARCH"
    assert resumed["run"]["version"] == 3, "Run version must be 3"
    assert requirement["version"] == 2, "Requirement version must be 2"
    assert resumed["run"]["requirement_version_id"] == (
        requirement["requirement_version_id"]
    )
    assert requirement["parent_version_id"] == (
        submitted["requirement"]["requirement_version_id"]
    )
    assert requirement["source_kind"] == "CLARIFICATION"
    UUID(requirement["source_answer_id"])
    assert resumed["clarification_identity_trust"] == "DEMO_UNVERIFIED"
    assert resumed["pending_questions"] == []
    print(
        "阶段 1 Smoke 通过：web=ok INTAKE→CLARIFY→RESEARCH "
        "Run v3 Requirement v2 identity=DEMO_UNVERIFIED phase2_calls=0"
    )


if __name__ == "__main__":
    main()
