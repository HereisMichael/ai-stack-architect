from datetime import UTC, datetime
from uuid import UUID

import pytest

from ai_stack_domain import (
    AgentRun,
    IllegalRunTransition,
    RunStatus,
    RunTransitionEvent,
    RunTransitionPolicy,
)


FIXED_NOW = datetime(2026, 8, 28, 3, 30, tzinfo=UTC)


def make_run(status: RunStatus) -> AgentRun:
    return AgentRun(
        run_id=UUID("22222222-2222-4222-8222-222222222222"),
        project_id=UUID("11111111-1111-4111-8111-111111111111"),
        tenant_id="tenant-a",
        status=status,
        version=3,
        requirement_version_id=None,
        created_at=FIXED_NOW,
        updated_at=FIXED_NOW,
    )


@pytest.mark.parametrize(
    ("status", "event", "public_path", "target"),
    [
        (
            RunStatus.INTAKE,
            RunTransitionEvent.REQUIREMENT_COMPLETE,
            (RunStatus.RESEARCH,),
            RunStatus.RESEARCH,
        ),
        (
            RunStatus.INTAKE,
            RunTransitionEvent.REQUIREMENT_MISSING,
            (RunStatus.CLARIFY,),
            RunStatus.CLARIFY,
        ),
        (
            RunStatus.CLARIFY,
            RunTransitionEvent.CLARIFICATION_COMPLETE,
            (RunStatus.INTAKE, RunStatus.RESEARCH),
            RunStatus.RESEARCH,
        ),
        (
            RunStatus.CLARIFY,
            RunTransitionEvent.CLARIFICATION_MISSING,
            (RunStatus.INTAKE, RunStatus.CLARIFY),
            RunStatus.CLARIFY,
        ),
    ],
)
def test_phase_one_transition_paths(
    status: RunStatus,
    event: RunTransitionEvent,
    public_path: tuple[RunStatus, ...],
    target: RunStatus,
) -> None:
    plan = RunTransitionPolicy().plan(make_run(status), event)

    assert plan.public_path == public_path
    assert plan.target_status is target
    assert plan.version_increment == 1


@pytest.mark.parametrize("status", [RunStatus.INTAKE, RunStatus.CLARIFY])
def test_schema_failure_does_not_advance_public_state(status: RunStatus) -> None:
    plan = RunTransitionPolicy().plan(
        make_run(status),
        RunTransitionEvent.ANALYST_SCHEMA_INVALID,
    )

    assert plan.public_path == ()
    assert plan.target_status is status
    assert plan.version_increment == 0


@pytest.mark.parametrize(
    ("status", "event"),
    [
        (RunStatus.INTAKE, RunTransitionEvent.CLARIFICATION_COMPLETE),
        (RunStatus.CLARIFY, RunTransitionEvent.REQUIREMENT_COMPLETE),
        (RunStatus.RESEARCH, RunTransitionEvent.REQUIREMENT_MISSING),
        (RunStatus.RESEARCH, RunTransitionEvent.ANALYST_SCHEMA_INVALID),
    ],
)
def test_illegal_phase_one_edges_are_rejected(
    status: RunStatus,
    event: RunTransitionEvent,
) -> None:
    with pytest.raises(IllegalRunTransition) as error:
        RunTransitionPolicy().plan(make_run(status), event)

    assert error.value.code == "ILLEGAL_RUN_TRANSITION"


def test_analyze_is_not_a_public_run_status() -> None:
    assert "ANALYZE" not in {status.value for status in RunStatus}
