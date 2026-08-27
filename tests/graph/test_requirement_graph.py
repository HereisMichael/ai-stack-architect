from dataclasses import dataclass, field
from uuid import UUID, uuid4

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import ValidationError

from ai_stack_agents import (
    AnalystRequest,
    InputSanitizer,
    RequirementAnalyst,
)
from ai_stack_domain import (
    AnalystSchemaInvalid,
    CriticalFieldPolicy,
    RequirementDetails,
    RunStatus,
    RunTransitionEvent,
    RunTransitionPolicy,
)
from ai_stack_orchestration import (
    RequirementGraph,
    RequirementGraphRequest,
)


def details(*, latency_slo_ms: int | None) -> RequirementDetails:
    return RequirementDetails(
        business_scenario="Enterprise RAG",
        peak_concurrency=40,
        latency_slo_ms=latency_slo_ms,
        knowledge_volume="2 TB",
        data_classification="confidential",
        data_residency="CN",
        deployment_constraints=("private cloud",),
    )


@dataclass
class StaticProvider:
    result: RequirementDetails
    requests: list[AnalystRequest] = field(default_factory=list)

    async def extract(self, request: AnalystRequest) -> RequirementDetails:
        self.requests.append(request)
        return self.result


def analyst(provider) -> RequirementAnalyst:
    return RequirementAnalyst(
        provider=provider,
        sanitizer=InputSanitizer(),
        critical_field_policy=CriticalFieldPolicy(policy_version="phase1-v1"),
    )


def request(
    *,
    current_status: RunStatus = RunStatus.INTAKE,
    previous_details: RequirementDetails | None = None,
) -> RequirementGraphRequest:
    return RequirementGraphRequest(
        command_id=uuid4(),
        requirement_version_id=uuid4(),
        base_run_version=2,
        target_run_version=3,
        policy_version="phase1-v1",
        current_status=current_status,
        redacted_source_input="Use [REDACTED_EMAIL] for notifications",
        previous_details=previous_details,
    )


@pytest.mark.parametrize(
    ("latency_slo_ms", "expected_status", "expected_event"),
    [
        (800, RunStatus.RESEARCH, RunTransitionEvent.REQUIREMENT_COMPLETE),
        (None, RunStatus.CLARIFY, RunTransitionEvent.REQUIREMENT_MISSING),
    ],
)
async def test_graph_routes_complete_and_missing_requirements(
    latency_slo_ms,
    expected_status,
    expected_event,
) -> None:
    saver = InMemorySaver()
    provider = StaticProvider(details(latency_slo_ms=latency_slo_ms))
    graph = RequirementGraph(
        analyst=analyst(provider),
        transition_policy=RunTransitionPolicy(),
        checkpointer=saver,
    )
    graph_request = request()

    outcome = await graph.run(graph_request, thread_id=uuid4())

    assert outcome.target_status is expected_status
    assert outcome.event is expected_event
    assert outcome.missing_critical_fields == (() if latency_slo_ms else ("latency_slo_ms",))
    assert provider.requests[0].redacted_source_input == (
        graph_request.redacted_source_input
    )


async def test_clarification_can_finish_or_remain_missing() -> None:
    previous = details(latency_slo_ms=None)
    for result, expected_status, expected_event in (
        (
            details(latency_slo_ms=750),
            RunStatus.RESEARCH,
            RunTransitionEvent.CLARIFICATION_COMPLETE,
        ),
        (
            previous,
            RunStatus.CLARIFY,
            RunTransitionEvent.CLARIFICATION_MISSING,
        ),
    ):
        provider = StaticProvider(result)
        graph = RequirementGraph(
            analyst=analyst(provider),
            transition_policy=RunTransitionPolicy(),
            checkpointer=InMemorySaver(),
        )

        outcome = await graph.run(
            request(
                current_status=RunStatus.CLARIFY,
                previous_details=previous,
            ),
            thread_id=uuid4(),
        )

        assert outcome.target_status is expected_status
        assert outcome.event is expected_event
        assert provider.requests[0].previous_details == previous


async def test_graph_checkpoint_contains_only_redacted_typed_state_and_metadata() -> None:
    saver = InMemorySaver()
    graph = RequirementGraph(
        analyst=analyst(StaticProvider(details(latency_slo_ms=800))),
        transition_policy=RunTransitionPolicy(),
        checkpointer=saver,
    )
    graph_request = request()
    thread_id = uuid4()

    await graph.run(graph_request, thread_id=thread_id)
    stored = await saver.aget_tuple(
        {"configurable": {"thread_id": str(thread_id), "checkpoint_ns": ""}}
    )

    assert stored is not None
    serialized = repr(stored.checkpoint)
    assert "raw_source_input" not in serialized
    assert "alice@example.com" not in serialized
    assert stored.metadata["command_id"] == str(graph_request.command_id)
    assert stored.metadata["base_run_version"] == 2
    assert stored.metadata["target_run_version"] == 3
    assert stored.metadata["policy_version"] == "phase1-v1"
    assert graph.node_names == ("ANALYZE", "ROUTE")

    with pytest.raises(ValidationError):
        RequirementGraphRequest(
            **graph_request.model_dump(),
            raw_source_input="alice@example.com",
        )


class FailingAnalyst:
    def __init__(self) -> None:
        self.calls = 0

    async def analyze(self, *args, **kwargs):
        self.calls += 1
        raise AnalystSchemaInvalid("provider repair exhausted")


async def test_graph_does_not_add_another_schema_repair_loop() -> None:
    failing = FailingAnalyst()
    graph = RequirementGraph(
        analyst=failing,
        transition_policy=RunTransitionPolicy(),
        checkpointer=InMemorySaver(),
    )

    with pytest.raises(AnalystSchemaInvalid):
        await graph.run(request(), thread_id=UUID(int=1))

    assert failing.calls == 1
