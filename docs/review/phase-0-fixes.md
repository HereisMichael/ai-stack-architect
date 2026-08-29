---
feature_ids: []
topics: [phase-0, review, fixes]
doc_kind: review
created: 2026-08-26
---

# 阶段 0 修正项（人工裁决后执行）

> 分支：`feat/phase-0-foundation`
> 范围约束：以下修正不得引入阶段 1 行为（状态迁移、乐观锁更新路径、LangGraph 等）。

## P0-1（🟡 中）书面声明租户请求头的信任模型

- [x] 已实施并通过完整验证矩阵

**问题：** `X-Tenant-ID` 由客户端自报且无任何认证（见 `apps/api/src/ai_stack_api/dependencies.py` 的 `tenant_id()`）。阶段 0 作为演示边界可接受，但没有任何文档声明这一点；后续阶段若在此地基上叠加 HITL 审批语义会产生安全错觉。

**位置：**
- `README.md`
- `docs/superpowers/specs/2026-08-25-ai-stack-architect-design.md` §13.3 安全边界

**修正要求：**
1. 在 `README.md` 增加「安全边界现状」章节，明确：阶段 0 的租户身份完全信任 `X-Tenant-ID` 请求头，仅用于演示与本地开发，不代表生产认证模型。
2. 在设计规格 §13.3 末尾追加一条边界说明：阶段 0–4 的租户头信任模型是演示用途，HITL 审批能力上线前必须先确立认证方案（见 `docs/review/phase-1-preconditions.md` 的 P1-3）。
3. 不修改任何代码；不实现认证。

**验证方式：** 文档评审——两段文字存在且互相引用；`git grep -n "X-Tenant-ID" README.md` 可定位说明。

---

## P0-2（🟡 中）加固 0002 迁移对自动生成外键名的依赖

- [x] 已在阶段 1 关闭后的加固分支完成

**人工裁决：** 当前规范升级路径由不可变的 0001 决定，且旧库逐版升级已有集成测试保护；本项不阻塞阶段 0 关闭。未来迁移应在创建约束时显式命名。

**问题：** `packages/persistence/migrations/versions/0002_tenant_project_fk.py` 的 `upgrade()` 硬编码删除 `agent_runs_project_id_fkey`。该名字来自 PostgreSQL 对 0001 中未命名外键的默认命名规则，不是契约：任何改变命名来源的重建路径都会让升级失败，且失败发生在数据迁移中途。

**位置：**
- `packages/persistence/migrations/versions/0002_tenant_project_fk.py`
- `tests/integration/test_migrations.py`

**修正要求：**
1. 不得修改已提交的 `0001_phase0.py`（迁移不可变纪律）。
2. 修改 0002 的 `upgrade()`：先通过 `pg_constraint`（`conrelid = 'agent_runs'`、`contype = 'f'` 且引用 `projects`）动态查出指向 `projects` 的外键约束名，再删除该约束；查不到时抛出明确错误而不是静默跳过。`downgrade()` 保持现有对称逻辑。
3. 确认 `tests/integration/test_migrations.py` 中「旧库升级路径」用例覆盖：仅升级到 0001 → 升级到 head → 复合租户约束存在。若现有用例已覆盖，无需新增；若未覆盖动态查名路径，补一个用例。

**验证方式：**
```bash
uv run pytest tests/integration/test_migrations.py -v -m integration
```
全部通过，且空库安装与旧库逐版升级两条路径均为绿色。

**实施结果：** 迁移通过 `to_regclass` 按完整 `search_path` 解析源表和目标表的实际关系 OID，再按列关系从 PostgreSQL 系统目录发现旧外键名称；找不到唯一候选时显式失败。真实 PostgreSQL 集成测试覆盖非默认约束名、前置空 schema 的跨搜索路径升级，以及零/多候选 fail-closed；0001 保持不变。完整根因与 Red→Green 证据见 `docs/bug-report/migration-0002-generated-fk-name/bug-report.md`。

---

## P0-3（🟢 低）回写 Node 版本漂移并记录偏离原因

- [x] 已实施并通过完整验证矩阵

**问题：** 阶段 0 计划声明 Node 22，实现统一使用 Node 24（`.github/workflows/ci.yml`、`apps/web/Dockerfile`、`@types/node` 三处自洽）。实现无内部不一致，但计划文档与实际漂移，违反「文档即事实」纪律。

**位置：** `docs/superpowers/plans/2026-08-25-ai-stack-architect-phase-0-foundation.md`

**修正要求：**
1. 将计划中所有 Node 22 的表述更新为 Node 24。
2. 在计划开头「技术栈」一行旁追加一句偏离说明：实现时（2026-08）采用当时的稳定版 Node 24，CI、Dockerfile 与类型依赖已按 24 锁定。
3. 不修改任何代码或配置文件。

**验证方式：** `git grep -n "node-version\|Node 22\|node 22" docs/ .github/ apps/web/Dockerfile` 输出一致，均为 24。

---

## P0-4（🟢 低，可选）领域对象与 ORM 行显式映射

- [x] 已在阶段 1 前置提交 `316acbf` 完成

**人工裁决：** 在 `RequirementSpec` 等大契约进入持久化层前完成；本批不修改 Repository。

**实施结果：** `316acbf` 新增独立 `mappers.py` 和逐字段单元测试，Repository 不再通过 `**model_dump()` 隐式构造 ORM 行；该项不再是遗留任务。

**问题：** `packages/persistence/src/ai_stack_persistence/repositories.py` 中 `ProjectRow(**project.model_dump())` 依赖领域模型与 ORM 行字段名隐式对齐。当前 5 个字段可控，但阶段 1 引入 `RequirementSpec` 等大契约后该模式会迅速腐化。

**位置：** `packages/persistence/src/ai_stack_persistence/repositories.py`

**修正要求：**
1. 引入私有映射函数（如 `_project_to_row()` / 反向仍用 `model_validate(from_attributes=True)`），替换 `**model_dump()` 展开写法；`AgentRunRow` 同理。
2. 不改变任何对外行为与测试预期。

**验证方式：**
```bash
uv run pytest tests/integration/test_repositories.py tests/unit -v
```
全部通过，无行为变化。

---

## P0-5（🟡 中）将 `PhaseZeroApi` 计划示例回写为真实接口

- [x] 已实施并通过完整验证矩阵

**问题：** 阶段 0 计划示例要求 `getRun()` 与 `readiness()`，实际 `apps/web/src/lib/api.ts` 只暴露真实消费者使用的 `getHealth/createProject/startRun`。机械补齐会增加无消费者接口，并制造 `getHealth`/`readiness` 同义方法。来源：`docs/review/phase-0-final-review.md` 规格轴 P1。

**位置：** `docs/superpowers/plans/2026-08-25-ai-stack-architect-phase-0-foundation.md`

**修正要求：**
1. 将计划中的接口与示例回写为 `getHealth/createProject/startRun`。
2. 不新增同义 `readiness()`，也不新增无人消费的 `getRun()`。
3. 阶段 1 先定义“运行状态读取与恢复”的真实消费者，再选择 GET、SSE 或缓存查询等接口，不提前固化方法名。

**验证方式：**
```bash
git grep -n "getRun\|readiness" docs/superpowers/plans/2026-08-25-ai-stack-architect-phase-0-foundation.md
```
仅允许出现解释“不预埋这些方法”的裁决文字；前端测试与类型检查保持绿色。

---

## P0-6（🟢 低）Smoke 脚本补 `version == 1` 断言并顺带去重迁移测试断言

- [x] 已实施并通过完整验证矩阵

**问题：** 计划任务 5 步骤 5 第 5 条要求 Smoke 断言 `status == "INTAKE"` **且** `version == 1`，`scripts/smoke.py` 缺后者。另评审发现 `tests/integration/test_migrations.py` 中复合租户约束断言存在两处相同形状，第二处应复用 `has_composite_tenant_relationship()` helper。来源：`docs/review/phase-0-final-review.md` 规格轴 P2 与规范轴 S2。

**位置：**
- `scripts/smoke.py`
- `tests/unit/test_smoke_script.py`
- `tests/integration/test_migrations.py`

**修正要求：**
1. `smoke.py` 增加 `assert run["version"] == 1`（对创建返回与查询返回各断言一次或至少覆盖查询返回）。
2. 同步更新 `tests/unit/test_smoke_script.py`，使 version 断言被测试保护。
3. 迁移测试第二处复合约束断言改为调用既有 helper。

**验证方式：**
```bash
uv run pytest tests/unit tests/integration -v -m "integration or not integration"
```
全部通过（或分别运行 `tests/unit` 与 `tests/integration -m integration`）。

---

## P0-7（🟢 低）单按钮 Workbench 交互回写计划文档

- [x] 已实施并通过完整验证矩阵

**问题：** 计划任务 4 步骤 3/6 描述两步操作（"Create project" → 显示项目摘要 → "Start empty run"），实际 `workbench.tsx` 合并为单按钮「创建项目并启动运行」。用户已认可该界面体验，处置为回写文档而非改回代码。来源：`docs/review/phase-0-final-review.md` 规格轴 P3。

**位置：** `docs/superpowers/plans/2026-08-25-ai-stack-architect-phase-0-foundation.md`

**修正要求：**
1. 更新任务 4 步骤 3/6 与相关测试描述：Workbench 采用单按钮「创建项目并启动运行」的合并流程。
2. 追加一句偏离说明：实现时经用户确认采用单按钮交互，减少演示步骤。
3. 不修改任何前端代码。

**验证方式：** 文档评审——计划描述与实际 `workbench.tsx` 交互一致。

---

## P0-8（🟢 低）删除无消费方的 docker-anonymous 夹具

- [x] 已实施并通过完整验证矩阵

**问题：** `tests/fixtures/docker-anonymous/config.json` 未被代码、测试、CI、环境变量或文档消费。人工复核确认它不是当前 Testcontainers 路径的依赖。

**修正要求：** 删除该文件及空目录，并运行迁移/集成测试确认无回归。

**验证方式：** 处置后运行 `uv run pytest tests/integration -v -m integration` 确认无回归。

---

## 完成后交接检查

- [x] 全部阻塞项完成后已运行完整阶段 0 验证矩阵，确认无回归。
- [x] 已以两个聚焦提交收尾：`fbe0f30`（test）与 `5376866`（docs）。

---

## 最终裁决（2026-08-27，研发 + 产品双角色合流，Codex 执行依据）

> 对 Qoder 双轴评审（`phase-0-final-review.md`）的人工裁决结果。裁决原则：评审是候选发现，不是执行真相源；文档与实现漂移时以"用户认可的实现"为事实，计划服从实现，而非机械补码。

### P0-1～P0-8 处置总表

| 项 | 处置 | 阻塞阶段 0 关闭 | 说明 |
|---|---|---|---|
| P0-1 租户头信任声明 | **采纳** | 是 | 独立完成，不依赖尚未批准的 MVP 信任契约；README + 规格 §13.3 各加一段，互相引用 |
| P0-2 动态查外键名 | **阶段 1 关闭后已完成** | 否 | 0001 保持不可变；0002 按关系发现真实约束名，并由非默认名称升级测试保护 |
| P0-3 Node 22→24 | **采纳** | 是 | 纯文档回写，不改实现（CI/Dockerfile/类型依赖已按 24 自洽） |
| P0-4 显式 ORM 映射 | **阶段 1 已完成** | 否 | `316acbf` 在 RequirementSpec 等大契约进入前完成显式 mapper 与测试 |
| P0-5 PhaseZeroApi | **改写裁决** | 是 | 保留现有 `getHealth()`，不新增同义 `readiness()`，不添加无消费者的 `getRun()`；回写计划为真实接口（getHealth/createProject/startRun）；阶段 1 计划先定义"运行状态读取与恢复"的真实消费者，再选 GET/SSE/缓存接口，不提前固化方法名 |
| P0-6 Smoke `version == 1` | **采纳** | 是 | `smoke.py` 增加断言；单测覆盖；补负向用例证明错误版本会失败 |
| P0-7 单按钮交互 | **采纳** | 是 | 实现是用户已认可的改进，回写计划文档，不改代码 |
| P0-8 docker-anonymous | **删除** | 是 | 已确认无代码/CI/环境变量/文档消费；删除后重跑集成测试确认无回归 |

### 执行顺序（Codex 按此顺序开工）

1. **文档类**（一次聚焦提交，`docs:` 前缀）：
   - P0-1：README 新增「安全边界现状」章节 + 规格 §13.3 追加边界说明；
   - P0-3：阶段 0 计划 Node 22 → 24，追加偏离说明；
   - P0-5：阶段 0 计划任务 4 步骤 5 回写为现有真实接口（getHealth/createProject/startRun），注明 `getRun`/`readiness` 不提前固化、由阶段 1 消费者定义；
   - P0-7：阶段 0 计划任务 4 步骤 3/6 回写为单按钮交互，追加偏离说明。
2. **断言类**（一次聚焦提交，`fix:` 前缀）：
   - P0-6：`scripts/smoke.py` 增加 `assert run["version"] == 1`（创建返回与查询返回至少各一次）；`tests/unit/test_smoke_script.py` 同步覆盖；补错误版本失败的负向用例。
3. **清理类**（并入断言提交或独立提交）：
   - P0-8：删除 `tests/fixtures/docker-anonymous/config.json`（目录一并清理），重跑集成测试确认无回归。
4. **原非阻塞项**（均已在后续完成）：
   - P0-2：阶段 1 关闭后完成动态外键名发现与迁移测试；P0-4：阶段 1 已由 `316acbf` 完成。

### 关闭阶段 0 门禁（全部完成后由 Codex 报告）

- [x] Python Unit、Integration（含迁移旧库升级路径）、Compose Contract 全绿（24 passed）；
- [x] Web Test、Typecheck、Build 全绿（2 files / 4 tests）；
- [x] 隔离 Compose Smoke 通过（四服务健康 + 创建项目 + 空 Run `status=INTAKE` `version=1`）；
- [x] 文档与实现一致性检查（Node 24、真实接口、单按钮交互一致）；
- [x] `git diff --check` 通过且工作树清洁；`docs/review/` 已纳入 Git。

> 范围约束沿用清单顶部声明：不得引入阶段 1 行为（状态迁移、乐观锁更新路径、LangGraph 等）。
