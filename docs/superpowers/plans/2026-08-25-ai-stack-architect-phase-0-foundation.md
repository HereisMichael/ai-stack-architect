# AI Stack Architect Phase 0 Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a runnable monorepo foundation where a user can create a project, start an empty `INTAKE` run, inspect its status, and verify API, PostgreSQL, Redis, web, migration, Compose, and CI health.

**Architecture:** The current directory becomes the repository root. Python packages use a `uv` workspace and `src/` layouts; FastAPI exposes HTTP endpoints and depends on domain repository ports implemented with async SQLAlchemy. Next.js provides the smallest SA Workbench vertical slice through a typed API client and TanStack Query. PostgreSQL is the system of record, while Redis is used only for readiness in Phase 0 and never stores domain facts.

**Tech Stack:** Python 3.12, uv, FastAPI, Pydantic v2, SQLAlchemy async, Alembic, asyncpg, redis-py, PostgreSQL/pgvector, Redis, Next.js, React, TypeScript, pnpm, TanStack Query, pytest, pytest-asyncio, Testcontainers, Vitest, Testing Library, Docker Compose, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-08-25-ai-stack-architect-design.md`

## Global Constraints

- Use Python `3.12`; all Python packages use `src/` layout.
- Resolve dependencies once during repository initialization, commit `uv.lock` and `pnpm-lock.yaml`, and reject unbounded dependency declarations.
- PostgreSQL is the source of truth; Redis may hold only short-lived cache, event, and lock state.
- Domain objects cross module boundaries as typed Pydantic models; unrestricted dictionaries are not accepted.
- Phase 0 starts an empty run in `INTAKE`; LangGraph orchestration begins in Phase 1 and is not added here.
- Every modifying API is tenant-scoped and versioned; responses expose an integer `version` for later optimistic locking.
- MVP tools and integrations are read-only; Phase 0 must not create or modify external cloud resources.
- Logs and traces must not include raw secrets, credentials, or sensitive user content.
- The web client never connects directly to PostgreSQL or Redis; it uses FastAPI only.
- All code changes follow red-green-refactor and end with a focused commit.
- Keep `docs/learning/phase-0-code-walkthrough.md` current with Red/Green evidence, code paths, design reasoning, and interview-ready summaries.

## Phase 0 File Map

```text
.
├── .env.example                         # Non-secret local configuration contract
├── .gitignore
├── .python-version                      # Python 3.12 pin
├── package.json                         # Root pnpm commands
├── pnpm-workspace.yaml
├── pyproject.toml                       # uv workspace and Python test configuration
├── compose.yaml                         # PostgreSQL, Redis, API, and web
├── apps/
│   ├── api/
│   │   ├── Dockerfile
│   │   ├── pyproject.toml
│   │   └── src/ai_stack_api/
│   │       ├── config.py                # Environment settings
│   │       ├── dependencies.py          # Repository and health dependencies
│   │       ├── main.py                  # FastAPI app factory and lifespan
│   │       └── routes/
│   │           ├── health.py            # Liveness and readiness
│   │           ├── projects.py          # Create/read project
│   │           └── runs.py              # Start/read empty run
│   └── web/
│       ├── Dockerfile
│       ├── package.json
│       ├── src/app/{layout.tsx,page.tsx,providers.tsx}
│       ├── src/features/projects/workbench.tsx
│       ├── src/lib/api.ts
│       └── src/test/setup.ts
├── packages/
│   ├── domain/
│   │   ├── pyproject.toml
│   │   └── src/ai_stack_domain/{project.py,run.py,ports.py,__init__.py}
│   └── persistence/
│       ├── pyproject.toml
│       ├── alembic.ini
│       ├── migrations/{env.py,versions/0001_phase0.py}
│       └── src/ai_stack_persistence/{database.py,models.py,repositories.py,health.py,__init__.py}
├── scripts/smoke.py                     # Clean-environment vertical-slice verification
├── tests/
│   ├── unit/domain/test_models.py
│   ├── unit/api/test_routes.py
│   ├── integration/conftest.py
│   ├── integration/test_repositories.py
│   ├── integration/test_migrations.py
│   └── smoke/test_compose_contract.py
├── .github/workflows/ci.yml
├── docs/learning/phase-0-code-walkthrough.md
└── README.md
```

---

### Task 1: Repository Foundation and Domain Contracts

**Files:**
- Create: `.gitignore`
- Create: `.python-version`
- Create: `.env.example`
- Create: `pyproject.toml`
- Create: `packages/domain/pyproject.toml`
- Create: `packages/domain/src/ai_stack_domain/project.py`
- Create: `packages/domain/src/ai_stack_domain/run.py`
- Create: `packages/domain/src/ai_stack_domain/ports.py`
- Create: `packages/domain/src/ai_stack_domain/__init__.py`
- Test: `tests/unit/domain/test_models.py`
- Generate: `uv.lock`
- Create: `docs/learning/phase-0-code-walkthrough.md`

**Interfaces:**
- Consumes: no application code; only Python 3.12 and uv.
- Produces: `ProjectCreate`, `Project`, `new_project()`, `RunStatus`, `AgentRun`, `new_run()`, `ProjectRepository`, and `RunRepository`.

- [ ] **Step 1: Initialize version control and the Python workspace**

Run:

```bash
git init -b main
```

Create `.python-version`:

```text
3.12
```

Create root `pyproject.toml`:

```toml
[project]
name = "ai-stack-architect-workspace"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = []

[tool.uv]
package = false

[tool.uv.workspace]
members = ["packages/domain"]

[dependency-groups]
dev = [
  "httpx",
  "pytest",
  "pytest-asyncio",
  "testcontainers[postgres,redis]",
]

[tool.pytest.ini_options]
addopts = "-ra --strict-markers"
asyncio_mode = "auto"
testpaths = ["tests"]
markers = [
  "integration: requires Docker",
  "smoke: validates assembled services",
]
```

Create `.gitignore` with `.env`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `.next/`, `node_modules/`, `coverage/`, `dist/`, and local database artifacts. Create `.env.example` with only non-secret placeholders:

```dotenv
DATABASE_URL=postgresql+asyncpg://architect:architect@postgres:5432/architect
REDIS_URL=redis://redis:6379/0
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

- [ ] **Step 2: Create the domain package metadata**

Create `packages/domain/pyproject.toml`:

```toml
[project]
name = "ai-stack-domain"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = ["pydantic>=2,<3"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/ai_stack_domain"]
```

Run `uv lock`, then `uv sync --all-packages --dev`, and commit the generated exact lock file. Do not hand-edit `uv.lock`.

- [ ] **Step 3: Write failing domain tests**

Create `tests/unit/domain/test_models.py`:

```python
from datetime import UTC, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from ai_stack_domain import ProjectCreate, RunStatus, new_project, new_run


FIXED_NOW = datetime(2026, 8, 25, 8, 0, tzinfo=UTC)


def test_new_project_normalizes_input_and_starts_at_version_one() -> None:
    project = new_project(
        ProjectCreate(tenant_id="tenant-a", name="  Enterprise RAG  "),
        now=FIXED_NOW,
    )

    assert isinstance(project.project_id, UUID)
    assert project.tenant_id == "tenant-a"
    assert project.name == "Enterprise RAG"
    assert project.version == 1
    assert project.created_at == FIXED_NOW


@pytest.mark.parametrize("field", ["tenant_id", "name"])
def test_project_create_rejects_blank_identifiers(field: str) -> None:
    payload = {"tenant_id": "tenant-a", "name": "Enterprise RAG"}
    payload[field] = "   "

    with pytest.raises(ValidationError):
        ProjectCreate(**payload)


def test_new_run_starts_in_intake_at_version_one() -> None:
    project = new_project(
        ProjectCreate(tenant_id="tenant-a", name="Enterprise RAG"),
        now=FIXED_NOW,
    )

    run = new_run(project.project_id, tenant_id=project.tenant_id, now=FIXED_NOW)

    assert isinstance(run.run_id, UUID)
    assert run.project_id == project.project_id
    assert run.tenant_id == project.tenant_id
    assert run.status is RunStatus.INTAKE
    assert run.version == 1
    assert run.created_at == FIXED_NOW
    assert run.updated_at == FIXED_NOW
```

- [ ] **Step 4: Run the tests and confirm the red state**

Run:

```bash
uv run pytest tests/unit/domain/test_models.py -v
```

Expected: FAIL during import because `ai_stack_domain` has not been implemented.

- [ ] **Step 5: Implement project and run contracts**

Create `project.py`:

```python
from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProjectCreate(BaseModel):
    tenant_id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=200)

    @field_validator("tenant_id", "name")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be blank")
        return stripped


class Project(BaseModel):
    model_config = ConfigDict(frozen=True)

    project_id: UUID
    tenant_id: str
    name: str
    version: int = Field(ge=1)
    created_at: datetime


def new_project(command: ProjectCreate, *, now: datetime | None = None) -> Project:
    return Project(
        project_id=uuid4(),
        tenant_id=command.tenant_id,
        name=command.name,
        version=1,
        created_at=now or datetime.now(UTC),
    )
```

Create `run.py`:

```python
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class RunStatus(StrEnum):
    INTAKE = "INTAKE"
    CLARIFY = "CLARIFY"
    RESEARCH = "RESEARCH"
    SIZE = "SIZE"
    DESIGN = "DESIGN"
    VALIDATE = "VALIDATE"
    HUMAN_REVIEW = "HUMAN_REVIEW"
    DELIVERED = "DELIVERED"
    PARTIAL = "PARTIAL"
    BLOCKED = "BLOCKED"
    REJECTED = "REJECTED"


class AgentRun(BaseModel):
    model_config = ConfigDict(frozen=True)

    run_id: UUID
    project_id: UUID
    tenant_id: str
    status: RunStatus
    version: int = Field(ge=1)
    created_at: datetime
    updated_at: datetime


def new_run(
    project_id: UUID,
    *,
    tenant_id: str,
    now: datetime | None = None,
) -> AgentRun:
    timestamp = now or datetime.now(UTC)
    return AgentRun(
        run_id=uuid4(),
        project_id=project_id,
        tenant_id=tenant_id,
        status=RunStatus.INTAKE,
        version=1,
        created_at=timestamp,
        updated_at=timestamp,
    )
```

Create `ports.py`:

```python
from typing import Protocol
from uuid import UUID

from .project import Project
from .run import AgentRun


class ProjectRepository(Protocol):
    async def add(self, project: Project) -> None:
        raise NotImplementedError

    async def get(self, project_id: UUID, *, tenant_id: str) -> Project | None:
        raise NotImplementedError


class RunRepository(Protocol):
    async def add(self, run: AgentRun) -> None:
        raise NotImplementedError

    async def get(self, run_id: UUID, *, tenant_id: str) -> AgentRun | None:
        raise NotImplementedError
```

Export all public names from `ai_stack_domain/__init__.py`.

- [ ] **Step 6: Run domain tests and verify green**

Run:

```bash
uv run pytest tests/unit/domain/test_models.py -v
```

Expected: `4 passed`.

- [ ] **Step 7: Commit the domain foundation**

```bash
git add .gitignore .python-version .env.example pyproject.toml uv.lock packages/domain tests/unit/domain
git commit -m "feat: add phase zero domain contracts"
```

---

### Task 2: PostgreSQL Persistence, Migration, and Redis Health

**Files:**
- Create: `packages/persistence/pyproject.toml`
- Create: `packages/persistence/alembic.ini`
- Create: `packages/persistence/migrations/env.py`
- Create: `packages/persistence/migrations/versions/0001_phase0.py`
- Create: `packages/persistence/src/ai_stack_persistence/database.py`
- Create: `packages/persistence/src/ai_stack_persistence/models.py`
- Create: `packages/persistence/src/ai_stack_persistence/repositories.py`
- Create: `packages/persistence/src/ai_stack_persistence/health.py`
- Create: `packages/persistence/src/ai_stack_persistence/__init__.py`
- Test support: `tests/integration/conftest.py`
- Test: `tests/integration/test_repositories.py`
- Test: `tests/integration/test_migrations.py`
- Modify: `uv.lock`

**Interfaces:**
- Consumes: `Project`, `AgentRun`, `ProjectRepository`, and `RunRepository` from Task 1.
- Produces: `Database`, `ProjectRow`, `AgentRunRow`, `SqlAlchemyProjectRepository`, `SqlAlchemyRunRepository`, and `InfrastructureHealth.check()`.

- [ ] **Step 1: Add the persistence package and locked dependencies**

Create `packages/persistence/pyproject.toml`:

```toml
[project]
name = "ai-stack-persistence"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = [
  "ai-stack-domain",
  "alembic>=1,<2",
  "asyncpg>=0.29,<1",
  "redis>=5,<7",
  "sqlalchemy[asyncio]>=2,<3",
]

[tool.uv.sources]
ai-stack-domain = { workspace = true }

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/ai_stack_persistence"]
```

Add `packages/persistence` to the root `[tool.uv.workspace].members`, run `uv lock`, and commit the updated lock file with this task.

- [ ] **Step 2: Create the isolated PostgreSQL fixture**

Create `tests/integration/conftest.py` so repository and migration tests share one migrated Testcontainers database:

```python
from collections.abc import AsyncIterator, Iterator

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from testcontainers.postgres import PostgresContainer

from ai_stack_persistence import Database


@pytest.fixture(scope="session")
def migrated_database_url() -> Iterator[str]:
    with PostgresContainer("pgvector/pgvector:pg16") as postgres:
        raw_url = postgres.get_connection_url()
        sync_url = raw_url.replace(
            "postgresql+psycopg2://", "postgresql+psycopg://"
        ).replace("postgresql://", "postgresql+psycopg://")
        config = Config("packages/persistence/alembic.ini")
        config.set_main_option("sqlalchemy.url", sync_url)
        command.upgrade(config, "head")
        yield sync_url.replace("postgresql+psycopg://", "postgresql+asyncpg://")


@pytest_asyncio.fixture
async def database(migrated_database_url: str) -> AsyncIterator[Database]:
    database = Database(migrated_database_url)
    yield database
    await database.dispose()
```

- [ ] **Step 3: Write failing repository integration tests**

Create `tests/integration/test_repositories.py` using the shared `database` fixture and test this behavior:

```python
@pytest.mark.integration
async def test_project_and_run_round_trip(database: Database) -> None:
    project = new_project(ProjectCreate(tenant_id="tenant-a", name="Enterprise RAG"))
    run = new_run(project.project_id, tenant_id=project.tenant_id)

    async with database.session() as session:
        projects = SqlAlchemyProjectRepository(session)
        runs = SqlAlchemyRunRepository(session)
        await projects.add(project)
        await runs.add(run)
        await session.commit()

    async with database.session() as session:
        stored_project = await SqlAlchemyProjectRepository(session).get(
            project.project_id,
            tenant_id="tenant-a",
        )
        stored_run = await SqlAlchemyRunRepository(session).get(
            run.run_id,
            tenant_id="tenant-a",
        )

    assert stored_project == project
    assert stored_run == run


@pytest.mark.integration
async def test_repository_enforces_tenant_scope(database: Database) -> None:
    project = new_project(ProjectCreate(tenant_id="tenant-a", name="Enterprise RAG"))
    async with database.session() as session:
        await SqlAlchemyProjectRepository(session).add(project)
        await session.commit()

    async with database.session() as session:
        result = await SqlAlchemyProjectRepository(session).get(
            project.project_id,
            tenant_id="tenant-b",
        )

    assert result is None
```

- [ ] **Step 4: Write a failing migration contract test**

Create `tests/integration/test_migrations.py`:

```python
@pytest.mark.integration
def test_phase_zero_migration_creates_required_tables(migrated_database_url: str) -> None:
    inspector = inspect(create_engine(migrated_database_url.replace("+asyncpg", "+psycopg")))
    assert {"projects", "agent_runs"}.issubset(set(inspector.get_table_names()))

    project_columns = {column["name"] for column in inspector.get_columns("projects")}
    run_columns = {column["name"] for column in inspector.get_columns("agent_runs")}
    assert {"project_id", "tenant_id", "name", "version", "created_at"} <= project_columns
    assert {"run_id", "project_id", "tenant_id", "status", "version", "created_at", "updated_at"} <= run_columns
```

Add `psycopg[binary]>=3,<4` to the root dev dependency group because Alembic and inspection run synchronously in tests.

- [ ] **Step 5: Run persistence tests and confirm the red state**

Run:

```bash
uv run pytest tests/integration/test_repositories.py tests/integration/test_migrations.py -v -m integration
```

Expected: FAIL because persistence modules and migration configuration do not exist.

- [ ] **Step 6: Implement database and ORM models**

Create `database.py`:

```python
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


class Database:
    def __init__(self, url: str) -> None:
        self.engine = create_async_engine(url, pool_pre_ping=True)
        self._sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self._sessions() as session:
            yield session

    async def dispose(self) -> None:
        await self.engine.dispose()
```

Create declarative `ProjectRow` and `AgentRunRow` in `models.py` with the following exact column contract:

```python
from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ProjectRow(Base):
    __tablename__ = "projects"
    __table_args__ = (Index("ix_projects_tenant_id", "tenant_id"),)

    project_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AgentRunRow(Base):
    __tablename__ = "agent_runs"
    __table_args__ = (
        Index("ix_agent_runs_tenant_id", "tenant_id"),
        CheckConstraint(
            "status IN ('INTAKE','CLARIFY','RESEARCH','SIZE','DESIGN','VALIDATE',"
            "'HUMAN_REVIEW','DELIVERED','PARTIAL','BLOCKED','REJECTED')",
            name="ck_agent_runs_status",
        ),
    )

    run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    project_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("projects.project_id"), nullable=False
    )
    tenant_id: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
```

- [ ] **Step 7: Implement tenant-scoped repositories**

Create `repositories.py` with `SqlAlchemyProjectRepository` and `SqlAlchemyRunRepository`. Map ORM rows to immutable domain models and ensure every `get()` predicate includes both the object ID and `tenant_id`:

```python
class SqlAlchemyProjectRepository(ProjectRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, project: Project) -> None:
        self._session.add(ProjectRow(**project.model_dump()))

    async def get(self, project_id: UUID, *, tenant_id: str) -> Project | None:
        row = await self._session.scalar(
            select(ProjectRow).where(
                ProjectRow.project_id == project_id,
                ProjectRow.tenant_id == tenant_id,
            )
        )
        return None if row is None else Project.model_validate(row, from_attributes=True)
```

Implement `SqlAlchemyRunRepository` with the identical ID-plus-tenant predicate and return `AgentRun.model_validate(row, from_attributes=True)` when a row exists.

- [ ] **Step 8: Implement migration and infrastructure health**

Create Alembic configuration rooted at `packages/persistence`. Migration `0001_phase0.py` must create `projects` first, then `agent_runs`, indexes on tenant IDs, the foreign key, status check constraint, and matching downgrade operations in reverse order.

Create `health.py`:

```python
from redis.asyncio import Redis
from sqlalchemy import text

from .database import Database


class InfrastructureHealth:
    def __init__(self, database: Database, redis: Redis) -> None:
        self._database = database
        self._redis = redis

    async def check(self) -> dict[str, str]:
        checks = {"postgres": "error", "redis": "error"}
        try:
            async with self._database.session() as session:
                await session.execute(text("SELECT 1"))
            checks["postgres"] = "ok"
        except Exception:
            pass
        try:
            if await self._redis.ping():
                checks["redis"] = "ok"
        except Exception:
            pass
        return checks
```

Do not log connection URLs or caught exception payloads in this Phase 0 probe.

- [ ] **Step 9: Run persistence tests and verify green**

Run:

```bash
uv run pytest tests/integration/test_repositories.py tests/integration/test_migrations.py -v -m integration
```

Expected: repository and migration tests all PASS.

- [ ] **Step 10: Commit persistence**

```bash
git add pyproject.toml uv.lock packages/persistence tests/integration
git commit -m "feat: add postgres persistence foundation"
```

---

### Task 3: FastAPI Health, Project, and Empty-Run API

**Files:**
- Create: `apps/api/pyproject.toml`
- Create: `apps/api/src/ai_stack_api/config.py`
- Create: `apps/api/src/ai_stack_api/dependencies.py`
- Create: `apps/api/src/ai_stack_api/main.py`
- Create: `apps/api/src/ai_stack_api/routes/health.py`
- Create: `apps/api/src/ai_stack_api/routes/projects.py`
- Create: `apps/api/src/ai_stack_api/routes/runs.py`
- Create: package `__init__.py` files
- Test: `tests/unit/api/test_routes.py`
- Modify: `uv.lock`

**Interfaces:**
- Consumes: domain factories and repository ports from Task 1; `Database`, SQLAlchemy repositories, and `InfrastructureHealth` from Task 2.
- Produces: `create_app() -> FastAPI` and the Phase 0 HTTP contract under `/api`.

- [ ] **Step 1: Add API package dependencies**

Create `apps/api/pyproject.toml`:

```toml
[project]
name = "ai-stack-api"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = [
  "ai-stack-domain",
  "ai-stack-persistence",
  "fastapi>=0.115,<1",
  "pydantic-settings>=2,<3",
  "uvicorn[standard]>=0.30,<1",
]

[project.scripts]
ai-stack-api = "ai_stack_api.main:run"

[tool.uv.sources]
ai-stack-domain = { workspace = true }
ai-stack-persistence = { workspace = true }

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/ai_stack_api"]
```

Add `apps/api` to the root `[tool.uv.workspace].members`, then run `uv lock` after creating the package.

- [ ] **Step 2: Write failing API route tests with fakes**

Create `tests/unit/api/test_routes.py`. Implement in-memory fakes that satisfy `ProjectRepository`, `RunRepository`, and a health probe with an async `check()` method. Override dependencies on an app returned by `create_app()`.

Test the complete contract:

```python
def test_liveness() -> None:
    response = client.get("/api/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_reports_dependencies() -> None:
    response = client.get("/api/health/ready")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"postgres": "ok", "redis": "ok"},
    }


def test_create_project_then_start_empty_run() -> None:
    project_response = client.post(
        "/api/projects",
        headers={"X-Tenant-ID": "tenant-a"},
        json={"name": "Enterprise RAG"},
    )
    assert project_response.status_code == 201
    project = project_response.json()
    assert project["tenant_id"] == "tenant-a"
    assert project["version"] == 1

    run_response = client.post(
        f"/api/projects/{project['project_id']}/runs",
        headers={"X-Tenant-ID": "tenant-a"},
    )
    assert run_response.status_code == 201
    run = run_response.json()
    assert run["project_id"] == project["project_id"]
    assert run["status"] == "INTAKE"
    assert run["version"] == 1

    status_response = client.get(
        f"/api/runs/{run['run_id']}",
        headers={"X-Tenant-ID": "tenant-a"},
    )
    assert status_response.status_code == 200
    assert status_response.json() == run


def test_cross_tenant_reads_return_not_found() -> None:
    project = create_project_for("tenant-a")
    response = client.get(
        f"/api/projects/{project.project_id}",
        headers={"X-Tenant-ID": "tenant-b"},
    )
    assert response.status_code == 404
```

Also test readiness returns HTTP `503` with `status="not_ready"` when either dependency reports `error`, missing `X-Tenant-ID` returns `422`, a nonexistent project returns `404`, and starting a run for another tenant returns `404`.

- [ ] **Step 3: Run API tests and confirm the red state**

Run:

```bash
uv run --package ai-stack-api pytest tests/unit/api/test_routes.py -v
```

Expected: FAIL because `ai_stack_api` does not exist.

- [ ] **Step 4: Implement settings and dependencies**

Create `config.py`:

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://architect:architect@localhost:5432/architect"
    redis_url: str = "redis://localhost:6379/0"
```

In `dependencies.py`, define one request-cached session dependency so routes that need both repositories still use a single transaction:

```python
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from ai_stack_domain import ProjectRepository, RunRepository
from ai_stack_persistence import (
    InfrastructureHealth,
    SqlAlchemyProjectRepository,
    SqlAlchemyRunRepository,
)


def tenant_id(x_tenant_id: Annotated[str, Header(min_length=1)]) -> str:
    value = x_tenant_id.strip()
    if not value:
        raise HTTPException(status_code=422, detail="X-Tenant-ID must not be blank")
    return value


async def database_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.database.session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def project_repository(
    session: Annotated[AsyncSession, Depends(database_session)],
) -> ProjectRepository:
    return SqlAlchemyProjectRepository(session)


def run_repository(
    session: Annotated[AsyncSession, Depends(database_session)],
) -> RunRepository:
    return SqlAlchemyRunRepository(session)


def health_probe(request: Request) -> InfrastructureHealth:
    return request.app.state.health
```

FastAPI caches `database_session` once per request, commits on success, rolls back on exception, and never exposes the session to route handlers. Add a test that sends an all-whitespace tenant header and expects HTTP `422`.

- [ ] **Step 5: Implement health routes**

Create `routes/health.py`:

```python
router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
async def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
async def ready(probe: Annotated[InfrastructureHealth, Depends(health_probe)]) -> JSONResponse:
    checks = await probe.check()
    ready = all(value == "ok" for value in checks.values())
    return JSONResponse(
        status_code=200 if ready else 503,
        content={"status": "ready" if ready else "not_ready", "checks": checks},
    )
```

- [ ] **Step 6: Implement project and run routes**

Use a request model containing only `name`; source `tenant_id` exclusively from the required header. Route signatures and responses:

```python
POST /api/projects                         -> 201 Project
GET  /api/projects/{project_id}            -> 200 Project | 404
POST /api/projects/{project_id}/runs       -> 201 AgentRun | 404
GET  /api/runs/{run_id}                    -> 200 AgentRun | 404
```

`POST /api/projects` constructs `ProjectCreate(tenant_id=header, name=body.name)`, calls `new_project()`, persists, and returns the model. Starting a run first loads the tenant-scoped project, then calls `new_run(project.project_id, tenant_id=project.tenant_id)`.

- [ ] **Step 7: Implement app factory and lifespan**

Create `main.py` with an async lifespan that constructs `Database`, Redis, and `InfrastructureHealth`, stores them on `app.state`, and closes Redis and the database engine on shutdown. `create_app()` registers all routers under `/api` and sets title `AI Stack Architect API`.

Expose:

```python
app = create_app()


def run() -> None:
    uvicorn.run("ai_stack_api.main:app", host="0.0.0.0", port=8000, reload=False)
```

- [ ] **Step 8: Run API tests and verify green**

Run:

```bash
uv run --package ai-stack-api pytest tests/unit/api/test_routes.py -v
```

Expected: all route tests PASS.

- [ ] **Step 9: Run all Python tests**

Run:

```bash
uv run pytest tests/unit -v
uv run pytest tests/integration -v -m integration
```

Expected: all unit and integration tests PASS.

- [ ] **Step 10: Commit the API slice**

```bash
git add apps/api tests/unit/api uv.lock
git commit -m "feat: add project and run api"
```

---

### Task 4: Next.js SA Workbench Vertical Slice

**Files:**
- Create: `package.json`
- Create: `pnpm-workspace.yaml`
- Create: `apps/web/package.json`
- Create: standard Next.js TypeScript configuration files
- Create: `apps/web/src/app/layout.tsx`
- Create: `apps/web/src/app/page.tsx`
- Create: `apps/web/src/app/providers.tsx`
- Create: `apps/web/src/features/projects/workbench.tsx`
- Create: `apps/web/src/lib/api.ts`
- Create: `apps/web/src/test/setup.ts`
- Test: `apps/web/src/lib/api.test.ts`
- Test: `apps/web/src/features/projects/workbench.test.tsx`
- Generate: `pnpm-lock.yaml`

**Interfaces:**
- Consumes: Phase 0 HTTP endpoints from Task 3.
- Produces: `PhaseZeroApi`, `ApiClient`, `ProjectDto`, `AgentRunDto`, and a browser flow for health → create project → start run → show `INTAKE`.

- [ ] **Step 1: Create and lock the frontend workspace**

Create `pnpm-workspace.yaml`:

```yaml
packages:
  - apps/web
```

Create root `package.json`:

```json
{
  "name": "ai-stack-architect-workspace",
  "private": true,
  "scripts": {
    "build:web": "pnpm --filter @ai-stack/web build",
    "test:web": "pnpm --filter @ai-stack/web test",
    "typecheck:web": "pnpm --filter @ai-stack/web typecheck"
  }
}
```

Create `apps/web/package.json` with exact versions resolved by pnpm and committed to `pnpm-lock.yaml`. Dependencies: `next`, `react`, `react-dom`, `@tanstack/react-query`. Dev dependencies: TypeScript, React/Node types, Vitest, jsdom, Testing Library React, Testing Library user-event, and jest-dom. Do not use `latest` in committed manifests.

- [ ] **Step 2: Write the failing API client test**

Create `apps/web/src/lib/api.test.ts`:

```typescript
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiClient } from "./api";

describe("ApiClient", () => {
  afterEach(() => vi.restoreAllMocks());

  it("sends the tenant header and starts an empty run", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response(JSON.stringify({
        project_id: "11111111-1111-4111-8111-111111111111",
        tenant_id: "tenant-a",
        name: "Enterprise RAG",
        version: 1,
        created_at: "2026-08-25T08:00:00Z"
      }), { status: 201 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({
        run_id: "22222222-2222-4222-8222-222222222222",
        project_id: "11111111-1111-4111-8111-111111111111",
        tenant_id: "tenant-a",
        status: "INTAKE",
        version: 1,
        created_at: "2026-08-25T08:01:00Z",
        updated_at: "2026-08-25T08:01:00Z"
      }), { status: 201 }));

    const client = new ApiClient("http://api.test");
    const project = await client.createProject("tenant-a", "Enterprise RAG");
    const run = await client.startRun("tenant-a", project.project_id);

    expect(run.status).toBe("INTAKE");
    expect(fetchMock.mock.calls[0][1]).toMatchObject({
      headers: { "Content-Type": "application/json", "X-Tenant-ID": "tenant-a" }
    });
  });
});
```

- [ ] **Step 3: Write the failing Workbench test**

Create `workbench.test.tsx` with a fresh `QueryClient` per test and an injected fake `ApiClient`:

```typescript
it("creates a project, starts a run, and displays its status", async () => {
  const user = userEvent.setup();
  const client = fakeApiClient();
  renderWithQueryClient(<Workbench client={client} />);

  await user.type(screen.getByLabelText("Tenant"), "tenant-a");
  await user.type(screen.getByLabelText("Project name"), "Enterprise RAG");
  await user.click(screen.getByRole("button", { name: "Create project" }));

  expect(await screen.findByText("Enterprise RAG")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Start empty run" }));

  expect(await screen.findByText("INTAKE")).toBeInTheDocument();
  expect(client.startRun).toHaveBeenCalledWith(
    "tenant-a",
    "11111111-1111-4111-8111-111111111111",
  );
});
```

Also test the create button remains disabled for blank tenant or project name, and API failures render a concise actionable error without exposing raw response bodies.

- [ ] **Step 4: Run frontend tests and confirm the red state**

Run:

```bash
pnpm test:web -- --run
```

Expected: FAIL because `ApiClient` and `Workbench` do not exist.

- [ ] **Step 5: Implement the typed API client**

Create `api.ts` with exact DTOs and methods:

```typescript
export type ProjectDto = {
  project_id: string;
  tenant_id: string;
  name: string;
  version: number;
  created_at: string;
};

export type AgentRunDto = {
  run_id: string;
  project_id: string;
  tenant_id: string;
  status: "INTAKE";
  version: number;
  created_at: string;
  updated_at: string;
};

export interface PhaseZeroApi {
  createProject(tenantId: string, name: string): Promise<ProjectDto>;
  startRun(tenantId: string, projectId: string): Promise<AgentRunDto>;
  getRun(tenantId: string, runId: string): Promise<AgentRunDto>;
  readiness(): Promise<{ status: string }>;
}

export class ApiError extends Error {
  constructor(public readonly status: number) {
    super(`Request failed (${status})`);
    this.name = "ApiError";
  }
}

export class ApiClient implements PhaseZeroApi {
  constructor(private readonly baseUrl: string) {
    this.baseUrl = baseUrl.replace(/\/$/, "");
  }

  private async request<T>(
    path: string,
    options: { tenantId?: string; method?: "GET" | "POST"; body?: unknown } = {},
  ): Promise<T> {
    const headers: Record<string, string> = {};
    if (options.tenantId) headers["X-Tenant-ID"] = options.tenantId;
    if (options.body !== undefined) headers["Content-Type"] = "application/json";

    const response = await fetch(`${this.baseUrl}${path}`, {
      method: options.method ?? "GET",
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
    if (!response.ok) throw new ApiError(response.status);
    return response.json() as Promise<T>;
  }

  createProject(tenantId: string, name: string): Promise<ProjectDto> {
    return this.request("/api/projects", {
      tenantId,
      method: "POST",
      body: { name },
    });
  }

  startRun(tenantId: string, projectId: string): Promise<AgentRunDto> {
    return this.request(`/api/projects/${encodeURIComponent(projectId)}/runs`, {
      tenantId,
      method: "POST",
    });
  }

  getRun(tenantId: string, runId: string): Promise<AgentRunDto> {
    return this.request(`/api/runs/${encodeURIComponent(runId)}`, { tenantId });
  }

  readiness(): Promise<{ status: string }> {
    return this.request("/api/health/ready");
  }
}

export const defaultApiClient = new ApiClient(
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000",
);
```

The client deliberately converts failures to status-only `ApiError` values and never copies an untrusted response body into UI text.

- [ ] **Step 6: Implement providers and Workbench**

Create a client-only `Providers` component with one stable `QueryClient`. `Workbench` receives `client: PhaseZeroApi = defaultApiClient` so the test fake remains structurally assignable, stores only tenant and name as local form state, and uses two `useMutation` calls:

1. create project;
2. start run using the returned project ID.

Render one ordered vertical flow: API readiness, project form, created project summary, start-run action, and run status. Keep Phase 0 styling intentionally minimal; reuse the Trace Blueprint vocabulary without building the full production design system.

- [ ] **Step 7: Implement App Router entry points**

`layout.tsx` exports metadata title `AI Stack Architect` and wraps children in `Providers`. `page.tsx` renders a heading, the Phase 0 description, and `<Workbench />`. Read `NEXT_PUBLIC_API_BASE_URL` once in `api.ts`, defaulting to `http://localhost:8000` for local development.

- [ ] **Step 8: Run tests, typecheck, and build**

Run:

```bash
pnpm test:web -- --run
pnpm typecheck:web
pnpm build:web
```

Expected: all tests PASS, TypeScript exits `0`, and Next.js production build exits `0`.

- [ ] **Step 9: Commit the Workbench slice**

```bash
git add package.json pnpm-workspace.yaml pnpm-lock.yaml apps/web
git commit -m "feat: add phase zero sa workbench"
```

---

### Task 5: Docker Compose and Clean-Environment Smoke Test

**Files:**
- Create: `apps/api/Dockerfile`
- Create: `apps/web/Dockerfile`
- Create: `compose.yaml`
- Create: `scripts/smoke.py`
- Test: `tests/smoke/test_compose_contract.py`

**Interfaces:**
- Consumes: API and web processes from Tasks 3–4.
- Produces: a reproducible four-service local stack and an executable end-to-end smoke check.

- [ ] **Step 1: Write the failing Compose contract test**

Add `pyyaml` to the root dev dependency group and create `tests/smoke/test_compose_contract.py`:

```python
from pathlib import Path

import yaml


def test_compose_defines_required_services_and_health_dependencies() -> None:
    compose = yaml.safe_load(Path("compose.yaml").read_text(encoding="utf-8"))
    services = compose["services"]

    assert set(services) == {"postgres", "redis", "api", "web"}
    assert services["api"]["depends_on"]["postgres"]["condition"] == "service_healthy"
    assert services["api"]["depends_on"]["redis"]["condition"] == "service_healthy"
    assert services["web"]["depends_on"]["api"]["condition"] == "service_healthy"
    assert "healthcheck" in services["postgres"]
    assert "healthcheck" in services["redis"]
    assert "healthcheck" in services["api"]
```

- [ ] **Step 2: Run the Compose contract test and confirm red**

Run:

```bash
uv run pytest tests/smoke/test_compose_contract.py -v -m smoke
```

Expected: FAIL because `compose.yaml` does not exist.

- [ ] **Step 3: Implement production-oriented Dockerfiles**

The API Dockerfile uses a Python 3.12 slim base, installs the locked uv workspace with `uv sync --frozen --no-dev --package ai-stack-api`, runs Alembic before Uvicorn in the container command, exposes `8000`, and runs as a non-root user.

The web Dockerfile uses pnpm through Corepack, installs with `pnpm install --frozen-lockfile`, builds Next.js, copies the standalone output into a minimal runtime stage, exposes `3000`, and runs as a non-root user.

- [ ] **Step 4: Implement Compose services**

Create `compose.yaml` with:

```yaml
services:
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: architect
      POSTGRES_USER: architect
      POSTGRES_PASSWORD: architect
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U architect -d architect"]
      interval: 5s
      timeout: 3s
      retries: 20
    volumes:
      - postgres_data:/var/lib/postgresql/data

  redis:
    image: redis:7.4-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 20

  api:
    build:
      context: .
      dockerfile: apps/api/Dockerfile
    environment:
      DATABASE_URL: postgresql+asyncpg://architect:architect@postgres:5432/architect
      REDIS_URL: redis://redis:6379/0
    ports: ["8000:8000"]
    depends_on:
      postgres: { condition: service_healthy }
      redis: { condition: service_healthy }
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health/ready')"]
      interval: 5s
      timeout: 3s
      retries: 20

  web:
    build:
      context: .
      dockerfile: apps/web/Dockerfile
      args:
        NEXT_PUBLIC_API_BASE_URL: http://localhost:8000
    ports: ["3000:3000"]
    depends_on:
      api: { condition: service_healthy }

volumes:
  postgres_data:
```

Only development credentials appear in Compose; production secrets remain external.

- [ ] **Step 5: Implement the vertical-slice smoke script**

Create `scripts/smoke.py` using only Python standard library. It must:

1. poll `/api/health/ready` for up to 90 seconds;
2. assert PostgreSQL and Redis are `ok`;
3. POST a project with `X-Tenant-ID: smoke-tenant`;
4. POST an empty run for that project;
5. GET the run and assert `status == "INTAKE"` and `version == 1`;
6. GET `http://localhost:3000` and assert the page contains `AI Stack Architect`;
7. print IDs and statuses only, never connection strings or response headers.

- [ ] **Step 6: Run the contract test and Compose smoke test**

Run:

```bash
uv run pytest tests/smoke/test_compose_contract.py -v -m smoke
docker compose config --quiet
docker compose up --build -d --wait
uv run python scripts/smoke.py
docker compose down
```

Expected: contract test PASS, Compose config exits `0`, all services become healthy, and smoke script prints `project=created run=INTAKE web=ok`. Named PostgreSQL volume is preserved by ordinary `docker compose down`.

- [ ] **Step 7: Commit container support**

```bash
git add apps/api/Dockerfile apps/web/Dockerfile compose.yaml scripts/smoke.py tests/smoke pyproject.toml uv.lock
git commit -m "feat: add reproducible local stack"
```

---

### Task 6: CI Gates and Phase 0 Runbook

**Files:**
- Create: `.github/workflows/ci.yml`
- Create: `README.md`
- Modify: `docs/architecture-visuals/README.md`

**Interfaces:**
- Consumes: all Phase 0 test and build commands.
- Produces: repeatable pull-request gates and a ten-minute local demo path.

- [ ] **Step 1: Write the CI workflow**

Create `.github/workflows/ci.yml` with two jobs on pull requests and pushes to `main`:

```yaml
name: ci

on:
  pull_request:
  push:
    branches: [main]

jobs:
  python:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
        with:
          python-version: "3.12"
          enable-cache: true
      - run: uv sync --frozen --all-packages
      - run: uv run pytest tests/unit -v
      - run: uv run pytest tests/integration -v -m integration
      - run: uv run pytest tests/smoke/test_compose_contract.py -v -m smoke

  web:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: pnpm/action-setup@v4
        with:
          run_install: false
      - uses: actions/setup-node@v4
        with:
          node-version: "22"
          cache: pnpm
      - run: pnpm install --frozen-lockfile
      - run: pnpm test:web -- --run
      - run: pnpm typecheck:web
      - run: pnpm build:web
```

Pin action major versions as shown and let Dependabot or an explicit maintenance task review upgrades; never silently advance CI actions while implementing a feature.

- [ ] **Step 2: Write the Phase 0 runbook**

Create `README.md` with these exact sections:

```markdown
# AI Stack Architect

## What Phase 0 proves
## Architecture and design links
## Prerequisites
## Start in under 10 minutes
## Create a project and empty run
## Run tests
## Stop services and preserve data
## Troubleshooting
## Phase roadmap
```

The start path is:

```bash
cp .env.example .env
docker compose up --build -d --wait
uv run python scripts/smoke.py
```

Include curl examples for project creation and starting a run, both with `X-Tenant-ID`. Explain that Phase 0 stops at `INTAKE`, that LangGraph begins in Phase 1, and that `docker compose down -v` removes local PostgreSQL data and must be used only when the user intentionally wants a clean database.

- [ ] **Step 3: Link the runbook from the architecture archive**

Add a `Project runbook` entry to `docs/architecture-visuals/README.md` pointing to `../../README.md`. Do not modify the visual design files.

- [ ] **Step 4: Run the complete Phase 0 verification matrix**

Run:

```bash
uv lock --check
uv run pytest tests/unit -v
uv run pytest tests/integration -v -m integration
uv run pytest tests/smoke/test_compose_contract.py -v -m smoke
pnpm install --frozen-lockfile
pnpm test:web -- --run
pnpm typecheck:web
pnpm build:web
docker compose config --quiet
docker compose up --build -d --wait
uv run python scripts/smoke.py
docker compose down
```

Expected: every command exits `0`; all tests pass; the production web build succeeds; Compose becomes healthy; smoke output confirms `project=created run=INTAKE web=ok`.

- [ ] **Step 5: Review for secret and artifact leakage**

Run:

```bash
git status --short
git diff --check
git grep -n -E "(BEGIN (RSA|OPENSSH|EC) PRIVATE KEY|api[_-]?key\s*=|password\s*=)" -- ':!pnpm-lock.yaml' ':!uv.lock' ':!compose.yaml' ':!.env.example'
```

Expected: only intended Phase 0 files are pending, `git diff --check` is clean, and the scan returns no matches after excluding lock files and the two documented local-development configuration files.

- [ ] **Step 6: Commit CI and documentation**

```bash
git add .github/workflows/ci.yml README.md docs/architecture-visuals/README.md
git commit -m "docs: add phase zero runbook and ci gates"
```

- [ ] **Step 7: Record the Phase 0 handoff**

Run:

```bash
git log --oneline --decorate -6
git status --short
```

Expected: six focused Phase 0 commits are visible and the working tree is clean. Record the exact test counts and smoke result in the task handoff; do not claim Phase 1 behavior.

---

## Phase 0 Completion Criteria

- A clean machine with Docker, Python 3.12, uv, Node 22, and pnpm can start the stack from the committed lock files.
- `GET /api/health/live` returns `200 {"status":"ok"}`.
- `GET /api/health/ready` returns `200` only when PostgreSQL and Redis are reachable; otherwise it returns `503` with per-dependency status.
- A tenant-scoped project can be created and read.
- An empty tenant-scoped run can be created and read with `status=INTAKE` and `version=1`.
- Cross-tenant reads behave as not found.
- PostgreSQL persists projects and runs; Redis contains no project or run facts.
- The browser flow creates a project, starts a run, and displays `INTAKE`.
- Unit, integration, migration, frontend, typecheck, build, Compose contract, and vertical-slice smoke checks all pass.
- No Phase 1 orchestration, Agent logic, RAG, capacity calculation, solution generation, or approvals are implemented.

## Next Plan Boundary

After this plan passes, create `docs/superpowers/plans/2026-08-25-ai-stack-architect-phase-1-requirements-state-machine.md`. It will add `RequirementSpec`, Requirement Analyst, LangGraph state transitions, PostgreSQL checkpoints, clarification pause/resume, and optimistic concurrency without changing the Phase 0 HTTP contracts.
