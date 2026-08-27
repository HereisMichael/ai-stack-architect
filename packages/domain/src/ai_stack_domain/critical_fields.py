from dataclasses import dataclass
from uuid import UUID, uuid5

from .requirement import (
    ClarifyingQuestion,
    CriticalFieldEvaluation,
    RequirementDetails,
)


QUESTION_NAMESPACE = UUID("5c35fc82-0db7-49c7-ae2b-efbd8b5bf116")


@dataclass(frozen=True, slots=True)
class CriticalFieldRule:
    key: str
    field_keys: tuple[str, ...]
    question_text: str
    decision_impact: str


class CriticalFieldPolicy:
    _ALWAYS_RULES = (
        CriticalFieldRule(
            "business-scenario",
            ("business_scenario",),
            "这个系统要解决的核心业务场景是什么？",
            "业务场景决定 Agent、RAG 与集成边界。",
        ),
        CriticalFieldRule(
            "peak-concurrency",
            ("peak_concurrency",),
            "预计峰值并发请求数是多少？",
            "峰值并发直接改变容量、限流与部署拓扑。",
        ),
        CriticalFieldRule(
            "latency-slo",
            ("latency_slo_ms",),
            "端到端延迟 SLO 是多少毫秒？",
            "延迟目标约束模型、检索链路与容量余量。",
        ),
        CriticalFieldRule(
            "data-classification",
            ("data_classification",),
            "数据的最高敏感级别是什么？",
            "数据分类决定网络、存储与模型接入边界。",
        ),
        CriticalFieldRule(
            "deployment-constraints",
            ("deployment_constraints",),
            "部署环境有哪些不可突破的边界？",
            "部署边界决定公有、私有或混合方案是否可行。",
        ),
    )
    _RAG_RULE = CriticalFieldRule(
        "knowledge-volume",
        ("knowledge_volume",),
        "需要纳管的知识数据规模是多少？",
        "知识规模改变索引、存储、更新和检索架构。",
    )
    _RESIDENCY_RULE = CriticalFieldRule(
        "data-residency",
        ("data_residency",),
        "敏感数据必须驻留在哪个地域或环境？",
        "驻留要求会排除不合规的模型与部署选项。",
    )
    _BUDGET_PERIOD_RULE = CriticalFieldRule(
        "budget-period",
        ("budget_period",),
        "这个预算范围对应月度、年度还是项目周期？",
        "预算周期决定方案成本是否可比较。",
    )
    _SENSITIVE_CLASSIFICATIONS = {
        "CONFIDENTIAL",
        "RESTRICTED",
        "SENSITIVE",
        "机密",
        "敏感",
    }

    def __init__(self, *, policy_version: str) -> None:
        if not policy_version.strip():
            raise ValueError("policy_version must not be blank")
        self.policy_version = policy_version.strip()

    def evaluate(
        self,
        details: RequirementDetails,
        *,
        requirement_version_id: UUID,
    ) -> CriticalFieldEvaluation:
        rules = list(self._ALWAYS_RULES)
        if self._is_rag(details.business_scenario):
            rules.append(self._RAG_RULE)
        if self._is_sensitive(details.data_classification):
            rules.append(self._RESIDENCY_RULE)
        if details.budget_range is not None:
            rules.append(self._BUDGET_PERIOD_RULE)

        missing_rules = [rule for rule in rules if self._is_missing(details, rule)]
        missing_fields = tuple(
            field_key for rule in missing_rules for field_key in rule.field_keys
        )
        questions = tuple(
            ClarifyingQuestion(
                question_id=uuid5(
                    QUESTION_NAMESPACE,
                    f"{self.policy_version}:{rule.key}",
                ),
                requirement_version_id=requirement_version_id,
                missing_field_keys=rule.field_keys,
                text=rule.question_text,
                decision_impact=rule.decision_impact,
            )
            for rule in missing_rules
        )
        return CriticalFieldEvaluation(
            policy_version=self.policy_version,
            missing_critical_fields=missing_fields,
            clarifying_questions=questions,
        )

    @staticmethod
    def _is_missing(details: RequirementDetails, rule: CriticalFieldRule) -> bool:
        return any(not getattr(details, field_key) for field_key in rule.field_keys)

    @staticmethod
    def _is_rag(business_scenario: str | None) -> bool:
        if business_scenario is None:
            return False
        normalized = business_scenario.casefold()
        return any(term in normalized for term in ("rag", "retrieval", "知识"))

    def _is_sensitive(self, classification: str | None) -> bool:
        return (
            classification is not None
            and classification.strip().upper() in self._SENSITIVE_CLASSIFICATIONS
        )
