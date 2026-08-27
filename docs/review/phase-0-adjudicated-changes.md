# 阶段 0 评审裁决与修改意见

> 日期：2026-08-27
> 状态：CLOSED
> 适用分支：`feat/phase-0-foundation`（基准 `1e6ed48`）
> 来源：Qoder 双轴评审、研发复核、产品复核与 co-creator 的收尾指令

本文件是 Qoder 评审意见的执行解释层。`phase-0-final-review.md` 保留原始发现，`phase-0-fixes.md` 保留问题详情；两者与本文件冲突时，以本文件的处置结论为准。

## 总体结论

阶段 0 功能性完成标准已经达成，剩余问题属于文档、示例契约、验收断言和遗留文件收尾，不需要架构返工。Qoder 的发现作为候选输入吸收，不机械执行其建议修法。

## 逐项裁决

| 项目 | 裁决 | 执行动作 | 阶段 0 阻塞 |
|---|---|---|---|
| P0-1 `X-Tenant-ID` 信任模型 | 采纳 | README 与设计规格明确客户端自报身份仅用于本地演示；同步修正阶段 1 前置文档中“已经声明”的超前表述 | 是 |
| P0-2 动态查找外键名 | 降级为可选加固 | 本轮不改 0002；规范升级路径由不可变的 0001 决定且已有升级测试。未来迁移从创建时显式命名约束 | 否 |
| P0-3 Node 22→24 | 采纳 | 阶段 0 计划统一回写 Node 24，并记录实现偏离原因 | 是 |
| P0-4 显式 ORM 映射 | 延期 | 保留为阶段 1 前置，在引入 `RequirementSpec` 等大型契约前完成 | 否 |
| P0-5 `PhaseZeroApi` | 改写 | 保留真实消费者使用的 `getHealth/createProject/startRun`；计划示例同步为现有接口，不新增同义 `readiness()` 或无人消费的 `getRun()` | 是 |
| P0-6 Smoke `version == 1` | 采纳 | 先补错误版本会失败的测试，再为创建返回与查询返回增加显式版本断言；复用迁移约束 helper | 是 |
| P0-7 Workbench 单按钮流程 | 采纳实现 | 回写计划和测试示例为“创建项目并启动运行”单按钮流程，不改前端行为 | 是 |
| P0-8 `docker-anonymous` | 删除 | 已确认无代码、CI、环境变量或文档消费，删除夹具并运行集成测试 | 是 |

阶段 1 必须定义“运行状态读取与恢复”的真实消费者，再选择 GET、SSE 或缓存查询等接口；本轮不提前固化为 `getRun()`。

## Qoder 报告修订

1. 将“9 条完成标准全部达成”改为“功能性完成标准已达成，文档与示例契约尚未完全对齐”。
2. 将“约半天”保留为粗略估计，不作为排期承诺。
3. 明确双轴评审产出是候选发现，须经人工裁决后进入执行清单。

## 明确不在本轮范围

- 不实现登录、RBAC、租户认证或 HITL；
- 不修改已提交的 `0001_phase0.py`；
- 不为阶段 1 预埋新的前端方法、状态迁移或 LangGraph 行为；
- 不把阶段 0 关闭绑定到尚未批准的 MVP 信任与验收契约；
- 不执行 P0-2 与 P0-4 的可选改造。

## 实施与验证结果

- TDD：先证明 Run `version=2` 不会使旧 Smoke 失败，再加入创建返回与回读返回的 `version == 1` 断言；负向用例转绿。
- Python：24 项全部通过，覆盖 Unit、Repository/Migration Integration 与 Compose Contract。
- Web：Vitest 2 个文件 / 4 项通过，TypeScript 类型检查与 Next.js 生产构建通过。
- 隔离运行时：使用独立 Compose 项目 `ai-stack-phase0-acceptance`、独立卷和宿主端口 8800/3300，四服务均为 healthy；Smoke 成功创建项目并回读 `status=INTAKE`、`version=1` 的 Run；随后已删除该验收项目的容器、卷、网络与临时镜像标签。
- 构建环境说明：首次隔离 `--build` 在拉取 Dockerfile frontend 时被 Docker Hub 认证端点的网络拒绝阻断，未进入项目构建。因为本轮未修改 API/Web 应用代码，运行时验收改用当前分支已有本地镜像；改动后的宿主机 Smoke 脚本真实调用了全新的隔离栈。Web 生产构建与全部 Python 测试仍使用当前工作树重新执行。
- 一致性：Node 24、`PhaseZeroApi` 真实方法、单按钮交互与计划已对齐；`docker-anonymous` 无运行时引用；`git diff --check` 通过。

## 完成门禁

- Python Unit、Integration、Migration 与 Compose Contract 全绿；
- Web Test、Typecheck、Build 全绿；
- 隔离 Compose 环境中的完整 Smoke 通过；
- 文档、计划示例与实际接口/交互一致；
- `git diff --check` 通过，工作树只包含本轮预期改动；
- 跨个体 review 通过后方可关闭阶段 0。

## 跨个体 review

缅因猫于 2026-08-27 对 `fbe0f30` 与 `5376866` 完成独立复核并放行：P0-1～P0-8 裁决均被正确兑现或如实延期，验证证据与 Docker Hub 网络边界记录一致，未混入阶段 1 行为。

## 里程碑关闭

co-creator 于 2026-08-27 批准正式关闭阶段 0。P0-2 作为可选迁移加固保留，P0-4 由阶段 1 前置项承接；二者均不构成阶段 0 未完成项。
