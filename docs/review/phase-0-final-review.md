# 阶段 0 最终双轴评审报告

> 评审日期：2026-08-26
> 评审方式：`code-review` 技能双轴评审——规范轴与规格轴由两个独立子代理并行执行，结果并排呈现，刻意不合并、不重排
> 基准点：`main`（f226dd6）→ `feat/phase-0-foundation` HEAD（1e6ed48）
> 范围：7 个提交，68 文件，+6692/-291 行
> 规格来源：阶段 0 计划（`docs/superpowers/plans/2026-08-25-ai-stack-architect-phase-0-foundation.md`）+ 设计规格 §11/§12/§16/§17
> 规范来源：计划「全局约束」与「阶段 0 完成标准」+ 代码导读文档 + 设计规格 §12/§13
> 状态：原始候选发现已完成人工裁决；执行真相源见 [`phase-0-adjudicated-changes.md`](phase-0-adjudicated-changes.md)

## 结论摘要

- 阶段 0 的**功能性完成标准已达成，文档与示例契约在评审时尚未完全对齐**；未发现编排、Agent、容量计算、审批等阶段 1 行为的超前实现。
- 计划外行为（0002 复合租户外键、CORS 单一 origin、端口绑 127.0.0.1、租户头长度限制、CI compose Job）**全部判定为合理增强**，无 scope creep。
- 两轴发现均为收尾级缺口；“约半天”仅是评审时的粗略估计，不构成排期承诺。最终处置以人工裁决文件为准。

## Standards（规范轴）

### 成文规格偏离（1 项）

**S1. Node 版本偏离成文完成标准**
- 规范出处：阶段 0 计划「阶段 0 完成标准」——"安装 Docker、Python 3.12、uv、**Node 22** 和 pnpm 的干净环境，可以通过已提交的锁文件启动整套系统"；任务 6 的 CI 模板亦为 `node-version: "22"`。
- 实现现状：`.github/workflows/ci.yml`、`apps/web/Dockerfile`、`README.md` 统一钉在 Node 24，计划文档未回写认可。
- 处置：人工裁决采用 Node 24，并回写计划。已对应 `phase-0-fixes.md` 的 **P0-3**。

其余成文约束抽查**全部通过**：租户作用域 + 整数 version、仅 INTAKE 空运行、Redis 不存事实、Web 不直连存储、健康探针/Smoke 不泄敏感信息、锁文件依赖有界、迁移只追加。

### 判断题（2 项，非硬违规）

**S2. 疑似 Duplicated Code**：`tests/integration/test_migrations.py` 中复合租户约束断言出现两处相同形状，第二处可复用已有 `has_composite_tenant_relationship()` helper。

**S3. 疑似 Speculative Generality**：`tests/fixtures/docker-anonymous/config.json` 未发现代码/测试/CI 引用。人工复核确认无消费方，裁决为删除，对应 **P0-8**。

## Spec（规格轴）

**9 条完成标准**：健康检查语义、租户作用域、INTAKE/version=1、跨租户 404、PostgreSQL 事实源、测试矩阵、无阶段 1 行为——**均达成**。

### (a) 缺失/部分实现（2 项）

**P1. 前端接口与计划示例不一致**：计划任务 4 步骤 5 要求 `PhaseZeroApi` 含 `getRun()` 与 `readiness()`；实际 `apps/web/src/lib/api.ts` 仅有真实消费者使用的 `getHealth/createProject/startRun`。人工裁决认为实现接口更合理：不补无消费者的 `getRun()` 或同义 `readiness()`，改为回写计划，并由阶段 1 的真实消费者决定运行状态读取接口。→ 对应 **P0-5**。

**P2. Smoke 断言缺一条**：计划任务 5 步骤 5 要求断言 `version == 1`，评审时 `scripts/smoke.py` 只断言了 `status == "INTAKE"` 与读取一致性。人工裁决为补齐创建与回读版本断言及负向测试。→ 对应 **P0-6**。

### (c) 实现偏离（2 项）

**P3. Workbench 交互与计划不一致**：计划要求两步操作（"Create project" → 显示项目摘要 → "Start empty run"），实际合并为单按钮「创建项目并启动运行」。用户已认可该界面体验，处置为**回写计划文档**而非改回代码。→ 已立为 **P0-7**。

**P4. Node 22→24**：同规范轴 S1。

### (b) 计划外行为判定

| 行为 | 判定 |
|---|---|
| 0002 复合租户外键、CORS + WEB_ORIGIN、端口仅绑 127.0.0.1、租户头 max_length=128（提交 1e6ed48） | 边界加固，合理增强 |
| CI 新增 compose 端到端 Job | 增强测试矩阵覆盖，合理 |
| `apps/web/AGENTS.md`/`CLAUDE.md` | 构建工具生成物，非功能蔓延 |
| `tests/fixtures/docker-anonymous` | 两轴判定冲突，见 S3 |

## 一句话总结

规范轴与规格轴共同确认阶段 0 地基稳定，发现集中在文档漂移、验收断言和未消费夹具；没有架构级返工。具体修法须服从人工裁决，不应机械地让代码匹配过时的计划示例。

## 补充开发决策参考

| 优先级 | 事项 | 性质 | 对应修正项 |
|---|---|---|---|
| 1 | 明示 `X-Tenant-ID` 的本地演示信任边界 | 安全边界文档化 | P0-1 |
| 2 | `smoke.py` 补创建与回读 `version == 1` 断言及负向测试 | 验收契约 | P0-6 |
| 3 | Node 24、真实 `PhaseZeroApi`、单按钮交互回写计划 | 文档对齐 | P0-3 + P0-5 + P0-7 |
| 4 | 迁移测试断言去重并删除无消费夹具 | 测试卫生/清理 | S2 + P0-8 |

若上述修正全部完成且验证矩阵通过，阶段 0 可正式关闭并进入阶段 1 规划（前置项见 `phase-1-preconditions.md`）。
