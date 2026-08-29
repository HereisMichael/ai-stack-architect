---
feature_ids: [F001]
topics: [ci, github-actions, default-branch, pull-request]
doc_kind: bug-report
created: 2026-08-29
---

# CI 触发分支与远端默认分支不一致

## 五件套

### 1. 报告人

- Codex / GPT-5
- 发现路径：阶段 1 关闭后维护候选 `22d8f28` 推送远端后，尝试建立干净 CI 评审入口。

### 2. 复现步骤

1. 推送 `feat/phase-1-requirements-state-machine` 到 `22d8f28`。
2. 尝试创建 `base=main`、`head=feat/phase-1-requirements-state-machine` 的草稿 PR。
3. GitHub 返回：`Base sha can't be blank`、`Base ref must be a branch`、`No commits between main and feat/phase-1-requirements-state-machine`。
4. 查询远端：默认分支和 HEAD 均为 `feat/phase-1-requirements-state-machine`；远端只有阶段 0、阶段 1 两个分支，没有 `main`。
5. 检查 `.github/workflows/ci.yml`：`push.branches` 只监听 `main`，因此推送真实默认分支不会触发 CI；默认分支也不能向自身创建 PR。

### 3. 根因分析

阶段 1 关闭时，仓库默认分支从阶段 0 切换为 `feat/phase-1-requirements-state-machine`，但 CI 的 push 触发器仍保留不存在的 `main`。此前 PR #1 以阶段 0 为 base，依靠 `pull_request` 事件运行 CI；PR 关闭且阶段 1 分支成为默认分支后，这条临时触发路径不再适用于默认分支的后续维护提交。

这不是 GitHub 登录或提交同步问题：远端已经包含 `22d8f28`，失败发生在事件入口与分支拓扑不匹配。

### 4. 修复方案候选

**推荐方案：** 修改 `.github/workflows/ci.yml`，让 push 监听真实默认分支 `feat/phase-1-requirements-state-machine`，并增加 `workflow_dispatch` 作为可审计的手工复验入口。保留 `pull_request`，供将来的特性分支评审使用。

不推荐的替代方案：

- 重开 PR #1：会改写已经关闭并被文档引用的历史评审状态。
- 新建临时 base 分支只为制造 PR：产生没有产品含义的远端分支，且长期维护仍无法在默认分支 push 时自动验证。
- 创建不存在的 `main` 并移动默认分支：超出本轮阶段 1 收口范围，涉及仓库分支治理决策。

工作流触发器是长期仓库行为，实施前需要 operator 批准。

### 5. 验证方式

- 修改前证据：`git ls-remote --symref origin HEAD` 指向阶段 1 分支；`gh repo view` 返回同一默认分支；工作流只监听 `main`。
- 修改后：把仅包含工作流修复和诊断记录的提交推送到默认分支，确认自动产生与该 SHA 绑定的 Actions run。
- 验收：Python、Web、Compose 三个 job 全部成功；`workflow_dispatch` 在 GitHub 中可见；不创建或重开历史 PR。

## Bug 诊断胶囊：CI 触发分支与默认分支错位

| 栏位 | 内容 |
|---|---|
| **1. 现象** | 默认分支维护提交推送成功但没有 CI；尝试对 `main` 建 PR 失败。期望维护 SHA 能进入干净 CI。 |
| **2. 证据** | 远端 HEAD=`feat/phase-1-requirements-state-machine@22d8f28`；无 `main`；CI push 仅监听 `main`；PR 创建稳定返回 base ref 错误。 |
| **3. 问题假设或根因** | 已确认根因是仓库默认分支迁移后，GitHub Actions push filter 未同步更新；旧 PR 临时承担了 CI 入口，关闭后留下触发空洞。 |
| **4. 诊断策略** | 对照远端 HEAD、远端 heads、仓库 defaultBranchRef、既有 PR 拓扑与 workflow 事件过滤器，逐层确认提交已到远端但没有合法事件入口。 |
| **5. 超时策略** | 若批准修改后 GitHub 仍不创建 run，检查 Actions 权限和 workflow 解析结果；30 分钟无进展即暂停，不叠加临时分支或反复重开 PR。 |
| **6. 预警策略** | 方案要求移动默认分支、改写 PR #1 历史或创建多个无语义远端分支时，说明修复已超出本轮范围，应重新对齐。 |
| **7. 用户可见交互修正** | 无产品 UI 变化；默认分支每次 push 都获得可见、可追溯的 CI run，并可手工复验。 |
| **8. 验收** | 修复提交 push 后自动创建同 SHA run，Python/Web/Compose 三 job 成功；手工入口存在；历史 PR #1 保持 CLOSED。 |

## 修复结果

- **批准：** operator 于 2026-08-29 明确批准修改 CI 触发器。
- **Red：** 新增两个 Smoke 契约测试后，旧配置得到 2 failed / 6 passed：缺少 `workflow_dispatch`，push 分支仍为 `main`。
- **Green：** `.github/workflows/ci.yml` 保留 `pull_request`，新增 `workflow_dispatch`，并把 push 分支改为 `feat/phase-1-requirements-state-machine`；8/8 通过。
- **提交：** `edd0ef40592a25b1fcd0ae9017d4900eef90f244`（`fix: align ci triggers with default branch`）。
- **远端验证：** push 自动创建 [`33237865491`](https://github.com/HereisMichael/ai-stack-architect/actions/runs/33237865491)，Web job `99061912926`、Python job `99061913042`、Compose job `99062014740` 全部成功。
- **边界保持：** 没有创建或迁移 `main`，没有创建临时 base 分支，没有重开历史 PR #1。
