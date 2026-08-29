---
feature_ids: [F001]
topics: [phase-1, finalization, quality-gate, review]
doc_kind: implementation-plan
created: 2026-08-29
---

# 阶段 1 最终收口实施计划

> **供智能体执行：** 必须使用 `superpowers:executing-plans` 按任务执行；每一步用复选框记录，遇到外部权限、价值取舍或独立审核入口缺失时暂停，不得自行降低门禁。

**目标：** 在不重开阶段 1 功能范围的前提下，完成关闭后维护补丁的文档收敛、可追溯提交链、远端干净环境 CI、独立审核与最终证据归档。

**实现方式：** 阶段 1 功能关闭基线保持为 `878c315`；关闭后维护补丁从 `8854cda` 分出，初始实现为 `d055ef1`。`edd0ef4` 经 operator 批准后把 CI push 触发器对齐真实默认分支并增加 `workflow_dispatch`；`db95285` 成为首次独立审核冻结候选并通过 run `33238275761`，reviewer 给出 `With fixes`。`29d286c` 修复 `search_path` 关系解析问题；修复后的新冻结 SHA 必须重新通过远端 CI 与独立复审，不用作者自检替代 reviewer。

**技术栈：** Git、GitHub Actions、GitHub CLI、Markdown、Alembic、PostgreSQL 16、pytest、pnpm、Playwright、Docker Compose。

**规格：** `docs/features/F001-phase-1-requirements-state-machine.md`、`docs/superpowers/plans/2026-08-25-ai-stack-architect-phase-1-requirements-state-machine.md`、`docs/review/phase-1-followup-quality-gate.md`。

## 全局约束

- 不修改不可变迁移 `0001_phase0.py`。
- 不重开 F001 AC-01～AC-16，不把阶段 2 检索能力混入本轮。
- Clowder 保留端口 3003/3004 不得占用；Redis 6399 不得连接，开发/测试使用 6398 或 Compose 内部 6379。
- 作者不得自我评审；远端 CI 与独立 reviewer 必须绑定最终候选 SHA。
- 文档使用中文与 YAML frontmatter；每次状态变化必须有 Git 提交或远端运行记录。

---

### 任务 1：收敛阶段 1 实施计划的遗留项状态

**文件：**
- 修改：`docs/superpowers/plans/2026-08-25-ai-stack-architect-phase-1-requirements-state-machine.md`
- 修改：`docs/review/README.md`
- 创建：`docs/superpowers/plans/2026-08-29-ai-stack-architect-phase-1-finalization.md`

**接口：**
- 输入：关闭基线 `878c315`、维护候选 `d055ef1`、最终 CI run `33151353534`。
- 输出：明确区分“阶段 1 功能关闭基线”与“关闭后维护候选”的计划真相源。

- [x] **步骤 1：更新 §9.1 证据说明**

保留 `878c315` 作为阶段 1 功能关闭基线，并补充 `d055ef1` 是关闭后维护候选，不能在独立审核与新 CI 前冒充新的冻结基线。

- [x] **步骤 2：更新 §9.3 遗留项表**

把“旧状态文档”和 P0-2 标记为已由 `d055ef1` 实施；P0-2 必须引用真实 PostgreSQL 非默认约束名与缺失约束测试。评审索引不得继续把 P0-2/P0-4 显示为延期。

- [x] **步骤 3：更新 §9.4 最小检查**

把已完成的文档与 P0-2 项勾选，新增维护候选的远端 CI、独立审核和最终证据归档门禁。

- [x] **步骤 4：验证文档没有相互矛盾**

运行：

```powershell
rg -n "P0-2|P0-4|d055ef1|878c315|33151353534|后续维护时" README.md docs/review/README.md docs/review/phase-0-fixes.md docs/review/phase-1-followup-quality-gate.md docs/superpowers/plans/2026-08-25-ai-stack-architect-phase-1-requirements-state-machine.md
git diff --check
```

当时结果：P0-2 不再显示为待实现；`878c315` 明确为功能关闭基线；`d055ef1` 明确为尚待远端复验和独立审核的初始维护候选；`git diff --check` 退出码为 0。后续候选演进记录在任务 4～5。

- [x] **步骤 5：提交计划收敛**

```powershell
git add docs/review/README.md docs/superpowers/plans/2026-08-25-ai-stack-architect-phase-1-requirements-state-machine.md docs/superpowers/plans/2026-08-29-ai-stack-architect-phase-1-finalization.md
git commit -m "docs: close phase one maintenance plan gaps"
```

---

### 任务 2：合并并同步阶段 1 长期分支

**文件：** 无产品文件修改。

**接口：**
- 输入：隔离分支 `codex/phase1-followup-hardening` 的已验证提交链。
- 输出：本地与远端 `feat/phase-1-requirements-state-machine` 指向同一维护候选。

- [x] **步骤 1：在隔离分支复核状态**

运行：

```powershell
git status --short --branch
git log -3 --oneline --decorate
```

预期：只有计划收敛提交领先本地阶段 1 分支，工作树无未提交变更。

- [x] **步骤 2：快进合并到本地阶段 1 分支**

在主工作区执行：

```powershell
git merge --ff-only codex/phase1-followup-hardening
```

预期：无冲突快进；用户现有未跟踪文件保持不变。

- [x] **步骤 3：运行合并后聚焦验证**

```powershell
uv run pytest tests/integration/test_migrations.py -q -m integration
git diff --check origin/feat/phase-1-requirements-state-machine...HEAD
```

当时结果：迁移专项 6/6 通过，差异格式检查通过；独立审核补强后迁移专项为 8/8。

- [x] **步骤 4：推送阶段 1 长期分支**

```powershell
git push origin feat/phase-1-requirements-state-machine
```

预期：远端分支更新到本地 HEAD；不强推、不改写历史。

---

### 任务 3：建立远端 CI 评审入口

**文件：**
- 修改：`.github/workflows/ci.yml`
- 修改：`tests/smoke/test_compose_contract.py`

**接口：**
- 输入：远端阶段 1 长期分支的维护候选 SHA。
- 输出：默认分支 push 自动触发、operator 可手工复验，并把 GitHub Actions 全矩阵绑定到候选 SHA。

- [x] **步骤 1：检查是否已有对应开放 PR**

```powershell
gh pr list --head feat/phase-1-requirements-state-machine --state open
```

预期：若已有开放 PR 就复用；若没有则创建新 PR，不重写已关闭 PR #1 的历史。

- [x] **步骤 2：修正默认分支 CI 触发器**

先增加两个契约测试，分别要求存在 `workflow_dispatch` 和默认分支 push 触发；旧配置稳定得到 2 failed / 6 passed。经 operator 明确批准后，把 push 过滤器从不存在的 `main` 改为 `feat/phase-1-requirements-state-machine`，保留 `pull_request`，新增 `workflow_dispatch`；最小修复后 8/8 通过。修复提交为 `edd0ef4`。

- [x] **步骤 3：等待首轮远端 CI**

运行：[`33237865491`](https://github.com/HereisMichael/ai-stack-architect/actions/runs/33237865491)

结果：`edd0ef40592a25b1fcd0ae9017d4900eef90f244` 由 `push` 自动触发，Python、Web、Compose 三个 job 全部成功；Compose 包含全新镜像构建、四服务健康检查、Smoke 与 Playwright。

> **阻塞关闭记录（2026-08-29）：** 远端默认分支已是 `feat/phase-1-requirements-state-machine`，不存在 `main`；CI push 过滤器却只监听 `main`，默认分支也不能向自身创建 PR。operator 批准推荐方案后，`edd0ef4` 修复了长期触发入口，且没有创建 `main`、临时 base 分支或重开历史 PR #1。根因与 Red→Green 证据见 `docs/bug-report/ci-trigger-default-branch-mismatch/bug-report.md`。

---

### 任务 4：归档远端证据并复验最终 SHA

**文件：**
- 修改：`docs/superpowers/plans/2026-08-29-ai-stack-architect-phase-1-finalization.md`
- 修改：`docs/review/phase-1-followup-quality-gate.md`
- 修改：`docs/bug-report/ci-trigger-default-branch-mismatch/bug-report.md`

**接口：**
- 输入：首次默认分支 CI 的 run ID、job ID、候选 SHA 与时间。
- 输出：仓库内可追溯的远端证据，以及包含证据文档的最终候选 SHA。

- [x] **步骤 1：写入首次 CI 证据**

首次运行 `33237865491` 在 `2026-08-29T06:11:03Z`～`06:13:53Z` 执行：Web job `99061912926`、Python job `99061913042`、Compose job `99062014740` 均为 `success`，绑定 SHA `edd0ef40592a25b1fcd0ae9017d4900eef90f244`。

- [x] **步骤 2：提交并推送证据文档**

证据文档提交为 `66751740c4899424704907f7a786402d48ac0557`（`docs: record phase one maintenance verification`），已推送到远端默认分支。

- [x] **步骤 3：等待证据文档 SHA 的第二次 CI**

运行：[`33238086421`](https://github.com/HereisMichael/ai-stack-architect/actions/runs/33238086421)

结果：`66751740c4899424704907f7a786402d48ac0557` 在 `2026-08-29T06:16:45Z`～`06:19:15Z` 完成第二轮全矩阵；Web job `99062515853`、Python job `99062515985`、Compose job `99062586872` 均为 `success`。

> **证据冻结规则：** 本步骤的状态回写会生成新的审核候选 SHA。为避免“为了记录本提交的 CI 又产生下一提交”的递归，最后一次状态回写后的精确 SHA 以 GitHub Actions 同 SHA check 为权威证据，不再仅为抄写自己的 run ID 创建提交；独立 reviewer 必须同时核对该 SHA 与远端 check。

- [x] **步骤 4：核验首次审核冻结候选的同 SHA CI**

运行 [`33238275761`](https://github.com/HereisMichael/ai-stack-architect/actions/runs/33238275761) 绑定 `db9528518716d281c3e20358db661c0795e9dcc3`；Web job `99063033184`、Python job `99063033352`、Compose job `99063106064` 均为 `success`。

---

### 任务 5：独立审核与目标关闭

**文件：**
- 修改：`docs/superpowers/plans/2026-08-29-ai-stack-architect-phase-1-finalization.md`
- 视 reviewer 输出修改：`docs/review/phase-1-followup-quality-gate.md` 或新增独立评审记录。

**接口：**
- 输入：基线 `8854cda`、首次审核候选 `db95285`、审核修复候选及远端 CI 证据。
- 输出：独立 reviewer 的接受或阻塞意见，以及阶段 1 最终收口结论。

- [x] **步骤 1：准备五元组审核交接**

- What：阶段 1 关闭证据同步与 P0-2 动态外键名加固。
- Why：消除历史数据库合法重命名外键时的升级失败，并让文档状态与最终证据一致。
- Tradeoff：迁移依赖 PostgreSQL 系统目录，明确只支持当前 PostgreSQL 目标；查询不到唯一约束时 fail closed。
- Open Questions：无价值级问题；reviewer 重点检查 schema/search_path、零候选/多候选语义与历史签署是否被改写。
- Next Action：reviewer 对 `8854cda..db95285` 给出首次 verdict；作者修复所有 Critical/Important 后，对新冻结 SHA 发起复审。

- [x] **步骤 2：取得首次独立审核**

独立智能体 `/root/phase1_independent_review` 以全新上下文只读审核 `8854cda..db95285`，结论为 `With fixes`：Critical 0、Important 2、Minor 2。详细记录见 `docs/review/phase-1-maintenance-independent-review.md`。

- [x] **步骤 3：处理首次审核意见**

Important 1 经真实 PostgreSQL 红灯确认后由 `29d286c` 修复；Important 2 由本次文档更新处理。Minor 1 已补强测试；Minor 2 按仓库无离线 SQL 使用证据记录为在线 PostgreSQL 迁移边界。修复后本地验证：迁移 8/8、Integration 29/29、Python 非集成 68/68、Web 9/9、类型检查与生产构建通过。

- [x] **步骤 4：推送审核修复并取得新冻结 SHA CI**

审核修复候选 `7cae7b2e78797af6f8d07643f0aacdf9844fb7b9` 已推送；run [`33240263212`](https://github.com/HereisMichael/ai-stack-architect/actions/runs/33240263212) 的 Python job `99068280924`、Web job `99068281020`、Compose job `99068402486` 全部成功。

- [x] **步骤 5：对审核修复候选取得第二次独立复审**

第二个全新上下文 reviewer 核验 `29d286c` 的 `to_regclass` 语义、8 个迁移测试、文档四层身份与 run `33240263212`，结论为 `With fixes`：代码、测试与 CI 均接受，只剩 `docs/review/phase-0-fixes.md` 的“当前 schema”描述与新契约矛盾。

- [x] **步骤 6：处理第二次复审文档问题**

本次更新把 P0-2 实施结果改为：通过 `to_regclass` 按完整 `search_path` 解析真实关系 OID，再按列关系定位外键；同时记录跨搜索路径与零/多候选测试。第二次审核的唯一 Important 已处理。

- [x] **步骤 7：取得第三次独立复审并核验提交元数据发现**

第三个全新上下文 reviewer 核验 `99737cd`、run `33241005919` 和完整维护范围，结论为 `With fixes`：Critical 0、Important 1、Minor 0。代码、测试、P0-2 文档契约和远端矩阵均接受；唯一 Important 是连续 6 个提交正文缺少强制 `Why:` 与执行签名。作者随后扫描 `8854cda..99737cd` 全部提交正文，确认同型遗漏范围准确。

- [x] **步骤 8：operator 裁决并实施安全追认方案**

operator 明确批准：不 force-push、不改写公开历史；由原执行智能体在新的合规提交中逐一追认 6 个 SHA 的身份与 Why，并给予仅限这些 SHA 的一次性元数据豁免。追认真相源为 `docs/review/phase-1-commit-provenance-attestation.md`；历史 commit object 仍诚实标记为正文不合规，未来提交不得沿用豁免。

## 最终外部冻结门

步骤 8 的追认提交是最后一次仓库内容变更。其 SHA 必须通过远端 Python、Web、Compose 三 job，并由第四个全新上下文独立 reviewer 给出 `Yes`。这两项外部证据直接绑定该 SHA；为避免为了记录自身 run/verdict 而产生新 SHA，不再追加证据回写提交。该规则不降低门禁：任何 CI 失败或 Critical/Important 复审意见都必须重新打开修复循环。

## 最终结论

只有独立审核接受、最终 SHA 三个 CI job 成功、计划内所有复选框关闭后，才能把本目标标记完成。远端不存在 `main`，本轮不创建或迁移该分支，也不重开历史 PR #1。
