from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from ai_stack_domain import (
    AgentRun,
    ProjectRepository,
    RunRepository,
    new_run,
)

from ..dependencies import project_repository, run_repository, tenant_id


router = APIRouter(tags=["runs"])


@router.post(
    "/projects/{project_id}/runs",
    response_model=AgentRun,
    status_code=status.HTTP_201_CREATED,
)
async def start_run(
    project_id: UUID,
    tenant: Annotated[str, Depends(tenant_id)],
    projects: Annotated[ProjectRepository, Depends(project_repository)],
    runs: Annotated[RunRepository, Depends(run_repository)],
) -> AgentRun:
    project = await projects.get(project_id, tenant_id=tenant)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    run = new_run(project.project_id, tenant_id=project.tenant_id)
    await runs.add(run)
    return run


@router.get("/runs/{run_id}", response_model=AgentRun)
async def get_run(
    run_id: UUID,
    tenant: Annotated[str, Depends(tenant_id)],
    repository: Annotated[RunRepository, Depends(run_repository)],
) -> AgentRun:
    run = await repository.get(run_id, tenant_id=tenant)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return run
