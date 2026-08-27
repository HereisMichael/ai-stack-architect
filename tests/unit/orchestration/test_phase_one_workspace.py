from datetime import UTC, datetime
from uuid import uuid4

from ai_stack_domain import (
    AgentRun,
    IdentityTrust,
    PhaseOneContext,
    RequirementSourceKind,
    RequirementSpec,
    RunStatus,
)
from ai_stack_orchestration import PhaseOneWorkspaceProjector


def test_workspace_keeps_the_latest_clarification_identity_visible() -> None:
    now = datetime(2026, 8, 28, 16, 0, tzinfo=UTC)
    project_id = uuid4()
    requirement_id = uuid4()
    context = PhaseOneContext(
        run=AgentRun(
            run_id=uuid4(),
            project_id=project_id,
            tenant_id="tenant-a",
            status=RunStatus.RESEARCH,
            version=3,
            requirement_version_id=requirement_id,
            created_at=now,
            updated_at=now,
        ),
        requirement=RequirementSpec(
            requirement_version_id=requirement_id,
            project_id=project_id,
            tenant_id="tenant-a",
            version=2,
            parent_version_id=uuid4(),
            source_answer_id=uuid4(),
            source_kind=RequirementSourceKind.CLARIFICATION,
            policy_version="phase1-v1",
            business_scenario="Internal assistant",
            missing_critical_fields=(),
            clarifying_questions=(),
            redacted_source_input="延迟SLO：700",
            created_at=now,
        ),
        next_requirement_version=3,
    )

    workspace = PhaseOneWorkspaceProjector().project(context)

    assert (
        workspace.clarification_identity_trust
        is IdentityTrust.DEMO_UNVERIFIED
    )
