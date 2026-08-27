---
feature_ids: [F001]
topics: [requirements, langgraph, state-machine, journal, recovery, workbench]
doc_kind: learning
created: 2026-08-28
---

# AI Stack Architect 阶段 1 代码导读

这份导读从一次用户需求开始，解释它如何穿过脱敏、分析、状态图、Checkpoint、事务 journal、API 和 Workbench，最终成为可恢复的决策输入。阅读目标不是记住文件，而是理解每条边界为什么存在。

## 1. 先建立正确的心智模型

阶段 1 不是“让 LangGraph 管一切”。系统有两个事实源，并由一个显式协议连接：

```text
PostgreSQL 业务表                         LangGraph Checkpoint
Project / AgentRun / Requirement          节点输入、输出与恢复位置
            │                                      │
            └──── Transition Command journal ──────┘
```

- `agent_runs` 是公开状态、Run 版本和需求绑定的业务事实源；
- Requirement 表是 Project 范围的不可变版本历史；
- Checkpoint 是图执行位置与类型化节点结果的事实源；
- journal 解释两个事务之间允许出现的短暂差异。

如果没有唯一未终结命令能解释差异，系统返回 `RECOVERY_INCONSISTENT`，记录事件并停止，不猜测哪个事实源“更像是对的”。

## 2. 包边界：谁知道什么

| 包 | 拥有的知识 | 刻意不知道 |
|---|---|---|
| `packages/domain` | 需求、回答、版本、状态迁移、关键字段规则、端口 | FastAPI、SQLAlchemy、LangGraph |
| `packages/agents` | 脱敏、Mock/HTTP Provider、Schema 修复边界 | 状态迁移、数据库事务 |
| `packages/orchestration` | Graph、workflow、journal/checkpoint 执行顺序、workspace 投影 | SQL 细节、HTTP 路由 |
| `packages/persistence` | ORM、显式映射、UoW、context reader、PostgreSQL Checkpointer | 页面与 HTTP 语义 |
| `apps/api` | HTTP schema、租户头、错误信封、依赖装配 | Graph 内部节点、SQL 语句 |
| `apps/web` | 用户输入、当前决策输入、双版本、冲突恢复 | 数据库、Checkpoint 内部结构 |

这条依赖方向让领域迁移表保持唯一，不会在 Graph、API 和 UI 各出现一套互相漂移的状态规则。

## 3. 三种版本不要混在一起

### Project version

只保护 Project 元数据。阶段 1 的需求命令不使用它。

### AgentRun version

保护“这个 Run 下一步还能不能执行”。客户端发送 `expected_run_version`；成功业务推进后版本加一。阶段 1 的典型路径是：

```text
INTAKE / Run v1
   └─ 提交缺失需求 ─► CLARIFY / Run v2
                           └─ 提交回答 ─► RESEARCH / Run v3
```

### RequirementSpec version

是 Project 范围的追加序列。原始输入创建 v1；澄清回答创建 v2，并用 `parent_version_id` 与 `source_answer_id` 形成证据链。旧版本不覆盖。

同一 Project 可以有多个 Run。一个 Run 创建 v3，不会偷偷改变另一个 Run 已绑定的 v1；Run 绑定的是明确 `requirement_version_id`，不是“当前最新需求”。

## 4. Requirement Analyst：模型只提取事实

入口在 `packages/agents/src/ai_stack_agents/analyst.py`，顺序是：

1. `InputSanitizer` 在任何模型、journal、Checkpoint 或业务写入之前处理输入；
2. Provider 返回 `RequirementDetails`，只能表达用户支持的事实；
3. `CriticalFieldPolicy` 根据固定规则计算关键缺失；
4. 是否进入 `CLARIFY` 由领域策略决定，不交给模型自由判断。

生产接口允许接 OpenAI-compatible Provider，但默认 Compose 使用确定性 `MockRequirementProvider`。HTTP Provider 的 Schema 失败最多修复一次；第二次仍非法就抛出 `ANALYST_SCHEMA_INVALID`，Run 状态与版本不变。

规则版本固定为 `phase1-v1`，离线验收集在 `tests/fixtures/phase1_requirement_cases.yaml`。22 个案例来自总体 Golden Dataset 的 Phase 1 投影，不另造一套容易漂移的样本。

## 5. 受控 Graph：`ANALYZE` 只是内部节点

`packages/orchestration/src/ai_stack_orchestration/graph.py` 使用 LangGraph 执行分析，但公开状态仍由领域迁移表控制：

```text
INTAKE -- REQUIREMENT_MISSING --> CLARIFY
INTAKE -- REQUIREMENT_COMPLETE -> RESEARCH
CLARIFY -- CLARIFICATION_MISSING --> CLARIFY
CLARIFY -- CLARIFICATION_COMPLETE -> RESEARCH
```

`ANALYZE` 只描述瞬时执行步骤，不是 `RunStatus`。因此它不能出现在 API、数据库约束或 Workbench 中。这样实现细节不会变成难以迁移的业务契约。

图的输入与输出都是类型化模型，不在包间传递自由字典。Checkpoint metadata 包含命令、基线 Run 版本、目标 Run 版本、目标需求 ID 和规则版本，恢复时逐项匹配。

## 6. journal 如何跨越两个事务

一次命令的正常路径是：

```text
1. begin_command
   PENDING + 基线版本 + 规范化载荷指纹
          │
2. graph.run
   PostgreSQL Checkpoint 写入类型化 outcome
          │
3. mark_checkpointed
   CHECKPOINTED + checkpoint_id + target_run_version
          │
4. commit_transition（一个业务事务）
   answer + requirement + run + command=COMMITTED
```

`commit_transition` 必须原子写入回答、新需求版本、Run 状态/版本/绑定和命令结果。任何乐观锁冲突都会回滚整个业务事务，不能留下“答案有了但 Run 没前进”的半成品。

### 幂等判定为什么先于版本校验

网络超时后，客户端会用同一个 `command_id` 和同一载荷重试。虽然 Run 已经前进，服务端仍应返回第一次的已提交结果，而不是先报版本过期。

判定顺序固定为：

1. 同键同规范化载荷：返回既有结果；
2. 同键不同载荷：`IDEMPOTENCY_KEY_REUSED`；
3. 没有命中命令：再检查 Run version、Requirement baseline、当前状态。

## 7. 三个崩溃点如何恢复

集成测试在三个位置注入进程崩溃：

| 崩溃位置 | 重启后看到的事实 | 恢复动作 |
|---|---|---|
| `after_pending` | journal=PENDING，无可信 terminal checkpoint | 重新执行图，再走正常提交 |
| `after_checkpoint` | journal=CHECKPOINTED，有匹配 outcome | 复用 checkpoint outcome，提交业务事务 |
| `after_commit` | command=COMMITTED，业务状态已完成 | 直接投影当前 workspace，不重复写入 |

恢复永远不通过“把 Checkpoint 版本抄回 Run”修正业务事实。如果 checkpoint 缺失、metadata 不匹配，或版本差异没有唯一 journal 解释，系统 fail-closed。

## 8. API seam 为什么只有三个 Phase 1 能力

FastAPI 暴露：

| 能力 | 路径 |
|---|---|
| 提交原始需求 | `POST /api/runs/{run_id}/requirements` |
| 读取当前工作区 | `GET /api/runs/{run_id}/workspace` |
| 提交回答并恢复 | `POST /api/runs/{run_id}/resume` |

回答和恢复是一个幂等业务命令，不能拆成“先保存回答，再恢复”的两个客户端动作，否则会制造新的跨事务半状态。

路由只依赖 `PhaseOneWorkflow`。版本冲突返回当前 Run/Requirement 双版本；跨租户读写统一 404；七类领域错误映射成稳定、安全的 code，不回显输入原文或内部异常。

`PhaseOneWorkspace` 是页面唯一读取模型：当前 Run、绑定需求、待答问题、最近恢复错误，以及最新澄清的 `DEMO_UNVERIFIED` 身份投影。身份投影来自已提交需求的 `source_answer_id`，不是前端临时状态。

## 9. Workbench：展示当前坐标，不伪造时间线

`apps/web/src/features/projects/workbench.tsx` 负责命令和查询；`phase-one-panel.tsx` 只渲染当前 workspace。

前端有三个关键约束：

- 每个修改命令生成稳定 UUID；同一草稿重试复用，同一输入改变后才生成新 ID；
- 409 不静默重试，保留 textarea，并显示服务端最新双版本和刷新动作；
- 页面只展示当前公开状态、版本、结构化事实、问题与恢复结果。完整事件时间线留给 Phase 5。

TanStack Query 的 cache 保存服务器 workspace；组件不复制可推导的 Run/Requirement 状态。API 错误只消费白名单 code 与版本字段，不显示服务端自由文本。

## 10. 安全边界

- `X-Tenant-ID` 是本地演示输入，不是登录身份；
- 澄清记录只能是 `DEMO_UNVERIFIED`，类型与数据库 CHECK 双重限制；
- API Key、邮箱、身份证类原值在 Provider seam 之前脱敏；
- journal 只保存规范化脱敏载荷的指纹，不保存未脱敏请求；
- Checkpoint 使用严格 serializer，不允许任意模块反序列化；
- PostgreSQL/Redis 只在 Compose 网络内，API/Web 只发布到 loopback；
- 阶段 1 没有任何真实检索、容量、方案、报告或云资源写调用。

## 11. 怎样阅读测试

建议按失败成本从低到高阅读：

1. `tests/unit/domain`：状态、关键字段与不可变模型；
2. `tests/contract`：Mock 与 HTTP Provider 的共同语义；
3. `tests/graph`：路由、Checkpoint 和 Schema 修复上限；
4. `tests/security` 与 `tests/evals`：脱敏和 22 场景质量阈值；
5. `tests/integration/test_phase_one_uow.py`：原子提交、锁与幂等顺序；
6. `tests/integration/test_phase_one_restart.py`：三崩溃点重启；
7. `tests/integration/test_phase_one_api.py`：真实 HTTP + PostgreSQL 垂直切片；
8. `apps/web` 的 Vitest 与 Playwright：组件行为、409 和浏览器闭环；
9. `scripts/smoke.py`：组装后的四服务终态。

## 12. 面试表达

> 我没有把 LangGraph 当成业务数据库。Run 与 Requirement 在 PostgreSQL 中是业务事实，Checkpoint 只负责节点恢复，两者由 Transition Command journal 桥接。所有命令先做幂等判定，再做双版本乐观锁；三个事务崩溃边界都有真实 PostgreSQL 重启测试。Requirement Analyst 只抽取事实，关键性与状态迁移由确定性领域规则控制。前端展示当前状态和双版本，409 时保留用户输入。整个 Phase 1 可以离线 Mock 复现，到 RESEARCH 即停止，不越界执行 Phase 2。

可以继续追问自己：

1. 为什么 Checkpoint 不能成为 Run 状态事实源？
2. 为什么幂等判断必须先于版本冲突？
3. 为什么 Requirement version 是 Project 范围，而 Run 仍要固定绑定 ID？
4. 为什么 `ANALYZE` 不应该成为公开状态？
5. `after_checkpoint` 崩溃时，什么证据允许恢复，什么情况必须 fail-closed？
