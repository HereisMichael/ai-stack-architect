from pathlib import Path

import pytest
import yaml


@pytest.mark.smoke
def test_compose_defines_required_services_and_health_dependencies() -> None:
    compose = yaml.safe_load(Path("compose.yaml").read_text(encoding="utf-8"))
    services = compose["services"]

    assert set(services) == {"postgres", "redis", "api", "web"}
    assert services["api"]["depends_on"]["postgres"]["condition"] == (
        "service_healthy"
    )
    assert services["api"]["depends_on"]["redis"]["condition"] == (
        "service_healthy"
    )
    assert services["web"]["depends_on"]["api"]["condition"] == "service_healthy"
    assert "healthcheck" in services["postgres"]
    assert "healthcheck" in services["redis"]
    assert "healthcheck" in services["api"]
    assert "postgresql+asyncpg://" in services["api"]["environment"]["DATABASE_URL"]
    assert services["api"]["environment"]["CHECKPOINT_DATABASE_URL"].startswith(
        "${CHECKPOINT_DATABASE_URL:-postgresql://"
    )
    assert services["api"]["environment"]["LANGGRAPH_STRICT_MSGPACK"] == "true"
    assert "postgresql+psycopg://" in services["api"]["environment"][
        "ALEMBIC_DATABASE_URL"
    ]


@pytest.mark.smoke
def test_compose_keeps_the_browser_behind_the_api_boundary() -> None:
    services = yaml.safe_load(Path("compose.yaml").read_text(encoding="utf-8"))[
        "services"
    ]

    web_environment = services["web"]["build"]["args"]
    assert web_environment["NEXT_PUBLIC_API_BASE_URL"] == (
        "${NEXT_PUBLIC_API_BASE_URL:-http://localhost:8000}"
    )
    assert "DATABASE_URL" not in services["web"].get("environment", {})
    assert "REDIS_URL" not in services["web"].get("environment", {})


@pytest.mark.smoke
def test_compose_only_exposes_user_facing_services_on_loopback() -> None:
    services = yaml.safe_load(Path("compose.yaml").read_text(encoding="utf-8"))[
        "services"
    ]

    assert "ports" not in services["postgres"]
    assert "ports" not in services["redis"]
    assert services["api"]["ports"] == ["127.0.0.1:${API_PORT:-8000}:8000"]
    assert services["web"]["ports"] == ["127.0.0.1:${WEB_PORT:-3000}:3000"]


@pytest.mark.smoke
def test_containers_run_as_non_root_users() -> None:
    api_dockerfile = Path("apps/api/Dockerfile").read_text(encoding="utf-8")
    web_dockerfile = Path("apps/web/Dockerfile").read_text(encoding="utf-8")

    assert "USER app" in api_dockerfile
    assert "USER nextjs" in web_dockerfile


@pytest.mark.smoke
def test_ci_gates_python_web_then_compose() -> None:
    workflow = yaml.load(
        Path(".github/workflows/ci.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )
    jobs = workflow["jobs"]

    assert set(jobs) == {"python", "web", "compose"}
    assert jobs["compose"]["needs"] == ["python", "web"]
    compose_steps = jobs["compose"]["steps"]
    assert any("docker compose up --build" in step.get("run", "") for step in compose_steps)
    assert any("scripts/smoke.py" in step.get("run", "") for step in compose_steps)
