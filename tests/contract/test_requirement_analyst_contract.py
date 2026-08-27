import json
from uuid import UUID

import httpx
import pytest

from ai_stack_agents import (
    InputSanitizer,
    MockRequirementProvider,
    OpenAICompatibleProvider,
    RequirementAnalyst,
)
from ai_stack_domain import (
    AnalystSchemaInvalid,
    CriticalFieldPolicy,
    RequirementDetails,
    RunStatus,
)


REQUIREMENT_ID = UUID("33333333-3333-4333-8333-333333333333")
SOURCE_INPUT = (
    "业务场景=Enterprise RAG assistant；峰值并发=80；延迟SLO=1800ms；"
    "知识规模=2 TB；数据分类=INTERNAL；部署边界=private-network"
)
VALID_DETAILS = RequirementDetails(
    business_scenario="Enterprise RAG assistant",
    peak_concurrency=80,
    latency_slo_ms=1800,
    knowledge_volume="2 TB",
    data_classification="INTERNAL",
    deployment_constraints=("private-network",),
)


def response_for(payload: dict[str, object]) -> httpx.Response:
    return httpx.Response(
        200,
        json={"choices": [{"message": {"content": json.dumps(payload)}}]},
    )


def make_analyst(provider: object) -> RequirementAnalyst:
    return RequirementAnalyst(
        provider=provider,
        sanitizer=InputSanitizer(),
        critical_field_policy=CriticalFieldPolicy(policy_version="phase1-v1"),
    )


@pytest.mark.asyncio
async def test_mock_and_http_adapters_return_the_same_domain_model() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return response_for(VALID_DETAILS.model_dump(mode="json"))

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="https://model.invalid",
    ) as client:
        http_provider = OpenAICompatibleProvider(client=client, model="test-model")
        http_result = await make_analyst(http_provider).analyze(
            SOURCE_INPUT,
            requirement_version_id=REQUIREMENT_ID,
        )

    mock_result = await make_analyst(MockRequirementProvider()).analyze(
        SOURCE_INPUT,
        requirement_version_id=REQUIREMENT_ID,
    )

    assert http_result.details == mock_result.details == VALID_DETAILS
    assert http_result.target_status is RunStatus.RESEARCH
    assert mock_result.target_status is RunStatus.RESEARCH


@pytest.mark.asyncio
async def test_http_adapter_repairs_invalid_schema_once() -> None:
    calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return response_for({"peak_concurrency": "many"})
        return response_for(VALID_DETAILS.model_dump(mode="json"))

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="https://model.invalid",
    ) as client:
        result = await make_analyst(
            OpenAICompatibleProvider(client=client, model="test-model")
        ).analyze(SOURCE_INPUT, requirement_version_id=REQUIREMENT_ID)

    assert calls == 2
    assert result.details == VALID_DETAILS


@pytest.mark.asyncio
async def test_http_adapter_repairs_non_json_output_once() -> None:
    calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": "not-json"}}]},
            )
        return response_for(VALID_DETAILS.model_dump(mode="json"))

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="https://model.invalid",
    ) as client:
        result = await make_analyst(
            OpenAICompatibleProvider(client=client, model="test-model")
        ).analyze(SOURCE_INPUT, requirement_version_id=REQUIREMENT_ID)

    assert calls == 2
    assert result.details == VALID_DETAILS


@pytest.mark.asyncio
async def test_http_adapter_stops_after_one_failed_repair() -> None:
    calls = 0
    request_bodies: list[str] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        request_bodies.append(request.content.decode())
        return response_for({"peak_concurrency": "secret-invalid-value"})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="https://model.invalid",
    ) as client:
        with pytest.raises(AnalystSchemaInvalid) as error:
            await make_analyst(
                OpenAICompatibleProvider(client=client, model="test-model")
            ).analyze(
                SOURCE_INPUT + "；联系邮箱=architect@example.com",
                requirement_version_id=REQUIREMENT_ID,
            )

    assert calls == 2
    assert "secret-invalid-value" not in str(error.value)
    assert all("architect@example.com" not in body for body in request_bodies)
