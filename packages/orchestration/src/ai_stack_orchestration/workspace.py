from pydantic import BaseModel, ConfigDict

from ai_stack_domain import (
    AgentRun,
    ClarifyingQuestion,
    IdentityTrust,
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
    clarification_identity_trust: IdentityTrust | None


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
            clarification_identity_trust=(
                IdentityTrust.DEMO_UNVERIFIED
                if context.requirement is not None
                and context.requirement.source_answer_id is not None
                else None
            ),
        )
