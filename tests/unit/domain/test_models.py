from datetime import UTC, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from ai_stack_domain import ProjectCreate, RunStatus, new_project, new_run


FIXED_NOW = datetime(2026, 8, 25, 8, 0, tzinfo=UTC)


def test_new_project_normalizes_input_and_starts_at_version_one() -> None:
    project = new_project(
        ProjectCreate(tenant_id="tenant-a", name="  Enterprise RAG  "),
        now=FIXED_NOW,
    )

    assert isinstance(project.project_id, UUID)
    assert project.tenant_id == "tenant-a"
    assert project.name == "Enterprise RAG"
    assert project.version == 1
    assert project.created_at == FIXED_NOW


@pytest.mark.parametrize("field", ["tenant_id", "name"])
def test_project_create_rejects_blank_identifiers(field: str) -> None:
    payload = {"tenant_id": "tenant-a", "name": "Enterprise RAG"}
    payload[field] = "   "

    with pytest.raises(ValidationError):
        ProjectCreate(**payload)


def test_new_run_starts_in_intake_at_version_one() -> None:
    project = new_project(
        ProjectCreate(tenant_id="tenant-a", name="Enterprise RAG"),
        now=FIXED_NOW,
    )

    run = new_run(project.project_id, tenant_id=project.tenant_id, now=FIXED_NOW)

    assert isinstance(run.run_id, UUID)
    assert run.project_id == project.project_id
    assert run.tenant_id == project.tenant_id
    assert run.status is RunStatus.INTAKE
    assert run.version == 1
    assert run.created_at == FIXED_NOW
    assert run.updated_at == FIXED_NOW
