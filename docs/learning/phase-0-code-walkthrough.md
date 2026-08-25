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
