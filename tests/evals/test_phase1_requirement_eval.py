from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import pytest
import yaml

from ai_stack_agents import InputSanitizer, MockRequirementProvider, RequirementAnalyst
from ai_stack_domain import CriticalFieldPolicy


FIXTURE = Path("tests/fixtures/phase1_requirement_cases.yaml")


def load_cases() -> tuple[str, list[dict[str, object]]]:
    fixture = yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))
    return fixture["policy_version"], fixture["cases"]


@pytest.mark.asyncio
async def test_phase_one_projection_meets_quality_thresholds() -> None:
    policy_version, cases = load_cases()
    analyst = RequirementAnalyst(
        provider=MockRequirementProvider(),
        sanitizer=InputSanitizer(),
        critical_field_policy=CriticalFieldPolicy(policy_version=policy_version),
    )
    matched_facts = 0
    expected_facts = 0
    matched_routes = 0
    matched_question_sets = 0

    for case in cases:
        requirement_version_id = uuid5(NAMESPACE_URL, str(case["id"]))
        result = await analyst.analyze(
            str(case["input"]),
            requirement_version_id=requirement_version_id,
        )
        repeated = await analyst.analyze(
            str(case["input"]),
            requirement_version_id=requirement_version_id,
        )
        assert result == repeated

        actual_facts = result.details.model_dump(mode="json")
        for field, expected in case["expected_facts"].items():
            expected_facts += 1
            matched_facts += actual_facts[field] == expected
        matched_routes += result.target_status.value == case["expected_route"]
        actual_question_ids = [
            str(question.question_id)
            for question in result.critical_fields.clarifying_questions
        ]
        matched_question_sets += (
            result.critical_fields.missing_critical_fields
            == tuple(case["expected_missing"])
            and actual_question_ids == case["expected_question_ids"]
        )

    assert len(cases) == 22
    assert matched_facts / expected_facts >= 0.95
    assert matched_routes / len(cases) == 1.0
    assert matched_question_sets / len(cases) == 1.0
