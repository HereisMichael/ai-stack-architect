# AI Stack Architect

> 面向 AI 解决方案架构师 / 售前 SA 的企业级 RAG 与 Agent 架构决策作品。

AI Stack Architect 从业务目标、数据边界、SLO、预算和技术约束出发，把自然语言需求转成可追溯、可恢复、可验证的架构决策输入。

[![Python 3.12](https://img.shields.io/badge/Python-3.12-276EF1?style=flat-square)](pyproject.toml)
[![Node.js 24](https://img.shields.io/badge/Node.js-24-0E8F78?style=flat-square)](apps/web/package.json)
[![Phase 1](https://img.shields.io/badge/Phase%201-CLOSED-0E8F78?style=flat-square)](docs/features/F001-phase-1-requirements-state-machine.md)
[![Policy](https://img.shields.io/badge/Requirement%20Policy-phase1--v1-55D893?style=flat-square)](tests/fixtures/phase1_requirement_cases.yaml)

![AI Stack Architect Trace Blueprint](docs/architecture-visuals/assets/ai-stack-architect-blueprint.svg)

阶段 1 已关闭：AC-01～AC-16、独立实现复核、正式 Compose 验收和最终 SHA `878c315` 的远端 CI 均已通过；关闭依据见[阶段 1 关闭记录](docs/superpowers/plans/2026-08-28-ai-stack-architect-phase-1-review-closeout.md)。

## 阶段 1 证明了什么

- 自然语言需求经入口脱敏后，由确定性 Mock Analyst 提取为不可变 `RequirementSpec`；
- `CriticalFieldPolicy` 只追问会改变方案、容量或部署边界的关键缺口；
- 公开状态只包含 `INTAKE`、`CLARIFY`、`RESEARCH`，内部 `ANALYZE` 不进入 API 或数据库；
- Run 乐观锁与 Project 范围需求版本共同防止静默覆盖；稳定 `command_id` 保证安全重试；
- PostgreSQL Transition Command journal 桥接业务事务与 LangGraph Checkpoint 的事务缝隙；
- 三个崩溃边界可重启恢复，无法解释的不一致会 `RECOVERY_INCONSISTENT` fail-closed；
- 澄清答案持久化为 `DEMO_UNVERIFIED`，后续 workspace 读取仍投影该身份边界；
- Workbench 完成“输入需求 → 关键澄清 → 新版本 → `RESEARCH`”浏览器闭环；
- 阶段 1 到 `RESEARCH` 即停止，不调用检索、容量、方案或报告模块。

```text
自然语言需求
    │ 入口检测与脱敏
    ▼
Requirement Analyst ── Schema 失败 ──► 状态/版本不推进
    │
    ▼
CriticalFieldPolicy
    ├── 关键缺失 ──► CLARIFY ── 有版本保护的回答 ──┐
    └── 输入完整 ─────────────────────────────────┤
                                                   ▼
                                              RESEARCH
                                           （Phase 1 停止）
```

## 架构与学习入口

- [系统设计规格](docs/superpowers/specs/2026-08-25-ai-stack-architect-design.md)
- [F001 验收真相源](docs/features/F001-phase-1-requirements-state-machine.md)
- [阶段 1 实施计划](docs/superpowers/plans/2026-08-25-ai-stack-architect-phase-1-requirements-state-machine.md)
- [阶段 1 中文代码导读](docs/learning/phase-1-code-walkthrough.md)
- [阶段 1 验收评审](docs/review/phase-1-ac-review.md)
- [阶段 0 代码导读](docs/learning/phase-0-code-walkthrough.md)
- [系统架构与端到端数据流](docs/architecture-visuals/assets/ai-stack-architect-architecture.svg)

## 前置条件

- Python 3.12、[uv](https://docs.astral.sh/uv/)；
- Node.js 24、pnpm 11；
- Docker Desktop 与 Docker Compose；
- 首次镜像构建建议预留至少 4 GB 内存和 5 GB 磁盘。

项目默认使用 Mock Provider，不需要模型密钥、云账号或外部写权限。

## 十分钟演示

### 1. 启动并验证四服务

PowerShell：

```powershell
Copy-Item .env.example .env
docker compose up --build --detach --wait
python -m uv run python scripts/smoke.py
```

Bash：

```bash
cp .env.example .env
docker compose up --build --detach --wait
uv run python scripts/smoke.py
```

Smoke 会真实创建测试 Project/Run，依次核验 `INTAKE → CLARIFY → RESEARCH`、Run v1→v3、Requirement v1→v2、问题 ID、`DEMO_UNVERIFIED` 和 Phase 2 零调用。

### 2. 从浏览器走一次澄清闭环

打开 <http://localhost:3000>：

1. 输入租户标识与项目名称，点击“创建项目并启动运行”；
2. 在需求描述中粘贴：

   ```text
   业务场景：内部助手；峰值并发：30；数据分类：internal；部署边界：private cloud
   ```

3. 点击“分析需求”，确认状态为 `CLARIFY`、Run v2、Requirement v1，并出现延迟 SLO 问题；
4. 回答 `延迟SLO：700`，确认状态变为 `RESEARCH`、Run v3、Requirement v2；
5. 留意恢复条：它明确显示最新版本来自 `DEMO_UNVERIFIED` 演示身份。

其他入口：

- API 文档：<http://localhost:8000/docs>
- API 就绪检查：<http://localhost:8000/api/health/ready>

## 安全与数据边界

这是本机学习与面试演示环境，不是生产级多租户服务：

- `X-Tenant-ID` 由客户端自报，只用于演示租户隔离，不是认证或可信操作者身份；
- 澄清回答固定标记为 `DEMO_UNVERIFIED`，不得描述为正式 HITL 审批或审计身份；
- API Key、邮箱和身份证类原值在模型、journal、Checkpoint、数据库与错误响应之前脱敏；
- PostgreSQL 与 Redis 不发布宿主机端口；API/Web 默认只绑定 `127.0.0.1`；
- 本地实验不得指向生产数据库或 Redis 6399；仓库 Compose 使用自己的网络和数据卷；
- Project、Run、Requirement、命令和回答默认持久化，不设置 TTL。删除数据只能由操作者显式执行。

项目尚未实现登录、RBAC、SSO、正式密钥管理、生产网关鉴权或未脱敏原文仓库。完整约束见[设计规格 §13.3](docs/superpowers/specs/2026-08-25-ai-stack-architect-design.md#133-安全边界)。

## 运行验证矩阵

Python：

```bash
python -m uv sync --frozen --all-packages
python -m uv run pytest tests/unit -v
python -m uv run pytest tests/contract tests/graph tests/security tests/evals -v
python -m uv run pytest tests/integration -v -m integration
python -m uv run pytest tests/smoke/test_compose_contract.py -v -m smoke
```

Web：

```bash
pnpm install --frozen-lockfile
pnpm test:web
pnpm typecheck:web
pnpm build:web
```

隔离 Compose + Playwright 验收使用专用 project、卷和端口：

```powershell
$env:COMPOSE_PROJECT_NAME = 'ai-stack-phase1-acceptance'
$env:API_PORT = '18000'
$env:WEB_PORT = '13000'
$env:NEXT_PUBLIC_API_BASE_URL = 'http://localhost:18000'
$env:WEB_ORIGIN = 'http://localhost:13000'
$env:SMOKE_API_BASE_URL = 'http://localhost:18000'
$env:SMOKE_WEB_BASE_URL = 'http://localhost:13000'
$env:AI_STACK_API_BASE_URL = 'http://localhost:18000'
$env:AI_STACK_WEB_BASE_URL = 'http://localhost:13000'
docker compose up --build --detach --wait --wait-timeout 180
python -m uv run python scripts/smoke.py
pnpm --filter @ai-stack/web exec playwright test e2e/phase-one.spec.ts
docker compose ps --all
```

## 停止与清理

普通停止会保留 PostgreSQL 数据：

```bash
docker compose down
```

只有确认要删除当前 Compose project 的全部本地测试数据时，才运行：

```bash
docker compose down --volumes
```

`--volumes` 删除后不可从本项目恢复；先确认 `COMPOSE_PROJECT_NAME` 指向预期测试 project。

## 故障排查

### API 或 Web 未就绪

```bash
docker compose ps --all
docker compose logs api postgres redis web
```

API 会先执行 Alembic，再幂等初始化 PostgreSQL Checkpointer，最后启动 Uvicorn。任何一步失败都不会带着旧结构提供流量。

### Docker Hub 拉取出现 TLS、EOF 或 token 错误

这是镜像尚未进入项目构建前的 registry 网络失败。检查 Docker Desktop 自身代理；终端的 `HTTP_PROXY`/`HTTPS_PROXY` 不会自动替代 Docker Engine 代理。不要把代理凭据、完整连接串或 `.env` 内容贴进日志。

### 端口被占用

覆盖 `API_PORT`/`WEB_PORT` 时，同时更新 `NEXT_PUBLIC_API_BASE_URL`、`WEB_ORIGIN`、Smoke 和 Playwright 地址。Clowder AI 保留 3003/3004 与 Redis 6399，本项目不得使用。

## 路线图

1. 阶段 0：工程骨架与可运行闭环（已关闭）；
2. 阶段 1：需求建模、LangGraph 状态机、澄清与恢复（已关闭）；
3. 阶段 2：知识导入、混合检索、Evidence Snapshot 与引用校验；
4. 阶段 3：显存、KV Cache、吞吐、节点、兼容性和 TCO 工具；
5. 阶段 4：三类部署方案、质量门与正式 HITL；
6. 阶段 5：完整 Workbench、SSE、Trace、证据和报告；
7. 阶段 6：40 场景 Benchmark、回归、安全与发布门禁。
