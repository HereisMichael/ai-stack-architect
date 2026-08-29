<!-- CAT-CAFE-GOVERNANCE-START -->
> Pack version: 1.4.1 | Provider: claude

## Clowder AI Governance Rules (Auto-managed)

### Hard Constraints (immutable)
- **Clowder AI runtime ports**: frontend 3003 and API 3004 are reserved by Clowder AI. Avoid using these ports for this project's dev servers.
- **Redis port 6399** is Clowder AI's production Redis. Never connect to it from external projects. Use 6398 for dev/test.
- **No self-review**: The same individual cannot review their own code. Cross-family review preferred.
- **Identity is constant**: Never impersonate another cat. Identity is a hard constraint.

### Collaboration Standards
- A2A handoff uses five-tuple: What / Why / Tradeoff / Open Questions / Next Action
- Vision Guardian: Read original requirements before starting. AC completion ≠ feature complete.
- Review flow: quality-gate → [fresh-context-review] → request-review → receive-review → merge-gate
- Skills are available via symlinked cat-cafe-skills/ — load the relevant skill before each workflow step
- Shared rules: See cat-cafe-skills/refs/shared-rules.md for full collaboration contract

### Quality Discipline (overrides "try simplest approach first")
- **Bug: find root cause before fixing**. No guess-and-patch. Steps: reproduce → logs → call chain → confirm root cause → fix
- **Uncertain direction: stop → search → ask → confirm → then act**. Never "just try it first"
- **"Done" requires evidence** (tests pass / screenshot / logs). Bug fix = red test first, then green

### Knowledge Engineering
- Documents use YAML frontmatter (feature_ids, topics, doc_kind, created)
- Three-layer info architecture: CLAUDE.md (≤100 lines) → Skills (on-demand) → refs/
- Backlog: BACKLOG.md (hot) → Feature files (warm) → raw docs (cold)
- Feature lifecycle: kickoff → discussion → implementation → review → completion
- SOP: See docs/SOP.md for the 6-step workflow
<!-- CAT-CAFE-GOVERNANCE-END -->

## 项目级阶段完成门禁（用户维护）

- 阶段完成必须同时满足：目标提交已冻结、CI 与独立评审通过、目标提交已同步到运行环境、数据库迁移完成、健康检查/API/关键 UI 路径验证通过，并将运行态证据写回对应 Feature 文档。
- 只完成代码、测试、CI 或评审，不能把阶段标记为 `closed`；运行环境尚未同步时必须标记为 `runtime-pending`。
- 运行态证据至少记录：目标提交 SHA、部署时间、服务启动时间或镜像身份、迁移版本、健康检查、阶段 API、浏览器关键路径及异常日志结论。
- 详细执行规范与关闭清单以 `docs/SOP.md` 的“阶段完成与运行环境同步门禁”为准。
