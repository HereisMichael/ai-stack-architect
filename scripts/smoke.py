"""验证阶段 0 在已启动 Compose 环境中的完整用户流程。"""

from __future__ import annotations

import json
import os
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


API_BASE_URL = os.getenv("SMOKE_API_BASE_URL", "http://localhost:8000").rstrip("/")
WEB_BASE_URL = os.getenv("SMOKE_WEB_BASE_URL", "http://localhost:3000").rstrip("/")
TENANT_ID = "smoke-tenant"
WEB_MARKER = "AI Stack Architect"


def is_workbench_page(html: str) -> bool:
    """区分真正的 Workbench 页面和只返回 200 的占位服务。"""
    return WEB_MARKER in html


def request_json(path: str, *, method: str = "GET", body: dict[str, Any] | None = None) -> Any:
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
        body={"name": "阶段 0 Smoke"},
    )
    run = request_json(
        f"/api/projects/{project['project_id']}/runs",
        method="POST",
    )
    stored_run = request_json(f"/api/runs/{run['run_id']}")

    assert project["tenant_id"] == TENANT_ID
    assert project["version"] == 1
    assert run["status"] == "INTAKE"
    assert run["version"] == 1, "Run version must be 1"
    assert stored_run["version"] == 1, "Run version must be 1"
    assert stored_run == run
    print("阶段 0 Smoke 通过：web=ok project=created run=INTAKE")


if __name__ == "__main__":
    main()
