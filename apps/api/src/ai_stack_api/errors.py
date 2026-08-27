from fastapi import FastAPI, Request, status
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.responses import Response

from ai_stack_domain import (
    AnalystSchemaInvalid,
    PhaseOneDomainError,
    VersionConflict,
)


class PhaseOneRunNotFound(Exception):
    pass


_SAFE_MESSAGES = {
    "RUN_VERSION_CONFLICT": "Run version changed. Refresh and retry.",
    "REQUIREMENT_VERSION_CONFLICT": (
        "Requirement version changed. Refresh and retry."
    ),
    "IDEMPOTENCY_KEY_REUSED": (
        "Command ID was already used for a different request."
    ),
    "ILLEGAL_RUN_TRANSITION": (
        "The run cannot accept this command in its current state."
    ),
    "CHECKPOINT_MISSING": "The run checkpoint is missing and cannot be resumed.",
    "RECOVERY_INCONSISTENT": (
        "Run recovery state is inconsistent and requires inspection."
    ),
    "ANALYST_SCHEMA_INVALID": (
        "Requirement analysis returned an invalid result."
    ),
}

_PHASE_ONE_PATH_SUFFIXES = ("/requirements", "/workspace", "/resume")


def _domain_status(error: PhaseOneDomainError) -> int:
    if isinstance(error, AnalystSchemaInvalid):
        return status.HTTP_502_BAD_GATEWAY
    return status.HTTP_409_CONFLICT


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(PhaseOneRunNotFound)
    async def run_not_found(
        _request: Request,
        _error: PhaseOneRunNotFound,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"code": "NOT_FOUND", "message": "Run not found."},
        )

    @app.exception_handler(PhaseOneDomainError)
    async def phase_one_error(
        _request: Request,
        error: PhaseOneDomainError,
    ) -> JSONResponse:
        content: dict[str, object] = {
            "code": error.code,
            "message": _SAFE_MESSAGES.get(
                error.code,
                "The Phase 1 command could not be completed.",
            ),
        }
        if isinstance(error, VersionConflict):
            content.update(
                current_run_version=error.current_run_version,
                current_requirement_version=error.current_requirement_version,
            )
        return JSONResponse(status_code=_domain_status(error), content=content)

    @app.exception_handler(RequestValidationError)
    async def request_validation_error(
        request: Request,
        error: RequestValidationError,
    ) -> Response:
        if not request.url.path.endswith(_PHASE_ONE_PATH_SUFFIXES):
            return await request_validation_exception_handler(request, error)
        fields = [
            {
                "loc": list(item["loc"]),
                "type": item["type"],
                "message": item["msg"],
            }
            for item in error.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "code": "REQUEST_VALIDATION_ERROR",
                "message": "Request validation failed.",
                "fields": fields,
            },
        )
