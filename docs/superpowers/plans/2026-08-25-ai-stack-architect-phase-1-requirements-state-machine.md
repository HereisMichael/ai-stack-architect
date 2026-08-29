---
feature_ids: [F001]
topics: [implementation-plan, requirements, langgraph, state-machine, recovery]
doc_kind: plan
created: 2026-08-28
---

# Phase 1 Requirement Modeling and State Machine Implementation Plan

**Feature:** F001 — `docs/features/F001-phase-1-requirements-state-machine.md`

**Goal:** 用户提交企业 RAG/Agent 需求后，系统形成不可变需求版本，在必要时最小澄清，并能跨进程崩溃恰好一次地恢复到 `CLARIFY` 或 `RESEARCH`。

**Acceptance Criteria:** F001 AC-01～AC-16，逐条抄录于下节并映射到任务与验证矩阵。

**Architecture cell:** Control Plane / Requirement Intake（设计规格 §6.1、§6.2、§8）

**Map delta:** none

**Map delta why:** 本阶段扩展已确认的 Coordinator、Requirement Analyst 与 Persistence seam，不建立第二套架构图或并行状态权威。

**Architecture:** FastAPI 只依赖一个深层 `PhaseOneWorkflow` interface；领域包拥有版本、迁移与关键字段规则；LangGraph 只执行内部分析图；SQLAlchemy Unit of Work 拥有业务提交，Transition Command journal 跨越业务事务与独立 PostgreSQL Checkpointer 的事务缝隙。

**Tech Stack:** Python 3.12、Pydantic v2、SQLAlchemy/Alembic、LangGraph 1.2.x、`langgraph-checkpoint-postgres` 3.1.x、FastAPI、Next.js 16、React 19、TanStack Query、Vitest、Playwright、Testcontainers、Docker Compose。
**前端验证:** Yes — 实现 reviewer 必须用真实浏览器完成缺失需求、澄清、409 和恢复路径，并保存截图证据。

---

## 1. 原始需求与终点

原始需求来源：

- `docs/superpowers/specs/2026-08-25-ai-stack-architect-design.md` §3.2、§7.1、§8、§11～§16.1；
- `docs/review/phase-1-preconditions.md` P1-1～P1-4；
- `docs/review/phase-1-ac-review.md`；
- `docs/features/F001-phase-1-requirements-state-machine.md`。

终点 B：在隔离 Compose 环境中，浏览器用户可以提交需求、看到结构化版本、回答最小澄清问题、跨 API 进程重启恢复并进入 `RESEARCH`；所有版本、幂等、安全和租户不变量有自动化证据。

本阶段不实现：知识导入/检索、容量与 TCO、三方案、质量门、正式 HITL、RBAC/SSO、SSE/持久化时间线、完整 40 场景 Benchmark、未脱敏原文仓库。

## 2. Acceptance Criteria（从 F001 抄录）

- **AC-01 浏览器闭环：** `INTAKE → CLARIFY → RESEARCH` 的用户闭环在浏览器与隔离 Compose 中成立。
- **AC-02 不可变需求历史：** 新需求版本只追加不覆盖，保留父版本、脱敏来源和回答关联，Run 绑定明确版本。
- **AC-03 关键字段质量：** 12 个完整需求与 10 个缺失/歧义需求的 Phase 1 投影集满足完整路由 100%、缺失路由 100%、关键字段 Recall ≥95%，非关键缺失不触发澄清。
- **AC-04 最小澄清：** Mock 问题集合与场景期望集合精确匹配，每个问题可追溯关键缺失字段，无闲聊。
- **AC-05 Schema 失败零推进：** 一次定向修复仍失败后公开状态/版本不变，不创建需求版本，不暴露 `ANALYZE`。
- **AC-06 崩溃恢复恰好一次：** journal、Checkpoint、业务提交三个边界重启后只提交一个答案、一个需求版本和一次 Run 推进。
- **AC-07 幂等与乐观锁：** 同键同载荷返回既有结果；同键异载荷冲突；过期 Run/需求基线返回最新双版本且零重复写入。
- **AC-08 状态与租户边界：** 非法迁移零写入，跨租户统一 404，领域迁移表是唯一权威。
- **AC-09 异常不一致 Fail-Closed：** 无 journal 解释的 Run/Checkpoint 差异返回 `RECOVERY_INCONSISTENT`，记录错误且不改写事实源。
- **AC-10 输入与身份安全：** 原始敏感值不进入模型之后的持久化、Checkpoint、日志或错误路径；澄清记录为 `DEMO_UNVERIFIED`。
- **AC-11 阶段边界：** 进入 `RESEARCH` 后停止，不调用 Phase 2+ 模块。
- **AC-12 确定性离线模式：** 相同 Mock 输入与规则版本得到相同需求、问题、状态和版本。
- **AC-13 Workbench 冲突体验：** 展示当前状态、双版本、待答问题和恢复结果；409 保留输入并提示刷新，不静默覆盖。
- **AC-14 多 Run 隔离：** 一个 Run 的新需求版本不改变同 Project 其他 Run 的绑定、状态或恢复。
- **AC-15 验证矩阵：** Unit、Contract、Graph、Repository、Restart、API、Security、Web、Compose Smoke 全绿；状态迁移/恢复 100% 通过。
- **AC-16 独立复核：** 独立 reviewer 对当前候选 SHA 完成规格与实现复核并关闭阻塞意见。

## 3. 终态 interface 与数据结构

### 3.1 API 只看一个深层 workflow interface

```python
class PhaseOneWorkflow(Protocol):
    async def submit_requirement(
        self, command: SubmitRequirement
    ) -> PhaseOneWorkspace: ...

    async def submit_clarification(
        self, command: SubmitClarification
    ) -> PhaseOneWorkspace: ...

    async def get_workspace(
        self, run_id: UUID, *, tenant_id: str
    ) -> PhaseOneWorkspace | None: ...
```

API 不分别编排 Repository、Analyst、Graph 或 Checkpointer。workflow interface 隐藏脱敏、幂等检查、Graph 执行、journal 恢复和业务提交顺序；Fake 与生产实现从同一 interface 测试。

### 3.2 命令与版本

```python
class SubmitRequirement(BaseModel):
    command_id: UUID
    run_id: UUID
    tenant_id: str
    expected_run_version: int
    source_input: str

class SubmitClarification(BaseModel):
    command_id: UUID
    run_id: UUID
    tenant_id: str
    expected_run_version: int
    base_requirement_version: int
    question_id: UUID
    answer: str
```

- `Project.version`：只保护项目名称等元数据，本阶段不消费它；
- `AgentRun.version`：每个成功提交的 Phase 1 命令恰好递增一次；
- `RequirementSpec.version`：Project 范围单调序号；父版本指向命令所属 Run 当前绑定版本，允许不同 Run 从不同父版本形成分支；
- 幂等查询顺序：`command_id` → 规范化载荷指纹 → Run/需求版本 → 执行；
- `PhaseOneWorkspace` 是读取投影，不单独持久化。

### 3.3 HTTP 契约

| 方法 | 路径 | 请求/响应 |
|---|---|---|
| `POST` | `/api/runs/{run_id}/requirements` | `command_id`、`expected_run_version`、`source_input` → `PhaseOneWorkspace` |
| `GET` | `/api/runs/{run_id}/workspace` | 当前 Run、绑定 RequirementSpec、待答问题、最近结构化错误 |
| `POST` | `/api/runs/{run_id}/resume` | `command_id`、`expected_run_version`、`base_requirement_version`、`question_id`、`answer` → `PhaseOneWorkspace` |

错误 envelope：

```json
{
  "code": "RUN_VERSION_CONFLICT",
  "message": "运行版本已变化，请刷新后重试。",
  "current_run_version": 3,
  "current_requirement_version": 2
}
```

稳定错误码：`RUN_VERSION_CONFLICT`、`REQUIREMENT_VERSION_CONFLICT`、`IDEMPOTENCY_KEY_REUSED`、`ILLEGAL_RUN_TRANSITION`、`CHECKPOINT_MISSING`、`RECOVERY_INCONSISTENT`、`ANALYST_SCHEMA_INVALID`。跨租户仍返回通用 404，不泄露对象存在性。

## 4. Stateful Object Gate

### 4.1 生命周期对象普查

| 对象 | 唯一 lifecycle owner | 存储 | 旁路规则 |
|---|---|---|---|
| `AgentRun` | 领域 `RunTransitionPolicy` + `PhaseOneUnitOfWork` | `agent_runs` | Repository 不提供绕过迁移表的通用 `save()` |
| `RequirementSpec` | `PhaseOneUnitOfWork` | `requirement_versions` | 只追加；禁止 update/delete；Run 只能显式重绑新版本 |
| `ClarifyingQuestion` | `CriticalFieldPolicy` | `clarifying_questions` | 问题不可编辑；待答状态由当前需求版本与 Answer 纯投影 |
| `ClarificationAnswer` | `PhaseOneUnitOfWork` | `clarification_answers` | 只追加；同一命令不重复插入；不持久化可信操作者声明 |
| `TransitionCommand` | `PhaseOneWorkflow` | `transition_commands` | 只有 workflow 可推进；API/Graph 不直接改状态 |
| LangGraph Checkpoint | `AsyncPostgresSaver` adapter | 官方 checkpoint tables | `thread_id=run_id`；业务代码不得直接 SQL 改官方表 |
| `RunError` | workflow/UoW | `run_errors` | 只追加脱敏详情；不能代替公开 `RunStatus` |
| `PhaseOneWorkspace` | workspace projector | 无（纯投影） | 禁止建立缓存表或第二版本号 |
| `CriticalFieldPolicy` | domain package | 代码 + `policy_version` | 模型不可覆盖规则；规则变更必须带 Eval 更新 |

### 4.2 状态×事件转移表

#### AgentRun

| 当前公开状态 | 事件 | 路径 | 最终公开状态 | 版本 |
|---|---|---|---|---|
| `INTAKE` | 完整原始需求 | `INTAKE → [ANALYZE] → RESEARCH` | `RESEARCH` | +1 |
| `INTAKE` | 缺失原始需求 | `INTAKE → [ANALYZE] → CLARIFY` | `CLARIFY` | +1 |
| `CLARIFY` | 回答后仍缺失 | `CLARIFY → INTAKE → [ANALYZE] → CLARIFY` | `CLARIFY` | +1 |
| `CLARIFY` | 回答后完整 | `CLARIFY → INTAKE → [ANALYZE] → RESEARCH` | `RESEARCH` | +1 |
| `INTAKE/CLARIFY` | Schema 修复失败 | 无已提交迁移 | 原状态 | 不变 |
| 任意 | 旧版本/幂等冲突/非法事件 | 无 | 原状态 | 不变 |
| `RESEARCH` | 任意 Phase 1 修改命令 | 拒绝 | `RESEARCH` | 不变 |

方括号表示内部 Graph 节点，不是 `RunStatus`。领域策略验证完整路径，数据库只提交最终公开状态和一次 Run 版本递增。

#### TransitionCommand

| 当前状态 | 事件 | 下一状态 | 可恢复动作 |
|---|---|---|---|
| 不存在 | 新命令、版本合法 | `PENDING` | 创建脱敏载荷指纹与基线 |
| `PENDING` | Graph 尚无终态 Checkpoint | `PENDING` | 从同一 `thread_id/command_id` 继续 Graph |
| `PENDING` | 终态 Checkpoint 已持久化 | `CHECKPOINTED` | 校验 outcome 与目标 Run 版本 |
| `CHECKPOINTED` | 业务 UoW 提交 | `COMMITTED` | 原子写答案/需求版本/Run/命令结果 |
| `PENDING/CHECKPOINTED` | 不可修复 Schema/Checkpoint 错误 | `FAILED` | 保存脱敏错误；不推进 Run |
| `COMMITTED/FAILED` | 同键同载荷重放 | 不变 | 返回已存结果 |
| 任意 | 同键不同载荷 | 不变 | `IDEMPOTENCY_KEY_REUSED` |

#### RequirementSpec、Question、Answer、Checkpoint

- RequirementSpec：成功命令只追加一个版本；父版本等于该 Run 提交前绑定版本；无成功命令不得出现孤儿版本；
- Question：随 RequirementSpec 创建后不可变；当前待答集合由 Run 绑定版本的问题减去已关联 Answer 投影；
- Answer：只在澄清命令最终提交时追加；固定 `DEMO_UNVERIFIED`；
- Checkpoint：每个终态 outcome 带 `command_id`、`base_run_version`、`target_run_version`、`policy_version`；已提交命令的 `target_run_version == agent_runs.version`。

### 4.3 不变量

| ID | 不变量 | 验证 |
|---|---|---|
| INV-01 | 所有公开状态迁移都由领域迁移表验证 | Domain Unit |
| INV-02 | `ANALYZE` 不进入数据库、API 或 Workbench `RunStatus` | Domain/Graph/API |
| INV-03 | 每个 `COMMITTED` 命令使 Run 版本恰好 +1；其他结果不增版 | Repository/Restart |
| INV-04 | 每个非空 Run 需求绑定都指向同 tenant、同 Project 的不可变版本 | DB FK + Integration |
| INV-05 | `(project_id, version)` 唯一；需求版本只追加，父版本不可改变 | Migration/Repository |
| INV-06 | 同一 Run/command ID 只有一个规范化载荷指纹与一个终态 | Repository/API |
| INV-07 | 幂等命中先于版本冲突；重放不新增任何业务行 | API/Restart |
| INV-08 | `COMMITTED` Checkpoint 目标版本等于 Run 当前版本 | Restart Integration |
| INV-09 | 版本不一致只有在唯一未终结命令可解释时可恢复 | Restart Integration |
| INV-10 | 无 journal 的不一致只记录 `RECOVERY_INCONSISTENT`，不改写事实源 | Negative Integration |
| INV-11 | 未脱敏 API Key、邮箱、身份证值不越过 sanitizer seam | Security Contract |
| INV-12 | Answer 必须关联 question/run/command/base version 且身份为 `DEMO_UNVERIFIED` | Domain + DB constraint |
| INV-13 | 所有读取和 FK 均保持 tenant 边界，越界对外 404 | Repository/API |
| INV-14 | `RESEARCH` 是 Phase 1 终点，不调用 Phase 2+ interface | Graph spy |
| INV-15 | Workspace 是纯投影，不建立独立状态或版本 | Unit/Schema inspection |
| INV-16 | 相同 `policy_version` 与 Mock 输入产生相同缺失字段和问题 ID 集合 | Eval/Contract |

### 4.4 对抗场景

1. 两个请求同时使用 Run v1：只允许一个提交，另一个得到当前双版本；
2. 响应丢失后以同 command ID 重试：返回已提交 workspace，不增版；
3. 同 command ID 换答案：冲突，旧结果保持不变；
4. journal `PENDING` 后崩溃：重启后从同 Graph thread 继续；
5. Checkpoint 完成、业务 UoW 前崩溃：重启后从 outcome 恰好一次提交；
6. 业务提交后响应前崩溃：重放返回原结果；
7. 人工篡改 Checkpoint 版本且无 journal：Fail-Closed，Run 不变；
8. 同 Project 两个 Run 从不同父版本并发分支：各自绑定新版本，互不漂移；
9. Schema 连续非法：一次修复后失败，Run/需求历史不变；
10. 敏感值同时出现在成功、409、Schema 错误和恢复错误路径：所有可观察输出均无原值；
11. 其他租户猜中 run/question/command ID：统一 404；
12. 通过旧 Phase 0 Repository 或通用恢复入口绕过 workflow：interface 不存在或领域层拒绝。

## 5. 实施任务（TDD 顺序）

### Task 1：建立最终包 seam 并锁定依赖

**Files:**
- Create: `packages/agents/pyproject.toml`
- Create: `packages/agents/src/ai_stack_agents/__init__.py`
- Create: `packages/orchestration/pyproject.toml`
- Create: `packages/orchestration/src/ai_stack_orchestration/__init__.py`
- Modify: `pyproject.toml`
- Modify: `apps/api/pyproject.toml`
- Modify: `packages/persistence/pyproject.toml`
- Modify: `apps/api/Dockerfile`
- Modify: `uv.lock`
- Test: `tests/unit/test_package_boundaries.py`

1. 写失败测试：导入 `ai_stack_agents`、`ai_stack_orchestration`，并断言 domain 不依赖 FastAPI/SQLAlchemy/LangGraph。
2. 运行 `uv run pytest tests/unit/test_package_boundaries.py -v`，预期因包不存在失败。
3. 建立最终包；加入 `langgraph>=1.2.11,<1.3`、`langgraph-checkpoint-postgres>=3.1.2,<3.2`、`httpx>=0.27,<1`，API 依赖新 workspace 包；Docker builder 复制新 manifest/source。
4. 运行 `uv lock && uv sync --frozen --all-packages`，确认 lockfile 只出现预期依赖；运行聚焦测试至绿。
5. 提交：`build: add phase one package boundaries`，body 说明 Why：保持 Analyst、Graph、Persistence seam 可独立替换和契约测试。

依赖依据：官方 [LangGraph PyPI](https://pypi.org/project/langgraph/)、[Postgres Checkpointer PyPI](https://pypi.org/project/langgraph-checkpoint-postgres/) 与[官方 persistence 文档](https://docs.langchain.com/oss/python/langgraph/persistence)。

### Task 2：先完成阶段 0 显式 ORM 映射（P1-4）

**Files:**
- Create: `packages/persistence/src/ai_stack_persistence/mappers.py`
- Modify: `packages/persistence/src/ai_stack_persistence/repositories.py`
- Test: `tests/unit/persistence/test_mappers.py`
- Test: `tests/integration/test_repositories.py`

1. 写失败测试，逐字段断言 `project_to_row/project_from_row/run_to_row/run_from_row`；增加未知领域字段不会被 `**model_dump()` 静默写入的回归断言。
2. 运行 `uv run pytest tests/unit/persistence/test_mappers.py tests/integration/test_repositories.py -v`，确认红灯。
3. 实现显式 mapper，删除两个 Repository 中的 `**model_dump()` 和散落的 `model_validate(row)` 映射。
4. 运行聚焦测试及 `uv run pytest tests/unit tests/integration -v`，确认阶段 0 行为无回归。
5. 提交：`refactor: make persistence mappings explicit`，body 说明 Why：大型 RequirementSpec 进入前固定领域/ORM seam。

### Task 3：实现领域终态 Schema、关键字段策略与迁移规则

**Files:**
- Create: `packages/domain/src/ai_stack_domain/requirement.py`
- Create: `packages/domain/src/ai_stack_domain/transition.py`
- Create: `packages/domain/src/ai_stack_domain/errors.py`
- Modify: `packages/domain/src/ai_stack_domain/run.py`
- Modify: `packages/domain/src/ai_stack_domain/ports.py`
- Modify: `packages/domain/src/ai_stack_domain/__init__.py`
- Test: `tests/unit/domain/test_requirement.py`
- Test: `tests/unit/domain/test_transitions.py`

1. 写失败测试覆盖 RequirementSpec 不可变、父版本、事实/假设边界、Question/Answer ID、`DEMO_UNVERIFIED` 和 AgentRun 可空需求绑定。
2. 写失败参数化测试覆盖 §4.2 全部 Run 路径、非法边和 `ANALYZE` 排除。
3. 写失败测试覆盖 `CriticalFieldPolicy(policy_version="phase1-v1")` 的始终关键规则、条件关键规则、非关键缺失和标准问题映射。
4. 实现 Pydantic 模型、`RunTransitionPlan`、领域异常和小 interface；不加入 ORM/FastAPI/LangGraph 类型。
5. 运行 `uv run pytest tests/unit/domain -v`，预期全绿；运行 `uv run pytest tests/unit -v` 防回归。
6. 提交：`feat: define requirement and run transition contracts`，body 说明 Why：领域包成为唯一业务状态与关键性权威。

### Task 4：实现入口脱敏、Mock Analyst 与 Phase 1 Eval 投影

**Files:**
- Create: `packages/agents/src/ai_stack_agents/sanitizer.py`
- Create: `packages/agents/src/ai_stack_agents/analyst.py`
- Create: `packages/agents/src/ai_stack_agents/mock_provider.py`
- Create: `packages/agents/src/ai_stack_agents/openai_compatible.py`
- Create: `tests/contract/test_requirement_analyst_contract.py`
- Create: `tests/security/test_input_sanitization.py`
- Create: `tests/fixtures/phase1_requirement_cases.yaml`
- Create: `tests/evals/test_phase1_requirement_eval.py`
- Modify: `packages/agents/src/ai_stack_agents/__init__.py`

1. 建立 22 个具名场景：`COMPLETE-01..12` 与 `MISSING-01..10`，每例包含输入、结构化事实、关键缺失字段、期望问题 ID 和最终路由；不复制 Phase 2+ 断言。
2. 写失败 Security Contract，覆盖 OpenAI-style key、Bearer token、邮箱和中国居民身份证；断言 sanitizer 返回脱敏文本、无原值检测摘要和规范化指纹。
3. 写 Mock/real adapter 共同 contract：同一合法 Provider 输出得到相同领域模型；非法 Schema 只定向修复一次；HTTP adapter 用 `httpx.MockTransport`，不访问网络。
4. 实现 `InputSanitizer`、`RequirementAnalyst` interface、确定性 Mock Provider 与可选 OpenAI-compatible adapter；真实 adapter 默认不装配、不得记录 key/prompt 原文。
5. 实现 Eval scorer，报告字段 Recall、路由准确率与问题 exact-match；运行 `uv run pytest tests/contract tests/security tests/evals -v`，达到 AC-03/04/10/12。
6. 提交：`feat: add deterministic requirement analyst`，body 说明 Why：把语义提取与业务关键性判断分离，并在任何副作用前脱敏。

### Task 5：追加 Phase 1 数据库 Schema 与租户约束

**Files:**
- Create: `packages/persistence/migrations/versions/0003_phase1_requirements.py`
- Modify: `packages/persistence/src/ai_stack_persistence/models.py`
- Modify: `tests/integration/test_migrations.py`

1. 先扩展迁移测试，要求：`agent_runs.requirement_version_id`；`requirement_versions`、`clarifying_questions`、`clarification_answers`、`transition_commands`、`run_errors`；复合 tenant FK、唯一键、状态 CheckConstraint 和必要索引。
2. 运行 `uv run pytest tests/integration/test_migrations.py -v -m integration`，确认缺表/缺列红灯。
3. 编写只追加的 `0003` migration；RequirementSpec 标量使用显式列，复杂 typed list 使用 JSONB，禁止整对象无版本 blob；TransitionCommand 状态只允许 `PENDING/CHECKPOINTED/COMMITTED/FAILED`。
4. 更新 ORM Row，并执行 `alembic -c packages/persistence/alembic.ini upgrade head` 的 Testcontainer 验证；再做 `downgrade 0002_tenant_project_fk → upgrade head` 往返测试。
5. 运行迁移测试至绿并提交：`feat: add phase one persistence schema`，body 说明 Why：数据库约束兜底多 Run、tenant、幂等和不可变历史。

### Task 6：实现 Requirement Repository、Transition journal 与业务 Unit of Work

**Files:**
- Modify: `packages/domain/src/ai_stack_domain/ports.py`
- Modify: `packages/persistence/src/ai_stack_persistence/mappers.py`
- Create: `packages/persistence/src/ai_stack_persistence/phase_one.py`
- Modify: `packages/persistence/src/ai_stack_persistence/__init__.py`
- Test: `tests/unit/persistence/test_phase_one_mappers.py`
- Test: `tests/integration/test_phase_one_repository.py`
- Test: `tests/integration/test_phase_one_uow.py`

1. 写 mapper 红测，逐字段覆盖 RequirementSpec、Question、Answer、TransitionCommand、RunError；不允许 `**model_dump()`。
2. 写 Repository 红测：Project 范围版本单调、父版本分支、多 Run 绑定不漂移、租户 FK、只追加历史。
3. 写 UoW 红测：`begin_command` 幂等先行；`mark_checkpointed` 只接受匹配 outcome；`commit_transition` 在一个 SQLAlchemy transaction 中写答案/需求/Run/命令结果；版本条件更新使用 `WHERE version=:expected` 并检查 rowcount。
4. 实现一个深层 `SqlAlchemyPhaseOneUnitOfWork`，不给调用方暴露内部 Repository 写入顺序；数据库异常映射为领域错误。
5. 运行 `uv run pytest tests/unit/persistence tests/integration/test_phase_one_* -v`；再运行全 integration。
6. 提交：`feat: add transactional phase one unit of work`，body 说明 Why：集中并发与追加不变量，避免 API/Graph 分散写库。

### Task 7：锁定 PostgreSQL Checkpointer contract 与安全配置

**Files:**
- Create: `packages/persistence/src/ai_stack_persistence/checkpoints.py`
- Create: `scripts/setup_checkpointer.py`
- Modify: `apps/api/src/ai_stack_api/config.py`
- Modify: `apps/api/src/ai_stack_api/main.py`
- Modify: `apps/api/Dockerfile`
- Modify: `compose.yaml`
- Modify: `.env.example`
- Test: `tests/integration/test_postgres_checkpointer.py`

1. 写真实 PostgreSQL contract 红测：调用 `AsyncPostgresSaver.setup()`，以 `thread_id=str(run_id)` 写/读 Checkpoint，往返 `command_id/base_run_version/target_run_version/policy_version` metadata，进程级对象重建后仍可读。
2. 添加负测：缺 Checkpoint、错误 command ID、目标版本不匹配必须返回领域结果，业务代码不得 SQL 修改官方 checkpoint tables。
3. 实现 adapter 生命周期；Compose 增加纯 psycopg `CHECKPOINT_DATABASE_URL`，设置 `LANGGRAPH_STRICT_MSGPACK=true`；部署在 API 启动前显式执行 setup，应用 lifespan 持有 async checkpointer context。
4. 运行 `uv run pytest tests/integration/test_postgres_checkpointer.py -v -m integration`，保存官方 1.2.11/3.1.2 contract 证据。
5. 提交：`feat: add durable langgraph checkpointer`，body 说明 Why：Checkpoint 是执行上下文 adapter，不取代业务状态事实源。

### Task 8：实现受控 LangGraph 与内部 ANALYZE 节点

**Files:**
- Create: `packages/orchestration/src/ai_stack_orchestration/state.py`
- Create: `packages/orchestration/src/ai_stack_orchestration/graph.py`
- Create: `packages/orchestration/src/ai_stack_orchestration/results.py`
- Modify: `packages/orchestration/src/ai_stack_orchestration/__init__.py`
- Test: `tests/graph/test_requirement_graph.py`

1. 写 Graph 红测：完整输入 outcome 为 `RESEARCH`，缺失输入为 `CLARIFY`，回答后可继续缺失或完成；spy 证明不调用 Phase 2 interface。
2. 写红测：Graph state 只包含脱敏文本、命令/版本/规则 ID；Checkpoint metadata 带目标 Run 版本；输出 Schema 非法最多修复一次。
3. 实现 `StateGraph`：内部 `ANALYZE` node 调 Analyst，纯 router 调领域 policy，终点只返回 `TransitionOutcome`；Graph 不直接写业务表。
4. 用 InMemorySaver 跑 Unit/Graph tests，再用 Task 7 adapter 跑一个 integration contract。
5. 运行 `uv run pytest tests/graph -v`，提交：`feat: add controlled requirement graph`，body 说明 Why：LangGraph 执行领域规则，不维护第二迁移权威。

### Task 9：实现 PhaseOneWorkflow、幂等恢复与崩溃矩阵

**Files:**
- Create: `packages/orchestration/src/ai_stack_orchestration/workflow.py`
- Create: `packages/orchestration/src/ai_stack_orchestration/workspace.py`
- Test: `tests/unit/orchestration/test_phase_one_workflow.py`
- Test: `tests/integration/test_phase_one_restart.py`

1. 写 workflow 红测，断言调用顺序：sanitize → begin/idempotency → graph/checkpoint → mark checkpointed → commit → project workspace；API 原始载荷不传给后续依赖。
2. 写幂等红测：COMMITTED/FAILED 同载荷重放、同键异载荷、过期 Run/需求版本、非法状态和跨租户。
3. 写三处 failpoint 的 Restart Integration：`after_pending`、`after_checkpoint`、`after_commit`；每次销毁 workflow/checkpointer/session 后用同一命令恢复，断言 INV-03/06/08/09。
4. 写异常不一致红测：手工构造无 pending journal 的版本差异，断言 `RECOVERY_INCONSISTENT`、Run/Checkpoint 不变、RunError 追加一次。
5. 实现 `PhaseOneWorkflow` 与纯 `PhaseOneWorkspace` projector；只有 workflow 能推进 journal，恢复不靠后台轮询或 Redis 锁。
6. 运行 `uv run pytest tests/unit/orchestration tests/integration/test_phase_one_restart.py -v`，提交：`feat: make phase one recovery idempotent`，body 说明 Why：把事务缝隙变成显式可恢复状态，而非猜测任一事实源。

### Task 10：暴露三个真实消费者 API 能力

**Files:**
- Create: `apps/api/src/ai_stack_api/routes/requirements.py`
- Create: `apps/api/src/ai_stack_api/schemas/phase_one.py`
- Create: `apps/api/src/ai_stack_api/errors.py`
- Modify: `apps/api/src/ai_stack_api/dependencies.py`
- Modify: `apps/api/src/ai_stack_api/main.py`
- Modify: `apps/api/src/ai_stack_api/routes/__init__.py`
- Test: `tests/unit/api/test_phase_one_routes.py`
- Test: `tests/integration/test_phase_one_api.py`

1. 用 Fake `PhaseOneWorkflow` 写 POST requirements、GET workspace、POST resume 的请求/响应红测；所有修改请求要求 UUID command ID 与明确版本。
2. 写错误映射红测：七个稳定 code、409 双版本、跨租户 404、422 字段错误；响应和日志不回显输入原文。
3. 写真实 persistence integration，验证路由不直接调用 Repository/Graph/Checkpointer，事务由 workflow/UoW 管理。
4. 实现 Pydantic HTTP schema、依赖装配与 exception handler；保留阶段 0 endpoint 契约。
5. 运行 `uv run pytest tests/unit/api tests/integration/test_phase_one_api.py -v`，提交：`feat: expose phase one workflow api`，body 说明 Why：以三个业务能力满足真实 Workbench 消费者，不预埋同义接口。

### Task 11：升级 Workbench 到 Phase 1 用户闭环

**Files:**
- Modify: `apps/web/src/lib/api.ts`
- Modify: `apps/web/src/lib/api.test.ts`
- Modify: `apps/web/src/features/projects/workbench.tsx`
- Modify: `apps/web/src/features/projects/workbench.test.tsx`
- Modify: `apps/web/src/app/globals.css`
- Modify: `apps/web/package.json`
- Create: `apps/web/playwright.config.ts`
- Create: `apps/web/e2e/phase-one.spec.ts`
- Modify: `pnpm-lock.yaml`

1. 实现前先读 `apps/web/AGENTS.md` 指向的本地 Next.js 16 文档；记录使用的表单/Client Component 指南路径，不依据旧训练记忆。
2. 先扩展 `PhaseOneApi` contract tests：提交需求、读取 workspace、resume、结构化 ApiError 双版本；每个修改生成并复用稳定 command ID。
3. 写组件红测：输入完整需求直达 RESEARCH；缺失需求展示问题；回答后展示新版本；409 保留 textarea 内容并显示刷新提示；敏感原文不出现在错误 UI。
4. 实现单一 Workbench 状态面板：自然语言输入、结构化预览、缺失字段、问题/回答、当前状态、Run vN/Requirement vM、恢复结果；不实现状态时间线。
5. 加 Playwright，写真实浏览器场景覆盖 AC-01/13；运行 `pnpm test:web && pnpm typecheck:web && pnpm build:web`。
6. 启动隔离栈后运行 `pnpm --filter @ai-stack/web exec playwright test apps/web/e2e/phase-one.spec.ts`，保存 reviewer 截图证据。
7. 提交：`feat: complete phase one workbench flow`，body 说明 Why：让用户看到决策输入、缺失和版本保护，而非只看到最终状态。

### Task 12：Compose Smoke、CI、文档与最终验收

**Files:**
- Modify: `scripts/smoke.py`
- Modify: `tests/unit/test_smoke_script.py`
- Modify: `tests/smoke/test_compose_contract.py`
- Modify: `.github/workflows/ci.yml`
- Modify: `README.md`
- Create: `docs/learning/phase-1-code-walkthrough.md`
- Modify: `docs/features/F001-phase-1-requirements-state-machine.md`
- Modify: `docs/review/phase-1-ac-review.md`

1. 先写 Smoke 红测：固定 Mock 缺失输入 → CLARIFY → resume → RESEARCH；断言双版本、问题 ID、`DEMO_UNVERIFIED`、Phase 2 零调用。
2. 扩展 Compose contract，要求 API 镜像包含 agents/orchestration、Checkpointer setup 可重复、四服务健康；使用独立 Compose project/卷/端口，不连接生产 Redis 6399。
3. 更新 CI：新增 contract/graph/security/evals；Playwright 与 Compose Smoke 在隔离服务上运行；依赖和 Prompt/规则版本进入证据输出。
4. 更新 README 十分钟演示和安全边界；写 Phase 1 中文代码导读，解释 seam、版本、journal、崩溃恢复和面试表达。
5. 运行完整验证矩阵：

```powershell
uv sync --frozen --all-packages
uv run pytest tests/unit -v
uv run pytest tests/contract tests/graph tests/security tests/evals -v
uv run pytest tests/integration -v -m integration
uv run pytest tests/smoke/test_compose_contract.py -v -m smoke
pnpm install --frozen-lockfile
pnpm test:web
pnpm typecheck:web
pnpm build:web
# REDIS_URL 已在 compose.yaml 固定为容器内部地址（redis://redis:6379/0），宿主全局 REDIS_URL 无法劫持 API 容器（与 Clowder 生产 Redis 6399 隔离）
# 使用 127.0.0.1 而非 localhost：Windows + Chromium 会把 localhost 解析为 ::1（IPv6），而 compose 仅绑定 IPv4，导致页面「服务未就绪」
$env:API_PORT = '18000'
$env:WEB_PORT = '13000'
$env:NEXT_PUBLIC_API_BASE_URL = 'http://127.0.0.1:18000'
$env:WEB_ORIGIN = 'http://127.0.0.1:13000'
$env:SMOKE_API_BASE_URL = 'http://127.0.0.1:18000'
$env:SMOKE_WEB_BASE_URL = 'http://127.0.0.1:13000'
docker compose -p ai-stack-phase1-acceptance up --build --detach --wait
uv run python scripts/smoke.py
docker compose -p ai-stack-phase1-acceptance ps --all
docker compose -p ai-stack-phase1-acceptance down --volumes
Remove-Item Env:API_PORT,Env:WEB_PORT,Env:NEXT_PUBLIC_API_BASE_URL,Env:WEB_ORIGIN,Env:SMOKE_API_BASE_URL,Env:SMOKE_WEB_BASE_URL
```

6. 逐项勾选 F001 AC-01～AC-15，记录精确测试数量、隔离环境和失败例外；不得只写“全绿”。
7. 提交：`docs: record phase one acceptance evidence`，body 说明 Why：让实现完成声明可由另一个个体独立复现。
8. 发起独立 review；reviewer 必须复跑 crash matrix 与浏览器路径。放行后更新 AC-16、评审 verdict 和 F001 status；未经复核不 merge。

## 6. AC / 不变量 / 任务映射

| AC | 不变量 | 实施任务 |
|---|---|---|
| AC-01 | INV-01/02/14 | T8/T10/T11/T12 |
| AC-02 | INV-04/05/12 | T3/T5/T6 |
| AC-03 | INV-16 | T3/T4 |
| AC-04 | INV-16 | T3/T4 |
| AC-05 | INV-02/03 | T4/T8/T9/T10 |
| AC-06 | INV-03/06/08/09 | T6/T7/T9 |
| AC-07 | INV-03/06/07 | T6/T9/T10 |
| AC-08 | INV-01/13 | T3/T5/T6/T10 |
| AC-09 | INV-09/10 | T7/T9 |
| AC-10 | INV-11/12 | T4/T5/T6/T9/T10 |
| AC-11 | INV-14 | T8/T12 |
| AC-12 | INV-16 | T4/T8 |
| AC-13 | INV-07/15 | T10/T11 |
| AC-14 | INV-04/05 | T5/T6/T9 |
| AC-15 | INV-01～16 | T12 |
| AC-16 | 全部 | 独立 review |

## 7. Open Questions

### 技术 OQ（实现中用 contract test 自决）

1. `AsyncPostgresSaver` 在锁定版本下返回的 checkpoint ID/metadata 具体形态：由 Task 7 真实 PostgreSQL contract 固定，不把内部表结构泄露给业务 interface。
2. API lifespan 使用单连接还是 pool：先以单进程 Compose 的最小安全 lifecycle 实现；若 contract 显示并发串行成为真实问题，再在同 interface 下替换 pool，不提前增加 fallback。
3. CriticalFieldPolicy v1 的条件谓词：以 22 个具名场景反推最小规则集，规则与 fixture 同提交；不让 LLM 自由决定路由。

### 价值 OQ

无。未脱敏原文、正式认证、状态时间线和真实模型 Eval 均已由 Phase 1 非目标排除，不需要 operator 再做技术 A/B 裁决。

## 8. 开工门禁（历史已满足）与最终关闭状态

阶段 1 开工前要求如下；截至最终基线 `878c315` 均已满足：

- [x] 设计规格 §16.1 与 F001 AC 无冲突；
- [x] 本计划回答 P1-1 的更新 interface、双事实职责与状态权威三问；
- [x] P1-2 的 Run version 有明确消费路径；
- [x] P1-3 的 `DEMO_UNVERIFIED` 已进入 Schema 和 AC；
- [x] P1-4 显式映射作为第一个行为改动前置任务完成，提交为 `316acbf`；
- [x] 独立 reviewer 对规格/计划修订给出聚焦放行，并在实现完成后签署 AC-01～AC-16。

历史执行路径为：聚焦评审放行 → 从 Task 1 按 TDD 实施 → 实现候选 `59c1378` → 独立实现复核 `63f1179` → 环境加固 `2253482` / `ef8db02` → co-creator 批准关闭 → 最终关闭复核 `878c315`。F001 状态为 `closed`，阶段 2 可从该冻结基线开始规划。

## 9. 阶段 1 实施复盘与可复用意见

### 9.1 最终证据基线

阶段完成结论必须绑定最终 SHA，而不是只引用曾经通过的中间候选：

| 证据 | 最终结果 | 用途 |
|---|---|---|
| 最终 SHA | `878c315f720f7d221198f9d5144563e9d92b4386` | 阶段 1 冻结基线与默认分支 HEAD |
| 独立实现复核 | `63f1179`，verdict `APPROVED` | 对照 AC-01～AC-16 与实现机制复验 |
| 最终关闭复核 | `878c315` | 核对关闭依据、环境加固与 co-creator 批准 |
| GitHub Actions | run `33151353534`，三个 job 全部成功 | 在最终 SHA 上验证 Python、Web 与隔离 Compose 全矩阵 |
| 最终浏览器证据 | Playwright 2/2，一次通过 | 澄清闭环与 409 草稿保留；未再次出现此前的单次 404 |

最终 run 的覆盖范围为：Python 99 个测试；Web 9 个测试、TypeScript 检查和 Next.js 生产构建；四服务 Compose 构建与健康检查；`scripts/smoke.py` 一条完整流程；真实 Chromium Playwright 2/2。不能把“三个 job 绿色”缩写成无法复验的“全绿”。

> **关闭后维护说明（2026-08-29）：** `878c315` 仍是阶段 1 功能关闭基线。`d055ef1` 是从后续文档复盘基线 `8854cda` 形成的初始维护实现；`db95285` 是首次独立审核冻结候选，审核结论为 `With fixes`；`29d286c` 修复了 reviewer 发现的 `search_path` 关系解析问题。只有审核修复形成新冻结 SHA、通过同 SHA 远端 CI 并获独立复审接受后，才能成为阶段 2 的推荐起点。执行与证据归档见[阶段 1 最终收口实施计划](2026-08-29-ai-stack-architect-phase-1-finalization.md)。

### 9.2 可复用工程意见

1. **CI 绿色是证据，不是里程碑关闭本身。** 阶段关闭还必须同时具备逐项 AC 证据、独立 reviewer 签署、最终 SHA 复验和 co-creator 的价值级批准。
2. **验收命令也是系统边界的一部分。** `compose.yaml` 必须固定容器内部 `REDIS_URL=redis://redis:6379/0`，避免宿主同名变量把容器指向保留 Redis 6399；Windows 浏览器路径使用 `127.0.0.1`，避免 `localhost → ::1` 与 Compose IPv4 绑定不一致。
3. **偶发通过不能替代根因定位。** 早期 CI 中 Playwright 首尝试曾出现一次 `createRun` 404；最终 run 未复现，因此它不构成阶段 1 阻塞项。若阶段 2 再次出现，必须采集请求时序、API 启动日志和容器健康变化，确认根因后修复，禁止单纯增加 retry。
4. **文档状态必须跟随事实源收敛。** F001 是验收状态真相源；评审报告保存 reviewer 结论；关闭记录保存最终证据；README 与总体设计只投影这些状态，不应继续保留“等待验收/等待开工”的旧描述。
5. **集成方式必须写清楚。** 本阶段沿用阶段 0 先例：PR 用于干净环境 CI，不通过 merge commit 集成；关闭后将默认分支从阶段 0 分支切换到 `feat/phase-1-requirements-state-machine`。因此 PR #1 的 `CLOSED` 且 `mergedAt=null` 是已记录决策，不是遗漏合并。

### 9.3 遗留项裁决

| 项目 | 裁决 | 后续动作 |
|---|---|---|
| README、总体设计、评审清单与关闭记录中的旧状态 | **已由 `d055ef1` 收敛** | 已统一投影 `F001=closed`、最终关闭 SHA `878c315` 与最终 run `33151353534`；Task 1～12 的历史实施步骤未改写 |
| P0-2：`0002_tenant_project_fk.py` 硬编码 PostgreSQL 外键名 | **初始实现 `d055ef1`；审核修复 `29d286c`；待新 SHA CI 与复审** | 0002 用 `to_regclass` 按真实 `search_path` 解析关系 OID，再从 `pg_constraint` 按列关系定位约束；真实 PostgreSQL 测试覆盖非默认名称、跨 schema 搜索及零/多候选 fail-closed；`0001` 保持不变 |
| P0-4：领域对象与 ORM 显式映射 | 已由 `316acbf` 完成 | 只需回填旧修正清单状态，不再创建实现任务 |
| Playwright 单次 404 | 最终 run 未复现，关闭为观察项 | 仅在再次复现时按系统化调试流程立项，不预先增加 retry 或 fallback |
| 未认证的 `X-Tenant-ID` | Phase 1 明确的演示边界，不是本阶段遗留 | 在正式 HITL/RBAC 能力进入范围前建立认证与可信操作者身份方案 |

### 9.4 进入阶段 2 前的最小检查

阶段 2 规划开始前只需要完成以下收敛，不回开阶段 1 功能范围：

- [x] 将 README、总体设计状态、阶段 1 评审清单和关闭记录同步到最终关闭证据；
- [x] 将 P0-2 作为独立维护项实现并用真实 PostgreSQL 升级测试保护，不混入阶段 2 检索功能；
- [ ] 按[阶段 1 最终收口实施计划](2026-08-29-ai-stack-architect-phase-1-finalization.md)完成维护候选的远端 CI、独立审核与最终证据归档；
- [ ] 审核通过后，以最终维护 SHA 创建阶段 2 规格；若维护候选未获接受，则阶段 2 仍以功能关闭基线 `878c315` 开始，不隐式吸收未审核改动。

阶段 2 规划本身继续遵守 Clowder 保留端口 3003/3004 与生产 Redis 6399 边界；新增状态对象、知识版本或 Evidence Snapshot 前重新执行 Stateful Object Gate，不复用 Phase 1 journal 作为通用工作流数据库。这些是阶段 2 的开工要求，不是阶段 1 的未完成功能。

[布丁/gpt-5.6-sol🐾]
