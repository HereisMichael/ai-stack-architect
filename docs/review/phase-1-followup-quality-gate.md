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
- **初始维护实现：** `d055ef1`
- **首次审核冻结候选：** `db9528518716d281c3e20358db661c0795e9dcc3`
- **审核修复：** `29d286c6008cd00eb811bfb3c77c57d7a55f62ce`
- **范围：** 阶段 1 最终关闭证据同步；阶段 0 遗留观察项 P0-2（迁移外键名加固）。
- **原始要求：** `docs/review/phase-0-fixes.md` 的 P0-2；`docs/superpowers/specs/2026-08-25-ai-stack-architect-design.md` 的阶段 1 关闭状态。

## 愿景与交付完整性

| 要求 | 结果 | 证据 |
|---|---|---|
| 不修改已发布的 `0001_phase0` | ✅ | 差异仅修改 0002、迁移测试和文档 |
| 迁移按外键关系而非自动名称工作 | ✅ | `0002_tenant_project_fk.py` 用 `to_regclass` 按真实 `search_path` 解析关系 OID，再按 `pg_constraint` 与列编号定位 |
| 找不到唯一旧外键时明确失败 | ✅ | `RuntimeError` 包含候选数量；零候选与多候选真实集成测试通过，迁移版本不前进 |
| 非默认外键名数据库可升级 | ✅ | 真实 PostgreSQL 16 中重命名约束后升级到 `head` 的测试通过 |
| 阶段 1 文档反映最终关闭事实 | ✅ | README、规格、AC 评审与关闭报告统一到 `878c315` / CI `33151353534` |

本次是完整的内部加固切片。首次审核冻结候选 `db95285` 的远端 CI 已通过，但独立 reviewer 给出 `With fixes`；两个 Important 已在 `29d286c` 与本次文档更新中处理，仍需新冻结 SHA 的远端 CI 与独立复审。

## 功能验收

| 项 | 状态 | 实现位置 | 测试覆盖 |
|---|---|---|---|
| 动态发现标量项目外键名 | ✅ | `packages/persistence/migrations/versions/0002_tenant_project_fk.py` | 非默认名称升级用例 |
| 跨前置空 schema 解析阶段 0 表 | ✅ | 同上 | `search_path=app,public`、表位于 `public` 的真实升级用例 |
| 零候选时拒绝继续 | ✅ | 同上 | 缺失旧外键用例 |
| 多候选时拒绝继续且不破坏原约束 | ✅ | 同上 | 双外键、`found 2`、版本与约束保持用例 |
| 普通升级与往返迁移无回归 | ✅ | 同上 | `test_migrations.py` 全部 8 个用例 |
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
| P0-2 Green + 边界 | 迁移专项 8/8 通过 |
| Python Unit / Contract / Graph / Security / Evals | 68/68 通过 |
| 全部 Integration | 29/29 通过 |
| Compose Contract | 8/8 通过 |
| Web 行为测试 | 9/9 通过 |
| Web TypeScript | 通过 |
| Web production build | 通过 |
| 隔离四服务状态 | PostgreSQL、Redis、API、Web 全部 healthy |
| 阶段 1 Smoke | 通过：`INTAKE → CLARIFY → RESEARCH`，Run v3，Requirement v2，`phase2_calls=0` |
| Playwright | 2/2 通过 |
| `git diff --check` | 通过 |
| 远端 CI 首轮 | run `33237865491`，绑定 `edd0ef40592a25b1fcd0ae9017d4900eef90f244`，三个 job 全部成功 |
| 远端 CI 证据文档复验 | run `33238086421`，绑定 `66751740c4899424704907f7a786402d48ac0557`，三个 job 全部成功 |
| 首次审核冻结候选 CI | run `33238275761`，绑定 `db9528518716d281c3e20358db661c0795e9dcc3`，三个 job 全部成功 |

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

### 首次审核冻结候选 CI

运行 [`33238275761`](https://github.com/HereisMichael/ai-stack-architect/actions/runs/33238275761) 绑定 `db9528518716d281c3e20358db661c0795e9dcc3`：Web job `99063033184`、Python job `99063033352`、Compose job `99063106064` 全部成功。该运行证明首次审核对象的远端矩阵，但不能替代 `29d286c` 之后新冻结 SHA 的复验。

## 独立审核与修复

- 首次独立审核范围：`8854cda..db9528518716d281c3e20358db661c0795e9dcc3`。
- Verdict：`With fixes`；Critical 0、Important 2、Minor 2。
- Important 1 已由 `29d286c` 修复并完成真实 `search_path` Red→Green。
- Important 2 已由本次文档更新处理；详细问题和处理证据见[独立审核记录](./phase-1-maintenance-independent-review.md)。

第二次独立复审核验了 `29d286c`、8 个迁移用例和 run `33240263212`：代码、测试与远端矩阵均成立，但 `docs/review/phase-0-fixes.md` 仍用“当前 schema”描述旧契约，因此 verdict 为 `With fixes`（Critical 0、Important 1、Minor 0）。本次更新已把该真相源改为 `to_regclass` 的完整 `search_path` 关系解析语义。

第三次独立复审核验了 `99737cd` 与 run `33241005919`：技术实现、文档契约和三个远端 job 均成立，但连续 6 个提交正文缺少强制 `Why:` 与执行签名，因此 verdict 为 `With fixes`（Critical 0、Important 1、Minor 0）。operator 已批准保留历史的安全方案；逐提交身份、决策理由与一次性元数据豁免见[追认记录](./phase-1-commit-provenance-attestation.md)。

### 本机镜像构建说明

本机从头构建在读取 `docker/dockerfile:1` 时被外部网络阻断：Docker Engine 已配置 `http.docker.internal:3128`，但 `auth.docker.io` 的上游 IPv6 连接超时，失败发生在项目构建开始之前。为验证当前迁移，运行态检查复用了上一轮已验收的 API/Web 镜像，并把本分支 `0002_tenant_project_fk.py` 只读挂载到 API 镜像；因此该证据只证明迁移与运行路径。远端 run `33237865491` 已补齐全新镜像构建证据。

### 运行态纠偏记录

首次复用镜像时使用 `18001/13001`，Playwright 因 Web 镜像内静态 API 地址仍为 `18000` 而 2/2 失败；API Smoke 同时通过。将隔离栈改回该镜像的构建端口 `18000/13000` 后，Playwright 2/2 首次复跑通过。该失败属于验证环境端口不一致，没有修改产品代码。

## 自检结论

审核修复后的本地矩阵已通过，三轮独立审核发现均已处理或由 operator 明确裁决。最终关闭仍要求：包含追认记录的新冻结 SHA 通过远端 Python、Web、Compose 三 job，并由第四个全新上下文独立 reviewer 给出 `Yes`；本报告不构成自我评审或合入批准。
