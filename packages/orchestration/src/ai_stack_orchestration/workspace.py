from pydantic import BaseModel, ConfigDict

from ai_stack_domain import (
    AgentRun,
    ClarifyingQuestion,
    PhaseOneContext,
    RequirementSpec,
    RunError,
)


class PhaseOneWorkspace(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    run: AgentRun
    requirement: RequirementSpec | None
    pending_questions: tuple[ClarifyingQuestion, ...]
    recent_errors: tuple[RunError, ...]


class PhaseOneWorkspaceProjector:
    def project(self, context: PhaseOneContext) -> PhaseOneWorkspace:
        questions = (
            ()
            if context.requirement is None
            else context.requirement.clarifying_questions
        )
        return PhaseOneWorkspace(
            run=context.run,
            requirement=context.requirement,
            pending_questions=questions,
            recent_errors=context.recent_errors,
        )
