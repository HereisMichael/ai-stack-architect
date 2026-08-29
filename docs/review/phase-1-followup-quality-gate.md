---
feature_ids: []
topics: [phase-1, quality-gate, migration, documentation]
doc_kind: quality-gate-report
created: 2026-08-29
---

# 阶段 1 关闭后加固：Quality Gate Report

- **检查时间：** 2026-08-29 02:59 +08:00
- **远端复验：** 2026-08-29 14:11～14:13 +08:00
- **工作树：** `D:\claudecode_project\AI Stack-phase1-followup`
- **分支：** `codex/phase1-followup-hardening`
- **远端默认分支：** `feat/phase-1-requirements-state-machine`
- **基线：** `8854cda`
- **范围：** 阶段 1 最终关闭证据同步；阶段 0 遗留观察项 P0-2（迁移外键名加固）。
- **原始要求：** `docs/review/phase-0-fixes.md` 的 P0-2；`docs/superpowers/specs/2026-08-25-ai-stack-architect-design.md` 的阶段 1 关闭状态。

## 愿景与交付完整性

| 要求 | 结果 | 证据 |
|---|---|---|
| 不修改已发布的 `0001_phase0` | ✅ | 差异仅修改 0002、迁移测试和文档 |
| 迁移按外键关系而非自动名称工作 | ✅ | `0002_tenant_project_fk.py` 查询 `pg_constraint`、表、schema 与列编号 |
| 找不到唯一旧外键时明确失败 | ✅ | `RuntimeError` 包含候选数量；缺失外键集成测试通过 |
| 非默认外键名数据库可升级 | ✅ | 真实 PostgreSQL 16 中重命名约束后升级到 `head` 的测试通过 |
| 阶段 1 文档反映最终关闭事实 | ✅ | README、规格、AC 评审与关闭报告统一到 `878c315` / CI `33151353534` |

本次是完整的内部加固切片；维护提交的首轮远端 CI 已完成，后续只需最终证据 SHA 复验与独立评审，不需要重写实现。

## 功能验收

| 项 | 状态 | 实现位置 | 测试覆盖 |
|---|---|---|---|
| 动态发现标量项目外键名 | ✅ | `packages/persistence/migrations/versions/0002_tenant_project_fk.py` | 非默认名称升级用例 |
| 零候选时拒绝继续 | ✅ | 同上 | 缺失旧外键用例 |
| 普通升级与往返迁移无回归 | ✅ | 同上 | `test_migrations.py` 全部 6 个用例 |
| 根因与 Red→Green 证据存档 | ✅ | `docs/bug-report/migration-0002-generated-fk-name/bug-report.md` | 文档检查 |

## 关闭门与尾项扫描

- 阶段 1 已由既有关闭报告和最终 CI 关闭；本次没有重开阶段 1 AC。
- P0-2 已从“可选加固”更新为“已完成”，没有新增 deferred / next phase / P2 实现尾项。
- 本次不生成新的阶段关闭报告；合入前仍必须经过独立代码评审，作者自检不替代 reviewer 放行。

## 设计稿与用户体验

- `*.pen` 扫描：无匹配。
- UI 改动：无。
- Dogfood-Your-Slice：🆗 可豁免（纯内部数据库迁移兼容性修复，无用户或智能体可感知交互变化）。
- 额外运行态验证：隔离 Compose 空库真实执行 `0001 → 0002 → 0003`，Smoke 通过，Playwright 2/2 通过。

## 架构所有权

- **Architecture cell：** persistence / database migration
- **Map delta：** none
- **Why：** 只加固现有 0002 迁移对历史 schema 的识别方式，不新增 Store、Queue、Router、Adapter 或服务边界。
- 仓库未提供 `check:architecture-ownership`、`check-hotfix-pattern.mjs` 或 `check-fallback-layers.mjs`；人工检查未发现新 fallback 层或架构边界变化。

## 本轮验证证据

| 验证 | 结果 |
|---|---|
| P0-2 Red | 旧实现稳定失败：PostgreSQL `UndefinedObject`，固定名称不存在 |
| P0-2 Green + 边界 | 迁移专项 6/6 通过 |
| Python Unit / Contract / Graph / Security / Evals | 68/68 通过 |
| 全部 Integration | 27/27 通过 |
| Compose Contract | 6/6 通过 |
| Web 行为测试 | 9/9 通过 |
| Web TypeScript | 通过 |
| Web production build | 通过 |
| 隔离四服务状态 | PostgreSQL、Redis、API、Web 全部 healthy |
| 阶段 1 Smoke | 通过：`INTAKE → CLARIFY → RESEARCH`，Run v3，Requirement v2，`phase2_calls=0` |
| Playwright | 2/2 通过 |
| `git diff --check` | 通过 |
| 远端 CI 首轮 | run `33237865491`，绑定 `edd0ef40592a25b1fcd0ae9017d4900eef90f244`，三个 job 全部成功 |
| 远端 CI 证据文档复验 | run `33238086421`，绑定 `66751740c4899424704907f7a786402d48ac0557`，三个 job 全部成功 |

### 远端 CI 首轮明细

| Job | Job ID | 时间（UTC） | 结果 |
|---|---:|---|---|
| Web 行为、类型与构建 | `99061912926` | 06:11:06～06:11:35 | success |
| Python 全验证矩阵 | `99061913042` | 06:11:06～06:12:01 | success |
| 隔离四服务 Phase 1 Smoke | `99062014740` | 06:12:04～06:13:52 | success |

运行入口：[`33237865491`](https://github.com/HereisMichael/ai-stack-architect/actions/runs/33237865491)。该运行由修复提交的默认分支 `push` 事件自动触发；Compose job 从头构建镜像并完成四服务健康检查、API Smoke、Playwright 及资源清理。GitHub 对部分 v4/v6 Action 给出 Node.js 20 运行时弃用提示，但 runner 已强制使用 Node.js 24，三个 job 均成功；该平台提示不改变本轮验证结论。

### 远端 CI 证据文档复验明细

| Job | Job ID | 时间（UTC） | 结果 |
|---|---:|---|---|
| Web 行为、类型与构建 | `99062515853` | 06:16:48～06:17:19 | success |
| Python 全验证矩阵 | `99062515985` | 06:16:48～06:17:27 | success |
| 隔离四服务 Phase 1 Smoke | `99062586872` | 06:17:29～06:19:15 | success |

运行入口：[`33238086421`](https://github.com/HereisMichael/ai-stack-architect/actions/runs/33238086421)，绑定证据文档提交 `66751740c4899424704907f7a786402d48ac0557`。三个 job 再次完成依赖安装、测试、构建、四服务 Smoke 与 Playwright。最后一次状态回写提交的 CI 以 GitHub 上的同 SHA check 为权威证据，不再为了把自己的 run ID 写回仓库而递归制造提交。

### 本机镜像构建说明

本机从头构建在读取 `docker/dockerfile:1` 时被外部网络阻断：Docker Engine 已配置 `http.docker.internal:3128`，但 `auth.docker.io` 的上游 IPv6 连接超时，失败发生在项目构建开始之前。为验证当前迁移，运行态检查复用了上一轮已验收的 API/Web 镜像，并把本分支 `0002_tenant_project_fk.py` 只读挂载到 API 镜像；因此该证据只证明迁移与运行路径。远端 run `33237865491` 已补齐全新镜像构建证据。

### 运行态纠偏记录

首次复用镜像时使用 `18001/13001`，Playwright 因 Web 镜像内静态 API 地址仍为 `18000` 而 2/2 失败；API Smoke 同时通过。将隔离栈改回该镜像的构建端口 `18000/13000` 后，Playwright 2/2 首次复跑通过。该失败属于验证环境端口不一致，没有修改产品代码。

## 自检结论

本地质量门和首轮远端 CI 满足提请独立评审的条件。最终关闭仍要求：证据文档提交后的最终 SHA 再次通过远端全矩阵，并由独立 reviewer 接受；本报告不构成自我评审或合入批准。
