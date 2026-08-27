from datetime import UTC, datetime
from typing import cast
from uuid import UUID

from ai_stack_domain import AgentRun, Project, RunStatus
from ai_stack_persistence.mappers import (
    project_from_row,
    project_to_row,
    run_from_row,
    run_to_row,
)
from ai_stack_persistence.models import AgentRunRow, ProjectRow


FIXED_NOW = datetime(2026, 8, 28, 3, 15, tzinfo=UTC)
PROJECT_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
REQUIREMENT_ID = UUID("33333333-3333-4333-8333-333333333333")


def make_project() -> Project:
    return Project(
        project_id=PROJECT_ID,
        tenant_id="tenant-a",
        name="Enterprise RAG",
        version=3,
        created_at=FIXED_NOW,
    )


def make_run() -> AgentRun:
    return AgentRun(
        run_id=RUN_ID,
        project_id=PROJECT_ID,
        tenant_id="tenant-a",
        status=RunStatus.CLARIFY,
        version=4,
        requirement_version_id=REQUIREMENT_ID,
        created_at=FIXED_NOW,
        updated_at=FIXED_NOW,
    )


def test_project_mapping_is_explicit_and_bidirectional() -> None:
    project = make_project()

    row = project_to_row(project)

    assert isinstance(row, ProjectRow)
    assert row.project_id == project.project_id
    assert row.tenant_id == project.tenant_id
    assert row.name == project.name
    assert row.version == project.version
    assert row.created_at == project.created_at
    assert project_from_row(row) == project


def test_run_mapping_is_explicit_and_bidirectional() -> None:
    run = make_run()

    row = run_to_row(run)

    assert isinstance(row, AgentRunRow)
    assert row.run_id == run.run_id
    assert row.project_id == run.project_id
    assert row.tenant_id == run.tenant_id
    assert row.status == RunStatus.CLARIFY.value
    assert row.version == run.version
    assert row.requirement_version_id == run.requirement_version_id
    assert row.created_at == run.created_at
    assert row.updated_at == run.updated_at
    assert run_from_row(row) == run


class ProjectWithFutureField:
    def __init__(self, project: Project) -> None:
        self.project_id = project.project_id
        self.tenant_id = project.tenant_id
        self.name = project.name
        self.version = project.version
        self.created_at = project.created_at

    def model_dump(self) -> dict[str, object]:
        return {
            "project_id": self.project_id,
            "tenant_id": self.tenant_id,
            "name": self.name,
            "version": self.version,
            "created_at": self.created_at,
            "future_domain_field": "must not cross the persistence seam",
        }


def test_new_domain_fields_do_not_silently_cross_the_mapper() -> None:
    expanded = cast(Project, ProjectWithFutureField(make_project()))

    row = project_to_row(expanded)

    assert not hasattr(row, "future_domain_field")
