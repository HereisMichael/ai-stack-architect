---
feature_ids: [F001]
related_features: []
topics: [requirements, langgraph, state-machine, clarification, recovery]
doc_kind: spec
created: 2026-08-28
---

# F001：阶段 1 需求建模与状态机

> Status: closed（代码、CI、独立评审与默认运行环境验收均已通过；2026-08-29 基于 `b27246d` 重新构建并完成阶段 1 浏览器闭环） | Owner: @opus

## Why

阶段 0 只能创建停留在 `INTAKE` 的空 Run。阶段 1 必须把用户的自然语言业务需求转化成可追溯的 `RequirementSpec`，在关键输入缺失时可靠暂停，并在用户回答或进程重启后恰好一次地恢复到下一公开状态。

## What

- Project 范围、追加式的 RequirementSpec 版本历史；
- Run 对明确需求版本的固定绑定；
- Requirement Analyst 的 Mock/真实 Provider 共同 interface；
- 由领域 `CriticalFieldPolicy` 控制的最小澄清；
- LangGraph 内部 `ANALYZE` 节点与 PostgreSQL Checkpointer；
- Transition Command journal、乐观锁、幂等命令和崩溃恢复；
- 输入脱敏、演示身份标记和租户隔离；
- 浏览器“输入需求 → 澄清 → 恢复 → RESEARCH”闭环。

## Acceptance Criteria

- [x] **AC-01 浏览器闭环：** 新建 `INTAKE` Run 后，用户可从浏览器提交缺失需求、查看结构化预览与问题、回答澄清，并看到新需求版本及最终 `RESEARCH`。本地一次性 PostgreSQL/Redis + API/Web 隔离栈的 Playwright 2/2 已通过；**2026-08-28 reviewer 在正式 `docker compose -p ai-stack-phase1-review` 隔离栈上复跑 Playwright 2/2 通过**。
- [x] **AC-02 不可变需求历史：** 新版本只追加不覆盖，包含父版本、脱敏来源与回答关联；每个 Run 绑定明确版本。
- [x] **AC-03 关键字段质量：** 使用总体 Golden Dataset 中 12 个完整需求与 10 个缺失/歧义需求的 Phase 1 投影集；完整需求 100% 进入 `RESEARCH`，关键缺失场景 100% 进入 `CLARIFY`，关键字段 Recall ≥95%，非关键缺失不触发澄清。
- [x] **AC-04 最小澄清：** Mock 模式的问题集合与场景期望集合精确匹配；每个问题关联一个或多个关键缺失字段，无开放式闲聊。
- [x] **AC-05 Schema 失败零推进：** 一次定向修复仍失败后，Run 公开状态和版本不变，不创建需求版本，且任何持久化/API 数据都不出现 `ANALYZE` 状态。
- [x] **AC-06 崩溃恢复恰好一次：** journal、Checkpoint、业务提交三个崩溃边界均能重启恢复；同一命令只产生一个答案、一个需求版本和一次 Run 推进。
- [x] **AC-07 幂等与乐观锁：** 同命令同载荷返回既有结果；同命令异载荷返回 `IDEMPOTENCY_KEY_REUSED`；过期 Run/需求基线返回包含最新双版本的 409；三者均不重复写入。
- [x] **AC-08 状态与租户边界：** 非法迁移零写入；跨租户读写统一 404；领域迁移表是唯一公开状态权威。
- [x] **AC-09 异常不一致 Fail-Closed：** 无唯一未终结命令可解释的 Run/Checkpoint 差异返回 `RECOVERY_INCONSISTENT`，记录人工排查事件且不自动改写事实源。
- [x] **AC-10 输入与身份安全：** API Key、邮箱、身份证类原值不进入模型之后的持久化载荷、journal、Checkpoint、数据库、日志或错误响应；澄清记录标记 `DEMO_UNVERIFIED`。
- [x] **AC-11 阶段边界：** Run 进入 `RESEARCH` 后停止，不调用检索、容量、方案或报告模块。
- [x] **AC-12 确定性离线模式：** 相同 Mock 输入和规则版本在断网 CI 中产生相同需求、问题、状态和版本。
- [x] **AC-13 Workbench 冲突体验：** 页面展示当前状态、Run/需求版本、待答问题与恢复结果；409 时保留输入并提示最新版本，不静默覆盖。
- [x] **AC-14 多 Run 隔离：** 同一 Project 的一个 Run 创建新需求版本时，其他 Run 的版本绑定、状态与恢复结果保持不变。
- [x] **AC-15 验证矩阵：** Unit、Contract、Graph、Repository、Restart、API、Security、Web、Compose Smoke 全绿；状态迁移与恢复用例 100% 通过。**2026-08-28 reviewer 复跑全矩阵通过：Python 68 非 Docker + 25 Integration + 6 Smoke contract + 9 Web + typecheck + 生产构建 + 正式 Compose 栈 smoke.py 1 flow + Playwright 2/2（总计 110 个自动化场景）。**
- [x] **AC-16 独立复核：** 独立 reviewer 对照当前候选 SHA 与 AC-01～AC-15，关闭全部阻塞意见或取得可追溯延期裁决。**2026-08-28 缅因猫签署：见下方 Reviewer Evidence 与评审报告。**
- [x] **AC-17 运行环境同步：** 最终阶段 1 目标版本已重新构建并同步到默认运行环境，迁移、健康检查、阶段 1 API 与浏览器关键路径均从当前实例取得可追溯证据。**2026-08-29 默认栈复验：四服务 healthy，迁移位于 `0003_phase1_requirements (head)`，浏览器完成 `INTAKE → CLARIFY → RESEARCH`。**

## 运行环境验收

### 2026-08-29 运行态检查

| 字段 | 证据 |
|---|---|
| Target commit | `bae5dc0ff49c808633346814addd4194baf23e8b`（阶段 1 最终关闭记录）；最新代码变更为 `29d286c6008cd00eb811bfb3c77c57d7a55f62ce` |
| Runtime ports | Web `127.0.0.1:3000`、API `127.0.0.1:8000` 均可访问 |
| Health | `/api/health/ready` 返回 ready，PostgreSQL 与 Redis 均为 ok |
| API identity | 当前 OpenAPI 仅包含 health、projects、runs 的阶段 0 路由；缺少 `/api/runs/{run_id}/requirements`、`/workspace`、`/resume` |
| UI identity | 强制刷新后仍显示 `PHASE 00 · FOUNDATION`；已加载前端脚本包含阶段 0 文案，不包含阶段 1 的“结构化需求预览”“保存回答并继续分析”等标记 |
| Browser logs | 刷新后未发现浏览器 warning/error；故障是版本未同步，不是页面脚本运行异常 |
| Verdict | `runtime-pending`：当前服务健康但运行旧产物，尚不能作为阶段 1 运行环境验收证据 |

上述 `runtime-pending` 记录的关闭条件是：基于目标提交重新构建并创建 Web/API 服务，执行迁移，并重新记录运行版本、阶段 1 OpenAPI 路由及浏览器 `INTAKE → CLARIFY → RESEARCH` 闭环证据。下节记录该条件的实际验收结果；全过程未打印 `.env`、令牌或代理敏感值。

### 2026-08-29 部署与关闭验收

| 字段 | 证据 |
|---|---|
| Deployment source | `b27246da717bca860e2a3aa1c7adacbe50ad3108`；其中阶段 1 最新代码变更为 `29d286c6008cd00eb811bfb3c77c57d7a55f62ce`，后续提交均为文档与治理记录 |
| Build | API/Web production 镜像构建成功；Buildx 仅在本次命令中继承已验证的本机代理，不修改 Docker Desktop 或系统代理设置，不输出代理凭据 |
| API runtime | 容器 `82ae1e694546`，启动时间 `2026-08-29T19:04:48+08:00`，镜像 `sha256:e6cb464de591a8f5a8969a354ddc842acdb6d83be5f924401a03b639c95af35a` |
| Web runtime | 容器 `78682894a6b0`，启动时间 `2026-08-29T19:05:17+08:00`，镜像 `sha256:b117e9692c08021e7b8189bc42ce6b516ec3658b4acac3810c12dd494a8a75b0` |
| Dependencies | PostgreSQL 与 Redis 原容器和持久化卷保持不变，Compose 四服务均为 healthy；未连接 Clowder 保留端口 `3003/3004` 或 Redis `6399` |
| Migration | API 启动执行 `0002_tenant_project_fk → 0003_phase1_requirements`；`alembic current` 返回 `0003_phase1_requirements (head)` |
| Health | `GET /api/health/ready` 返回 ready，PostgreSQL 与 Redis 均为 ok |
| Phase 1 API | OpenAPI 已包含 `/api/runs/{run_id}/requirements`、`/workspace`、`/resume` |
| Phase 1 UI | 强制刷新后显示 `PHASE 01 · REQUIREMENTS`、`结构化需求预览` 与 `API / PHASE 1`，旧阶段 0 介绍文案不再存在于加载产物 |
| Browser E2E | 在默认 `localhost:3000` 创建一次性验收项目：`INTAKE / Run v1 → CLARIFY / Run v2 / Requirement v1 → RESEARCH / Run v3 / Requirement v2`；问题为延迟 SLO，回答合并后显示 `DEMO_UNVERIFIED` 与“关键决策输入已齐备” |
| Log conclusion | API 迁移、启动和健康日志无阻塞错误；浏览器闭环无操作错误 |
| Verdict | `closed`：阶段 1 已同步到默认运行环境并满足运行态关闭门禁 |

本节是部署后的证据回写，证据提交只修改文档，不改变已部署的应用构建输入，因此不触发递归重建。

## Implementer Evidence（2026-08-28）

| 层 | 精确结果 | 关键覆盖 |
|---|---:|---|
| Python Unit | 56 passed | 领域迁移、Schema 零推进、显式映射、workflow 顺序、Smoke 行为 |
| Contract / Graph / Security / Eval | 12 passed | 4 contract、5 graph、2 security、1 eval；22 场景为 12 `RESEARCH` + 10 `CLARIFY` |
| PostgreSQL Integration | 25 passed | migration、repository、UoW、API、Checkpointer、三崩溃点、异常恢复 |
| Compose 静态 contract | 6 passed | 四服务健康、边界、镜像内容、幂等 setup、隔离 CI |
| Web Component/API | 9 passed | 完整/缺失需求、恢复身份、409 保留草稿、稳定 command ID |
| TypeScript / Next.js | 通过 / 通过 | `tsc --noEmit`、Next 16 production build |
| Playwright（等价隔离本地栈） | 2 passed | 澄清闭环、409 冲突；API/Web 18000/13000，PostgreSQL/Redis 15432/16398 |
| API Smoke（等价隔离本地栈） | 1 flow passed | `INTAKE→CLARIFY→RESEARCH`、Run v3、Requirement v2、`DEMO_UNVERIFIED`、Phase 2 零调用 |

不重复计算 Playwright 时，共有 108 个自动化测试通过；加 2 个浏览器场景为 110。正式 Compose 镜像构建在 implementer 时段连续三次被 Docker Hub 匿名 token 失败阻塞（外部网络，发生在任何项目 Dockerfile 指令执行之前）；**2026-08-28 registry 恢复后 reviewer 已完成正式 Compose 复验并关闭该例外**。

## Reviewer Evidence（2026-08-28，独立复核：缅因猫）

| 复验项 | 结果 | 说明 |
|---|---:|---|
| 非 Docker Python（unit/contract/graph/security/evals） | 68 passed | 与 implementer 声明一致 |
| PostgreSQL Integration（Testcontainers） | 25 passed | 含 crash matrix 三 failpoint、`RECOVERY_INCONSISTENT`、幂等顺序、Checkpointer 真实 contract |
| Compose 静态 contract | 6 passed | 与 implementer 声明一致 |
| Web + typecheck + 生产构建 | 9 passed + exit 0 + exit 0 | 与 implementer 声明一致 |
| **正式 Compose 隔离栈**（`ai-stack-phase1-review`，端口 18000/13000，独立 project/卷，未触碰 Clowder 保留端口与生产 Redis） | 四服务 healthy | 迁移 0001→0003 完整执行；`/api/health/ready` postgres+redis ok |
| 正式栈 smoke.py | 1 flow passed | `INTAKE→CLARIFY→RESEARCH`、Run v3、Requirement v2、`DEMO_UNVERIFIED`、phase2_calls=0 |
| 正式栈 Playwright | 2 passed | 澄清闭环 + 409 草稿保留（真实 Chromium） |

**静态审查**（无代码改动）：workflow 调用顺序与幂等短路、UoW 单事务与版本条件更新、Graph 领域权威、0003 迁移约束（含 `identity_trust='DEMO_UNVERIFIED'` DB 级 CheckConstraint）、稳定错误码安全 envelope、脱敏 seam、API 三能力、Workbench 409/双版本/DEMO 投影、e2e 断言质量——全部与规格 §16.1、INV-01～16 一致。

**复核发现（非阻塞，环境加固建议，不构成实现缺陷）**：

1. `compose.yaml` 的 `${REDIS_URL:-redis://redis:6379/0}` 会吸收宿主全局 `REDIS_URL=redis://localhost:6399`（Clowder 生产 Redis）并注入 API 容器，使按计划原样命令的验收栈 health 503 不可复现；本次容器内 `localhost` 不可达恰好隔离，且只读探测 6399 未见 AI Stack 数据残留，但该劫持风险应在验收命令中显式钉死 `REDIS_URL=redis://redis:6379/0`（CI 亦然），或让 compose 对该值使用固定内部地址。
2. `NEXT_PUBLIC_API_BASE_URL` 使用 `localhost` 时，Windows + Chromium 会解析为 `::1`（IPv6），而 compose 仅将端口绑定到 `127.0.0.1`（IPv4），导致页面「服务未就绪」。验收命令应显式使用 `http://127.0.0.1:18000`。此二项均为验收环境命令的加固项，建议回写计划 Task 12 验证矩阵命令。

**已执行（2026-08-28 缅因猫）**：compose.yaml 第 35 行已改为固定内部地址 `redis://redis:6379/0`（从源头消除宿主全局 `REDIS_URL` 劫持，CI 与本地命令均不再需要显式钉死）；计划 Task 12 验证矩阵命令已改用 `127.0.0.1` 并附原因注释。

## Dependencies

- [设计规格 §16.1](../superpowers/specs/2026-08-25-ai-stack-architect-design.md#阶段-1需求建模与状态机第-1-周)
- [阶段 1 前置项](../review/phase-1-preconditions.md)
- [阶段 1 验收评审](../review/phase-1-ac-review.md)
- [阶段 1 实施计划](../superpowers/plans/2026-08-25-ai-stack-architect-phase-1-requirements-state-machine.md)
- 阶段 0 PostgreSQL、Repository、FastAPI、Workbench 与 Compose 基线。

## Risk

- LangGraph Checkpointer 与 SQLAlchemy 业务仓储没有共享事务，必须由 Transition Command journal 显式跨越事务缝隙；
- RequirementSpec 字段较多，若继续隐式 ORM 映射会造成静默漂移；
- 输入原文可能含敏感信息，必须在任何持久化与模型调用前完成脱敏；
- 关键性规则若退化为全局必填清单，会造成过度澄清。

## Open Questions

无价值级 Open Question。LangGraph Checkpointer 的连接生命周期与迁移装配属于可逆技术问题，按实施计划中的 Spike 以官方接口和集成测试定稿。
