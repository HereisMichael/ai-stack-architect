import json
from typing import Any

import httpx
from pydantic import ValidationError

from ai_stack_domain import AnalystSchemaInvalid, RequirementDetails

from .analyst import AnalystRequest


class _ProviderOutputInvalid(Exception):
    pass


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        client: httpx.AsyncClient,
        model: str,
        endpoint: str = "/chat/completions",
    ) -> None:
        self._client = client
        self._model = model
        self._endpoint = endpoint

    async def extract(self, request: AnalystRequest) -> RequirementDetails:
        repair_errors: list[dict[str, object]] | None = None
        for attempt in range(2):
            try:
                payload = await self._request_payload(
                    request,
                    repair_errors=repair_errors,
                )
                return RequirementDetails.model_validate(payload)
            except (ValidationError, _ProviderOutputInvalid) as error:
                if attempt == 1:
                    raise AnalystSchemaInvalid(
                        "provider output remained invalid after one schema repair"
                    ) from error
                repair_errors = self._safe_error_summary(error)
        raise AssertionError("schema repair loop exceeded its fixed bound")

    async def _request_payload(
        self,
        request: AnalystRequest,
        *,
        repair_errors: list[dict[str, object]] | None = None,
    ) -> dict[str, Any]:
        messages: list[dict[str, str]] = [
            {
                "role": "system",
                "content": (
                    "Extract only user-supported facts as JSON matching this schema. "
                    "Put inferences only in assumptions: "
                    + json.dumps(
                        RequirementDetails.model_json_schema(),
                        ensure_ascii=False,
                    )
                ),
            }
        ]
        if request.previous_details is not None:
            messages.append(
                {
                    "role": "system",
                    "content": "Previous redacted facts: "
                    + request.previous_details.model_dump_json(),
                }
            )
        if repair_errors is not None:
            messages.append(
                {
                    "role": "system",
                    "content": "Repair these schema errors once: "
                    + json.dumps(repair_errors, ensure_ascii=False),
                }
            )
        messages.append(
            {"role": "user", "content": request.redacted_source_input}
        )
        response = await self._client.post(
            self._endpoint,
            json={
                "model": self._model,
                "messages": messages,
                "response_format": {"type": "json_object"},
                "temperature": 0,
            },
        )
        response.raise_for_status()
        try:
            content = response.json()["choices"][0]["message"]["content"]
            payload = json.loads(content) if isinstance(content, str) else content
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as error:
            raise _ProviderOutputInvalid("invalid JSON or response shape") from error
        if not isinstance(payload, dict):
            raise _ProviderOutputInvalid("provider output was not a JSON object")
        return payload

    @staticmethod
    def _safe_error_summary(
        error: ValidationError | _ProviderOutputInvalid,
    ) -> list[dict[str, object]]:
        if isinstance(error, _ProviderOutputInvalid):
            return [{"type": "invalid_response", "message": str(error)}]
        return [
            {
                "loc": list(item["loc"]),
                "type": item["type"],
                "message": item["msg"],
            }
            for item in error.errors(include_input=False, include_url=False)
        ]
