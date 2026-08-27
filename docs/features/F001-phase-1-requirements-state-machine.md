---
feature_ids: [F001]
related_features: []
topics: [requirements, langgraph, state-machine, clarification, recovery]
doc_kind: spec
created: 2026-08-28
---

# F001：阶段 1 需求建模与状态机

> Status: review | Owner: @opus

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

- [ ] **AC-01 浏览器闭环：** 新建 `INTAKE` Run 后，用户可从浏览器提交缺失需求、查看结构化预览与问题、回答澄清，并看到新需求版本及最终 `RESEARCH`。
- [ ] **AC-02 不可变需求历史：** 新版本只追加不覆盖，包含父版本、脱敏来源与回答关联；每个 Run 绑定明确版本。
- [ ] **AC-03 关键字段质量：** 使用总体 Golden Dataset 中 12 个完整需求与 10 个缺失/歧义需求的 Phase 1 投影集；完整需求 100% 进入 `RESEARCH`，关键缺失场景 100% 进入 `CLARIFY`，关键字段 Recall ≥95%，非关键缺失不触发澄清。
- [ ] **AC-04 最小澄清：** Mock 模式的问题集合与场景期望集合精确匹配；每个问题关联一个或多个关键缺失字段，无开放式闲聊。
- [ ] **AC-05 Schema 失败零推进：** 一次定向修复仍失败后，Run 公开状态和版本不变，不创建需求版本，且任何持久化/API 数据都不出现 `ANALYZE` 状态。
- [ ] **AC-06 崩溃恢复恰好一次：** journal、Checkpoint、业务提交三个崩溃边界均能重启恢复；同一命令只产生一个答案、一个需求版本和一次 Run 推进。
- [ ] **AC-07 幂等与乐观锁：** 同命令同载荷返回既有结果；同命令异载荷返回 `IDEMPOTENCY_KEY_REUSED`；过期 Run/需求基线返回包含最新双版本的 409；三者均不重复写入。
- [ ] **AC-08 状态与租户边界：** 非法迁移零写入；跨租户读写统一 404；领域迁移表是唯一公开状态权威。
- [ ] **AC-09 异常不一致 Fail-Closed：** 无唯一未终结命令可解释的 Run/Checkpoint 差异返回 `RECOVERY_INCONSISTENT`，记录人工排查事件且不自动改写事实源。
- [ ] **AC-10 输入与身份安全：** API Key、邮箱、身份证类原值不进入模型之后的持久化载荷、journal、Checkpoint、数据库、日志或错误响应；澄清记录标记 `DEMO_UNVERIFIED`。
- [ ] **AC-11 阶段边界：** Run 进入 `RESEARCH` 后停止，不调用检索、容量、方案或报告模块。
- [ ] **AC-12 确定性离线模式：** 相同 Mock 输入和规则版本在断网 CI 中产生相同需求、问题、状态和版本。
- [ ] **AC-13 Workbench 冲突体验：** 页面展示当前状态、Run/需求版本、待答问题与恢复结果；409 时保留输入并提示最新版本，不静默覆盖。
- [ ] **AC-14 多 Run 隔离：** 同一 Project 的一个 Run 创建新需求版本时，其他 Run 的版本绑定、状态与恢复结果保持不变。
- [ ] **AC-15 验证矩阵：** Unit、Contract、Graph、Repository、Restart、API、Security、Web、Compose Smoke 全绿；状态迁移与恢复用例 100% 通过。
- [ ] **AC-16 独立复核：** 独立 reviewer 对照当前候选 SHA 与 AC-01～AC-15，关闭全部阻塞意见或取得可追溯延期裁决。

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
