---
topics: [sop, workflow]
doc_kind: note
created: 2026-08-27
---

# Standard Operating Procedure

## Workflow (7 steps)

| Step | What | Skill |
|------|------|-------|
| 1 | Create worktree | `worktree` |
| 2 | Self-check (spec compliance) | `quality-gate` |
| 3 | Peer review | `request-review` / `receive-review` |
| 4 | Merge gate | `merge-gate` |
| 5 | PR + cloud review | (merge-gate handles) |
| 6 | Merge + cleanup | (SOP steps) |
| 7 | 同步运行环境并记录验收证据 | runtime sync gate |

## 阶段完成与运行环境同步门禁

阶段开发完成后，必须把已冻结的目标提交同步到项目运行环境。代码合入、测试通过、CI 全绿和评审批准只代表“代码候选可交付”，不单独构成阶段关闭条件。

### 执行顺序

1. 冻结并记录目标提交 SHA，确认运行环境需要加载的代码版本。
2. 使用该提交重新构建并创建受影响的服务，禁止仅重启旧镜像。
3. 执行并核对数据库迁移；迁移失败时保持 `runtime-pending`，不得宣称阶段完成。
4. 验证服务健康、阶段新增 API 以及至少一条关键 UI/端到端业务路径。
5. 检查当前运行实例的启动时间、镜像或版本身份和相关日志，确认响应来自目标版本，而不是旧进程或旧容器。
6. 将证据写回对应 `docs/features/Fxxx-*.md` 的“运行环境验收”章节，再把状态从 `runtime-pending` 改为 `closed`。

### 必需证据

| 证据 | 最低要求 |
|---|---|
| 目标版本 | 完整 commit SHA；运行镜像或服务必须能关联到该 SHA |
| 部署身份 | 部署时间，以及容器启动时间、镜像标签/摘要或等价版本信息 |
| 数据迁移 | 当前迁移版本与预期版本一致 |
| 服务健康 | Web/API 及依赖服务的健康检查通过 |
| 阶段能力 | 新增 API 可发现并返回预期结果；关键 UI 路径从刷新后的页面验证 |
| 日志结论 | 当前实例日志无阻塞错误；证据不得泄露密钥、令牌或环境变量敏感值 |

### 状态规则

- `spec`：规格尚未批准。
- `in-progress`：代码仍在开发或验证。
- `review`：等待评审或 CI 结果。
- `runtime-pending`：代码、CI、评审已满足，但目标版本尚未同步到运行环境，或运行态证据不完整。
- `closed`：运行环境同步及上述全部证据均已写回。

每次新阶段计划和 Feature 文档都必须显式包含此门禁。发现线上或本地运行环境仍加载旧版本时，应立即把阶段恢复为 `runtime-pending`，完成部署和复验后才能再次关闭。

## Code Quality

- Biome: `pnpm check` / `pnpm check:fix`
- Types: `pnpm lint`
- File limits: 200 lines warn / 350 hard cap
