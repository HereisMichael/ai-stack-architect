from datetime import UTC, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from ai_stack_domain import (
    ClarificationAnswer,
    ClarifyingQuestion,
    CriticalFieldPolicy,
    IdentityTrust,
    RequirementDetails,
    RequirementSourceKind,
    RequirementSpec,
)


FIXED_NOW = datetime(2026, 8, 28, 3, 30, tzinfo=UTC)
PROJECT_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
REQUIREMENT_ID = UUID("33333333-3333-4333-8333-333333333333")
PARENT_ID = UUID("44444444-4444-4444-8444-444444444444")
ANSWER_ID = UUID("55555555-5555-4555-8555-555555555555")
QUESTION_ID = UUID("66666666-6666-4666-8666-666666666666")
COMMAND_ID = UUID("77777777-7777-4777-8777-777777777777")


def complete_details(**updates: object) -> RequirementDetails:
    values: dict[str, object] = {
        "business_scenario": "Enterprise RAG assistant",
        "user_count": 1200,
        "peak_concurrency": 80,
        "latency_slo_ms": 1800,
        "availability_target": 99.9,
        "model_preferences": ("open-weight",),
        "min_context_tokens": 32768,
        "knowledge_volume": "2 TB",
        "daily_query_volume": 50000,
        "data_classification": "INTERNAL",
        "data_residency": "CN",
        "deployment_constraints": ("private-network",),
        "domestic_stack_required": False,
        "budget_range": "CNY 1M-2M",
        "budget_period": "annual",
        "hard_constraints": ("no public ingress",),
        "soft_preferences": ("reuse Kubernetes",),
        "assumptions": (),
    }
    values.update(updates)
    return RequirementDetails(**values)


def test_requirement_spec_is_immutable_and_traces_parent_and_answer() -> None:
    spec = RequirementSpec(
        **complete_details().model_dump(),
        requirement_version_id=REQUIREMENT_ID,
        project_id=PROJECT_ID,
        tenant_id="tenant-a",
        version=2,
        parent_version_id=PARENT_ID,
        source_answer_id=ANSWER_ID,
        source_kind=RequirementSourceKind.CLARIFICATION,
        policy_version="phase1-v1",
        missing_critical_fields=(),
        clarifying_questions=(),
        redacted_source_input="Use [REDACTED_EMAIL] for notifications",
        created_at=FIXED_NOW,
    )

    assert spec.parent_version_id == PARENT_ID
    assert spec.source_answer_id == ANSWER_ID
    assert isinstance(spec.hard_constraints, tuple)
    with pytest.raises(ValidationError):
        spec.version = 3


def test_requirement_rejects_a_question_owned_by_another_version() -> None:
    question = ClarifyingQuestion(
        question_id=QUESTION_ID,
        requirement_version_id=PARENT_ID,
        missing_field_keys=("latency_slo_ms",),
        text="What is the latency SLO?",
        decision_impact="Determines serving topology.",
    )

    with pytest.raises(ValidationError, match="question requirement version"):
        RequirementSpec(
            **complete_details().model_dump(),
            requirement_version_id=REQUIREMENT_ID,
            project_id=PROJECT_ID,
            tenant_id="tenant-a",
            version=1,
            source_kind=RequirementSourceKind.ORIGINAL_INPUT,
            policy_version="phase1-v1",
            missing_critical_fields=("latency_slo_ms",),
            clarifying_questions=(question,),
            redacted_source_input="Build enterprise RAG.",
            created_at=FIXED_NOW,
        )


def test_clarification_answer_uses_stable_ids_and_demo_identity() -> None:
    answer = ClarificationAnswer(
        answer_id=ANSWER_ID,
        question_id=QUESTION_ID,
        run_id=RUN_ID,
        command_id=COMMAND_ID,
        tenant_id="tenant-a",
        base_requirement_version=1,
        result_requirement_version_id=REQUIREMENT_ID,
        redacted_answer="Data must stay in CN",
        created_at=FIXED_NOW,
    )

    assert answer.answer_id == ANSWER_ID
    assert answer.question_id == QUESTION_ID
    assert answer.identity_trust is IdentityTrust.DEMO_UNVERIFIED

    with pytest.raises(ValidationError):
        ClarificationAnswer(
            **answer.model_dump(exclude={"identity_trust"}),
            identity_trust="TRUSTED",
        )


def test_assumptions_cannot_fill_an_always_critical_fact() -> None:
    policy = CriticalFieldPolicy(policy_version="phase1-v1")
    details = complete_details(
        peak_concurrency=None,
        assumptions=("Assume peak_concurrency=80",),
    )

    evaluation = policy.evaluate(details, requirement_version_id=REQUIREMENT_ID)

    assert evaluation.missing_critical_fields == ("peak_concurrency",)
    assert evaluation.clarifying_questions[0].missing_field_keys == (
        "peak_concurrency",
    )


def test_sensitive_data_conditionally_requires_residency() -> None:
    policy = CriticalFieldPolicy(policy_version="phase1-v1")
    details = complete_details(
        data_classification="CONFIDENTIAL",
        data_residency=None,
    )

    evaluation = policy.evaluate(details, requirement_version_id=REQUIREMENT_ID)

    assert evaluation.missing_critical_fields == ("data_residency",)
    assert evaluation.clarifying_questions[0].decision_impact


def test_noncritical_missing_fields_do_not_trigger_clarification() -> None:
    policy = CriticalFieldPolicy(policy_version="phase1-v1")
    details = complete_details(
        availability_target=None,
        min_context_tokens=None,
        model_preferences=(),
        soft_preferences=(),
    )

    evaluation = policy.evaluate(details, requirement_version_id=REQUIREMENT_ID)

    assert evaluation.missing_critical_fields == ()
    assert evaluation.clarifying_questions == ()


def test_standard_question_ids_are_stable_across_requirement_versions() -> None:
    policy = CriticalFieldPolicy(policy_version="phase1-v1")
    details = complete_details(peak_concurrency=None)
    another_requirement_id = UUID("88888888-8888-4888-8888-888888888888")

    first = policy.evaluate(details, requirement_version_id=REQUIREMENT_ID)
    second = policy.evaluate(details, requirement_version_id=another_requirement_id)

    assert first.clarifying_questions[0].question_id == (
        second.clarifying_questions[0].question_id
    )
    assert first.clarifying_questions[0].requirement_version_id == REQUIREMENT_ID
    assert second.clarifying_questions[0].requirement_version_id == (
        another_requirement_id
    )
