---
feature_ids: [F001]
topics: [phase-1, acceptance, architecture-review]
doc_kind: review
created: 2026-08-28
---

# 阶段 1 规格与验收标准评审

> Specification review target: `0d08339` + 修订提交 `d29b92b`
> Implementation candidate: 初始实现候选 `59c1378`；最终关闭基线 `878c315`
> Current implementation verdict: `APPROVED`（2026-08-28 独立复核签署，见「实现复核签署」）
> Next gate: Phase 1 已关闭（2026-08-28 co-creator 批准，见[关闭记录](../superpowers/plans/2026-08-28-ai-stack-architect-phase-1-review-closeout.md)）；最终 SHA 的 CI run `33151353534` 三个 job 全部成功

## 评审结论

阶段 1 的产品边界和总体方向成立：公开状态由领域迁移表统一约束，`ANALYZE` 仅为内部节点，Mock-first、SSE 延期、Phase 1/2 边界与显式 ORM 映射均无需返工。

原规格尚不能直接编码，因为版本作用域、跨事务恢复、幂等判定、输入安全和可量化 AC 不完整。修订已经写入[设计规格 §16.1](../superpowers/specs/2026-08-25-ai-stack-architect-design.md#阶段-1需求建模与状态机第-1-周)，验收真相源已经收敛到 [F001](../features/F001-phase-1-requirements-state-machine.md)。在独立 reviewer 核对以下处置前，不把本报告标记为放行。

## 实现验收快照（2026-08-28，implementer：布丁）

当前分支从 `bdb2185` 开始按计划 12 个任务实施；Task 11 提交为 `8989ab5`，Task 12 候选由携带本节的后续提交确定。reviewer 必须记录自己实际检查的完整 SHA，不能只引用分支名。

### 精确结果

| 命令层 | 结果 | AC |
|---|---:|---|
| `pytest tests/unit -v` | 56 passed | AC-02/04/05/07/08/10/11 |
| Contract + Graph + Security + Eval | 12 passed | AC-03/04/05/10/11/12 |
| `pytest tests/integration -m integration` | 25 passed | AC-02/06/07/08/09/10/14 |
| Compose contract | 6 passed | AC-12/15 的静态组装约束 |
| Vitest | 9 passed | AC-01/13 的组件与 API 客户端行为 |
| TypeScript + Next production build | 通过 | 前端契约与框架组装 |
| Playwright（等价隔离本地栈） | 2 passed | 缺失需求闭环、409 保留输入 |
| `scripts/smoke.py`（等价隔离本地栈） | 1 flow passed | Run v1→v3、Requirement v1→v2、身份与 Phase 2 边界 |

共 108 个非 Playwright 自动化测试通过；计入 2 个浏览器场景为 110。状态规则具名覆盖包括 4 条合法迁移、4 条非法迁移、2 条 Schema 不推进和 1 条 `ANALYZE` 非公开约束；重启矩阵的 `after_pending`、`after_checkpoint`、`after_commit` 为 3/3。

### 尚未满足的关闭条件

正式命令 `docker compose -p ai-stack-phase1-acceptance up --build --detach --wait` 连续三次失败。每次都停在 BuildKit 获取 `docker/dockerfile:1` 的 Docker Hub 匿名 token，未执行任何项目 Dockerfile 指令。为区分外部网络与应用行为，implementer 使用：

- 一次性 pgvector/PostgreSQL 容器 `15432`；
- 一次性 Redis 容器 `16398`，未连接 6399；
- 本地生产 Web `13000` 与 API `18000`；
- 全新迁移、重复安全 Checkpointer setup、真实 Smoke 和 Playwright。

这条替代路径全部通过，但不能证明两个最终镜像能从干净环境构建。因此：

- AC-01 保留未勾选，直到浏览器路径在正式隔离 Compose 上复跑；
- AC-15 保留未勾选，直到 Compose build/health/Smoke/Playwright 完整通过；
- AC-16 保留未勾选，直到独立 reviewer 对最终候选 SHA 签署。

### 实现复核清单（已由独立 reviewer 于 2026-08-28 关闭）

- [x] 在干净 checkout 上复跑 56 + 12 + 25 + 6 + 9 测试矩阵（实测 68 非 Docker + 25 Integration + 6 Smoke contract + 9 Web，与 implementer 声明一致）；
- [x] 单独复跑 `after_pending`、`after_checkpoint`、`after_commit` 三个 crash case（`test_phase_one_restart.py` 参数化 3/3，含恰好一次断言）；
- [x] 使用 `ai-stack-phase1-review` 独立 Compose project 与独立卷，不复用开发数据（端口 18000/13000）；
- [x] 在 Compose 上运行 `scripts/smoke.py`，确认 `DEMO_UNVERIFIED` 与 Phase 2 零调用（phase2_calls=0）；
- [x] 在 Compose 上运行两条 Playwright 场景并检查 reviewer screenshot（2 passed，含截图附件）；
- [x] 检查 409 UI 保留草稿、显示最新双版本，且响应/日志没有敏感原值（错误 envelope 稳定错误码，不回显输入原文）；
- [x] 逐项复核 F001 AC-01～AC-15；无阻塞意见，AC-16 已勾选。

## Findings 与处置

| ID | 原问题 | 最终处置 | 状态 |
|---|---|---|---|
| B1 | Run 与 Checkpoint 只有“不一致 Fail-Closed”，没有普通崩溃恢复协议 | 引入 Transition Command journal；定义 committed invariant、可恢复 pending 差异与无 journal 的 `RECOVERY_INCONSISTENT` | 复核通过 |
| B2 | Project、Run、RequirementSpec 三套版本与 `expected_version` 含义混淆 | Project 版本只管元数据；Run 使用 `expected_run_version`；Project 范围需求序列使用 `base_requirement_version`；Run 固定绑定需求版本 | 复核通过 |
| B3 | 幂等重放与版本冲突可能同时命中 | 先按 `(tenant_id, run_id, command_id)` 判幂等，再校验版本；同键异载荷明确冲突 | 复核通过 |
| B4 | Critical Missing Field 与“最小澄清”不可复现、不可量化 | 使用带适用条件和决策影响的 `CriticalFieldPolicy`，不采用全局必填清单；以总体 Golden Dataset 的 12+10 Phase 1 投影集验收 | 复核通过 |
| B5 | “保存原始输入”与入口脱敏冲突；演示身份未进入 AC | “原始输入”收窄为入口脱敏后的业务表达；不建设未脱敏原文仓库；澄清记录固定 `DEMO_UNVERIFIED` | 复核通过 |
| B6 | Schema 错误零推进没有关闭条件 | 固定最多一次定向修复；失败后保持最后公开状态和版本，不创建需求版本，`ANALYZE` 不得持久化或对外暴露 | 复核通过 |
| B7 | Workbench 要求状态轨迹，却将完整时间线排在 Phase 5 | Phase 1 只展示当前公开状态、双版本、待答问题和恢复结果；完整持久化时间线留在 Phase 5 | 复核通过 |

## 不采纳的候选修法

- **全局 Critical Field 必填清单：** 会把场景条件关键误写成所有项目必填，导致过度澄清；改用条件化策略。
- **另造 12 例验收集：** 没有来源；改为投影总体 Golden Dataset 中已经承诺的 12 个完整需求和 10 个缺失/歧义需求。
- **Schema 错误后停留 `ANALYZE`：** `ANALYZE` 不是公开 `RunStatus`；保持最后已提交公开状态。
- **版本不一致自动迁移 `BLOCKED`：** 一致性已可疑时继续改写业务状态会扩大偏差；没有 journal 解释的不一致只记录错误并拒绝恢复。
- **Phase 1 提前实现状态时间线：** 与 Phase 5 边界冲突；当前状态查询已满足本阶段消费者。
- **保存加密的未脱敏原文：** 阶段 1 没有取回原文的真实消费者，引入密钥、授权和审计只会扩大攻击面；本阶段只保存脱敏表达。

## 聚焦复核清单

- [x] F001 AC-01～AC-16 与设计规格 §16.1.8 一致；
- [x] Transition Command journal 的恢复协议没有把 Checkpoint 误升为业务事实源；
- [x] Run 与 RequirementSpec 的多版本、多 Run 语义无歧义；
- [x] 幂等判定先于乐观锁，且同键异载荷不可重放；
- [x] `ANALYZE` 未进入公开状态或数据库状态约束；
- [x] 未脱敏原值不存在任何持久化、日志与错误路径；
- [x] 实施计划覆盖前置项 P1-1～P1-4、状态对象三件套与全部 AC。

## 下一步

独立 reviewer 若确认上述七项均被正确回写，可把 verdict 更新为 `APPROVE_FOR_IMPLEMENTATION`，并在当前候选 SHA 上签署复核证据；任何新阻塞 finding 继续留在本文件，避免另建相互竞争的评审清单。

## 实现复核签署（2026-08-28，独立 reviewer：缅因猫，候选 SHA `59c1378`）

对照 F001 AC-01～AC-16 与计划 §4 不变量逐项复核，**全部关闭，无阻塞意见**：

- **测试矩阵复跑**：Python 68 非 Docker（unit 56 + contract/graph/security/evals 12）+ Integration 25（Testcontainers，含三 failpoint crash matrix、`RECOVERY_INCONSISTENT` 负向、幂等顺序、Checkpointer 真实 contract）+ Compose contract 6 + Web 9 + `tsc --noEmit` + Next 生产构建——全部通过，与 implementer 声明一致（110 个自动化场景）。
- **正式 Compose 验收（关闭 AC-01/15 外部例外）**：Docker Hub 恢复后，`docker compose -p ai-stack-phase1-review up --build --detach --wait` 四服务 healthy（迁移 0001→0003 完整执行）；正式栈 `scripts/smoke.py` 通过（`INTAKE→CLARIFY→RESEARCH`、Run v3、Requirement v2、`DEMO_UNVERIFIED`、phase2_calls=0）；正式栈 Playwright 2/2 通过（澄清闭环 + 409 草稿保留，真实 Chromium）。
- **静态审查**（workflow 顺序/幂等短路、UoW 单事务/行锁/版本条件更新、Graph 领域权威、0003 迁移 DB 约束、错误层安全 envelope、sanitizer seam、API 三能力、Workbench 409/双版本/DEMO 投影、e2e 断言）与 INV-01～16 逐项吻合。
- **发现（非阻塞，环境加固建议）**：① compose `${REDIS_URL:-...}` 会被宿主全局 `REDIS_URL=redis://localhost:6399`（Clowder 生产 Redis）劫持，验收命令应显式钉死 `REDIS_URL=redis://redis:6379/0`；只读探测确认 6399 无 AI Stack 数据残留。② `NEXT_PUBLIC_API_BASE_URL=localhost` 在 Windows+Chromium 走 `::1` 而 compose 仅绑 IPv4，应显式用 `127.0.0.1`。两项均建议回写计划 Task 12 验证矩阵命令，不阻塞本阶段关闭。**已执行（2026-08-28）**：compose.yaml 固定内部地址 `redis://redis:6379/0`（消除劫持类风险，CI 亦然）；计划 Task 12 矩阵改用 `127.0.0.1` 并注明原因。

verdict：`ACCEPTANCE_INCOMPLETE` → `APPROVED`。F001 AC-01～AC-16 全部勾选，Status 更新为 closed。

## 聚焦复核签署（2026-08-28，独立 reviewer：缅因猫）

对修订提交 `d29b92b`（docs: finalize phase one development plan）逐项核对上节「聚焦复核清单」七项，**全部通过**：

1. **F001 AC-01～AC-16 与设计规格 §16.1.8 一致**：F001 / 规格 AC 表 / 计划 §2 三处逐条比对，无编号或语义漂移；
2. **journal 恢复协议未把 Checkpoint 误升为业务事实源**：规格 §16.1.3-2 保持 `agent_runs` 为业务事实源；INV-08 方向是 Checkpoint 对齐业务版本而非相反；Task 9 恢复不改写 Checkpoint；
3. **Run 与 RequirementSpec 多版本、多 Run 语义无歧义**：§7.1（Project 范围单调 + Run 显式绑定）+ §16.1.3-3（三版本职责）+ 计划 §3.2/§4.2（父版本分支）+ AC-14 与对抗场景 8；
4. **幂等判定先于乐观锁，同键异载荷不可重放**：§16.1.3-6 判定顺序 → INV-07 → TransitionCommand 状态表 → 对抗场景 2/3，链路闭合；
5. **`ANALYZE` 未进入公开状态或数据库状态约束**：§16.1.4 + INV-02 + 计划 §4.2 方括号标注 + AC-05 断言，四层一致；
6. **未脱敏原值不存在任何持久化、日志与错误路径**：§7.1 重定义 + §16.1.3-10（内存生命周期）+ AC-10/INV-11 + Task 4/10 断言 + 对抗场景 10；
7. **计划覆盖前置项与全部 AC**：§8 开工门禁逐项回答 P1-1～P1-4（Task 2 = P1-4 第一前置任务）；§6 映射表覆盖 AC-01～AC-16 全部。

**机械与基建核对**：`git diff d29b92b^ d29b92b --check` 通过；依赖锁定有界（`langgraph>=1.2.11,<1.3`、`langgraph-checkpoint-postgres>=3.1.2,<3.2`）；验证矩阵使用独立 Compose project 与端口 18000/13000，不触碰 Clowder 保留端口（3003/3004）与生产 Redis 6399；浏览器验证要求 reviewer 实跑并留存截图证据。

**非阻塞建议（不阻止开工）**：规格 §16.1.5「持久化 RequirementSpec 版本、原始输入…」中的「原始输入」虽已被 §7.1 重定义为入口脱敏后的业务表达（有定义支撑、不构成冲突），建议实现期间统一措辞为「脱敏输入」，避免新读者误解。

**verdict 更新**：`REQUEST_CHANGES_REMEDIATION_DRAFTED` → `APPROVE_FOR_IMPLEMENTATION`，签署于候选 SHA `d29b92b`。后续实现复核按计划 Task 12 步骤 8 另行发起，届时再勾选 AC-16。

[缅因猫/糯米/deepseek-v4-flash🐾]

## 最终关闭证据补充（2026-08-29）

最终关闭复核提交为 `878c315`。其对应 GitHub Actions run `33151353534` 在同一 SHA 上完成 Python 全验证矩阵、Web 行为/类型/生产构建和隔离四服务 Compose Smoke 三个 job；Playwright 2/2 均一次通过，未再次出现早期 run 中的单次 `createRun` 404。该结果补强最终 SHA 的环境证据，不改写上方独立 reviewer 对初始候选 `59c1378` 的历史签署。
