---
feature_ids: [F001]
topics: [phase-1, independent-review, migration, ci]
doc_kind: code-review
created: 2026-08-29
---

# 阶段 1 关闭后维护：独立审核记录

## 首次审核

- **Reviewer：** 独立智能体 `/root/phase1_independent_review`
- **审核方式：** 全新上下文、只读审核；reviewer 未修改工作树、索引、HEAD 或远端状态，也未派发子智能体。
- **范围：** `8854cda..db9528518716d281c3e20358db661c0795e9dcc3`
- **远端证据：** [`33238275761`](https://github.com/HereisMichael/ai-stack-architect/actions/runs/33238275761)，绑定 `db9528518716d281c3e20358db661c0795e9dcc3`，Python、Web、Compose 三个 job 成功。
- **结论：** `With fixes`；Critical 0、Important 2、Minor 2。

### Important 发现

1. `0002_tenant_project_fk.py` 用 `current_schema()` 限定系统目录，但未限定 DDL 按完整 `search_path` 解析关系；当连接为 `search_path=app,public`、表实际位于 `public` 时会误报零候选。
2. 收口文档仍包含 Compose contract 6/6、旧候选 `d055ef1` 等待审核、`<最终候选>` 占位符，并缺少 `db952851…` 与最终 run `33238275761` 的仓库内证据。

### Minor 发现

1. 缺少真实多候选测试以及零/多候选失败后 Alembic 版本和原约束保持不变的断言。
2. 0002 需要在线 PostgreSQL 系统目录连接，不能使用 `alembic upgrade --sql` 离线渲染。

## 处理结果

| 发现 | 处理 | 证据 |
|---|---|---|
| Important 1：`current_schema()` 与关系解析语义不一致 | 已修复 | `29d286c` 改用 `to_regclass('agent_runs')` / `to_regclass('projects')` 获取与未限定 DDL 一致的实际关系 OID；真实 PostgreSQL `search_path=app,public` 用例先红后绿 |
| Important 2：冻结候选和 CI 文档未收敛 | 已修复于本次文档更新 | 评审索引、质量门、主实施计划和本记录统一四层身份、8/8 计数及 run `33238275761` |
| Minor 1：多候选与失败状态缺少测试 | 已补强 | 真实双外键得到 `found 2`；零/多候选均验证版本保持 `0001_phase0`，双约束保持完整；迁移专项 8/8 |
| Minor 2：离线 SQL 路径 | 接受为已知边界，不扩展本轮 | 仓库与部署计划没有 `alembic ... --sql` 使用；0002 的目标是在线 PostgreSQL 历史 schema 识别。若未来引入离线 SQL 审批，应另立迁移设计任务 |

## 复审门禁

首次 verdict 不是关闭批准。审核修复必须形成新的冻结 SHA，完成同 SHA 远端三 job CI，并由独立 reviewer 对新范围给出 `Yes` 才能关闭本轮。

## 第二次独立复审

- **Reviewer：** 第二个全新上下文独立智能体 `/root/phase1_final_re_review`。
- **范围：** 完整维护范围 `8854cda..7cae7b2e78797af6f8d07643f0aacdf9844fb7b9`；重点增量 `db95285..7cae7b2`。
- **远端证据：** [`33240263212`](https://github.com/HereisMichael/ai-stack-architect/actions/runs/33240263212) 绑定 `7cae7b2e78797af6f8d07643f0aacdf9844fb7b9`；Python job `99068280924`、Web job `99068281020`、Compose job `99068402486` 全部成功。
- **结论：** `With fixes`；Critical 0、Important 1、Minor 0。
- **已关闭：** 首次审核的 `search_path` 代码问题、多候选/事务状态测试和在线迁移边界均被 reviewer 认定为 Closed。
- **剩余发现：** `docs/review/phase-0-fixes.md` 仍写“当前 schema”，与 `to_regclass` 的完整 `search_path` 契约冲突。
- **处理：** 本次文档更新已把 P0-2 真相源改为“按完整 `search_path` 解析实际关系 OID”，并同步跨搜索路径及零/多候选测试范围。

## 第三次独立复审

- **Reviewer：** 第三个全新上下文独立智能体 `/root/phase1_final_freeze_review`。
- **范围：** 完整维护范围 `8854cda..99737cdcbacf43ab6be6bde1520965f126738876`；重点增量 `7cae7b2..99737cd`。
- **远端证据：** [`33241005919`](https://github.com/HereisMichael/ai-stack-architect/actions/runs/33241005919) 绑定 `99737cdcbacf43ab6be6bde1520965f126738876`；Python job `99070225260`、Web job `99070225382`、Compose job `99070295424` 全部成功。
- **结论：** `With fixes`；Critical 0、Important 1、Minor 0。
- **已关闭：** P0-2 文档已准确对齐 `to_regclass` 的完整 `search_path` 契约；实现、真实 PostgreSQL 8/8、0001 不变性和最终三 job CI 均获接受。
- **剩余发现：** `edd0ef4`、`6675174`、`db95285`、`29d286c`、`7cae7b2`、`99737cd` 的提交正文缺少强制 `Why:` 与 `[昵称/模型🐾]`，削弱开发进度溯源。
- **处理决策：** operator 批准“不改写远端历史”的安全方案；由原执行智能体新增[提交身份与 Why 追认记录](./phase-1-commit-provenance-attestation.md)，对 6 个精确 SHA 作一次性元数据豁免，未来提交仍须直接合规。

## 最终外部冻结门

包含追认记录的提交生成新的冻结 SHA 后，必须满足以下外部证据：同 SHA GitHub Actions Python/Web/Compose 三 job 成功，且第四个全新上下文独立 reviewer 对完整维护范围给出 `Yes`。这些结果直接绑定冻结 SHA；为避免仅为抄写自身 run/verdict 而递归改变 SHA，不再创建证据回写提交。
