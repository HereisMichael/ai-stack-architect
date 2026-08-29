---
feature_ids: []
topics: [migration, postgresql, foreign-key, compatibility]
doc_kind: bug-report
created: 2026-08-29
---

# 0002 迁移依赖数据库自动生成外键名

## 五件套

### 1. 报告人

- Codex / GPT-5
- 来源：阶段 0 遗留观察项 P0-2，在阶段 1 关闭后的加固工作中处理。

### 2. 复现步骤

1. 在 PostgreSQL 16 上执行迁移 `0001_phase0`。
2. 将 `agent_runs(project_id) -> projects(project_id)` 外键从 PostgreSQL 默认名称 `agent_runs_project_id_fkey` 重命名为任意合法名称。
3. 执行迁移到 `head`。
4. 预期：迁移根据外键关系识别并替换旧外键；实际：`0002_tenant_project_fk` 按默认名称删除约束，数据库报告该约束不存在。

### 3. 根因分析

`0002_tenant_project_fk` 将 PostgreSQL 自动生成的约束名称当成了迁移输入。约束名称不是关系语义的一部分，可能因历史迁移、人工修复或导入方式不同而变化；因此，合法但名称不同的阶段 0 数据库无法升级。

### 4. 修复方案

在 `0002_tenant_project_fk` 中查询 PostgreSQL 系统目录，按源表、目标表和外键类型定位旧外键，再使用查询到的真实名称删除。查询结果不是唯一一个时明确失败，避免静默删除错误约束。`0001_phase0` 保持不可变。

### 5. 验证方式

- 新增真实 PostgreSQL 集成测试：执行 `0001_phase0`、重命名旧外键、升级到 `head`，最终验证租户与项目的复合约束。
- 先运行新测试确认旧实现失败，再修改迁移并确认新测试和全部迁移测试通过。

## Bug 诊断胶囊：0002 迁移依赖生成式外键名

| 栏位 | 内容 |
|------|------|
| **1. 现象** | 名称经过重命名但关系语义正确的阶段 0 外键无法升级；预期迁移成功，实际提示 `agent_runs_project_id_fkey` 不存在。 |
| **2. 证据** | `0001_phase0` 创建标量项目外键；`0002_tenant_project_fk.upgrade()` 固定删除 `agent_runs_project_id_fkey`。复现环境为 PostgreSQL 16 容器与 Alembic 集成测试。 |
| **3. 问题假设或根因** | 已确认根因是“标识符耦合”：迁移依赖数据库生成的约束名，而不是外键关系本身；重命名后语义仍合法，但固定名称失效。 |
| **4. 诊断策略** | 对照 `0001` 和 `0002` 的约束生命周期；先在真实数据库中只改变约束名称，观察升级失败；再用系统目录按关系识别约束。 |
| **5. 超时策略** | 若 30 分钟内无法稳定定位约束，则暂停实现，检查 schema/search_path 与 PostgreSQL 系统目录行为，并请求数据库迁移评审。 |
| **6. 预警策略** | 查询得到零个或多个候选外键、测试必须依赖 mock、或修复要求改写 `0001`，均说明当前方案边界不正确，应停止并重新设计。 |
| **7. 用户可见交互修正** | 无界面变化；具有等价外键关系但约束名不同的历史数据库可正常升级。 |
| **8. 验收** | `test_upgrade_discovers_non_default_project_foreign_key_name` 先红后绿；全部迁移集成测试与项目质量门通过。 |

## Red→Green 证据

- Red：新增非默认外键名测试后，旧实现失败于 `ALTER TABLE agent_runs DROP CONSTRAINT agent_runs_project_id_fkey`，PostgreSQL 返回 `UndefinedObject`。
- Green：迁移改为按关系查询真实名称后，非默认名称用例通过。
- 边界：删除旧外键后升级，迁移以 `Expected exactly one ... found 0` 明确失败。
- 专项回归：`tests/integration/test_migrations.py` 共 8 个用例全部通过，覆盖普通升级、非默认名称、跨 `search_path` 解析、零/多候选 fail-closed、阶段 0/1 schema 与往返迁移。
- 运行态：隔离 Compose 栈从空库顺序执行 `0001_phase0 → 0002_tenant_project_fk → 0003_phase1_requirements`，四服务 healthy，Smoke 通过，Playwright 2/2 通过。

## 独立审核补充：`current_schema()` 与 `search_path` 语义不一致

首次修复用 `current_schema()` 限定源表和目标表 schema。独立 reviewer 指出：`current_schema()` 只返回搜索路径中的第一个有效 schema，而未限定的 `ALTER TABLE agent_runs` 会沿完整 `search_path` 解析第一个实际存在的关系。阶段 0 表位于 `public`、前置空 schema 为 `app`、连接使用 `search_path=app,public` 时，旧查询误报 `found 0`。

- **Red：** 真实 PostgreSQL 16 创建空 `app` schema 后，使用 `search_path=app,public` 升级，旧查询稳定抛出 `Expected exactly one ... found 0`。
- **Green：** `29d286c` 改用 `to_regclass('agent_runs')` 与 `to_regclass('projects')`，按与未限定 DDL 相同的关系解析语义获取 OID；目标用例通过。
- **边界补强：** 双等价外键时明确 `found 2`；零/多候选失败后 Alembic 版本仍为 `0001_phase0`，多候选原约束保持完整。
- **完整本地矩阵：** 迁移 8/8、全部 Integration 29/29、Python 非集成 68/68、Web 9/9、类型检查与生产构建通过。
