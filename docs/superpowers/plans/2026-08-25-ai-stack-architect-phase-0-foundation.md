# AI Stack Architect 阶段 0 工程基础实施计划

> **供执行 Agent 使用：** 必须使用 `superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans`，逐任务执行本计划。使用复选框（`- [ ]`）跟踪步骤状态。

**目标：** 建立可运行的 Monorepo 基础，使用户能够创建项目、启动状态为 `INTAKE` 的空运行、查看运行状态，并验证 API、PostgreSQL、Redis、Web、数据库迁移、Compose 和 CI 的健康状态。

**架构：** 当前目录作为仓库根目录。Python 包采用 `uv` 工作区和 `src/` 布局；FastAPI 暴露 HTTP 接口，并依赖由异步 SQLAlchemy 实现的领域 Repository 端口。Next.js 通过类型化 API 客户端和 TanStack Query 提供最小的 SA Workbench 垂直切片。PostgreSQL 是事实数据源；阶段 0 中 Redis 仅用于就绪检查，不存储领域事实。

**技术栈：** Python 3.12、uv、FastAPI、Pydantic v2、异步 SQLAlchemy、Alembic、asyncpg、redis-py、PostgreSQL/pgvector、Redis、Node.js 24、Next.js、React、TypeScript、pnpm、TanStack Query、pytest、pytest-asyncio、Testcontainers、Vitest、Testing Library、Docker Compose、GitHub Actions。

**实现偏离记录：** 原计划草案采用 Node.js 22；实现时（2026-08）统一选择当时的稳定版 Node.js 24，CI、Dockerfile 与类型依赖均按 24 锁定。本计划现已回写为实际版本。

**规格：** `docs/superpowers/specs/2026-08-25-ai-stack-architect-design.md`

## 全局约束

- 使用 Python `3.12`；所有 Python 包采用 `src/` 布局。
- 在仓库初始化阶段统一解析依赖，提交 `uv.lock` 和 `pnpm-lock.yaml`，禁止无上限的依赖声明。
- PostgreSQL 是事实数据源；Redis 只能保存短生命周期的缓存、事件和锁状态。
- 领域对象以类型化 Pydantic 模型跨模块传递，不接受无约束字典。
- 阶段 0 只启动状态为 `INTAKE` 的空运行；LangGraph 编排从阶段 1 开始，本阶段不引入。
- 所有修改型 API 都必须包含租户作用域和版本；响应暴露整数 `version`，为后续乐观锁做准备。
- MVP 工具和集成保持只读；阶段 0 不得创建或修改外部云资源。
- 日志和 Trace 不得包含原始密钥、凭据或敏感用户内容。
- Web 客户端不得直接连接 PostgreSQL 或 Redis，只能调用 FastAPI。
- 所有代码变更遵循 Red-Green-Refactor，并以聚焦的提交结束。
- 持续更新 `docs/learning/phase-0-code-walkthrough.md`，记录 Red/Green 证据、代码路径、设计推理和面试表达。

## 阶段 0 文件结构

```text
.
├── .env.example                         # 非敏感本地配置契约
├── .gitignore
├── .python-version                      # 固定 Python 3.12
├── package.json                         # 根目录 pnpm 命令
├── pnpm-workspace.yaml
├── pyproject.toml                       # uv workspace and Python test configuration
├── compose.yaml                         # PostgreSQL、Redis、API 和 Web
├── apps/
│   ├── api/
│   │   ├── Dockerfile
│   │   ├── pyproject.toml
│   │   └── src/ai_stack_api/
│   │       ├── config.py                # 环境配置
│   │       ├── dependencies.py          # Repository 与健康检查依赖
│   │       ├── main.py                  # FastAPI 应用工厂与生命周期
│   │       └── routes/
│   │           ├── health.py            # 存活与就绪检查
│   │           ├── projects.py          # 创建/读取项目
│   │           └── runs.py              # 启动/读取空 Run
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
├── scripts/smoke.py                     # 干净环境垂直切片验证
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

### 任务 1：仓库基础与领域契约

**文件：**
- 新建：`.gitignore`
- 新建：`.python-version`
- 新建：`.env.example`
- 新建：`pyproject.toml`
- 新建：`packages/domain/pyproject.toml`
- 新建：`packages/domain/src/ai_stack_domain/project.py`
- 新建：`packages/domain/src/ai_stack_domain/run.py`
- 新建：`packages/domain/src/ai_stack_domain/ports.py`
- 新建：`packages/domain/src/ai_stack_domain/__init__.py`
- 测试：`tests/unit/domain/test_models.py`
- 生成：`uv.lock`
- 新建：`docs/learning/phase-0-code-walkthrough.md`

**接口：**
- 输入依赖：不依赖应用代码，只依赖 Python 3.12 和 uv。
- 输出能力：`ProjectCreate`、`Project`、`new_project()`、`RunStatus`、`AgentRun`、`new_run()`、`ProjectRepository` 和 `RunRepository`。

- [ ] **步骤 1：初始化版本控制和 Python 工作区**

运行：

```bash
git init -b main
```

创建 `.python-version`：

```text
3.12
```

创建根目录 `pyproject.toml`：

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

创建 `.gitignore`，忽略 `.env`、`.venv/`、`__pycache__/`、`.pytest_cache/`、`.next/`、`node_modules/`、`coverage/`、`dist/` 和本地数据库产物。创建 `.env.example`，其中只允许出现非敏感占位配置：

```dotenv
DATABASE_URL=postgresql+asyncpg://architect:architect@postgres:5432/architect
REDIS_URL=redis://redis:6379/0
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

- [ ] **步骤 2：创建领域包元数据**

创建 `packages/domain/pyproject.toml`：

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

运行 `uv lock`，再运行 `uv sync --all-packages --dev`，并提交生成的精确锁文件。不得手动修改 `uv.lock`。

- [ ] **步骤 3：编写失败的领域测试**

创建 `tests/unit/domain/test_models.py`：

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

- [ ] **步骤 4：运行测试并确认 Red 状态**

运行：

```bash
uv run pytest tests/unit/domain/test_models.py -v
```

预期：导入阶段失败，因为 `ai_stack_domain` 尚未实现。

- [ ] **步骤 5：实现 Project 与 Run 契约**

创建 `project.py`：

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

创建 `run.py`：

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

创建 `ports.py`：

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

从 `ai_stack_domain/__init__.py` 导出所有公共名称。

- [ ] **步骤 6：运行领域测试并确认 Green 状态**

运行：

```bash
uv run pytest tests/unit/domain/test_models.py -v
```

预期：`4 passed`。

- [ ] **步骤 7：提交领域基础**

```bash
git add .gitignore .python-version .env.example pyproject.toml uv.lock packages/domain tests/unit/domain
git commit -m "feat: add phase zero domain contracts"
```

---

### 任务 2：PostgreSQL 持久化、数据库迁移与 Redis 健康检查

**文件：**
- 新建：`packages/persistence/pyproject.toml`
- 新建：`packages/persistence/alembic.ini`
- 新建：`packages/persistence/migrations/env.py`
- 新建：`packages/persistence/migrations/versions/0001_phase0.py`
- 新建：`packages/persistence/src/ai_stack_persistence/database.py`
- 新建：`packages/persistence/src/ai_stack_persistence/models.py`
- 新建：`packages/persistence/src/ai_stack_persistence/repositories.py`
- 新建：`packages/persistence/src/ai_stack_persistence/health.py`
- 新建：`packages/persistence/src/ai_stack_persistence/__init__.py`
- 测试支持：`tests/integration/conftest.py`
- 测试：`tests/integration/test_repositories.py`
- 测试：`tests/integration/test_migrations.py`
- 修改：`uv.lock`

**接口：**
- 输入依赖：任务 1 提供的 `Project`、`AgentRun`、`ProjectRepository` 和 `RunRepository`。
- 输出能力：`Database`、`ProjectRow`、`AgentRunRow`、`SqlAlchemyProjectRepository`、`SqlAlchemyRunRepository` 和 `InfrastructureHealth.check()`。

- [ ] **步骤 1：添加持久化包和锁定依赖**

创建 `packages/persistence/pyproject.toml`：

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

将 `packages/persistence` 加入根目录的 `[tool.uv.workspace].members`，运行 `uv lock`，并随本任务提交更新后的锁文件。

- [ ] **步骤 2：创建隔离的 PostgreSQL Fixture**

创建 `tests/integration/conftest.py`，让 Repository 测试和迁移测试共享一个已完成迁移的 Testcontainers 数据库：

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

- [ ] **步骤 3：编写失败的 Repository 集成测试**

创建 `tests/integration/test_repositories.py`，使用共享的 `database` Fixture 测试以下行为：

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

- [ ] **步骤 4：编写失败的迁移契约测试**

创建 `tests/integration/test_migrations.py`：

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

将 `psycopg[binary]>=3,<4` 加入根目录开发依赖组，因为测试中的 Alembic 与数据库结构检查采用同步方式运行。

- [ ] **步骤 5：运行持久化测试并确认 Red 状态**

运行：

```bash
uv run pytest tests/integration/test_repositories.py tests/integration/test_migrations.py -v -m integration
```

预期：测试失败，因为持久化模块和迁移配置尚不存在。

- [ ] **步骤 6：实现数据库连接和 ORM 模型**

创建 `database.py`：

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

在 `models.py` 中创建声明式 `ProjectRow` 和 `AgentRunRow`，严格遵循以下字段契约：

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

- [ ] **步骤 7：实现带租户作用域的 Repository**

在 `repositories.py` 中创建 `SqlAlchemyProjectRepository` 和 `SqlAlchemyRunRepository`。把 ORM 行映射为不可变领域模型，并确保每个 `get()` 条件同时包含对象 ID 和 `tenant_id`：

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

以相同的“ID + 租户”条件实现 `SqlAlchemyRunRepository`；存在数据行时返回 `AgentRun.model_validate(row, from_attributes=True)`。

- [ ] **步骤 8：实现数据库迁移和基础设施健康检查**

创建以 `packages/persistence` 为根目录的 Alembic 配置。迁移 `0001_phase0.py` 必须先创建 `projects`，再创建 `agent_runs`，同时创建租户 ID 索引、外键和状态检查约束；降级操作按相反顺序执行。

创建 `health.py`：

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

阶段 0 的该探针不得记录连接 URL 或捕获到的异常内容。

- [ ] **步骤 9：运行持久化测试并确认 Green 状态**

运行：

```bash
uv run pytest tests/integration/test_repositories.py tests/integration/test_migrations.py -v -m integration
```

预期：Repository 测试和迁移测试全部通过。

- [ ] **步骤 10：提交持久化实现**

```bash
git add pyproject.toml uv.lock packages/persistence tests/integration
git commit -m "feat: add postgres persistence foundation"
```

---

### 任务 3：FastAPI 健康检查、项目与空运行接口

**文件：**
- 新建：`apps/api/pyproject.toml`
- 新建：`apps/api/src/ai_stack_api/config.py`
- 新建：`apps/api/src/ai_stack_api/dependencies.py`
- 新建：`apps/api/src/ai_stack_api/main.py`
- 新建：`apps/api/src/ai_stack_api/routes/health.py`
- 新建：`apps/api/src/ai_stack_api/routes/projects.py`
- 新建：`apps/api/src/ai_stack_api/routes/runs.py`
- 新建：各包的 `__init__.py`
- 测试：`tests/unit/api/test_routes.py`
- 修改：`uv.lock`

**接口：**
- 输入依赖：任务 1 的领域工厂和 Repository 端口，以及任务 2 的 `Database`、SQLAlchemy Repository 和 `InfrastructureHealth`。
- 输出能力：`create_app() -> FastAPI`，以及 `/api` 下的阶段 0 HTTP 契约。

- [ ] **步骤 1：添加 API 包依赖**

创建 `apps/api/pyproject.toml`：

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

创建包后，将 `apps/api` 加入根目录的 `[tool.uv.workspace].members`，然后运行 `uv lock`。

- [ ] **步骤 2：使用 Fake 编写失败的 API 路由测试**

创建 `tests/unit/api/test_routes.py`。实现满足 `ProjectRepository`、`RunRepository` 契约的内存 Fake，以及带异步 `check()` 方法的健康探针 Fake；覆盖 `create_app()` 返回应用中的依赖。

测试完整契约：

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

还要测试以下情况：任一依赖报告 `error` 时，就绪接口返回 HTTP `503` 和 `status="not_ready"`；缺少 `X-Tenant-ID` 时返回 `422`；项目不存在时返回 `404`；为其他租户的项目启动 Run 时返回 `404`。

- [ ] **步骤 3：运行 API 测试并确认 Red 状态**

运行：

```bash
uv run --package ai-stack-api pytest tests/unit/api/test_routes.py -v
```

预期：测试失败，因为 `ai_stack_api` 尚不存在。

- [ ] **步骤 4：实现配置和依赖注入**

创建 `config.py`：

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://architect:architect@localhost:5432/architect"
    redis_url: str = "redis://localhost:6379/0"
```

在 `dependencies.py` 中定义一个按请求缓存的 Session 依赖，使同时需要两个 Repository 的路由仍然使用同一个事务：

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

FastAPI 在单次请求内缓存 `database_session`，成功时提交、异常时回滚，并且不向路由处理函数暴露 Session。增加一个全空白租户请求头的测试，预期 HTTP `422`。

- [ ] **步骤 5：实现健康检查路由**

创建 `routes/health.py`：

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

- [ ] **步骤 6：实现项目和 Run 路由**

请求模型只包含 `name`；`tenant_id` 必须且只能来自请求头。路由签名和响应如下：

```python
POST /api/projects                         -> 201 Project
GET  /api/projects/{project_id}            -> 200 Project | 404
POST /api/projects/{project_id}/runs       -> 201 AgentRun | 404
GET  /api/runs/{run_id}                    -> 200 AgentRun | 404
```

`POST /api/projects` 构造 `ProjectCreate(tenant_id=header, name=body.name)`，调用 `new_project()`，完成持久化后返回模型。启动 Run 时，先加载租户作用域内的项目，再调用 `new_run(project.project_id, tenant_id=project.tenant_id)`。

- [ ] **步骤 7：实现应用工厂和生命周期**

在 `main.py` 中实现异步生命周期：创建 `Database`、Redis 和 `InfrastructureHealth`，保存到 `app.state`，并在关闭时释放 Redis 与数据库引擎。`create_app()` 在 `/api` 下注册所有路由，并把标题设置为 `AI Stack Architect API`。

暴露以下入口：

```python
app = create_app()


def run() -> None:
    uvicorn.run("ai_stack_api.main:app", host="0.0.0.0", port=8000, reload=False)
```

- [ ] **步骤 8：运行 API 测试并确认 Green 状态**

运行：

```bash
uv run --package ai-stack-api pytest tests/unit/api/test_routes.py -v
```

预期：所有路由测试通过。

- [ ] **步骤 9：运行全部 Python 测试**

运行：

```bash
uv run pytest tests/unit -v
uv run pytest tests/integration -v -m integration
```

预期：所有单元测试和集成测试通过。

- [ ] **步骤 10：提交 API 垂直切片**

```bash
git add apps/api tests/unit/api uv.lock
git commit -m "feat: add project and run api"
```

---

### 任务 4：Next.js SA Workbench 垂直切片

**文件：**
- 新建：`package.json`
- 新建：`pnpm-workspace.yaml`
- 新建：`apps/web/package.json`
- 新建：标准 Next.js TypeScript 配置文件
- 新建：`apps/web/src/app/layout.tsx`
- 新建：`apps/web/src/app/page.tsx`
- 新建：`apps/web/src/app/providers.tsx`
- 新建：`apps/web/src/features/projects/workbench.tsx`
- 新建：`apps/web/src/lib/api.ts`
- 新建：`apps/web/src/test/setup.ts`
- 测试：`apps/web/src/lib/api.test.ts`
- 测试：`apps/web/src/features/projects/workbench.test.tsx`
- 生成：`pnpm-lock.yaml`

**接口：**
- 输入依赖：任务 3 提供的阶段 0 HTTP 接口。
- 输出能力：`PhaseZeroApi`、`ApiClient`、`ProjectDto`、`AgentRunDto`，以及“健康检查 → 创建项目 → 启动 Run → 显示 `INTAKE`”的浏览器流程。

- [ ] **步骤 1：创建并锁定前端工作区**

创建 `pnpm-workspace.yaml`：

```yaml
packages:
  - apps/web
```

创建根目录 `package.json`：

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

创建 `apps/web/package.json`，由 pnpm 解析精确版本并提交到 `pnpm-lock.yaml`。运行依赖包括 `next`、`react`、`react-dom`、`@tanstack/react-query`；开发依赖包括 TypeScript、React/Node 类型、Vitest、jsdom、Testing Library React、Testing Library user-event 和 jest-dom。提交的清单中不得使用 `latest`。

- [ ] **步骤 2：编写失败的 API 客户端测试**

创建 `apps/web/src/lib/api.test.ts`：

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

- [ ] **步骤 3：编写失败的 Workbench 测试**

创建 `workbench.test.tsx`：每个测试使用全新的 `QueryClient`，并注入 Fake `ApiClient`：

```typescript
it("creates a project, starts a run, and reveals the intake trace", async () => {
  const user = userEvent.setup();
  const api = createApi();
  renderWithQueryClient(<Workbench api={api} />);

  await user.clear(screen.getByLabelText("租户标识"));
  await user.type(screen.getByLabelText("租户标识"), "tenant-a");
  await user.type(screen.getByLabelText("项目名称"), "企业 RAG 架构");
  await user.click(screen.getByRole("button", { name: "创建项目并启动运行" }));

  expect(await screen.findByText("企业 RAG 架构")).toBeInTheDocument();
  expect(screen.getByRole("status", { name: "运行状态：INTAKE" }))
    .toHaveTextContent("INTAKE");
  expect(api.startRun).toHaveBeenCalledWith(
    "tenant-a",
    "11111111-1111-4111-8111-111111111111",
  );
});
```

还要测试：浏览器原生必填约束阻止空表单提交；API 失败时，界面显示简洁且可操作的错误，不暴露原始响应内容。

- [ ] **步骤 4：运行前端测试并确认 Red 状态**

运行：

```bash
pnpm test:web -- --run
```

预期：测试失败，因为 `ApiClient` 和 `Workbench` 尚不存在。

- [ ] **步骤 5：实现类型化 API 客户端**

创建 `api.ts`，严格定义以下 DTO 和方法：

```typescript
export type DependencyStatus = "ok" | "error";

export type HealthDto = {
  status: "ready" | "not_ready";
  checks: { postgres: DependencyStatus; redis: DependencyStatus };
};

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
  getHealth(): Promise<HealthDto>;
  createProject(tenantId: string, name: string): Promise<ProjectDto>;
  startRun(tenantId: string, projectId: string): Promise<AgentRunDto>;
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

  getHealth(): Promise<HealthDto> {
    return this.request("/api/health/ready");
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

}

export const defaultApiClient = new ApiClient(
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000",
);
```

客户端主动把失败转换为只包含状态码的 `ApiError`，绝不把不可信的响应正文复制到 UI 文本中。

`PhaseZeroApi` 是 Workbench 与测试 Fake 共用的接口，只保留阶段 0 真实调用方使用的 `getHealth/createProject/startRun`。运行状态读取与恢复接口由阶段 1 的真实消费者决定，不在本阶段预埋 `getRun()`、同义 `readiness()` 或其他透传方法。

- [ ] **步骤 6：实现 Providers 和 Workbench**

创建仅在客户端运行的 `Providers` 组件，并保持一个稳定的 `QueryClient`。`Workbench` 接收 `api: PhaseZeroApi = defaultApiClient`，使测试 Fake 可以按结构类型赋值；本地表单状态只保存租户和名称，并使用一个 `useMutation` 依次创建项目、再使用返回的项目 ID 启动 Run。

Workbench 采用经用户确认的单按钮「创建项目并启动运行」，减少演示步骤；按顺序渲染 API 就绪状态、项目表单、合并后的创建与启动操作、项目/Run 摘要和运行状态。阶段 0 的样式保持精简；复用 Trace Blueprint 的视觉语言，但不构建完整生产级设计系统。

- [ ] **步骤 7：实现 App Router 入口**

`layout.tsx` 导出标题为 `AI Stack Architect` 的元数据，并使用 `Providers` 包裹子组件。`page.tsx` 渲染标题、阶段 0 说明和 `<Workbench />`。在 `api.ts` 中只读取一次 `NEXT_PUBLIC_API_BASE_URL`，本地开发默认值为 `http://localhost:8000`。

- [ ] **步骤 8：运行测试、类型检查和构建**

运行：

```bash
pnpm test:web -- --run
pnpm typecheck:web
pnpm build:web
```

预期：所有测试通过，TypeScript 以 `0` 退出，Next.js 生产构建也以 `0` 退出。

- [ ] **步骤 9：提交 Workbench 垂直切片**

```bash
git add package.json pnpm-workspace.yaml pnpm-lock.yaml apps/web
git commit -m "feat: add phase zero sa workbench"
```

---

### 任务 5：Docker Compose 与干净环境 Smoke 测试

**文件：**
- 新建：`apps/api/Dockerfile`
- 新建：`apps/web/Dockerfile`
- 新建：`compose.yaml`
- 新建：`scripts/smoke.py`
- 测试：`tests/smoke/test_compose_contract.py`

**接口：**
- 输入依赖：任务 3–4 提供的 API 和 Web 进程。
- 输出能力：可复现的四服务本地环境，以及可执行的端到端 Smoke 检查。

- [ ] **步骤 1：编写失败的 Compose 契约测试**

将 `pyyaml` 加入根目录开发依赖组，并创建 `tests/smoke/test_compose_contract.py`：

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

- [ ] **步骤 2：运行 Compose 契约测试并确认 Red 状态**

运行：

```bash
uv run pytest tests/smoke/test_compose_contract.py -v -m smoke
```

预期：测试失败，因为 `compose.yaml` 尚不存在。

- [ ] **步骤 3：实现面向生产的 Dockerfile**

API Dockerfile 使用 Python 3.12 slim 基础镜像，通过 `uv sync --frozen --no-dev --package ai-stack-api` 安装已锁定的 uv 工作区；容器命令先运行 Alembic，再启动 Uvicorn；暴露 `8000` 端口，并使用非 root 用户运行。

Web Dockerfile 通过 Corepack 使用 pnpm，以 `pnpm install --frozen-lockfile` 安装依赖并构建 Next.js；把 standalone 产物复制到最小运行阶段，暴露 `3000` 端口，并使用非 root 用户运行。

- [ ] **步骤 4：实现 Compose 服务**

创建包含以下内容的 `compose.yaml`：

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

Compose 中只允许出现本地开发凭据；生产密钥必须保留在外部。

- [ ] **步骤 5：实现垂直切片 Smoke 脚本**

仅使用 Python 标准库创建 `scripts/smoke.py`。脚本必须：

1. 最多轮询 `/api/health/ready` 90 秒；
2. 断言 PostgreSQL 和 Redis 状态均为 `ok`；
3. 使用 `X-Tenant-ID: smoke-tenant` 创建项目；
4. 为该项目创建一个空 Run；
5. 查询 Run，并断言 `status == "INTAKE"` 且 `version == 1`；
6. 请求 `http://localhost:3000`，并断言页面包含 `AI Stack Architect`；
7. 只打印 ID 和状态，不打印连接字符串或响应头。

- [ ] **步骤 6：运行契约测试和 Compose Smoke 测试**

运行：

```bash
uv run pytest tests/smoke/test_compose_contract.py -v -m smoke
docker compose config --quiet
docker compose up --build -d --wait
uv run python scripts/smoke.py
docker compose down
```

预期：契约测试通过，Compose 配置检查以 `0` 退出，所有服务进入健康状态，Smoke 脚本打印 `project=created run=INTAKE web=ok`。普通 `docker compose down` 会保留具名 PostgreSQL 数据卷。

- [ ] **步骤 7：提交容器支持**

```bash
git add apps/api/Dockerfile apps/web/Dockerfile compose.yaml scripts/smoke.py tests/smoke pyproject.toml uv.lock
git commit -m "feat: add reproducible local stack"
```

---

### 任务 6：CI 门禁与阶段 0 运行手册

**文件：**
- 新建：`.github/workflows/ci.yml`
- 新建：`README.md`
- 修改：`docs/architecture-visuals/README.md`

**接口：**
- 输入依赖：阶段 0 的全部测试和构建命令。
- 输出能力：可重复执行的 Pull Request 门禁，以及十分钟内可完成的本地演示路径。

- [ ] **步骤 1：编写 CI 工作流**

创建 `.github/workflows/ci.yml`，在 Pull Request 和推送到 `main` 时运行两个 Job：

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
          node-version: "24"
          cache: pnpm
      - run: pnpm install --frozen-lockfile
      - run: pnpm test:web -- --run
      - run: pnpm typecheck:web
      - run: pnpm build:web
```

按示例固定 Action 主版本，由 Dependabot 或明确的维护任务审查升级；实现功能时不得静默升级 CI Action。

- [ ] **步骤 2：编写阶段 0 运行手册**

创建 `README.md`，包含以下固定章节：

```markdown
# AI Stack Architect

## 阶段 0 证明了什么
## 架构与设计链接
## 前置条件
## 十分钟内启动
## 创建项目和空 Run
## 运行测试
## 停止服务并保留数据
## 故障排查
## 阶段路线图
```

启动流程如下：

```bash
cp .env.example .env
docker compose up --build -d --wait
uv run python scripts/smoke.py
```

提供使用 curl 创建项目和启动 Run 的示例，两者都必须包含 `X-Tenant-ID`。说明阶段 0 停止在 `INTAKE`，LangGraph 从阶段 1 开始；同时说明 `docker compose down -v` 会删除本地 PostgreSQL 数据，仅在用户明确需要干净数据库时使用。

- [ ] **步骤 3：从架构归档链接运行手册**

在 `docs/architecture-visuals/README.md` 中增加“项目运行手册”条目，指向 `../../README.md`。不得修改视觉设计文件。

- [ ] **步骤 4：运行完整的阶段 0 验证矩阵**

运行：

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

预期：每条命令都以 `0` 退出；所有测试通过；Web 生产构建成功；Compose 进入健康状态；Smoke 输出确认 `project=created run=INTAKE web=ok`。

- [ ] **步骤 5：检查密钥和构建产物泄漏**

运行：

```bash
git status --short
git diff --check
git grep -n -E "(BEGIN (RSA|OPENSSH|EC) PRIVATE KEY|api[_-]?key\s*=|password\s*=)" -- ':!pnpm-lock.yaml' ':!uv.lock' ':!compose.yaml' ':!.env.example'
```

预期：只有计划内的阶段 0 文件处于待提交状态；`git diff --check` 无问题；排除锁文件和两份已说明的本地开发配置后，扫描无匹配项。

- [ ] **步骤 6：提交 CI 和文档**

```bash
git add .github/workflows/ci.yml README.md docs/architecture-visuals/README.md
git commit -m "docs: add phase zero runbook and ci gates"
```

- [ ] **步骤 7：记录阶段 0 交接信息**

运行：

```bash
git log --oneline --decorate -6
git status --short
```

预期：可以看到聚焦的阶段 0 提交链，工作区保持干净。在任务交接中记录精确测试数量和 Smoke 结果，不得声称已实现阶段 1 行为。

---

## 阶段 0 完成标准

- 安装 Docker、Python 3.12、uv、Node.js 24 和 pnpm 的干净环境，可以通过已提交的锁文件启动整套系统。
- `GET /api/health/live` 返回 `200 {"status":"ok"}`。
- 只有 PostgreSQL 和 Redis 都可访问时，`GET /api/health/ready` 才返回 `200`；否则返回 `503` 和各依赖状态。
- 可以创建和读取带租户作用域的项目。
- 可以创建和读取空 Run，且 `status=INTAKE`、`version=1`。
- 跨租户读取表现为资源不存在。
- PostgreSQL 持久化项目与 Run；Redis 不保存项目或 Run 事实。
- 浏览器流程能够创建项目、启动 Run 并显示 `INTAKE`。
- 单元测试、集成测试、迁移测试、前端测试、类型检查、构建、Compose 契约和垂直切片 Smoke 检查全部通过。
- 不实现阶段 1 的编排、Agent 逻辑、RAG、容量计算、方案生成或审批。

## 下一计划边界

本计划通过后，创建 `docs/superpowers/plans/2026-08-25-ai-stack-architect-phase-1-requirements-state-machine.md`。下一计划将增加 `RequirementSpec`、Requirement Analyst、LangGraph 状态转换、PostgreSQL 检查点、澄清暂停/恢复和乐观并发控制，同时保持阶段 0 HTTP 契约不变。
