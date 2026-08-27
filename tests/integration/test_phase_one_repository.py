from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError

from ai_stack_domain import ProjectCreate, RequirementSourceKind, RequirementSpec
from ai_stack_domain import new_project, new_run
from ai_stack_persistence import (
    Database,
    SqlAlchemyProjectRepository,
    SqlAlchemyRequirementRepository,
    SqlAlchemyRunRepository,
)
from ai_stack_persistence.mappers import requirement_to_row
from ai_stack_persistence.models import AgentRunRow


def requirement(project_id, tenant_id, version, *, parent_version_id=None):
    return RequirementSpec(
        requirement_version_id=uuid4(),
        project_id=project_id,
        tenant_id=tenant_id,
        version=version,
        parent_version_id=parent_version_id,
        source_kind=RequirementSourceKind.ORIGINAL_INPUT,
        policy_version="phase1-v1",
        business_scenario=f"Branch {version}",
        missing_critical_fields=(),
        clarifying_questions=(),
        redacted_source_input=f"requirement {version}",
        created_at=datetime.now(UTC),
    )


@pytest.mark.integration
async def test_requirement_repository_projects_branches_without_run_drift(
    database: Database,
) -> None:
    project = new_project(ProjectCreate(tenant_id="tenant-repo", name="Branches"))
    run_a = new_run(project.project_id, tenant_id=project.tenant_id)
    run_b = new_run(project.project_id, tenant_id=project.tenant_id)
    root = requirement(project.project_id, project.tenant_id, 1)
    branch_a = requirement(
        project.project_id,
        project.tenant_id,
        2,
        parent_version_id=root.requirement_version_id,
    )
    branch_b = requirement(
        project.project_id,
        project.tenant_id,
        3,
        parent_version_id=root.requirement_version_id,
    )

    async with database.session() as session:
        await SqlAlchemyProjectRepository(session).add(project)
        await SqlAlchemyRunRepository(session).add(run_a)
        await SqlAlchemyRunRepository(session).add(run_b)
        session.add_all(map(requirement_to_row, (root, branch_a, branch_b)))
        await session.flush()
        await session.execute(
            update(AgentRunRow)
            .where(AgentRunRow.run_id == run_a.run_id)
            .values(requirement_version_id=branch_a.requirement_version_id)
        )
        await session.execute(
            update(AgentRunRow)
            .where(AgentRunRow.run_id == run_b.run_id)
            .values(requirement_version_id=branch_b.requirement_version_id)
        )
        await session.commit()

    async with database.session() as session:
        repository = SqlAlchemyRequirementRepository(session)
        history = await repository.list_for_project(
            project.project_id,
            tenant_id=project.tenant_id,
        )
        current_a = await repository.get_for_run(
            run_a.run_id,
            tenant_id=project.tenant_id,
        )
        current_b = await repository.get_for_run(
            run_b.run_id,
            tenant_id=project.tenant_id,
        )
        hidden = await repository.get(
            root.requirement_version_id,
            tenant_id="another-tenant",
        )

    assert [item.version for item in history] == [1, 2, 3]
    assert current_a == branch_a
    assert current_b == branch_b
    assert hidden is None
    assert not any(hasattr(repository, name) for name in ("add", "save", "delete"))


@pytest.mark.integration
async def test_database_rejects_duplicate_project_version_and_wrong_tenant(
    database: Database,
) -> None:
    project = new_project(ProjectCreate(tenant_id="tenant-constraints", name="Rules"))
    first = requirement(project.project_id, project.tenant_id, 1)
    duplicate = requirement(project.project_id, project.tenant_id, 1)
    wrong_tenant = requirement(project.project_id, "another-tenant", 2)

    async with database.session() as session:
        await SqlAlchemyProjectRepository(session).add(project)
        session.add(requirement_to_row(first))
        await session.commit()

    for invalid in (duplicate, wrong_tenant):
        async with database.session() as session:
            session.add(requirement_to_row(invalid))
            with pytest.raises(IntegrityError):
                await session.commit()
            await session.rollback()
