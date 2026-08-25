# AI Stack Architect 阶段 0 代码导读

本文档随项目实现持续更新。每个检查点都会说明业务目标、架构边界、TDD 循环、关键代码路径、设计取舍，以及可用于面试的总结。

## 检查点 1：领域基础

### 我们正在实现什么

领域包定义 API 层与持久化层共同使用的业务语言。它知道什么是项目、什么是 Agent Run，但不知道 HTTP、SQL、Redis 或 UI 框架的实现细节。

### 为什么要建立这条边界

让领域规则保持独立，可以提高测试速度，并防止基础设施选择渗透到业务决策中。后续 FastAPI 和 SQLAlchemy 会依赖这些领域契约，但领域包不会反向依赖它们。

### TDD 目标

第一组测试保护三个可观察行为：

1. 项目输入会被规范化，新项目的版本从 1 开始；
2. 空白的租户标识和项目名称会被拒绝；
3. 新 Agent Run 从 `INTAKE` 状态和版本 1 开始。

### Red：失败证据

第一次有效运行使用项目管理的 Python 3.12.13 环境，并在测试收集阶段出现以下失败：

```text
ModuleNotFoundError: No module named 'ai_stack_domain'
```

这是预期失败：测试运行器和依赖已经正常工作，但目标业务模块尚不存在。更早的一次尝试误用了系统 Python 3.13 的测试运行器，那属于环境错误，不是有效的 Red，因此在开始实现前先修正了运行环境。

### Green：最小实现

最小实现拆分为四个文件：

- `project.py`：负责项目输入校验、不可变的 `Project` 模型和 `new_project()`；
- `run.py`：负责运行状态词汇、不可变的 `AgentRun` 模型和 `new_run()`；
- `ports.py`：定义存储能力，但不指定 PostgreSQL 或其他数据库；
- `__init__.py`：作为其他包导入领域能力的公共入口。

验证结果：

```text
4 passed in 0.19s
Python 3.12.13
```

### 数据流

```text
原始 tenant/name
      |
      v
ProjectCreate -- 校验并清理首尾空白
      |
      v
new_project() -- 分配 UUID、version=1 和 UTC 时间
      |
      v
Project -- 不可变的领域事实
      |
      v
new_run() -- 绑定项目与租户，status=INTAKE，version=1
      |
      v
AgentRun -- 不可变的领域事实
```

### 重要实现选择

`ProjectCreate` 和 `Project` 分开建模，是因为输入命令还没有数据库身份、版本或创建时间。如果混用同一个模型，调用方就可能提交本应由服务端控制的字段。

工厂函数允许注入 `now`。生产调用方不传该参数时会获得当前 UTC 时间；测试传入固定时间，因此不用模拟整个时钟模块，也能得到确定性的断言。

`RunStatus` 使用 `StrEnum`。它在 Python 中具有领域枚举的约束能力，同时在后续 HTTP 和数据库边界上可以自然序列化为字符串。

Repository 使用 `Protocol` 定义契约。领域层只声明自己需要哪些操作；下一个检查点的持久化层再决定如何通过 SQLAlchemy 实现这些操作。这体现了依赖倒置：基础设施依赖业务契约，而不是业务代码依赖具体数据库框架。

### 面试表达

> 我会先建立一个与框架无关的领域包。Pydantic 模型负责保证类型和业务不变量，工厂函数负责生成身份与初始状态，Repository Protocol 则反转领域层对持久化的依赖。只要契约不变，API 和 SQLAlchemy 实现就可以独立演进。我使用测试先行验证输入规范化、非法输入、初始版本和 Agent 初始状态。

### 理解检查

1. 创建项目时，为什么不应该允许客户端提交 `version` 或 `created_at`？
2. 如果 `ProjectRepository` 直接导入 SQLAlchemy 的 `AsyncSession`，会产生什么耦合？
3. 为什么注入 `now` 比模拟整个 `datetime` 模块更合适？
4. 未来应该由哪个阶段负责把 Run 从 `INTAKE` 推进到 `CLARIFY`？

## 检查点 2：PostgreSQL 持久化与迁移

### 这个模块解决什么问题

领域层只声明“项目和运行需要被保存、按租户读取”，持久化包负责把这份能力翻译成 PostgreSQL 能执行的表、SQL 和事务。它同时提供数据库连接管理、Repository 适配器、Alembic 迁移，以及 PostgreSQL/Redis 基础设施健康检查。

模块职责如下：

- `database.py`：创建异步连接池，并把 Session 生命周期包装成异步上下文管理器；
- `models.py`：定义数据库表的 ORM 映射、外键、索引和状态检查约束；
- `repositories.py`：实现领域层的 `ProjectRepository` 与 `RunRepository` 契约；
- `health.py`：用最小查询检查 PostgreSQL 和 Redis 是否可用；
- `migrations/`：把表结构变化保存为可重复执行、可回滚的版本历史。

### 模块之间怎样连接

```text
领域 Project / AgentRun
          |
          | Repository Protocol（业务需要什么）
          v
SqlAlchemyProjectRepository / SqlAlchemyRunRepository
          |
          | 领域对象 <-> ORM Row 映射
          v
AsyncSession -> SQLAlchemy Engine -> asyncpg -> PostgreSQL

Alembic -> psycopg 同步驱动 -> PostgreSQL 表结构
InfrastructureHealth -> Database + Redis -> 健康状态字典
```

这里刻意让箭头只从基础设施指向领域契约。领域包没有导入 SQLAlchemy、asyncpg 或 Redis，因此将来替换数据库或给单元测试注入内存仓储时，不需要修改核心业务模型。

### TDD 循环与发现的问题

持久化测试先于实现创建，第一轮有效 Red 是：

```text
ModuleNotFoundError: No module named 'ai_stack_persistence'
```

写出最小包、迁移和 Repository 后，真实 PostgreSQL 测试发现第二个有价值的问题：同一事务里连续添加 `Project` 和 `AgentRun` 时，运行记录可能先于项目记录刷新，触发外键错误。

根因不是数据库外键错误，而是领域对象与 ORM 对象刻意解耦后，SQLAlchemy 的单元工作没有对象级关系可用于推断写入顺序。修复是在项目仓储的 `add()` 中调用 `flush()`：

- `flush` 把父项目同步到当前数据库事务；
- `flush` 不提交事务，后续添加运行失败时仍可整体回滚；
- 最终 `commit` 仍由应用服务或 API 层统一控制。

这个区别很适合面试说明：`flush` 解决事务内 SQL 顺序和尽早发现约束错误，`commit` 才让事务结果正式生效。

独立代码审查随后发现了另一条更深的租户不变量：如果 `agent_runs.project_id` 只外键到项目 ID，数据库仍可能接受“tenant-b 的 Run 指向 tenant-a 的 Project”。修复不是再加一条应用层 `if`，而是让 `projects(project_id, tenant_id)` 成为复合唯一键，并让 `agent_runs(project_id, tenant_id)` 通过复合外键引用它。这样无论写入来自 API、脚本还是未来任务队列，数据库都会拒绝租户错配。

这项修复使用新的 `0002_tenant_project_fk` 迁移，而没有改写已经提交的 `0001_phase0`。Alembic 只记录迁移版本号，不会发现同名迁移文件后来被改过；直接修改 `0001` 会让已有数据卷误以为自己已经是最新结构。为此测试专门创建旧版结构，先升级到 `0001`，确认复合约束尚不存在，再升级到 `head` 并确认约束出现。这个用例保护的是“升级路径”，与只从空库迁移到最新版的测试互补。

### 使用到的编程技巧

1. **异步上下文管理器**：`@asynccontextmanager` 保证每次使用 Session 后都执行正确的关闭流程，调用方使用 `async with` 即可表达资源边界。
2. **类型化 ORM**：SQLAlchemy 2 的 `Mapped[T]` 与 `mapped_column()` 让表字段同时具备运行时映射和静态类型信息。
3. **依赖倒置与适配器**：Repository 实现继承结构化 `Protocol`，对外暴露领域能力，对内隐藏 SQLAlchemy。
4. **租户条件内聚**：每个读取查询同时使用对象 ID 与 `tenant_id`，避免先查后鉴权造成越权窗口。
5. **复合租户外键**：读取时用 ID + 租户过滤，写入时再由数据库保证父子记录的租户一致，形成读写双边界。
6. **数据库双重校验**：领域枚举防止应用内非法状态，数据库 `CHECK` 约束防止脚本或其他写入端绕过规则。
7. **迁移与运行时驱动分离**：API 使用 `asyncpg` 获得异步 I/O；Alembic 使用同步 `psycopg`，保持迁移流程简单可靠。
8. **真实依赖集成测试**：Testcontainers 启动临时 pgvector/PostgreSQL，验证的是真实 SQL、外键和迁移，而不是 SQLite 的近似行为。
9. **只追加迁移历史**：已提交的迁移视为不可变事件；结构修复新增 revision，并同时测试空库安装与旧库逐版升级。
10. **故障信息收敛**：健康检查只返回组件是否可用，不把连接串、主机细节或异常文本暴露给客户端。

### 当前测试保护的行为

- 从空数据库执行迁移后必须存在 `projects` 与 `agent_runs` 表；
- 已执行原始 `0001` 的数据库升级到 `head` 后必须获得复合租户约束；
- 项目和运行可以在同一事务写入并完整往返；
- 使用其他租户标识读取项目时必须得到 `None`；
- Run 使用与所属 Project 不同的租户时，提交必须触发数据库完整性错误；
- 数据库连接在每个异步测试后正确释放。

### 面试表达

> 我的持久化层是领域端口的 SQLAlchemy 适配器。领域模型不认识 ORM，Repository 负责双向映射；应用层拥有事务提交权。表结构由 Alembic 版本化，应用运行时走 asyncpg，测试则用 Testcontainers 在真实 PostgreSQL 上验证迁移、外键和租户隔离。同一事务创建父子对象时，我用 flush 保证父键先可见，同时保留整体回滚能力；Project 与 Run 之间再使用包含 tenant_id 的复合外键，让数据库本身拒绝跨租户父子关系。

### 理解检查

1. 为什么 Repository 查询必须把 `tenant_id` 放进 SQL 条件，而不是查出记录后再判断？
2. `flush()` 和 `commit()` 在本项目中分别由谁负责，为什么？
3. 为什么集成测试不使用 SQLite 替代 PostgreSQL？
4. 数据库已经有 `CHECK` 约束后，领域层为什么仍需要 `RunStatus`？

## 检查点 3：FastAPI 应用与阶段 0 HTTP 契约

### 这个模块解决什么问题

API 是浏览器与领域能力之间的翻译层。它负责解析 HTTP 路径、请求头和 JSON，调用领域工厂与 Repository，再把类型化领域对象序列化为响应。阶段 0 暴露三类能力：

- `/api/health/live` 与 `/api/health/ready`：区分进程存活和依赖就绪；
- `/api/projects`：创建项目、按租户读取项目；
- `/api/projects/{id}/runs` 与 `/api/runs/{id}`：启动状态为 `INTAKE` 的空运行、读取运行状态。

### 请求怎样穿过不同模块

```text
HTTP 请求
   |
   v
FastAPI Router -- 路径、请求体、X-Tenant-ID 校验
   |
   v
领域工厂 -- new_project() / new_run()
   |
   v
Repository Protocol -- 路由只知道业务存储契约
   |
   v
dependencies.py -- 把 Protocol 装配成 SQLAlchemy Repository
   |
   v
database_session -- 同一请求共享 Session，成功 commit，异常 rollback
   |
   v
PostgreSQL
```

`main.py` 位于最外层组合根。只有这里知道如何创建数据库连接池、Redis 客户端、健康探针和 FastAPI 应用。这种集中装配避免每条路由各自读取配置或创建连接。

### TDD 过程

API 包实现前先创建 7 个路由测试，第一轮 Red 为：

```text
ModuleNotFoundError: No module named 'ai_stack_api'
```

测试使用内存 `FakeProjectRepository`、`FakeRunRepository` 与 `FakeHealthProbe` 覆盖生产依赖。Green 后验证了：

```text
7 passed
```

Fake 不是在模拟 SQLAlchemy 的内部调用，而是在实现与生产适配器相同的领域端口。这样测试关注的是 HTTP 契约和业务编排，不会因为 SQLAlchemy 的内部实现调整而脆弱；真实 SQL 行为已经由检查点 2 的集成测试负责。

### 使用到的编程技巧

1. **应用工厂**：`create_app()` 每次返回独立应用，测试可以覆盖依赖，生产仍可暴露模块级 `app` 给 Uvicorn。
2. **组合根**：数据库、Redis 和健康探针只在 `main.py` 生命周期里实例化，使构造关系集中可见。
3. **生成器依赖管理事务**：`database_session()` 在 `yield` 前提供 Session，在响应成功后提交，异常时回滚。
4. **请求级依赖缓存**：FastAPI 默认缓存同一次请求对同一依赖函数的解析，因此启动 Run 时两个 Repository 共享同一个 Session 和事务。
5. **依赖替换而非打补丁**：测试通过 `dependency_overrides` 注入 Fake，不修改全局模块，也不需要真实数据库。
6. **DTO 与领域命令分离**：HTTP 请求体只允许 `name`；`tenant_id` 只能来自请求头，ID、时间、状态和版本仍由领域工厂生成。
7. **租户存在性隐藏**：其他租户读取项目或 Run 时统一返回 404，避免泄漏资源是否存在。
8. **存活与就绪分离**：`live` 只说明进程可以响应；`ready` 在 PostgreSQL 或 Redis 任一失败时返回 503，便于编排平台停止转发流量。
9. **最小 CORS 白名单**：只允许配置的 Workbench Origin、必要方法和必要请求头，不使用任意来源通配符。
10. **生命周期清理**：应用关闭时显式关闭 Redis 客户端和 SQLAlchemy Engine，防止测试或服务重载泄漏连接。

### 模块边界为什么这样划分

- `config.py` 只负责把环境变量解析成类型化配置；
- `dependencies.py` 只负责把基础设施对象装配成路由依赖，并拥有请求事务；
- `routes/` 只负责 HTTP 语义和用例编排；
- `main.py` 只负责进程生命周期与总装配。

这种划分把“变化原因”分开：改环境变量命名不需要动路由，替换数据库适配器不需要改业务 HTTP 契约，增加新路由也不需要复制连接管理代码。

### 面试表达

> 我把 FastAPI 当作输入适配器。路由把 HTTP 数据转换成领域命令，只依赖 Repository Protocol；生产环境通过 Depends 注入 SQLAlchemy 适配器，测试通过同一端口注入内存 Fake。数据库 Session 是请求级生成器依赖，成功统一提交、失败统一回滚。应用生命周期负责创建和释放共享连接，live/ready 分别表达进程存活和基础设施就绪，所有资源读取都在 SQL 查询边界带上租户作用域。

### 理解检查

1. 为什么路由不应该直接调用 `AsyncSession.execute()`？
2. 启动 Run 时两个 Repository 为什么必须共享同一个请求 Session？
3. 为什么其他租户访问资源时返回 404，而不是告诉对方“无权限访问这个已存在资源”？
4. `live=200` 但 `ready=503` 对 Kubernetes 或其他调度平台分别意味着什么？

## 检查点 4：Next.js Trace Blueprint Workbench

### 这个模块解决什么问题

Workbench 把阶段 0 的后端闭环变成面试时可以直接演示的浏览器流程：用户先看到 PostgreSQL 与 Redis 就绪状态，再填写租户和项目名称，一次操作创建项目并启动空 Run，最后看到项目标识、运行标识、版本和 `INTAKE` 状态。

界面沿用已经确认的 Trace Blueprint 方向：深海蓝底、青色轨迹、琥珀色关键动作，以及贯穿 SaaS、PaaS、MaaS、IaaS 的四层 trace 线路。视觉元素不是装饰；四层线路提前建立本项目后续所有架构决策的阅读框架。

### 模块怎样连接

```text
Next.js page（服务端外壳）
        |
        v
Providers（每个浏览器会话一个 QueryClient）
        |
        v
Workbench（表单、健康查询、创建/运行 mutation）
        |
        v
PhaseZeroApi 接口
        |
        v
ApiClient（fetch、HTTP 错误翻译、X-Tenant-ID）
        |
        v
FastAPI /api
```

`PhaseZeroApi` 是前端内部的能力边界。生产使用真正的 `ApiClient`，组件测试传入 Fake API；组件因此不依赖 `fetch` 的实现细节，API 客户端测试则专门检查 URL、请求头、请求体和错误解析。

### TDD 过程

测试先定义两组行为：

1. API 客户端必须携带租户请求头，创建项目后能启动 Run；失败时只把 HTTP 状态码转成受控错误，不显示不可信的后端响应正文；
2. Workbench 必须完成“健康检查 → 创建项目 → 启动 Run → 显示 `INTAKE`”，失败时给出可恢复提示。

第一轮有效 Red 是：

```text
Failed to resolve import "./api"
Failed to resolve import "./workbench"
```

最小实现完成后，测试还帮助发现两个测试质量问题：`INTAKE` 在界面有多处合理文本，断言需要使用 `role=status` 的可访问语义；Vitest 每例后需要显式清理 DOM。修正测试隔离和状态语义后得到：

```text
2 test files passed
4 tests passed
```

### 使用到的编程技巧

1. **接口隔离**：组件依赖 `PhaseZeroApi`，而不是具体 `ApiClient`，让测试替身和未来 API 版本更容易接入。
2. **泛型请求函数**：`request<T>()` 集中处理状态码和成功响应 JSON；错误只生成带状态码的 `ApiError`，避免未来后端内部细节泄漏到页面。
3. **末尾斜杠规范化**：构造客户端时去掉 base URL 的最后一个 `/`，避免拼接出双斜杠地址。
4. **依赖型异步顺序**：创建 Run 必须使用刚创建项目的 ID，因此两个请求串行；健康检查独立交给 TanStack Query 缓存和定时刷新。
5. **Mutation 状态机**：`isPending` 禁止重复提交，`data` 驱动成功视图，`error` 驱动恢复提示，不额外维护可推导的布尔状态。
6. **QueryClient 会话隔离**：`Providers` 用惰性 `useState` 创建 QueryClient，既避免每次渲染重建，也避免多个用户请求共享模块级可变缓存。
7. **Server/Client 边界**：`layout.tsx` 与 `page.tsx` 保持服务端组件；只有需要 Context、状态和事件的 Providers/Workbench 标注 `use client`。
8. **可访问语义**：表单使用真实 label，运行状态使用 `role=status` 和可读名称，键盘焦点清晰，错误消息使用 `role=alert`。
9. **响应式 CSS Grid**：桌面是输入与追踪双栏；980px 以下改为纵向；620px 以下表单与运行明细进一步单列化。
10. **减少动态视觉负担**：唯一的动作反馈集中在主按钮与 trace 点亮，同时尊重 `prefers-reduced-motion`。
11. **Standalone 输出**：Next.js 启用 `output: "standalone"`，构建时生成最小 Node 运行文件，供后续多阶段 Dockerfile 使用。

### 设计审查如何影响实现

真实浏览器在 1280×720 和 390×844 两个视口完成检查。第一版桌面标题被压成五行，主要按钮落到首屏以下；根据视觉审查把左栏比例从 0.82 调整到 0.9，降低标题最大字号并减少横向内边距。调整后标题为三行、按钮回到首屏，两个视口都没有横向溢出，移动端表单为单列。

这体现了一个重要前端技巧：组件测试验证行为，类型检查验证契约，生产构建验证框架集成，浏览器截图验证真实布局；它们互补，不能互相替代。

### 面试表达

> 我把前端分成类型化 API 客户端和可注入 API 接口的 Workbench。TanStack Query 管理健康查询与创建流程状态，组件只渲染可推导状态。Next.js 保留最小客户端边界，QueryClient 按浏览器会话创建。设计上使用 Trace Blueprint 把 SaaS/PaaS/MaaS/IaaS 四层变成运行轨迹，而不是普通仪表盘卡片。我用 Vitest/Testing Library 验证用户行为，再用类型检查、生产构建和桌面/移动浏览器审查覆盖不同失败面。

### 理解检查

1. 为什么 `PhaseZeroApi` 能让 Workbench 测试比直接 mock `global.fetch` 更稳定？
2. 为什么 QueryClient 不应该直接作为模块级单例在服务端和客户端共享？
3. 创建项目和启动 Run 为什么不能用 `Promise.all()` 并行？
4. 组件测试、TypeScript、生产构建和截图审查分别能发现什么类型的问题？

## 检查点 5：Docker Compose 与端到端 Smoke

### 这个模块解决什么问题

前四个检查点分别证明单个模块可工作，Compose 负责证明它们能以正确顺序组成一个系统。阶段 0 定义四个服务：

- `postgres`：保存项目和 Run，是领域事实来源；
- `redis`：阶段 0 只参与就绪检查，为后续缓存、锁和事件预留；
- `api`：先执行 Alembic 迁移，再启动 FastAPI；
- `web`：只调用公开 API，不接触 PostgreSQL 或 Redis。

### 启动依赖怎样连接

```text
postgres -- healthcheck --+
                           +--> api -- /health/ready --> web
redis ---- healthcheck ---+                         |
                                                     v
                                              scripts/smoke.py
                                                     |
                        web=ok -> project=created -> run=INTAKE
```

`depends_on.condition=service_healthy` 表达的是可用性顺序，不只是进程创建顺序。API 容器只有在数据库和 Redis 健康后启动；Web 只有在 API 的真实就绪端点返回成功后启动。

### TDD 与验证层次

Compose 文件和 Dockerfile 实现前，3 个 smoke 契约测试因文件不存在而 Red。最小实现完成后的静态 Green 为：

```text
3 passed
```

静态契约保护四服务集合、健康依赖、异步/迁移驱动、浏览器隔离、回环端口绑定和非 root 用户。随后又为 `scripts/smoke.py` 增加行为测试：第一轮先因 `wait_until_web` 不存在而 Red；独立审查又用“任意 HTTP 200 页面也会通过”的反例推动第二轮 Red。现在脚本会读取 HTML 并核验 `AI Stack Architect` 页面标识，再执行项目与 Run API 流程。

阶段 0 的容器 Smoke 有意保持轻量：它验证真实 Web 产物、服务连接和 API 领域闭环，但不模拟表单点击；表单的“填写 → 提交 → 显示 INTAKE”由 Testing Library 组件测试覆盖。后续如果需要验证浏览器中的 CORS、脚本运行时与点击链路，会在 UI 流程增长后加入 Playwright，而不是把“页面可识别”夸大成浏览器自动化。

真实 `docker compose config --quiet` 已通过。当前开发机的真实镜像构建仍需在 Docker Hub 授权链路恢复后复验：Docker Desktop 已配置内部代理，但 `auth.docker.io` 在本机 7897 代理上出现 TLS/EOF；该问题发生在 Redis 镜像授权阶段，尚未进入项目 Dockerfile 构建。CI 的 Compose Job 会在干净 GitHub Runner 上执行相同构建与 Smoke，避免把本机网络状态当作代码正确性证据。

### 使用到的编程技巧

1. **健康依赖而非延时等待**：不使用固定 `sleep` 猜服务何时可用，每个服务给出可观测健康条件。
2. **迁移与 API 启动串联**：容器命令先执行 Alembic，迁移成功后才 `exec uvicorn`；失败时容器直接失败，不带着旧表结构提供流量。
3. **运行时驱动分离**：`DATABASE_URL` 使用 asyncpg，`ALEMBIC_DATABASE_URL` 使用 psycopg，避免把异步引擎硬塞进同步迁移流程。
4. **多阶段镜像**：构建阶段安装完整工具并编译，运行阶段只复制 `.venv` 或 Next standalone 产物，减少运行面。
5. **非 root 用户**：API 使用 `app`，Web 使用 `nextjs`，降低应用进程被利用后的容器权限。
6. **依赖锁冻结**：镜像内分别使用 `uv sync --frozen` 和 `pnpm install --frozen-lockfile`，构建不会静默改变版本。
7. **Build-time 公开配置**：`NEXT_PUBLIC_API_BASE_URL` 作为 Web 构建参数；只有 `NEXT_PUBLIC_` 配置进入浏览器包，数据库连接不会传入 Web。
8. **配置默认值插值**：Compose 使用 `${NAME:-default}`，十分钟启动不需要手工配置，真实端口或 Origin 仍可由 `.env` 覆盖。
9. **条件轮询 Smoke**：脚本使用单调时钟和截止时间轮询 API/Web，而不是无限等待；就绪后再验证领域流程。
10. **最小网络暴露**：PostgreSQL/Redis 只在 Compose 网络可见，API/Web 的宿主机端口只绑定 `127.0.0.1`；这不会替代生产鉴权，但能缩小本地演示面的默认风险。
11. **本机工具隔离**：缺少 Docker CLI 时，把官方 Compose 可执行文件放在已忽略的 `.tools/`，不修改系统 PATH 或仓库依赖。

### 面试表达

> 我的 Compose 不只负责拉起进程，还把健康依赖、迁移顺序和安全边界编码成契约。PostgreSQL 和 Redis 健康后 API 才启动，API 就绪后 Web 才启动；数据库与缓存不发布宿主机端口，API 与 Web 只绑定回环地址并使用非 root 镜像。最后的 smoke 不看容器是否“Running”，而是识别真实 Workbench 页面、创建项目、启动 Run 并回读 `INTAKE` 状态。

### 理解检查

1. 为什么 `depends_on` 只判断容器已创建还不够？
2. Alembic 为什么使用独立的同步连接 URL？
3. 为什么 `NEXT_PUBLIC_API_BASE_URL` 是构建参数，而数据库 URL 绝不能是？
4. 静态 Compose 契约测试和真实端到端 Smoke 分别能发现什么问题？

## 检查点 6：CI 门禁与中文运行手册

### 这个模块解决什么问题

CI 把个人电脑上的验证命令变成每次推送和 Pull Request 都会执行的团队契约；README 则把实现转成十分钟内可复现的演示路径。二者共同回答面试官最关心的一个问题：别人能否在干净环境中复现你的结论。

### CI 三层门禁

```text
python job                         web job
领域/API 单测                      API 客户端/组件测试
真实 PostgreSQL 集成               TypeScript
Compose 静态契约                   Next.js 生产构建
        \                           /
         +------ 两者都通过 -------+
                       |
                       v
                 compose job
          四镜像构建 -> 健康等待 -> smoke
```

Python 与 Web 可以并行，减少反馈时间；Compose Job 依赖两者成功后再执行昂贵构建。Compose 无论成功或失败都运行 `docker compose down`，避免 CI Runner 留下进程和网络。

### 使用到的编程技巧

1. **快速失败与分层成本**：便宜的单元、类型和组件测试先运行，较慢的四容器构建最后运行。
2. **干净环境复现**：CI 使用 `--frozen` 锁定 Python 与 Node 依赖，防止本机缓存掩盖缺少依赖。
3. **Job 依赖图**：`needs: [python, web]` 明确 Compose 是全栈集成门，而不是与基础检查重复竞争资源。
4. **总会清理**：GitHub Actions 的 `if: always()` 表达 finally 语义。
5. **文档即接口**：README 固定说明前置条件、启动、API 示例、测试、停止、数据删除风险、代理与端口排障。
6. **危险命令分级**：普通停止使用 `docker compose down`；会删除 PostgreSQL 卷的 `--volumes` 被单独说明并标记用途。

### 面试表达

> 我把阶段 0 的质量门拆成 Python、Web、Compose 三层。前两层并行验证领域、数据库、HTTP、组件、类型和构建；只有它们通过才做四容器垂直 Smoke。Smoke 的通过条件不是端口打开，而是 Web 返回可识别的 Workbench、项目可创建、Run 可启动并回读为 `INTAKE`。README 给出十分钟演示路径和可恢复排障，同时把删除数据的命令明确隔离。

### 理解检查

1. 为什么 Compose Job 要依赖 Python 与 Web Job，而不是三者完全并行？
2. 锁文件为什么必须和 `--frozen` 一起使用？
3. CI 中 `if: always()` 对清理有什么意义？
4. 为什么运行手册也属于系统接口的一部分？
