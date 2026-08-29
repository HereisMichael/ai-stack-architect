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
    assert "healthcheck" in services["web"]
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
    compose = yaml.safe_load(Path("compose.yaml").read_text(encoding="utf-8"))
    services = compose["services"]

    assert "ports" not in services["postgres"]
    assert "ports" not in services["redis"]
    assert services["api"]["ports"] == ["127.0.0.1:${API_PORT:-8000}:8000"]
    assert services["web"]["ports"] == ["127.0.0.1:${WEB_PORT:-3000}:3000"]
    assert compose["volumes"]["postgres_data"] is None
    assert "6399" not in Path("compose.yaml").read_text(encoding="utf-8")


@pytest.mark.smoke
def test_api_image_contains_phase_one_runtime_and_repeatable_setup() -> None:
    dockerfile = Path("apps/api/Dockerfile").read_text(encoding="utf-8")
    setup_script = Path("scripts/setup_checkpointer.py").read_text(encoding="utf-8")
    checkpoints = Path(
        "packages/persistence/src/ai_stack_persistence/checkpoints.py"
    ).read_text(encoding="utf-8")

    assert "COPY packages/agents packages/agents" in dockerfile
    assert "COPY packages/orchestration packages/orchestration" in dockerfile
    assert "COPY scripts/setup_checkpointer.py scripts/setup_checkpointer.py" in dockerfile
    assert dockerfile.index("python scripts/setup_checkpointer.py") < dockerfile.index(
        "exec uvicorn"
    )
    assert "setup_postgres_checkpointer" in setup_script
    assert "await checkpointer.setup()" in checkpoints


@pytest.mark.smoke
def test_containers_run_as_non_root_users() -> None:
    api_dockerfile = Path("apps/api/Dockerfile").read_text(encoding="utf-8")
    web_dockerfile = Path("apps/web/Dockerfile").read_text(encoding="utf-8")

    assert "USER app" in api_dockerfile
    assert "USER nextjs" in web_dockerfile


@pytest.mark.smoke
def test_ci_gates_the_full_phase_one_matrix_then_isolated_compose() -> None:
    workflow = yaml.load(
        Path(".github/workflows/ci.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )
    jobs = workflow["jobs"]

    assert set(jobs) == {"python", "web", "compose"}
    python_commands = "\n".join(
        step.get("run", "") for step in jobs["python"]["steps"]
    )
    for suite in ("tests/contract", "tests/graph", "tests/security", "tests/evals"):
        assert suite in python_commands
    assert "uv tree" in python_commands
    assert "openai_compatible.py" in python_commands
    assert "phase1_requirement_cases.yaml" in python_commands

    web_commands = "\n".join(
        step.get("run", "") for step in jobs["web"]["steps"]
    )
    assert "pnpm --filter @ai-stack/web list --depth 0" in web_commands
    assert jobs["compose"]["needs"] == ["python", "web"]
    compose_steps = jobs["compose"]["steps"]
    compose_commands = "\n".join(step.get("run", "") for step in compose_steps)
    compose_environment = jobs["compose"]["env"]

    assert compose_environment["COMPOSE_PROJECT_NAME"] == (
        "ai-stack-phase1-acceptance"
    )
    assert compose_environment["API_PORT"] == "18000"
    assert compose_environment["WEB_PORT"] == "13000"
    assert compose_environment["NEXT_PUBLIC_API_BASE_URL"].endswith(":18000")
    assert compose_environment["WEB_ORIGIN"].endswith(":13000")
    assert compose_environment["SMOKE_API_BASE_URL"].endswith(":18000")
    assert compose_environment["SMOKE_WEB_BASE_URL"].endswith(":13000")
    assert "docker compose up --build" in compose_commands
    assert "--wait" in compose_commands
    assert "scripts/smoke.py" in compose_commands
    assert "playwright test" in compose_commands
    assert "docker compose ps --all" in compose_commands
    assert "docker compose down --volumes" in compose_commands
    cleanup = next(
        step for step in compose_steps if "docker compose down" in step.get("run", "")
    )
    assert cleanup["if"] == "always()"


@pytest.mark.smoke
def test_ci_can_be_replayed_manually_for_auditable_verification() -> None:
    workflow = yaml.load(
        Path(".github/workflows/ci.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )

    assert "workflow_dispatch" in workflow["on"]


@pytest.mark.smoke
def test_ci_push_trigger_tracks_the_repository_default_branch() -> None:
    workflow = yaml.load(
        Path(".github/workflows/ci.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )

    assert workflow["on"]["push"]["branches"] == [
        "feat/phase-1-requirements-state-machine"
    ]
