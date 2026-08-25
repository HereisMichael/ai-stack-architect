import pytest
from sqlalchemy.exc import IntegrityError

from ai_stack_domain import ProjectCreate, new_project, new_run
from ai_stack_persistence import (
    Database,
    SqlAlchemyProjectRepository,
    SqlAlchemyRunRepository,
)


@pytest.mark.integration
async def test_project_and_run_round_trip(database: Database) -> None:
    project = new_project(ProjectCreate(tenant_id="tenant-a", name="Enterprise RAG"))
    run = new_run(project.project_id, tenant_id=project.tenant_id)

    async with database.session() as session:
        projects = SqlAlchemyProjectRepository(session)
        runs = SqlAlchemyRunRepository(session)
        await projects.add(project)
        await runs.add(run)
        await session.commit()

    async with database.session() as session:
        stored_project = await SqlAlchemyProjectRepository(session).get(
            project.project_id,
            tenant_id="tenant-a",
        )
        stored_run = await SqlAlchemyRunRepository(session).get(
            run.run_id,
            tenant_id="tenant-a",
        )

    assert stored_project == project
    assert stored_run == run


@pytest.mark.integration
async def test_repository_enforces_tenant_scope(database: Database) -> None:
    project = new_project(ProjectCreate(tenant_id="tenant-a", name="Tenant Scope"))
    async with database.session() as session:
        await SqlAlchemyProjectRepository(session).add(project)
        await session.commit()

    async with database.session() as session:
        result = await SqlAlchemyProjectRepository(session).get(
            project.project_id,
            tenant_id="tenant-b",
        )

    assert result is None


@pytest.mark.integration
async def test_run_cannot_reference_a_project_from_another_tenant(
    database: Database,
) -> None:
    project = new_project(ProjectCreate(tenant_id="tenant-a", name="Tenant Boundary"))
    mismatched_run = new_run(project.project_id, tenant_id="tenant-b")

    async with database.session() as session:
        await SqlAlchemyProjectRepository(session).add(project)
        await session.commit()

    async with database.session() as session:
        await SqlAlchemyRunRepository(session).add(mismatched_run)
        with pytest.raises(IntegrityError):
            await session.commit()
        await session.rollback()
