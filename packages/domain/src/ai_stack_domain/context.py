from pydantic import BaseModel, ConfigDict, Field

from .journal import RunError
from .requirement import RequirementSpec
from .run import AgentRun


class PhaseOneContext(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    run: AgentRun
    requirement: RequirementSpec | None
    next_requirement_version: int = Field(ge=1)
    recent_errors: tuple[RunError, ...] = ()
