from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from ai_stack_agents import InputSanitizer, MockRequirementProvider, RequirementAnalyst
from ai_stack_domain import (
    CriticalFieldPolicy,
    ProjectRepository,
    RunRepository,
    RunTransitionPolicy,
)
from ai_stack_orchestration import (
    PhaseOneWorkflow,
    PhaseOneWorkspaceProjector,
    RequirementGraph,
)
from ai_stack_persistence import (
    Database,
    InfrastructureHealth,
    PostgresCheckpointStore,
    SqlAlchemyPhaseOneContextReader,
    SqlAlchemyPhaseOneUnitOfWork,
    SqlAlchemyProjectRepository,
    SqlAlchemyRunRepository,
)


def tenant_id(
    x_tenant_id: Annotated[str, Header(min_length=1, max_length=128)],
) -> str:
    value = x_tenant_id.strip()
    if not value:
        raise HTTPException(status_code=422, detail="X-Tenant-ID must not be blank")
    return value


async def database_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.database.session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def project_repository(
    session: Annotated[AsyncSession, Depends(database_session)],
) -> ProjectRepository:
    return SqlAlchemyProjectRepository(session)


def run_repository(
    session: Annotated[AsyncSession, Depends(database_session)],
) -> RunRepository:
    return SqlAlchemyRunRepository(session)


def health_probe(request: Request) -> InfrastructureHealth:
    return request.app.state.health


def build_phase_one_workflow(
    database: Database,
    checkpoints: PostgresCheckpointStore,
    *,
    policy_version: str,
) -> PhaseOneWorkflow:
    sanitizer = InputSanitizer()
    graph = RequirementGraph(
        analyst=RequirementAnalyst(
            provider=MockRequirementProvider(),
            sanitizer=sanitizer,
            critical_field_policy=CriticalFieldPolicy(
                policy_version=policy_version
            ),
        ),
        transition_policy=RunTransitionPolicy(),
        checkpointer=checkpoints.checkpointer,
    )
    return PhaseOneWorkflow(
        sanitizer=sanitizer,
        unit_of_work=SqlAlchemyPhaseOneUnitOfWork(database),
        graph=graph,
        checkpoints=checkpoints,
        context_reader=SqlAlchemyPhaseOneContextReader(database),
        projector=PhaseOneWorkspaceProjector(),
        policy_version=policy_version,
    )


def phase_one_workflow(request: Request) -> PhaseOneWorkflow:
    workflow = request.app.state.phase_one_workflow
    if workflow is None:
        raise HTTPException(
            status_code=503,
            detail="Phase 1 workflow is unavailable",
        )
    return workflow
