# AI Stack Architect

AI Stack Architect 将企业 AI 需求转化为可验证、可比较、可审批的架构决策。本词汇表固定项目领域语言，避免需求、运行状态和执行恢复概念互相混用。

## Language

**Project（项目）**：
一个租户范围内的架构决策案例，聚合需求、运行和后续决策产物。
_Avoid_：任务、会话、聊天

**Agent Run（Agent 运行）**：
让一个 Project 沿受控决策流程推进的一次有版本执行实例；创建时需求绑定为空，之后只有该 Run 的成功转换命令可以显式更新其 RequirementSpec 绑定，Project 的其他新版本不会让它自动漂移。
_Avoid_：对话、请求、作业

**Run Status（运行状态）**：
Agent Run 在公开业务流程中的持久化位置，例如 `INTAKE`、`CLARIFY` 或 `RESEARCH`。
_Avoid_：节点、步骤、页面状态

**RequirementSpec（需求规格）**：
描述业务目标、SLO、数据边界、预算、部署约束、假设和未知项的 Project 范围不可变结构化版本。
_Avoid_：Prompt、需求文本、表单数据

**Critical Missing Field（关键缺失字段）**：
缺失后会改变架构、容量或部署结论，因而必须在继续决策前澄清的需求信息。
_Avoid_：可选信息、普通空字段

**Clarifying Question（澄清问题）**：
为补齐一个或多个 Critical Missing Field 而提出的最小必要问题。
_Avoid_：闲聊问题、访谈问题

**Clarification Answer（澄清回答）**：
用户对 Clarifying Question 的有版本补充，能够形成新的 RequirementSpec 版本。
_Avoid_：消息、评论、审批

**Checkpoint（检查点）**：
Agent Run 暂停时保留的执行上下文与恢复位置，不等同于公开业务状态。
_Avoid_：Run Status、需求版本、数据库快照

**Transition Command（转换命令）**：
要求一个 Agent Run 基于明确 Run 版本和需求版本执行一次业务推进的幂等意图；同一命令重放只能得到同一结果。
_Avoid_：Checkpoint、状态、HTTP 请求

**Stage Handoff（阶段交接）**：
当前阶段已满足其关闭条件，并将结构化产物交给下一阶段处理的边界。
_Avoid_：功能完成、最终交付
