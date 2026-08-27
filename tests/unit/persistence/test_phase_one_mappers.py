from datetime import UTC, datetime
from inspect import getsource
from uuid import UUID

from ai_stack_domain import (
    ClarificationAnswer,
    ClarifyingQuestion,
    CommandKind,
    CommandStatus,
    IdentityTrust,
    RequirementSourceKind,
    RequirementSpec,
    RunError,
    TransitionCommand,
)
from ai_stack_persistence import mappers


NOW = datetime(2026, 8, 28, 8, 0, tzinfo=UTC)
PROJECT_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
REQUIREMENT_ID = UUID("33333333-3333-4333-8333-333333333333")
QUESTION_ID = UUID("44444444-4444-4444-8444-444444444444")
COMMAND_ID = UUID("55555555-5555-4555-8555-555555555555")
ANSWER_ID = UUID("66666666-6666-4666-8666-666666666666")


def make_question() -> ClarifyingQuestion:
    return ClarifyingQuestion(
        question_id=QUESTION_ID,
        requirement_version_id=REQUIREMENT_ID,
        missing_field_keys=("latency_slo_ms",),
        text="What is the latency SLO?",
        decision_impact="Determines serving topology.",
    )


def make_requirement() -> RequirementSpec:
    return RequirementSpec(
        requirement_version_id=REQUIREMENT_ID,
        project_id=PROJECT_ID,
        tenant_id="tenant-a",
        version=2,
        parent_version_id=None,
        source_kind=RequirementSourceKind.ORIGINAL_INPUT,
        policy_version="phase1-v1",
        business_scenario="Enterprise RAG",
        user_count=200,
        peak_concurrency=40,
        latency_slo_ms=None,
        availability_target=99.9,
        model_preferences=("openai-compatible",),
        min_context_tokens=32_000,
        knowledge_volume="2 TB",
        daily_query_volume=50_000,
        data_classification="confidential",
        data_residency="CN",
        deployment_constraints=("private cloud",),
        domestic_stack_required=True,
        budget_range="100k-200k",
        budget_period="annual",
        hard_constraints=("no public data egress",),
        soft_preferences=("low ops burden",),
        assumptions=("vector index available",),
        missing_critical_fields=("latency_slo_ms",),
        clarifying_questions=(make_question(),),
        redacted_source_input="Build an enterprise RAG system.",
        created_at=NOW,
    )


def test_requirement_and_question_mapping_is_explicit_and_bidirectional() -> None:
    requirement = make_requirement()
    row = mappers.requirement_to_row(requirement)
    question_row = mappers.question_to_row(
        requirement.clarifying_questions[0],
        tenant_id=requirement.tenant_id,
        project_id=requirement.project_id,
        position=0,
    )

    assert row.requirement_version_id == requirement.requirement_version_id
    assert row.business_scenario == requirement.business_scenario
    assert row.model_preferences == list(requirement.model_preferences)
    assert row.deployment_constraints == list(requirement.deployment_constraints)
    assert row.hard_constraints == list(requirement.hard_constraints)
    assert row.soft_preferences == list(requirement.soft_preferences)
    assert row.assumptions == list(requirement.assumptions)
    assert row.missing_critical_fields == list(requirement.missing_critical_fields)
    assert question_row.tenant_id == requirement.tenant_id
    assert question_row.project_id == requirement.project_id
    assert question_row.position == 0
    assert mappers.question_from_row(question_row) == make_question()
    assert mappers.requirement_from_row(row, [question_row]) == requirement


def test_answer_command_and_error_mapping_is_explicit_and_bidirectional() -> None:
    answer = ClarificationAnswer(
        answer_id=ANSWER_ID,
        question_id=QUESTION_ID,
        run_id=RUN_ID,
        command_id=COMMAND_ID,
        tenant_id="tenant-a",
        base_requirement_version=2,
        result_requirement_version_id=REQUIREMENT_ID,
        redacted_answer="p95 under 800 ms",
        identity_trust=IdentityTrust.DEMO_UNVERIFIED,
        created_at=NOW,
    )
    command = TransitionCommand(
        tenant_id="tenant-a",
        project_id=PROJECT_ID,
        run_id=RUN_ID,
        command_id=COMMAND_ID,
        command_kind=CommandKind.SUBMIT_CLARIFICATION,
        status=CommandStatus.CHECKPOINTED,
        payload_fingerprint="a" * 64,
        expected_run_version=3,
        base_requirement_version=2,
        base_requirement_version_id=REQUIREMENT_ID,
        target_run_version=4,
        target_requirement_version_id=REQUIREMENT_ID,
        checkpoint_id="checkpoint-1",
        result_payload={"status": "CLARIFY"},
        created_at=NOW,
        updated_at=NOW,
    )
    error = RunError(
        error_id=ANSWER_ID,
        run_id=RUN_ID,
        command_id=COMMAND_ID,
        project_id=PROJECT_ID,
        tenant_id="tenant-a",
        code="ANALYST_SCHEMA_INVALID",
        details={"attempts": 2},
        created_at=NOW,
    )

    answer_row = mappers.answer_to_row(
        answer,
        project_id=PROJECT_ID,
        question_requirement_version_id=REQUIREMENT_ID,
    )
    assert answer_row.identity_trust == "DEMO_UNVERIFIED"
    assert mappers.answer_from_row(answer_row) == answer
    assert mappers.command_from_row(mappers.command_to_row(command)) == command
    assert mappers.run_error_from_row(mappers.run_error_to_row(error)) == error


def test_phase_one_mappers_do_not_expand_domain_models_implicitly() -> None:
    source = getsource(mappers)

    assert "model_dump" not in source
    assert "model_validate" not in source
