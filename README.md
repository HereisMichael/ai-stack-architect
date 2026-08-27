# AI Stack Architect

> 面向 AI 解决方案架构师 / 售前 SA 的企业级 RAG 与 Agent 架构决策作品。

AI Stack Architect 从业务目标、数据边界、SLO、预算和技术约束出发，比较公有 MaaS、私有化和混合云方案，并用证据、容量计算、质量门和 Benchmark 解释每一个架构结论。

[![Python 3.12](https://img.shields.io/badge/Python-3.12-276EF1?style=flat-square)](pyproject.toml)
[![Node.js 24](https://img.shields.io/badge/Node.js-24-0E8F78?style=flat-square)](apps/web/package.json)
[![Phase 0](https://img.shields.io/badge/Phase%200-CLOSED-0D1B2A?style=flat-square)](docs/review/phase-0-adjudicated-changes.md)
[![Architecture](https://img.shields.io/badge/Architecture-Trace%20Blueprint-F29D38?style=flat-square)](docs/architecture-visuals/ai-stack-architect-starting-design.html)

![AI Stack Architect Trace Blueprint](docs/architecture-visuals/assets/ai-stack-architect-blueprint.svg)

当前仓库完成的是阶段 0：工程骨架与可运行闭环。

## 系统架构

控制平面通过受控状态图推进需求、证据、容量和方案决策；客户方案平面使用同一组业务约束，从 SaaS、PaaS、MaaS、IaaS 四层固定比较三类部署方式。

![AI Stack Architect 系统架构与端到端数据流](docs/architecture-visuals/assets/ai-stack-architect-architecture.svg)

| 决策切面 | 项目回答的问题 |
|---|---|
| SaaS | 谁使用、如何协作、租户和权限如何划分、SLA 如何兑现？ |
| PaaS | Agent、RAG、API、数据、缓存、可观测性和 CI/CD 如何组合？ |
| MaaS | 生成模型、Embedding、Reranker、路由、限流和 Eval 如何选择？ |
| IaaS | GPU/NPU/CPU、Kubernetes、网络、存储、高可用和容灾如何规划？ |

## 阶段 0 证明了什么

阶段 0 已经具备以下模块：

- 与 Web 框架和数据库框架解耦的 `Project`、`AgentRun` 领域模型与 Repository 契约；
- PostgreSQL/pgvector 表结构、Alembic 迁移、异步 SQLAlchemy Repository，以及数据库级复合租户约束；
- Redis 与 PostgreSQL 就绪检查；
- FastAPI 项目创建、项目读取、空 Run 启动、Run 状态读取接口；
- Next.js Trace Blueprint Workbench；
- PostgreSQL、Redis、API、Web 四服务 Docker Compose；
- Python、Web、Compose 三层 CI 门禁；
- 单元、真实 PostgreSQL 集成、前端组件、构建契约与端到端 Smoke 测试。

阶段 0 的 Run 固定停在 `INTAKE`。LangGraph、需求澄清、RAG、容量工具和多阶段状态迁移从阶段 1 开始实现。

## 架构与设计链接

- [Trace Blueprint 高清项目总览](docs/architecture-visuals/assets/ai-stack-architect-blueprint.svg)
- [系统架构与端到端数据流](docs/architecture-visuals/assets/ai-stack-architect-architecture.svg)
- [已通过的完整设计规格](docs/superpowers/specs/2026-08-25-ai-stack-architect-design.md)
- [阶段 0 实现计划](docs/superpowers/plans/2026-08-25-ai-stack-architect-phase-0-foundation.md)
- [阶段 0 代码实现逻辑与学习导读](docs/learning/phase-0-code-walkthrough.md)
- [Trace Blueprint 项目起始设计图](docs/architecture-visuals/ai-stack-architect-starting-design.html)
- [视觉设计归档](docs/architecture-visuals/README.md)

## 前置条件

- Python 3.12；
- [uv](https://docs.astral.sh/uv/)；
- Node.js 24；
- pnpm 11；
- Docker Desktop，包含 Docker Compose；
- 建议至少预留 4 GB 内存和 5 GB 磁盘空间用于首次镜像构建。

项目不会要求真实云账号、模型密钥或外部写权限。`.env.example` 只包含本地开发配置；真实 `.env` 已被 Git 忽略。

## 安全边界现状

阶段 0 是本机学习与面试演示环境，不是生产级多租户服务：它尚未实现登录、RBAC、SSO、正式密钥管理和网关鉴权。Compose 不向宿主机发布 PostgreSQL/Redis，Workbench 与 API 默认只绑定 `127.0.0.1`，避免把固定的本地开发凭据和未认证接口暴露到局域网。

阶段 0 的租户身份完全信任每个请求中由客户端自报的 `X-Tenant-ID`。任何能够访问 API 的调用方都可以声明任意租户标识，因此该请求头只用于本地演示租户隔离，不代表生产认证或可信的操作者身份。完整约束见[设计规格 §13.3](docs/superpowers/specs/2026-08-25-ai-stack-architect-design.md#133-安全边界)；引入人工澄清或 HITL 前必须先满足[阶段 1 身份前置项](docs/review/phase-1-preconditions.md#p1-3-中hitl-语义不得建立在无认证的租户头上)。

## 十分钟内启动

PowerShell：

```powershell
Copy-Item .env.example .env
docker compose up --build --detach --wait
uv run python scripts/smoke.py
```

Bash：

```bash
cp .env.example .env
docker compose up --build --detach --wait
uv run python scripts/smoke.py
```

Smoke 成功后打开：

- Workbench：<http://localhost:3000>
- API 文档：<http://localhost:8000/docs>
- API 就绪检查：<http://localhost:8000/api/health/ready>

如果 Docker Desktop 已启动但终端找不到 `docker`，请先确认 Docker Desktop 的命令行工具已加入 PATH。本项目开发机也可以使用放在 `.tools/docker/` 下的本地 Compose 可执行文件；该目录不会提交到 Git。

## 创建项目和空 Run

在 Workbench 中填写租户标识与项目名称，点击“创建项目并启动运行”即可完成完整流程。

也可以直接调用 API。以下 Bash 示例中的两个修改请求都显式携带相同的 `X-Tenant-ID`：

```bash
PROJECT=$(curl --silent --request POST http://localhost:8000/api/projects \
  --header 'Content-Type: application/json' \
  --header 'X-Tenant-ID: demo-tenant' \
  --data '{"name":"企业 RAG 架构"}')

PROJECT_ID=$(printf '%s' "$PROJECT" | python -c "import json,sys; print(json.load(sys.stdin)['project_id'])")

curl --silent --request POST "http://localhost:8000/api/projects/$PROJECT_ID/runs" \
  --header 'X-Tenant-ID: demo-tenant'
```

返回的 Run 应满足：

```json
{
  "status": "INTAKE",
  "version": 1
}
```

实际响应还包含 `run_id`、`project_id`、`tenant_id` 和 UTC 时间。

## 运行测试

Python 单元、集成与 Compose 契约：

```bash
uv sync --frozen --all-packages
uv run pytest tests/unit -v
uv run pytest tests/integration -v -m integration
uv run pytest tests/smoke/test_compose_contract.py -v -m smoke
```

集成测试使用 Testcontainers 启动临时 PostgreSQL，需要 Docker Desktop 正在运行。

Web 测试、类型检查与生产构建：

```bash
pnpm install --frozen-lockfile
pnpm test:web
pnpm typecheck:web
pnpm build:web
```

四服务端到端检查：

```bash
docker compose config --quiet
docker compose up --build --detach --wait
uv run python scripts/smoke.py
```

## 停止服务并保留数据

停止并移除容器，但保留 PostgreSQL 数据卷：

```bash
docker compose down
```

仅在明确需要一个全新的本地数据库时使用：

```bash
docker compose down --volumes
```

`--volumes` 会删除本项目 Compose 管理的本地 PostgreSQL 数据，不能用于普通停止流程。

## 故障排查

### API 一直未就绪

```bash
docker compose ps
docker compose logs api postgres redis
```

API 会先执行 Alembic 迁移，再启动服务；PostgreSQL 或 Redis 未健康时，API 不会进入健康状态。

### Docker Hub 拉取出现 EOF 或 TLS 错误

先确认代理端口确实可用，并检查 Docker Desktop 的代理设置。Codex 的 `HTTP_PROXY`/`HTTPS_PROXY` 不会自动替代 Docker Desktop 引擎代理。不要把代理凭据、完整连接串或 `.env` 内容粘贴进日志和 Issue。

### 端口被占用

可以在 `.env` 中增加非敏感端口覆盖：

```dotenv
API_PORT=18000
WEB_PORT=13000
```

PostgreSQL 与 Redis 只在 Compose 内部网络通信，不发布宿主机端口。如果修改 API 或 Web 对外端口，还要同步调整 `WEB_ORIGIN`、`NEXT_PUBLIC_API_BASE_URL` 和 Smoke 地址；两个用户界面端口仍只绑定本机回环地址。

### Web 显示“服务未就绪”

直接访问 <http://localhost:8000/api/health/ready>。如果返回 503，根据 `checks` 中的 `postgres`/`redis` 状态检查对应容器；响应不会暴露连接串或内部异常。

## 阶段路线图

1. 阶段 0：工程骨架与可运行闭环；
2. 阶段 1：需求建模、LangGraph 状态机、澄清与恢复；
3. 阶段 2：知识导入、混合检索、Evidence Snapshot 与引用校验；
4. 阶段 3：显存、KV Cache、吞吐、节点、兼容性和 TCO 工具；
5. 阶段 4：公有 MaaS、私有化、混合云三方案、质量门与 HITL；
6. 阶段 5：完整 Workbench、SSE、Trace、证据和报告；
7. 阶段 6：40 场景 Benchmark、回归、安全与发布门禁。

每个阶段都会同步更新[中文代码导读](docs/learning/phase-0-code-walkthrough.md)，记录模块目的、实现技巧、依赖连接、测试证据与面试表达。
