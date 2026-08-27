---
feature_ids: [F001]
topics: [phase-1, acceptance, architecture-review]
doc_kind: review
created: 2026-08-28
---

# 阶段 1 规格与验收标准评审

> Review target: `0d08339` + 修订提交 `d29b92b`
> Current verdict: `APPROVE_FOR_IMPLEMENTATION`
> Next gate: 创建 Phase 1 worktree，从计划 Task 1 的失败测试开始 TDD 开发

## 评审结论

阶段 1 的产品边界和总体方向成立：公开状态由领域迁移表统一约束，`ANALYZE` 仅为内部节点，Mock-first、SSE 延期、Phase 1/2 边界与显式 ORM 映射均无需返工。

原规格尚不能直接编码，因为版本作用域、跨事务恢复、幂等判定、输入安全和可量化 AC 不完整。修订已经写入[设计规格 §16.1](../superpowers/specs/2026-08-25-ai-stack-architect-design.md#阶段-1需求建模与状态机第-1-周)，验收真相源已经收敛到 [F001](../features/F001-phase-1-requirements-state-machine.md)。在独立 reviewer 核对以下处置前，不把本报告标记为放行。

## Findings 与处置

| ID | 原问题 | 最终处置 | 状态 |
|---|---|---|---|
| B1 | Run 与 Checkpoint 只有“不一致 Fail-Closed”，没有普通崩溃恢复协议 | 引入 Transition Command journal；定义 committed invariant、可恢复 pending 差异与无 journal 的 `RECOVERY_INCONSISTENT` | 已写入规格，待复核 |
| B2 | Project、Run、RequirementSpec 三套版本与 `expected_version` 含义混淆 | Project 版本只管元数据；Run 使用 `expected_run_version`；Project 范围需求序列使用 `base_requirement_version`；Run 固定绑定需求版本 | 已写入规格，待复核 |
| B3 | 幂等重放与版本冲突可能同时命中 | 先按 `(tenant_id, run_id, command_id)` 判幂等，再校验版本；同键异载荷明确冲突 | 已写入规格，待复核 |
| B4 | Critical Missing Field 与“最小澄清”不可复现、不可量化 | 使用带适用条件和决策影响的 `CriticalFieldPolicy`，不采用全局必填清单；以总体 Golden Dataset 的 12+10 Phase 1 投影集验收 | 已写入规格与 F001，待复核 |
| B5 | “保存原始输入”与入口脱敏冲突；演示身份未进入 AC | “原始输入”收窄为入口脱敏后的业务表达；不建设未脱敏原文仓库；澄清记录固定 `DEMO_UNVERIFIED` | 已写入规格与 F001，待复核 |
| B6 | Schema 错误零推进没有关闭条件 | 固定最多一次定向修复；失败后保持最后公开状态和版本，不创建需求版本，`ANALYZE` 不得持久化或对外暴露 | 已写入规格与 F001，待复核 |
| B7 | Workbench 要求状态轨迹，却将完整时间线排在 Phase 5 | Phase 1 只展示当前公开状态、双版本、待答问题和恢复结果；完整持久化时间线留在 Phase 5 | 已写入规格，待复核 |

## 不采纳的候选修法

- **全局 Critical Field 必填清单：** 会把场景条件关键误写成所有项目必填，导致过度澄清；改用条件化策略。
- **另造 12 例验收集：** 没有来源；改为投影总体 Golden Dataset 中已经承诺的 12 个完整需求和 10 个缺失/歧义需求。
- **Schema 错误后停留 `ANALYZE`：** `ANALYZE` 不是公开 `RunStatus`；保持最后已提交公开状态。
- **版本不一致自动迁移 `BLOCKED`：** 一致性已可疑时继续改写业务状态会扩大偏差；没有 journal 解释的不一致只记录错误并拒绝恢复。
- **Phase 1 提前实现状态时间线：** 与 Phase 5 边界冲突；当前状态查询已满足本阶段消费者。
- **保存加密的未脱敏原文：** 阶段 1 没有取回原文的真实消费者，引入密钥、授权和审计只会扩大攻击面；本阶段只保存脱敏表达。

## 聚焦复核清单

- [ ] F001 AC-01～AC-16 与设计规格 §16.1.8 一致；
- [ ] Transition Command journal 的恢复协议没有把 Checkpoint 误升为业务事实源；
- [ ] Run 与 RequirementSpec 的多版本、多 Run 语义无歧义；
- [ ] 幂等判定先于乐观锁，且同键异载荷不可重放；
- [ ] `ANALYZE` 未进入公开状态或数据库状态约束；
- [ ] 未脱敏原值不存在任何持久化、日志与错误路径；
- [ ] 实施计划覆盖前置项 P1-1～P1-4、状态对象三件套与全部 AC。

## 下一步

独立 reviewer 若确认上述七项均被正确回写，可把 verdict 更新为 `APPROVE_FOR_IMPLEMENTATION`，并在当前候选 SHA 上签署复核证据；任何新阻塞 finding 继续留在本文件，避免另建相互竞争的评审清单。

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
