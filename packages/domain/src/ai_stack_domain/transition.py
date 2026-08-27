from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from .errors import IllegalRunTransition
from .run import AgentRun, RunStatus


class RunTransitionEvent(StrEnum):
    REQUIREMENT_COMPLETE = "REQUIREMENT_COMPLETE"
    REQUIREMENT_MISSING = "REQUIREMENT_MISSING"
    CLARIFICATION_COMPLETE = "CLARIFICATION_COMPLETE"
    CLARIFICATION_MISSING = "CLARIFICATION_MISSING"
    ANALYST_SCHEMA_INVALID = "ANALYST_SCHEMA_INVALID"


class RunTransitionPlan(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    current_status: RunStatus
    event: RunTransitionEvent
    public_path: tuple[RunStatus, ...]
    target_status: RunStatus
    version_increment: int = Field(ge=0, le=1)


class RunTransitionPolicy:
    _PATHS = {
        (
            RunStatus.INTAKE,
            RunTransitionEvent.REQUIREMENT_COMPLETE,
        ): (RunStatus.RESEARCH,),
        (
            RunStatus.INTAKE,
            RunTransitionEvent.REQUIREMENT_MISSING,
        ): (RunStatus.CLARIFY,),
        (
            RunStatus.CLARIFY,
            RunTransitionEvent.CLARIFICATION_COMPLETE,
        ): (RunStatus.INTAKE, RunStatus.RESEARCH),
        (
            RunStatus.CLARIFY,
            RunTransitionEvent.CLARIFICATION_MISSING,
        ): (RunStatus.INTAKE, RunStatus.CLARIFY),
    }
    _FAILURE_STATES = {RunStatus.INTAKE, RunStatus.CLARIFY}

    def plan(
        self,
        run: AgentRun,
        event: RunTransitionEvent,
    ) -> RunTransitionPlan:
        return self.plan_status(run.status, event)

    def plan_status(
        self,
        current_status: RunStatus,
        event: RunTransitionEvent,
    ) -> RunTransitionPlan:
        if (
            event is RunTransitionEvent.ANALYST_SCHEMA_INVALID
            and current_status in self._FAILURE_STATES
        ):
            return RunTransitionPlan(
                current_status=current_status,
                event=event,
                public_path=(),
                target_status=current_status,
                version_increment=0,
            )

        public_path = self._PATHS.get((current_status, event))
        if public_path is None:
            raise IllegalRunTransition(
                f"{event.value} is not valid from {current_status.value}"
            )
        return RunTransitionPlan(
            current_status=current_status,
            event=event,
            public_path=public_path,
            target_status=public_path[-1],
            version_increment=1,
        )
