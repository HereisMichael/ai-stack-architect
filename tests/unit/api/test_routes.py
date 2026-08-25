from collections.abc import Iterator
from dataclasses import dataclass, field
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from ai_stack_api.dependencies import health_probe, project_repository, run_repository
from ai_stack_api.main import create_app
from ai_stack_domain import AgentRun, Project


@dataclass
class FakeProjectRepository:
    projects: dict[UUID, Project] = field(default_factory=dict)

    async def add(self, project: Project) -> None:
        self.projects[project.project_id] = project

    async def get(self, project_id: UUID, *, tenant_id: str) -> Project | None:
        project = self.projects.get(project_id)
        if project is None or project.tenant_id != tenant_id:
            return None
        return project


@dataclass
class FakeRunRepository:
    runs: dict[UUID, AgentRun] = field(default_factory=dict)

    async def add(self, run: AgentRun) -> None:
        self.runs[run.run_id] = run

    async def get(self, run_id: UUID, *, tenant_id: str) -> AgentRun | None:
        run = self.runs.get(run_id)
        if run is None or run.tenant_id != tenant_id:
            return None
        return run


@dataclass
class FakeHealthProbe:
    checks: dict[str, str]

    async def check(self) -> dict[str, str]:
        return self.checks


@pytest.fixture
def repositories() -> tuple[FakeProjectRepository, FakeRunRepository]:
    return FakeProjectRepository(), FakeRunRepository()


@pytest.fixture
def client(
    repositories: tuple[FakeProjectRepository, FakeRunRepository],
) -> Iterator[TestClient]:
    projects, runs = repositories
    app = create_app()
    app.dependency_overrides[project_repository] = lambda: projects
    app.dependency_overrides[run_repository] = lambda: runs
    app.dependency_overrides[health_probe] = lambda: FakeHealthProbe(
        {"postgres": "ok", "redis": "ok"}
    )
    with TestClient(app) as test_client:
        yield test_client


def test_liveness(client: TestClient) -> None:
    response = client.get("/api/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_reports_dependencies(client: TestClient) -> None:
    response = client.get("/api/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"postgres": "ok", "redis": "ok"},
    }


def test_readiness_fails_closed_when_a_dependency_is_down() -> None:
    app = create_app()
    app.dependency_overrides[health_probe] = lambda: FakeHealthProbe(
        {"postgres": "ok", "redis": "error"}
    )
    with TestClient(app) as client:
        response = client.get("/api/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"postgres": "ok", "redis": "error"},
    }


def test_create_project_then_start_empty_run(client: TestClient) -> None:
    project_response = client.post(
        "/api/projects",
        headers={"X-Tenant-ID": "tenant-a"},
        json={"name": "Enterprise RAG"},
    )
    assert project_response.status_code == 201
    project = project_response.json()
    assert project["tenant_id"] == "tenant-a"
    assert project["name"] == "Enterprise RAG"
    assert project["version"] == 1

    project_status = client.get(
        f"/api/projects/{project['project_id']}",
        headers={"X-Tenant-ID": "tenant-a"},
    )
    assert project_status.status_code == 200
    assert project_status.json() == project

    run_response = client.post(
        f"/api/projects/{project['project_id']}/runs",
        headers={"X-Tenant-ID": "tenant-a"},
    )
    assert run_response.status_code == 201
    run = run_response.json()
    assert run["project_id"] == project["project_id"]
    assert run["tenant_id"] == "tenant-a"
    assert run["status"] == "INTAKE"
    assert run["version"] == 1

    run_status = client.get(
        f"/api/runs/{run['run_id']}",
        headers={"X-Tenant-ID": "tenant-a"},
    )
    assert run_status.status_code == 200
    assert run_status.json() == run


def test_tenant_scope_hides_projects_and_runs(client: TestClient) -> None:
    project = client.post(
        "/api/projects",
        headers={"X-Tenant-ID": "tenant-a"},
        json={"name": "Private Architecture"},
    ).json()
    run = client.post(
        f"/api/projects/{project['project_id']}/runs",
        headers={"X-Tenant-ID": "tenant-a"},
    ).json()

    hidden_project = client.get(
        f"/api/projects/{project['project_id']}",
        headers={"X-Tenant-ID": "tenant-b"},
    )
    hidden_run = client.get(
        f"/api/runs/{run['run_id']}",
        headers={"X-Tenant-ID": "tenant-b"},
    )

    assert hidden_project.status_code == 404
    assert hidden_run.status_code == 404


def test_blank_tenant_header_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/projects",
        headers={"X-Tenant-ID": "   "},
        json={"name": "Enterprise RAG"},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "X-Tenant-ID must not be blank"


def test_browser_origin_can_call_the_api(client: TestClient) -> None:
    response = client.options(
        "/api/projects",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-tenant-id",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
