from typing import Protocol
from uuid import UUID

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph

from ai_stack_agents import RequirementAnalysis, RequirementAnalyst
from ai_stack_domain import (
    ClarifyingQuestion,
    IllegalRunTransition,
    RecoveryInconsistent,
    RequirementDetails,
    RunStatus,
    RunTransitionEvent,
    RunTransitionPolicy,
)

from .results import TransitionOutcome
from .state import (
    RequirementGraphOutput,
    RequirementGraphRequest,
    RequirementGraphState,
)


class RequirementAnalyzer(Protocol):
    async def analyze(
        self,
        source_input: str,
        *,
        requirement_version_id: UUID,
        previous_details: RequirementDetails | None = None,
    ) -> RequirementAnalysis:
        raise NotImplementedError


class RequirementGraph:
    def __init__(
        self,
        *,
        analyst: RequirementAnalyst | RequirementAnalyzer,
        transition_policy: RunTransitionPolicy,
        checkpointer: BaseCheckpointSaver,
    ) -> None:
        self._analyst = analyst
        self._transition_policy = transition_policy
        builder = StateGraph(
            RequirementGraphState,
            input_schema=RequirementGraphState,
            output_schema=RequirementGraphOutput,
        )
        builder.add_node("ANALYZE", self._analyze)
        builder.add_node("ROUTE", self._route)
        builder.add_edge(START, "ANALYZE")
        builder.add_edge("ANALYZE", "ROUTE")
        builder.add_edge("ROUTE", END)
        self._compiled = builder.compile(
            checkpointer=checkpointer,
            name="phase-one-requirement",
        )

    @property
    def node_names(self) -> tuple[str, ...]:
        return ("ANALYZE", "ROUTE")

    async def run(
        self,
        request: RequirementGraphRequest,
        *,
        thread_id: UUID,
    ) -> TransitionOutcome:
        result = await self._compiled.ainvoke(
            request.to_state(),
            config={
                "configurable": {
                    "thread_id": str(thread_id),
                    "checkpoint_ns": "",
                },
                "metadata": request.checkpoint_metadata(),
            },
        )
        return TransitionOutcome.model_validate(result["outcome"])

    async def load_outcome(
        self,
        *,
        thread_id: UUID,
    ) -> TransitionOutcome | None:
        snapshot = await self._compiled.aget_state(
            {
                "configurable": {
                    "thread_id": str(thread_id),
                    "checkpoint_ns": "",
                }
            }
        )
        payload = snapshot.values.get("outcome")
        return (
            None
            if payload is None
            else TransitionOutcome.model_validate(payload)
        )

    async def _analyze(
        self,
        state: RequirementGraphState,
    ) -> RequirementGraphState:
        previous_payload = state.get("previous_details")
        previous = (
            None
            if previous_payload is None
            else RequirementDetails.model_validate(previous_payload)
        )
        analysis = await self._analyst.analyze(
            state["redacted_source_input"],
            requirement_version_id=UUID(state["requirement_version_id"]),
            previous_details=previous,
        )
        if analysis.critical_fields.policy_version != state["policy_version"]:
            raise RecoveryInconsistent("analyst policy version changed")
        return {
            "redacted_source_input": analysis.sanitized_input.redacted_text,
            "details": analysis.details.model_dump(mode="json"),
            "missing_critical_fields": list(
                analysis.critical_fields.missing_critical_fields
            ),
            "clarifying_questions": [
                question.model_dump(mode="json")
                for question in analysis.critical_fields.clarifying_questions
            ],
            "target_status": analysis.target_status.value,
        }

    def _route(
        self,
        state: RequirementGraphState,
    ) -> RequirementGraphState:
        current_status = RunStatus(state["current_status"])
        has_missing = bool(state["missing_critical_fields"])
        if current_status is RunStatus.INTAKE:
            event = (
                RunTransitionEvent.REQUIREMENT_MISSING
                if has_missing
                else RunTransitionEvent.REQUIREMENT_COMPLETE
            )
        elif current_status is RunStatus.CLARIFY:
            event = (
                RunTransitionEvent.CLARIFICATION_MISSING
                if has_missing
                else RunTransitionEvent.CLARIFICATION_COMPLETE
            )
        else:
            raise IllegalRunTransition(
                f"Phase 1 graph cannot run from {current_status.value}"
            )
        plan = self._transition_policy.plan_status(current_status, event)
        if plan.target_status.value != state["target_status"]:
            raise RecoveryInconsistent("analyst and transition policy disagree")
        outcome = TransitionOutcome(
            command_id=UUID(state["command_id"]),
            requirement_version_id=UUID(state["requirement_version_id"]),
            base_run_version=state["base_run_version"],
            target_run_version=state["target_run_version"],
            policy_version=state["policy_version"],
            event=event,
            target_status=plan.target_status,
            details=RequirementDetails.model_validate(state["details"]),
            missing_critical_fields=tuple(state["missing_critical_fields"]),
            clarifying_questions=tuple(
                ClarifyingQuestion.model_validate(question)
                for question in state["clarifying_questions"]
            ),
            redacted_source_input=state["redacted_source_input"],
        )
        return {"outcome": outcome.model_dump(mode="json")}
