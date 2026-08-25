from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from ai_stack_persistence import InfrastructureHealth

from ..dependencies import health_probe


router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
async def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
async def ready(
    probe: Annotated[InfrastructureHealth, Depends(health_probe)],
) -> JSONResponse:
    checks = await probe.check()
    is_ready = all(value == "ok" for value in checks.values())
    return JSONResponse(
        status_code=200 if is_ready else 503,
        content={
            "status": "ready" if is_ready else "not_ready",
            "checks": checks,
        },
    )
