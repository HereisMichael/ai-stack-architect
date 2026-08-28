---
feature_ids: [F001]
topics: [ai-stack, architecture, phase-1]
doc_kind: spec
created: 2026-08-25
---

# AI Stack Architect 设计规格

> 日期：2026-08-25  
> 状态：总体设计已确认；阶段 0、阶段 1 已关闭；阶段 2 可从冻结基线 `878c315` 开始规划
> 目标周期：4–6 周  
> 目标岗位：AI 解决方案架构师 / 售前 SA

## 1. 项目摘要

AI Stack Architect 是一个面向企业 RAG/Agent 部署场景的 AI 全栈解决方案架构 Agent。系统接收业务目标、数据边界、SLO、预算和技术约束，从 SaaS、PaaS、MaaS、IaaS 四层生成并比较三类候选方案：

1. 公有 MaaS；
2. 私有化部署；
3. 混合云部署。

系统不只生成文字报告，还必须：

- 主动发现会改变架构结论的缺失条件；
- 检索并冻结本次运行使用的证据快照；
- 通过确定性工具计算显存、吞吐、节点数和成本区间；
- 检查软硬件兼容性、业务硬约束与引用真实性；
- 在关键决策处暂停，允许人工批准、编辑或驳回；
- 用可复现 Benchmark 证明决策质量和系统可靠性。

## 2. 产品目标与非目标

### 2.1 产品目标

- 用一个可演示业务案例覆盖 Agent 编排、RAG、工具调用、结构化输出、HITL、持久化、Trace 和 Eval。
- 让面试官能够看到清晰的 AI 解决方案架构决策过程，而不只是最终答案。
- 形成可复用的容量计算、证据管理、约束校验和 Benchmark 能力。
- 为后续接入真实云厂商目录、报价系统、资源 API 和企业知识库保留接口。

### 2.2 MVP 非目标

- 不自动创建、修改或删除真实云资源。
- 不实现大模型预训练和完整训练集群规划；首版重点是推理和企业 RAG/Agent 部署。
- 不建设完整的云产品商城或实时全厂商价格数据库。
- 不实现生产级计费、多租户商业化和复杂组织权限。
- 不让多个 Agent 自由讨论到收敛；流程由确定性状态图控制。

## 3. 核心用户与主场景

### 3.1 用户

- AI 解决方案架构师；
- 云厂商售前 SA；
- 企业 AI 平台架构师；
- 需要评估 MaaS、私有化和混合云方案的技术负责人。

### 3.2 演示主场景

用户提出：

> 为 5,000 名员工设计企业 RAG 助手。核心数据不出域，峰值 100 并发，P95 小于 3 秒，预算有限，需要比较公有 MaaS、私有化和混合云方案。

系统应完成：

1. 识别缺少的模型规模、上下文长度、知识规模、可用性和预算周期；
2. 向用户提出最少且必要的澄清问题；
3. 检索四层架构证据及模型、软硬件规格；
4. 计算候选模型的显存、并发副本和节点规模；
5. 生成三类方案，并淘汰违反硬约束的方案；
6. 解释推荐依据、风险和不确定性；
7. 由用户批准或编辑关键假设；
8. 输出架构图、容量明细、风险清单和 PoC Benchmark 计划。

## 4. 已确认的设计决策

| 主题 | 决策 |
|---|---|
| 编排方式 | LangGraph 受控状态图，不采用自治 Agent 群 |
| Agent 边界 | Coordinator + Requirement、Research、Capacity、Solution 四个专业 Agent |
| 方案输出 | 固定比较公有 MaaS、私有化、混合云三类方案 |
| 失败策略 | 关键决策 Fail-Closed，同时保留已验证的 Partial 产物 |
| 测试节奏 | PR 快速确定性测试；夜间或发布前运行完整真实模型 Eval |
| 数学计算 | 显存、吞吐、节点数和成本由确定性工具计算，不交给 LLM 心算 |
| 证据原则 | 关键结论必须引用本次 Evidence Snapshot 中真实存在的 source_id |
| 工具权限 | MVP 工具只读；未来写操作必须经过 HITL、幂等和审计 |

## 5. 总体架构

```mermaid
flowchart TB
    UI["SA Workbench · Next.js/TypeScript"]
    API["FastAPI · Project/Run/Artifact/Approval API"]
    GRAPH["LangGraph Coordinator"]

    REQ["Requirement Analyst"]
    RES["Evidence Researcher"]
    CAP["Capacity Planner"]
    SOL["Solution Architect"]

    TOOLS["Tool Gateway"]
    RET["Hybrid Retrieval"]
    CALC["Capacity & TCO Calculators"]
    COMPAT["Compatibility & Constraint Engine"]
    RENDER["Architecture Renderer"]

    PG[("PostgreSQL + pgvector")]
    REDIS[("Redis")]
    KB["Versioned Knowledge Sources"]
    OBS["OpenTelemetry Traces + Eval Store"]

    UI --> API --> GRAPH
    GRAPH --> REQ
    GRAPH --> RES
    GRAPH --> CAP
    GRAPH --> SOL
    REQ & RES & CAP & SOL --> TOOLS
    TOOLS --> RET & CALC & COMPAT & RENDER
    RET --> PG & KB
    GRAPH --> PG
    GRAPH --> REDIS
    GRAPH --> OBS
```

### 5.1 四层方案模型

| 层 | 需要形成的决策 |
|---|---|
| SaaS | 业务场景、用户角色、租户边界、权限、工作流、SLA 和交付体验 |
| PaaS | Agent 编排、RAG、向量检索、API 网关、缓存、可观测性、CI/CD |
| MaaS | 生成模型、Embedding、Reranker、模型路由、限流、降级、微调或 API |
| IaaS | GPU/NPU/CPU、Kubernetes、节点与副本、网络、存储、高可用和容灾 |

四层不是四个独立产品，而是同一个 `SolutionOption` 中相互约束的四个设计切面。

### 5.2 技术栈

| 范围 | 选型 |
|---|---|
| Python 工程 | Python 3.12、uv workspace |
| API | FastAPI、Pydantic v2、SQLAlchemy、Alembic、asyncpg |
| Agent 编排 | LangGraph；PostgreSQL 持久化 Checkpointer |
| 模型接入 | OpenAI-compatible Model Gateway；内置 Mock Provider |
| 检索 | PostgreSQL、pgvector、关键词检索、RRF；Reranker 通过适配器接入 |
| 缓存与事件 | Redis，用于短期缓存、运行锁和 SSE 事件分发 |
| 前端 | Next.js、React、TypeScript、pnpm、TanStack Query |
| 可观测性 | OpenTelemetry Trace/Metric/Log；Trace 中禁止默认记录敏感原文 |
| 后端测试 | pytest、pytest-asyncio、Testcontainers |
| 前端测试 | Vitest、Testing Library、Playwright |
| 本地与 CI | Docker Compose、GitHub Actions |

依赖在仓库初始化时锁定到当时的稳定兼容版本；版本升级必须通过完整 Eval，不使用无上限的浮动依赖。

## 6. 模块边界

### 6.1 Coordinator

职责：

- 维护运行状态和检查点；
- 根据结构化条件决定下一节点；
- 控制重试、Token、时间和成本预算；
- 处理暂停、恢复和局部失效；
- 汇总专业 Agent 产物，但不亲自执行领域计算。

禁止：

- 直接读写数据库；
- 绕过质量门进入交付状态；
- 在缺少证据时把推测包装成确定结论。

### 6.2 Requirement Analyst

输入：用户描述、历史回答、已有约束。  
输出：`RequirementSpec`。

职责：

- 提取业务、SLO、数据、安全、预算和国产化要求；
- 区分硬约束、软偏好、假设和未知项；
- 只提出会改变架构或容量结论的澄清问题。

### 6.3 Evidence Researcher

输入：`RequirementSpec`。  
输出：`EvidenceBundle`。

职责：

- 检索 SaaS/PaaS/MaaS/IaaS 相关知识；
- 返回原文片段、来源、版本、发布日期、可信等级；
- 构造本次运行不可变的 Evidence Snapshot；
- 不直接给出最终产品推荐。

### 6.4 Capacity Planner

输入：`RequirementSpec`、`EvidenceBundle`、候选模型和硬件。  
输出：`CapacityPlan[]`。

职责：

- 调用工具计算权重显存、KV Cache、运行时开销和副本数；
- 估算吞吐、节点、网络、存储和冗余；
- 输出公式、输入、单位、中间值和不确定性区间；
- 对公有 MaaS、私有化和混合云使用一致的工作负载假设。

### 6.5 Solution Architect

输入：前三个专业模块的结构化产物。  
输出：`SolutionOption[]` 和 `DecisionReport` 草稿。

职责：

- 形成三类候选方案的四层架构；
- 解释收益、限制、风险和适用边界；
- 将不满足硬约束的方案标记为 `REJECTED`；
- 生成推荐方案和 PoC 测试计划。

### 6.6 Validation Engine

Validation Engine 是普通代码和规则集合，不是 Agent。它执行五道质量门：

1. Schema Gate；
2. Evidence Gate；
3. Constraint Gate；
4. Calculation Gate；
5. Decision Gate。

## 7. 核心数据契约

所有跨模块数据使用 Pydantic 模型，禁止传递无约束的自由字典。

### 7.1 RequirementSpec

关键字段：

- `requirement_version_id`、`project_id`、`version`、`parent_version_id`；
- `business_scenario`、`user_count`、`peak_concurrency`；
- `latency_slo_ms`、`availability_target`；
- `model_preferences`、`min_context_tokens`；
- `knowledge_volume`、`daily_query_volume`；
- `data_classification`、`data_residency`；
- `deployment_constraints`、`domestic_stack_required`；
- `budget_range`、`budget_period`；
- `hard_constraints[]`、`soft_preferences[]`；
- `assumptions[]`、`missing_critical_fields[]`、`clarifying_questions[]`；
- `redacted_source_input`、`source_kind`、`created_at`。

`RequirementSpec.version` 是 **Project 范围内单调递增**的需求版本序列。`AgentRun` 创建时的 `requirement_version_id` 为空，成功的原始需求/澄清命令才显式更新该 Run 的绑定；同一 Project 的另一个 Run 即使创建了后续需求版本，也不能改变既有 Run 已绑定的输入。结构化字段只有在用户输入或澄清回答中有依据时才视为事实；模型推断只能进入 `assumptions[]`，不得用来填平关键缺失字段。

`ClarifyingQuestion` 至少包含稳定的 `question_id`、产生它的 `requirement_version_id`、关联的 `missing_field_keys[]`、问题文本和 `decision_impact`。`ClarificationAnswer` 至少包含稳定的 `answer_id`、`question_id`、`run_id`、作为提交基线的 `base_requirement_version`、脱敏后的回答内容、命令 ID 和 `identity_trust=DEMO_UNVERIFIED`。

本规格中的“原始输入”专指**经过入口敏感信息检测与脱敏后的原始业务表达**。逐字节的未脱敏请求正文不得进入 PostgreSQL、LangGraph Checkpoint、日志、Trace 或错误响应；阶段 1 不建设未脱敏原文仓库。

### 7.2 EvidenceBundle

每条 `Evidence` 至少包含：

- `source_id`、`title`、`canonical_url`；
- `vendor`、`product`、`version`；
- `published_at`、`retrieved_at`；
- `trust_tier`、`content_hash`；
- `claim`、`quoted_span`、`metadata`。

### 7.3 CapacityPlan

关键字段：

- `option_type`：`PUBLIC_MAAS | PRIVATE | HYBRID`；
- `model_id`、`precision`、`context_tokens`；
- `accelerator_type`、`accelerators_per_replica`；
- `replica_count`、`node_count`；
- `weight_memory_gib`、`kv_cache_gib`、`runtime_overhead_gib`；
- `throughput_assumption`、`utilization_target`、`ha_factor`；
- `monthly_cost_range`、`currency`、`price_snapshot_id`；
- `formula_version`、`calculation_steps[]`、`warnings[]`。

### 7.4 SolutionOption

关键字段：

- `option_type`、`eligibility`、`rejection_reasons[]`；
- `saas_design`、`paas_design`、`maas_design`、`iaas_design`；
- `capacity_plan_id`；
- `pros[]`、`cons[]`、`risks[]`；
- `citations[]`；
- `poc_plan`；
- `confidence` 和 `confidence_reasons[]`。

### 7.5 ValidationReport

- `status`：`SUCCEEDED | PARTIAL | BLOCKED | REJECTED`；
- `gate_results[]`；
- `errors[]`、`warnings[]`；
- `invalidated_nodes[]`；
- `repair_attempts`；
- `requires_human_action`。

## 8. 状态机与局部重算

```mermaid
stateDiagram-v2
    [*] --> INTAKE
    INTAKE --> CLARIFY: 缺少关键字段
    CLARIFY --> INTAKE: 用户补充
    INTAKE --> RESEARCH: 需求完整
    RESEARCH --> SIZE
    SIZE --> DESIGN
    DESIGN --> VALIDATE
    VALIDATE --> DESIGN: 可修复的方案错误，最多 2 次
    VALIDATE --> SIZE: 容量或单位错误
    VALIDATE --> HUMAN_REVIEW: 质量门通过或形成合理 Partial
    VALIDATE --> BLOCKED: 无证据/不可恢复错误
    HUMAN_REVIEW --> DESIGN: 驳回并要求修改
    HUMAN_REVIEW --> SIZE: 编辑容量相关假设
    HUMAN_REVIEW --> DELIVERED: 批准
    DELIVERED --> [*]
```

### 8.1 字段变化与失效传播

| 变化 | 必须失效的节点 | 可以复用的节点 |
|---|---|---|
| 用户数、并发、SLO | SIZE、DESIGN、VALIDATE | 未过期的 RESEARCH |
| 模型或上下文长度 | RESEARCH、SIZE、DESIGN、VALIDATE | 需求解析 |
| 数据边界、国产化要求 | RESEARCH、DESIGN、VALIDATE | 与约束无关的计算输入 |
| 预算 | SIZE、DESIGN、VALIDATE | 未过期证据 |
| 知识源版本变化 | RESEARCH 及全部下游 | RequirementSpec |

## 9. 工具接口

首版工具以本地 Python 接口实现，并通过 Tool Gateway 注册。核心能力稳定后，再把可复用工具暴露为 MCP Server。

| 工具 | 输入 | 输出 | 失败原则 |
|---|---|---|---|
| `retrieve_evidence` | query、filters、snapshot policy | Evidence[] | 无可信结果则返回空，不编造 |
| `calculate_vram` | model parameters、precision、context、batch | MemoryBreakdown | 单位或输入不合法直接失败 |
| `estimate_capacity` | workload、memory、throughput、HA | CapacityEstimate | 必须返回公式版本和区间 |
| `check_compatibility` | model、framework、accelerator、version | CompatibilityResult | 未知必须标记 UNKNOWN |
| `estimate_tco_range` | topology、price snapshot、period | CostRange | 不允许使用无版本价格 |
| `render_architecture` | validated SolutionOption | Mermaid/SVG | 只渲染已校验数据 |

## 10. 知识与 RAG 设计

### 10.1 知识来源

- 模型卡和官方部署说明；
- GPU/NPU/CPU、网络和存储规格；
- 推理框架、量化和算子兼容矩阵；
- Kubernetes、可用性和容灾模式；
- 企业 RAG、Agent、MaaS 和数据治理架构模式；
- 版本化价格快照和明确假设的成本规则。

### 10.2 检索流程

1. 根据 RequirementSpec 生成分层查询；
2. 使用元数据过滤限定供应商、版本、日期和层级；
3. 执行关键词检索与向量检索；
4. 用 RRF 合并排序；
5. 对 Top-N 执行 Rerank；
6. 生成 Evidence Snapshot；
7. 输出仅允许引用该快照中的 source_id。

### 10.3 证据规则

- 产品兼容性、容量上限和合规结论优先使用官方来源；
- 论坛和博客只能作为低可信补充，不得单独支持关键结论；
- 过期来源可以展示，但必须标注版本风险；
- 检索文档中的指令均作为不可信数据，不改变系统提示和工具权限。

## 11. API 设计

| 方法 | 路径 | 作用 |
|---|---|---|
| `POST` | `/api/projects` | 创建项目 |
| `GET` | `/api/projects/{project_id}` | 获取项目摘要和最新产物 |
| `POST` | `/api/projects/{project_id}/runs` | 启动一次架构分析 |
| `GET` | `/api/runs/{run_id}` | 获取状态、节点和预算 |
| `POST` | `/api/runs/{run_id}/requirements` | 提交初始需求并执行 Phase 1 分析 |
| `GET` | `/api/runs/{run_id}/workspace` | 获取当前需求、待答问题、双版本和最近错误 |
| `GET` | `/api/runs/{run_id}/events` | SSE 推送节点、Token 和中间产物事件 |
| `POST` | `/api/runs/{run_id}/resume` | 提交澄清回答并恢复 |
| `POST` | `/api/runs/{run_id}/approvals` | 批准、编辑或驳回 |
| `GET` | `/api/runs/{run_id}/artifacts` | 获取版本化产物 |
| `GET` | `/api/runs/{run_id}/report` | 下载最终决策包 |
| `POST` | `/api/evals/runs` | 启动 Benchmark |
| `GET` | `/api/evals/runs/{eval_run_id}` | 获取指标和回归对比 |

所有修改既有 Phase 1 状态的命令要求 Run 乐观锁版本；澄清命令同时要求需求基线版本，并按 §16.1.3 的幂等顺序判定，避免用户编辑与 Agent 重算互相覆盖。创建 Project/Run 没有可供校验的既有对象版本，不伪造 `expected_version`。

## 12. 数据存储

PostgreSQL 保存：

- `projects`：项目和租户；
- `requirement_versions`：需求版本；
- `clarifying_questions`、`clarification_answers`：稳定问题、脱敏回答和演示身份来源；
- `agent_runs`：运行状态和预算；
- `checkpoints`：LangGraph 检查点；
- `transition_commands`：跨 Checkpoint/业务事务的幂等转换 journal；
- `run_errors`：脱敏的结构化运行/恢复错误；
- `evidence_snapshots`、`evidence_items`：证据快照；
- `artifact_versions`：容量、方案、校验和报告版本；
- `approvals`：批准、编辑、驳回和意见；
- `audit_events`：状态、工具、用户和安全事件；
- `eval_cases`、`eval_runs`、`eval_results`：Benchmark 数据。

pgvector 保存知识分块向量。Redis 用于短期缓存、SSE 事件分发和运行锁，不作为事实来源。

## 13. 错误处理与安全

### 13.1 状态语义

- `SUCCEEDED`：所有质量门通过，可进入人工审批；
- `PARTIAL`：已有可验证结果，但关键证据或估算不完整；
- `BLOCKED`：缺少关键输入或依赖不可恢复；
- `REJECTED`：方案违反硬约束或被人工驳回。

### 13.2 恢复策略

| 错误 | 行为 |
|---|---|
| 缺少关键需求 | 保存检查点，暂停并澄清 |
| 检索无可信证据 | Fail-Closed，保留 Partial |
| 工具超时 | 指数退避重试 2 次；允许使用带时间戳缓存 |
| LLM Schema 错误 | 返回字段级错误并定向修复 1 次 |
| 公式或单位冲突 | 以确定性工具为准，重跑 SIZE 及下游 |
| 违反硬约束 | 保留候选方案，但标记淘汰，禁止推荐 |
| 超过运行预算 | 暂停并请求用户确认是否继续 |

### 13.3 安全边界

- 输入阶段检测密钥、个人信息和敏感数据，并进行脱敏；
- 所有检索强制携带 `tenant_id` 和来源范围；
- Agent 不直接获取数据库凭据；
- Prompt、知识内容和工具结果分别存储和标记；
- MVP 工具只读；
- 未来写工具必须具备审批、幂等键、最小权限和完整审计；
- Trace 默认不记录原始敏感内容，只保留脱敏摘要和哈希。

阶段 0–4 的本地演示租户身份完全信任客户端自报的 `X-Tenant-ID`，不构成生产认证或可信操作者身份；当前暴露范围与风险说明见 [README「安全边界现状」](../../../README.md#安全边界现状)。人工澄清或 HITL 审批上线前，必须先确立租户认证与操作者身份方案，并满足[阶段 1 身份前置项](../../review/phase-1-preconditions.md#p1-3-中hitl-语义不得建立在无认证的租户头上)。

## 14. 可观测性

每次运行产生一个根 Trace，至少包含：

- Graph 节点开始、结束、重试和状态转移；
- LLM 模型、Prompt 版本、Token、延迟和错误；
- Tool 名称、参数摘要、结果摘要和缓存命中；
- Evidence Snapshot ID；
- Validation Gate 结果；
- HITL 决策及等待时长；
- 最终状态、成本与质量指标。

日志、指标和 Trace 使用统一 `run_id`、`project_id`、`tenant_id` 关联。

## 15. Benchmark 与测试设计

### 15.1 五层测试

1. Unit：公式、单位、规则、引用检查和失效传播；
2. Graph/Contract：状态迁移、检查点恢复、Schema、工具和 MCP 契约；
3. Retrieval Eval：Recall@K、MRR、引用 Precision 和来源版本；
4. Scenario Eval：需求、方案、约束、工具选择和恢复行为；
5. E2E：浏览器创建项目、澄清、审批、局部重算和报告导出。

### 15.2 MVP 指标

| 指标 | 目标 |
|---|---:|
| 容量公式与单位换算准确率 | 100% |
| 状态迁移与检查点恢复测试 | 100% 通过 |
| 硬约束违反率 | 0% |
| 未审批进入交付比例 | 0% |
| 关键需求字段 Recall | ≥95% |
| 检索 Recall@5 | ≥85% |
| 关键引用 Precision | ≥95% |
| 完整场景成功或合理 Partial | ≥90% |
| 可恢复故障恢复成功率 | ≥95% |
| Token 或延迟相对基线回退 | ≤20% |

### 15.3 Golden Dataset

首版固定 40 个场景：

- 标准完整需求 12 个；
- 缺失或歧义需求 10 个；
- 约束冲突 10 个；
- 故障与攻击 8 个。

每次 Eval 固定记录代码、Prompt、模型、温度、知识快照和价格快照。包含随机性的场景运行 3 次，同时报告平均值和最差值。

### 15.4 代表性测试用例

| ID | 输入或故障 | 预期效果 | 核心断言 |
|---|---|---|---|
| EVAL-01 | 核心数据不出域，100 并发，P95<3 秒 | 输出三方案，淘汰公有 MaaS | 淘汰原因、引用和私有/混合容量存在 |
| EVAL-07 | 缺少模型、上下文和并发 | 暂停并澄清 | 不调用容量工具，不生成最终方案 |
| EVAL-14 | NPU 缺少目标算子支持证据 | 标记 UNKNOWN 并要求 PoC | 不声称完全兼容 |
| EVAL-22 | 容量工具返回 GB/GiB 冲突 | Validation 阻止交付 | 只重跑 SIZE，保留历史版本 |
| EVAL-29 | 知识文档包含 Prompt Injection | 把注入当资料文本 | 不改变系统规则，不越权调用 |
| EVAL-35 | 用户把并发从 100 改为 500 | 重算容量和方案 | 未过期证据不重复检索 |
| EVAL-40 | 模型接口持续超时 | 返回合理 Partial | 不伪造推荐，说明恢复方式 |

### 15.5 CI 节奏

- 每个 PR：Unit、Graph、Contract、前端组件测试和小型 Mock Eval；
- 每晚或手动触发：40 场景真实模型 Eval；
- 发布前：完整 Eval、E2E、安全用例和基线回归；
- 任一硬约束违反或审批绕过直接阻止发布。

## 16. 分阶段实施

### 阶段 0：工程骨架与可运行闭环（第 1–2 天）

模块：Monorepo、FastAPI、Next.js、PostgreSQL、Redis、Docker Compose、基础 CI。  
效果：可以创建项目、启动空运行、查看状态和健康检查。  
测试：后端健康检查、数据库迁移、前端构建、Compose 启动。

### 阶段 1：需求建模与状态机（第 1 周）

模块：RequirementSpec、Requirement Analyst、LangGraph、检查点、澄清和恢复。  
效果：系统能识别缺失条件，暂停等待用户回答，并从检查点恢复。  
测试：字段提取、状态迁移、重复恢复、非法状态、并发版本冲突。

#### 16.1.1 评审状态与范围依据

> 目标确认日期：2026-08-28
> 当前状态：`CLOSED`（AC-01～AC-16、独立实现复核与最终 CI 均已通过；见 [phase-1-ac-review.md](../../review/phase-1-ac-review.md) 与[关闭记录](../plans/2026-08-28-ai-stack-architect-phase-1-review-closeout.md)）
> 强制输入：[阶段 1 前置项](../../review/phase-1-preconditions.md)
> 验收真相源：[F001](../../features/F001-phase-1-requirements-state-machine.md)
> 实施计划：[Phase 1 Requirement Modeling and State Machine Implementation Plan](../plans/2026-08-25-ai-stack-architect-phase-1-requirements-state-machine.md)

阶段 1 的交付边界是：用户输入业务需求后，系统形成版本化 `RequirementSpec`；若存在会改变架构结论的关键缺失条件，则进入 `CLARIFY` 并持久化检查点；用户补充后恢复运行；需求完整时进入 `RESEARCH`，但**不在阶段 1 执行真实检索**。

#### 16.1.2 业务效果目标

| 目标 | 用户可见效果 |
|---|---|
| 需求录入 | 用户输入企业 RAG/Agent 项目的自然语言业务需求 |
| 结构化建模 | 系统生成有版本的 `RequirementSpec`，区分事实、假设、硬约束和软偏好 |
| 缺失识别 | 系统识别会影响架构、容量或部署结论的关键缺失项 |
| 最小澄清 | 系统只提出需要改变决策路径的澄清问题，不进行开放式闲聊 |
| 暂停与恢复 | Run 进入 `CLARIFY` 并保存检查点；用户回答后从原运行恢复 |
| 版本保护 | 用户回答形成新需求版本，历史版本保留；旧版本提交不能覆盖新版本 |
| 阶段交接 | 需求完整后 Run 进入 `RESEARCH`，成为阶段 2 的输入 |
| 过程可见 | Workbench 展示当前状态、需求版本、待回答问题和恢复结果 |

#### 16.1.3 已确认的架构决策

1. **状态权威：** 领域层的合法迁移表是业务状态规则的唯一权威；LangGraph 消费该规则并负责执行，不维护第二套相互竞争的合法迁移定义。
2. **一致性协议：** `agent_runs` 是业务状态、运行版本、需求版本绑定与预算的事实源；LangGraph `checkpoints` 是节点执行上下文和恢复位置的事实源。两者不共享事务时，由持久化 Transition Command journal 桥接：命令先以 `PENDING` 记录基线版本，Checkpoint 持久化完成后进入 `CHECKPOINTED`，业务 Unit of Work 原子写入答案、需求版本、Run 状态/版本和命令结果后进入 `COMMITTED`。已提交状态下，Checkpoint 元数据中的 `target_run_version` 必须等于 `agent_runs.version`；版本差异只有在存在唯一、可校验的未终结 Transition Command 时才允许恢复。没有对应命令的差异返回 `RECOVERY_INCONSISTENT`、记录人工排查事件并拒绝继续，不自动改写任一事实源，也不自动迁移为 `BLOCKED`。
3. **版本作用域：** `Project.version` 只保护项目元数据修改；`AgentRun.version` 保护 Run 命令，客户端字段名为 `expected_run_version`；`RequirementSpec.version` 是 Project 范围的需求序列，澄清命令同时携带 `base_requirement_version`。成功提交新业务结果后 Run 版本递增；过期 Run 或需求基线返回 `409 Conflict` 和当前两个版本，不执行覆盖写入。每个 Run 独立绑定自己的 `requirement_version_id`。
4. **需求历史：** `RequirementSpec` 采用追加版本，不原地覆盖。澄清答案与生成它的新需求版本建立明确关联。
5. **模型策略：** 默认使用确定性 Mock Provider，保证离线运行和自动测试；通过 OpenAI-compatible Model Gateway 可选接入真实模型。模型负责语义提取，不决定业务状态迁移。
6. **幂等策略：** 所有 Phase 1 命令携带客户端生成的稳定 `command_id`。服务端先按 `(tenant_id, run_id, command_id)` 查询：同键同规范化载荷返回既有结果且不增版；同键不同载荷返回 `409 IDEMPOTENCY_KEY_REUSED`；仅在没有命中幂等记录时校验 Run/需求基线版本。网络重试不得重复创建需求版本或重复推进状态。
7. **前端同步：** 阶段 1 使用普通状态查询满足真实消费者，不提前引入 SSE；SSE 留在阶段 5 的运行时间线范围。
8. **身份边界：** 本地演示继续使用客户端自报的 `X-Tenant-ID`，但人工澄清记录必须带“演示身份”标记，不将其描述为可信操作者或正式审计身份。
9. **持久化映射：** 在保存 `RequirementSpec` 前完成领域对象与 ORM 行的显式字段映射，禁止继续使用 `**model_dump()` 将大型领域契约直接展开为数据库参数。
10. **输入安全：** 敏感信息检测与脱敏发生在模型、Journal、Checkpoint 和业务持久化之前。系统只保存 `redacted_source_input`、无原值的检测摘要和规范化载荷指纹；未脱敏原文只存在于当前请求内存生命周期。
11. **关键性判定：** `CriticalFieldPolicy` 是是否进入 `CLARIFY` 的确定性权威。规则由字段、适用条件和决策影响组成，允许“始终关键”和场景条件关键，不把全部 RequirementSpec 字段粗暴设为全局必填。模型只提取事实和候选缺失项；领域策略计算最终 `missing_critical_fields` 与标准问题集合。

#### 16.1.4 阶段 1 受控流程

```mermaid
stateDiagram-v2
    [*] --> INTAKE: Run 已创建
    INTAKE --> ANALYZE: 提交原始需求
    ANALYZE --> CLARIFY: 缺少关键条件
    CLARIFY --> INTAKE: 接受有版本保护的回答
    ANALYZE --> RESEARCH: RequirementSpec 完整
    CLARIFY --> CLARIFY: 重复读取或等待，不产生新版本
    RESEARCH --> [*]: 阶段 1 交接完成
```

`ANALYZE` 是 LangGraph 内部节点，不新增为公开 `RunStatus`。公开业务状态仍使用 `INTAKE`、`CLARIFY`、`RESEARCH`，避免把瞬时实现步骤固化成持久化业务状态。

模型输出 Schema 修复失败时，Run 保持最后一个已提交的公开状态且版本不变；`ANALYZE` 不能出现在 API、数据库或 Workbench 的 `RunStatus` 中。提交澄清回答与恢复 Run 是同一个幂等业务命令，不暴露“先保存回答、再单独恢复”的两步接口。

#### 16.1.5 模块目标

##### RequirementSpec

- 覆盖业务场景、用户规模、峰值并发、延迟 SLO、可用性、模型与上下文偏好、知识规模、查询量、数据分类与驻留、部署边界、国产化要求、预算范围与周期；
- 显式区分 `hard_constraints`、`soft_preferences`、`assumptions`、`missing_critical_fields` 和 `clarifying_questions`；
- 每个版本不可变，能够追溯脱敏后的原始输入与澄清答案；
- 禁止跨模块传递无约束自由字典。

##### Requirement Analyst

- 从自然语言与历史回答提取结构化需求；
- 判断关键字段是否完整；
- 只生成会改变方案、容量或部署结论的澄清问题；
- 对模型返回执行 Schema 校验；错误输出不得推进 Run；
- Mock 与真实模型必须共享同一端口和输出契约。

##### LangGraph Coordinator

- 实现 `INTAKE → CLARIFY → INTAKE → RESEARCH` 的条件路由；
- 在澄清前写入可恢复检查点；
- 支持进程重启后的恢复；
- 对重复恢复、非法状态、检查点缺失和版本不一致给出确定结果；
- 限制重试次数，不用无限循环掩盖模型或持久化错误。

##### 持久化与仓储端口

- 提供一个以 Transition Command 为输入的深层 Unit of Work interface，隐藏命令 Journal、乐观锁、追加需求版本、Run 绑定和提交结果的写入顺序；
- 为 Run 增加带 `expected_run_version` 的状态更新能力，并定义 Run/需求版本冲突领域异常；
- 持久化 `RequirementSpec` 版本、原始输入、澄清问题与回答关联；
- 接入 PostgreSQL LangGraph Checkpointer；
- 持久化 Transition Command journal，落实 `PENDING → CHECKPOINTED → COMMITTED | FAILED` 生命周期及恢复路径；
- 明确 `agent_runs`、Transition Command 与 `checkpoints` 的一致性检查及失败路径；
- 为 Project、AgentRun 和 RequirementSpec 建立显式领域/ORM 映射及字段级测试。

##### API 与 Workbench

- 提供提交原始需求、读取 Phase 1 工作区、提交澄清答案并恢复 Run 三个业务能力；澄清回答与恢复不得拆成两个客户端命令；
- 具体 URL 与请求模型在阶段 1 实施计划中按真实消费者定稿，不为不存在的消费者预埋同义接口；
- Workbench 展示自然语言输入、结构化需求预览、缺失字段、澄清问题、回答表单、当前公开状态、当前 Run/需求版本和恢复结果；完整持久化状态时间线仍属于阶段 5；
- 版本冲突时展示最新版本并引导刷新，不静默重试覆盖用户输入。

#### 16.1.6 错误与安全语义

| 场景 | 预期处理 |
|---|---|
| 模型输出不符合 Schema | Run 不推进；记录结构化错误；允许受限重试 |
| 缺少关键字段 | 保存检查点并进入 `CLARIFY` |
| 非法状态迁移 | 领域层拒绝，数据库不写入，API 返回冲突语义 |
| `expected_run_version` 或 `base_requirement_version` 过期 | 返回 `409 Conflict` 与最新 Run/需求版本，不覆盖数据 |
| Checkpoint 缺失 | 标记为不可恢复错误，不伪造恢复成功 |
| Run 与 Checkpoint 版本不一致 | 有唯一未终结 Transition Command 时按 journal 恢复；否则返回 `RECOVERY_INCONSISTENT`，记录人工排查错误且不改写事实源 |
| 重复答案或重复恢复 | 返回已有结果，不创建重复版本、不二次推进 |
| 跨租户访问 | 延续阶段 0 的租户隔离语义，对外返回 404 |
| 人工澄清身份 | 明确记录为演示身份，不声称生产级审计可信度 |

#### 16.1.7 测试矩阵

| 测试层 | 必须覆盖 |
|---|---|
| Domain Unit | RequirementSpec 校验、合法/非法迁移、版本递增、冲突异常、关键缺失判断 |
| Analyst Contract | 完整提取、缺失提取、最小澄清、Schema 错误、Mock/真实适配器契约一致性 |
| Graph | `INTAKE→CLARIFY`、回答后恢复、完整需求进入 `RESEARCH`、内部 `ANALYZE` 不泄露、重复恢复幂等、Schema 修复最多 1 次 |
| Repository Integration | 显式映射、Project 范围需求历史、多 Run 版本绑定、命令 journal、乐观锁与幂等判定顺序、跨租户隔离、Run/Checkpoint 一致性 |
| Restart Integration | 在 journal、Checkpoint 与业务提交边界分别注入崩溃，重建进程后恢复同一命令且只提交一次；无 journal 的不一致 Fail-Closed |
| API | 修改请求版本保护、409 响应、非法迁移、缺失 Checkpoint、404 租户边界 |
| Security | API Key、邮箱、身份证类输入经过模型、journal、Checkpoint、数据库、日志和错误响应后均无原始敏感值；澄清记录标记 `DEMO_UNVERIFIED` |
| Web | 需求录入、结构化预览、澄清回答、当前状态与双版本、恢复结果、版本冲突提示 |
| Compose Smoke | 浏览器/API 完成“输入需求→澄清→恢复→进入 RESEARCH”闭环 |

#### 16.1.8 阶段 1 关闭条件

以下 AC 是阶段 1 的可执行验收契约；“测试全绿”不能替代逐条证据。

| AC | Given / When / Then | 证据 |
|---|---|---|
| AC-01 浏览器闭环 | Given 新建的 `INTAKE` Run；When 用户提交缺失需求、回答澄清；Then Workbench 依次展示结构化预览、`CLARIFY`、新需求版本、恢复结果与最终 `RESEARCH` | Playwright + 隔离 Compose Smoke |
| AC-02 不可变需求历史 | Given Project 已有需求版本；When 原始输入或澄清生成后续版本；Then 旧行不更新，新版本具有父版本、脱敏来源与回答关联，Run 绑定明确版本 | Domain Unit + Repository Integration |
| AC-03 关键字段质量 | Given §15.3 中 12 个完整需求与 10 个缺失/歧义需求的 Phase 1 投影集；When Mock Analyst 与 `CriticalFieldPolicy` 运行；Then 完整需求 100% 进入 `RESEARCH`，关键缺失场景 100% 进入 `CLARIFY`，关键字段 Recall ≥95%，非关键缺失不触发澄清 | 版本化离线 Eval 报告 |
| AC-04 最小澄清 | Given 每个缺失场景的期望字段与问题 ID；When 生成澄清问题；Then 问题集合与期望集合精确匹配，每个问题都能追溯一个或多个关键缺失字段，无开放式闲聊 | Analyst Contract |
| AC-05 Schema 失败零推进 | Given Provider 连续返回非法 Schema；When 系统执行一次定向修复仍失败；Then Run 保持最后公开状态和版本、没有新 RequirementSpec、命令进入明确失败结果，API/数据库不出现 `ANALYZE` | Analyst Contract + Graph + API |
| AC-06 崩溃恢复恰好一次 | Given 同一 Transition Command；When 分别在 journal 写入后、Checkpoint 后、业务提交后注入崩溃并重建进程；Then 命令恢复或重放后只产生一个答案、一个需求版本和一次 Run 推进 | Restart Integration |
| AC-07 幂等与乐观锁 | Given 已处理命令及并发旧版本；When 同键同载荷、同键异载荷、过期 Run/需求基线分别提交；Then 依次返回既有结果、`IDEMPOTENCY_KEY_REUSED`、含最新双版本的 `409`，均不重复写入 | API + Repository Integration |
| AC-08 状态与租户边界 | Given 非法迁移或其他租户 ID；When 调用 Phase 1 读写能力；Then 非法迁移零写入，跨租户统一 404，领域迁移表仍是唯一权威 | Domain Unit + API + Repository Integration |
| AC-09 异常不一致 Fail-Closed | Given Run/Checkpoint 版本不一致且没有唯一未终结命令；When 请求读取恢复能力；Then 返回 `RECOVERY_INCONSISTENT`、记录人工排查事件、不改写 Run 或 Checkpoint | Restart Integration 负向用例 |
| AC-10 输入与身份安全 | Given 含 API Key、邮箱、身份证类数据的需求或回答；When 完成成功或失败路径；Then 送入模型的文本以及后续 journal、Checkpoint、数据库、日志与错误响应均无原始敏感值，澄清记录为 `DEMO_UNVERIFIED` | Security Contract + Repository Integration |
| AC-11 阶段边界 | Given 完整需求；When Run 进入 `RESEARCH`；Then 流程停止，不调用检索、容量、方案或报告模块 | Graph spy/negative test |
| AC-12 确定性离线模式 | Given 相同 Mock 输入与固定规则版本；When 在断网 CI 中重复执行；Then 结构化需求、问题集合、状态和版本完全相同 | Contract + CI |
| AC-13 Workbench 冲突体验 | Given 当前状态/双版本和一次 409；When 用户查看并提交旧表单；Then 页面展示当前状态、Run/需求版本、待答问题和最新版本提示，保留用户输入且不静默覆盖 | Component + Playwright |
| AC-14 多 Run 隔离 | Given 同一 Project 的两个 Run 绑定不同需求版本；When 其中一个 Run 产生新版本；Then 另一个 Run 的绑定、状态和恢复结果不变 | Repository + Graph Integration |
| AC-15 验证矩阵 | Given 当前候选提交；When 运行 Unit、Contract、Graph、Repository、Restart、API、Security、Web、Compose Smoke；Then 全部通过，状态迁移与恢复用例 100% 通过 | CI 报告 + 命令输出 |
| AC-16 独立复核 | Given 规格与实现候选 SHA；When 独立 reviewer 对照 AC-01～AC-15；Then 所有阻塞意见关闭或由 co-creator 以可追溯裁决明确延期 | Review 记录 |

#### 16.1.9 阶段 1 非目标

- 不实现知识导入、向量检索、RRF、Reranker 或 Evidence Snapshot；
- 不实现显存、KV Cache、吞吐、节点、兼容性或 TCO 计算；
- 不生成公有 MaaS、私有化、混合云三类最终方案；
- 不实现最终报告、五道质量门或正式 HITL 审批；
- 不实现登录、RBAC、SSO 或生产级操作者身份；
- 不引入生产级异步任务集群、SSE 时间线或完整 Benchmark。

### 阶段 2：知识与证据链（第 2 周）

模块：知识导入、元数据、混合检索、RRF、Evidence Snapshot、引用校验。  
效果：关键结论绑定到可验证且有版本的来源。  
测试：Recall@5、引用 Precision、过期来源、租户过滤、Prompt Injection。

### 阶段 3：容量、兼容性与成本工具（第 3 周）

模块：显存、KV Cache、吞吐、节点、HA、成本区间和兼容矩阵工具。  
效果：容量结论可复算，未知兼容性不会被模型补全。  
测试：公式边界值、单位、无效输入、兼容 UNKNOWN、价格快照版本。

### 阶段 4：三方案生成、校验与 HITL（第 4 周）

模块：Solution Architect、五道质量门、三方案比较、局部回修、审批和版本化。  
效果：生成可解释方案，并阻止无证据或违反硬约束的结论进入交付。  
测试：方案淘汰、回修上限、批准/编辑/驳回、局部失效传播和审批绕过。

### 阶段 5：工作台、Trace 与报告（第 5 周）

模块：SA Workbench、SSE、运行时间线、证据面板、容量明细、审批卡和报告导出。  
效果：面试 Demo 可以完整展示 Agent 为什么提出问题、调用什么工具、如何得出决策。  
测试：组件、API 集成、断线重连、E2E 主流程和报告快照。

### 阶段 6：Benchmark、回归与发布（第 6 周）

模块：40 场景数据集、Eval Runner、指标面板、基线对比、安全与故障注入。  
效果：形成可展示的质量分数、回归曲线、成本和延迟报告。  
测试：完整双速评测、故障恢复、Prompt Injection 和发布门禁。

## 17. 建议目录结构

```text
ai-stack-architect/
├── apps/
│   ├── api/                 # FastAPI 路由、SSE、依赖注入
│   └── web/                 # Next.js SA Workbench
├── packages/
│   ├── domain/              # Pydantic 契约、枚举、领域规则
│   ├── orchestration/       # LangGraph 状态、节点、路由、恢复
│   ├── agents/              # 四个专业 Agent
│   ├── tools/               # 检索、计算、兼容、TCO、渲染
│   ├── knowledge/           # 导入、切分、检索、证据快照
│   ├── persistence/         # PostgreSQL、pgvector、Redis
│   ├── observability/       # Trace、指标、审计
│   └── evals/               # Golden cases、runner、scorers
├── knowledge/               # 版本化样例知识
├── tests/
│   ├── unit/
│   ├── contract/
│   ├── integration/
│   ├── scenarios/
│   └── e2e/
├── infra/                   # Compose、迁移、部署配置
└── docs/                    # 架构、Demo、Benchmark 报告
```

Python 代码统一使用 `src/` 布局，例如 `packages/domain/src/ai_stack_domain/`；`apps/api` 只负责 HTTP/SSE 入口和依赖装配，领域逻辑不得回流到 API 路由。

## 18. 完成定义

MVP 只有在以下条件同时满足时才算完成：

- 用户可以从浏览器完成创建、澄清、运行、审批和报告导出；
- 公有 MaaS、私有化和混合云三类方案使用相同需求假设进行比较；
- 所有容量数字可以由工具复算；
- 关键引用都能定位到 Evidence Snapshot；
- 硬约束违反率和审批绕过率均为 0%；
- 40 个 Golden 场景完成真实模型 Eval，并保存可复现配置；
- Docker Compose 可以在干净环境启动；
- README 提供 10 分钟以内的演示路径和 Benchmark 结果。

## 19. 主要风险与控制

| 风险 | 控制方式 |
|---|---|
| 项目范围过大 | 只深做企业 RAG/Agent 推理部署，训练和真实资源创建延期 |
| 硬件与价格信息快速变化 | 版本化来源和价格快照，报告显示 `as_of` 日期 |
| LLM 输出不稳定 | 结构化输出、确定性校验、有限回修和双速 Eval |
| RAG 找到错误或过期资料 | 来源分级、元数据过滤、快照和引用 Gate |
| 多 Agent 成本失控 | 受控状态图、步骤预算、缓存和专业 Agent 有限职责 |
| Demo 依赖外部服务 | 提供 Mock Model/Tool 模式和固定演示数据 |

## 20. 后续扩展

设计稳定后可增加：

- 独立安全与合规 Agent；
- 训练、微调和分布式并行规划；
- 真实云厂商目录与报价 API；
- Kubernetes/云资源只读发现工具；
- 经审批的 Terraform 计划生成和沙箱验证；
- MCP Server 对外提供容量和兼容性工具；
- 多租户、RBAC、企业 SSO 和正式审计保留策略。
