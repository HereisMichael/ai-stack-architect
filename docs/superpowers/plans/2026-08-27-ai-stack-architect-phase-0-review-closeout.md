# AI Stack Architect 阶段 0 评审收尾实施计划

> 日期：2026-08-27
> 状态：REVIEW_PASSED_AWAITING_OPERATOR_CLOSE
> 基准：`feat/phase-0-foundation@1e6ed48`
> 规范输入：`docs/review/phase-0-adjudicated-changes.md`

## 目标

完成阶段 0 的文档对齐、Smoke 版本契约和遗留夹具清理，在不引入任何阶段 1 行为的前提下，取得完整验证矩阵与隔离 Compose Smoke 的新鲜证据。

## 测试 seam

1. `scripts.smoke.main()` 是 Smoke 行为的公开 seam：错误的 Run `version` 必须使流程失败，正确的创建与回读结果必须通过。
2. `PhaseZeroApi` 是 Workbench 与测试 Fake 共用的接口：只保留真实调用方使用的方法，不为计划示例扩大接口。
3. Alembic 集成测试通过迁移后的数据库结构观察行为，不测试迁移实现细节。

## 任务 1：建立干净基线

1. 确认 HEAD、工作树和 `docs/review/` 的现有归属，不覆盖非本轮改动。
2. 运行当前 Python 测试，记录基线。
3. 使用锁文件重建本地 Web 依赖；只处理被 Git 忽略的 `node_modules`，不更新锁文件。
4. 运行当前 Web Test、Typecheck、Build，先区分环境问题与代码回归。

## 任务 2：修正文档信任边界（P0-1）

1. README 明确：阶段 0 的租户身份完全信任客户端自报的 `X-Tenant-ID`，仅用于本地演示，不代表生产认证。
2. 设计规格 §13.3 写入相同边界，并引用阶段 1 的身份前置项。
3. 修正 `phase-1-preconditions.md` 中“已经声明”的超前描述。
4. 不实现认证代码。

## 任务 3：回写阶段 0 计划（P0-3、P0-5、P0-7）

1. 所有 Node 22 描述改为 Node 24，并记录 2026-08 实现选择。
2. `PhaseZeroApi` 示例改为 `getHealth/createProject/startRun`，删除计划中的 `getRun/readiness` 示例与虚假承诺。
3. Workbench 测试和实现示例改为单按钮“创建项目并启动运行”。
4. 保留后端 Run 查询路由与 Smoke 回读行为；只收窄前端接口文档。

## 任务 4：以 TDD 补齐 Smoke 版本契约（P0-6）

### Red

新增公开 seam 测试：创建返回或查询返回的 Run `version != 1` 时，`smoke.main()` 必须失败。先运行该测试并确认它因缺少版本断言而失败。

### Green

在 `smoke.main()` 中显式断言创建返回与查询返回的 `version == 1`；仅实现使该测试通过的最小行为。

### Review cleanup

在测试保持绿色后，让第二个迁移测试复用 `has_composite_tenant_relationship()`，删除重复断言形状，不改变迁移行为。

## 任务 5：删除未消费夹具（P0-8）

1. 删除 `tests/fixtures/docker-anonymous/config.json`。
2. 再次搜索 `DOCKER_CONFIG` 与该路径，确认无悬空引用。
3. 运行集成测试，确认 Testcontainers 不依赖该夹具。

## 任务 6：同步评审真相源

1. 更新 `phase-0-final-review.md` 的结论措辞和估时边界。
2. 更新 `phase-0-fixes.md`：标明各项 `ACCEPTED/REWRITTEN/DEFERRED/REMOVED`，不得继续把 P0-2/P0-4列为阶段 0 阻塞项。
3. `docs/review/README.md` 链接裁决文件并声明执行优先级。

## 任务 7：完整验证矩阵

依次运行：

```powershell
& '.venv\Scripts\python.exe' -m pytest -v
pnpm.cmd test:web
pnpm.cmd typecheck:web
pnpm.cmd build:web
docker compose config --quiet
git diff --check
git status --short --branch
```

隔离 Compose Smoke 使用独立项目名和端口，避免污染正在运行的开发栈：

```powershell
$acceptanceProject = 'ai-stack-phase0-acceptance'
$env:API_PORT = '8800'
$env:WEB_PORT = '3300'
$env:WEB_ORIGIN = 'http://localhost:3300'
$env:NEXT_PUBLIC_API_BASE_URL = 'http://localhost:8800'
try {
  docker compose -p $acceptanceProject up --build --detach --wait
  docker compose -p $acceptanceProject ps --all
  $env:SMOKE_API_BASE_URL = 'http://localhost:8800'
  $env:SMOKE_WEB_BASE_URL = 'http://localhost:3300'
  & '.venv\Scripts\python.exe' scripts/smoke.py
} finally {
  docker compose -p $acceptanceProject ps --all
  docker compose -p $acceptanceProject down --volumes
}
```

删除卷的命令只允许针对已核对的 `ai-stack-phase0-acceptance` 项目执行，并在执行前用 `docker compose -p ai-stack-phase0-acceptance ps --all` 确认目标。

## 任务 8：交付与 review

1. 汇总改动、验证输出和仍延期的 P0-2/P0-4。
2. 使用聚焦提交记录 Why，不把阶段 1 行为混入收尾提交。
3. 请求跨个体 review；review 通过后才把阶段 0 标记为关闭。

## 完成定义

- 裁决中所有阶段 0 阻塞项已关闭；
- P0-2/P0-4 有明确延期归属，不伪装成已完成；
- 所有验证门禁有新鲜绿色证据；
- 阶段 0 计划、评审文件、代码与演示行为重新一致；
- 没有新增阶段 1 接口或行为。

## 执行结果

阻塞项 P0-1、P0-3、P0-5、P0-6、P0-7、P0-8 已按本计划实施；P0-2 降级为可选加固，P0-4 延至阶段 1。完整验证证据与 Docker Hub 网络例外记录见 [`docs/review/phase-0-adjudicated-changes.md`](../../review/phase-0-adjudicated-changes.md#实施与验证结果)。聚焦提交与跨个体 review 均已完成，当前仅待 co-creator 正式关闭阶段 0。
