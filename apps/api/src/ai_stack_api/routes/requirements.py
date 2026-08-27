from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from ai_stack_orchestration import (
    PhaseOneWorkflow,
    PhaseOneWorkspace,
    SubmitClarification,
    SubmitRequirement,
)

from ..dependencies import phase_one_workflow, tenant_id
from ..errors import PhaseOneRunNotFound
from ..schemas import SubmitClarificationBody, SubmitRequirementBody


router = APIRouter(prefix="/runs/{run_id}", tags=["requirements"])


@router.post("/requirements", response_model=PhaseOneWorkspace)
async def submit_requirement(
    run_id: UUID,
    body: SubmitRequirementBody,
    tenant: Annotated[str, Depends(tenant_id)],
    workflow: Annotated[PhaseOneWorkflow, Depends(phase_one_workflow)],
) -> PhaseOneWorkspace:
    try:
        return await workflow.submit_requirement(
            SubmitRequirement(
                **body.model_dump(),
                run_id=run_id,
                tenant_id=tenant,
            )
        )
    except LookupError as error:
        raise PhaseOneRunNotFound from error


@router.get("/workspace", response_model=PhaseOneWorkspace)
async def get_workspace(
    run_id: UUID,
    tenant: Annotated[str, Depends(tenant_id)],
    workflow: Annotated[PhaseOneWorkflow, Depends(phase_one_workflow)],
) -> PhaseOneWorkspace:
    workspace = await workflow.get_workspace(run_id, tenant_id=tenant)
    if workspace is None:
        raise PhaseOneRunNotFound
    return workspace


@router.post("/resume", response_model=PhaseOneWorkspace)
async def resume_run(
    run_id: UUID,
    body: SubmitClarificationBody,
    tenant: Annotated[str, Depends(tenant_id)],
    workflow: Annotated[PhaseOneWorkflow, Depends(phase_one_workflow)],
) -> PhaseOneWorkspace:
    try:
        return await workflow.submit_clarification(
            SubmitClarification(
                **body.model_dump(),
                run_id=run_id,
                tenant_id=tenant,
            )
        )
    except LookupError as error:
        raise PhaseOneRunNotFound from error
