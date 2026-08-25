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

### 使用到的编程技巧

1. **异步上下文管理器**：`@asynccontextmanager` 保证每次使用 Session 后都执行正确的关闭流程，调用方使用 `async with` 即可表达资源边界。
2. **类型化 ORM**：SQLAlchemy 2 的 `Mapped[T]` 与 `mapped_column()` 让表字段同时具备运行时映射和静态类型信息。
3. **依赖倒置与适配器**：Repository 实现继承结构化 `Protocol`，对外暴露领域能力，对内隐藏 SQLAlchemy。
4. **租户条件内聚**：每个读取查询同时使用对象 ID 与 `tenant_id`，避免先查后鉴权造成越权窗口。
5. **数据库双重校验**：领域枚举防止应用内非法状态，数据库 `CHECK` 约束防止脚本或其他写入端绕过规则。
6. **迁移与运行时驱动分离**：API 使用 `asyncpg` 获得异步 I/O；Alembic 使用同步 `psycopg`，保持迁移流程简单可靠。
7. **真实依赖集成测试**：Testcontainers 启动临时 pgvector/PostgreSQL，验证的是真实 SQL、外键和迁移，而不是 SQLite 的近似行为。
8. **故障信息收敛**：健康检查只返回组件是否可用，不把连接串、主机细节或异常文本暴露给客户端。

### 当前测试保护的行为

- 从空数据库执行迁移后必须存在 `projects` 与 `agent_runs` 表；
- 项目和运行可以在同一事务写入并完整往返；
- 使用其他租户标识读取项目时必须得到 `None`；
- 数据库连接在每个异步测试后正确释放。

### 面试表达

> 我的持久化层是领域端口的 SQLAlchemy 适配器。领域模型不认识 ORM，Repository 负责双向映射；应用层拥有事务提交权。表结构由 Alembic 版本化，应用运行时走 asyncpg，测试则用 Testcontainers 在真实 PostgreSQL 上验证迁移、外键和租户隔离。同一事务创建父子对象时，我用 flush 保证父键先可见，同时保留整体回滚能力。

### 理解检查

1. 为什么 Repository 查询必须把 `tenant_id` 放进 SQL 条件，而不是查出记录后再判断？
2. `flush()` 和 `commit()` 在本项目中分别由谁负责，为什么？
3. 为什么集成测试不使用 SQLite 替代 PostgreSQL？
4. 数据库已经有 `CHECK` 约束后，领域层为什么仍需要 `RunStatus`？
