from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, StringConstraints

from ai_stack_domain import Project, ProjectCreate, ProjectRepository, new_project

from ..dependencies import project_repository, tenant_id


router = APIRouter(prefix="/projects", tags=["projects"])


class CreateProjectBody(BaseModel):
    name: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    ]


@router.post("", response_model=Project, status_code=status.HTTP_201_CREATED)
async def create_project(
    body: CreateProjectBody,
    tenant: Annotated[str, Depends(tenant_id)],
    repository: Annotated[ProjectRepository, Depends(project_repository)],
) -> Project:
    project = new_project(ProjectCreate(tenant_id=tenant, name=body.name))
    await repository.add(project)
    return project


@router.get("/{project_id}", response_model=Project)
async def get_project(
    project_id: UUID,
    tenant: Annotated[str, Depends(tenant_id)],
    repository: Annotated[ProjectRepository, Depends(project_repository)],
) -> Project:
    project = await repository.get(project_id, tenant_id=tenant)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project
