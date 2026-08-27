import re

from pydantic import ValidationError

from ai_stack_domain import AnalystSchemaInvalid, RequirementDetails

from .analyst import AnalystRequest


class MockRequirementProvider:
    _ALIASES = {
        "业务场景": "business_scenario",
        "用户数": "user_count",
        "峰值并发": "peak_concurrency",
        "延迟SLO": "latency_slo_ms",
        "可用性": "availability_target",
        "模型偏好": "model_preferences",
        "上下文": "min_context_tokens",
        "知识规模": "knowledge_volume",
        "日查询量": "daily_query_volume",
        "数据分类": "data_classification",
        "数据驻留": "data_residency",
        "部署边界": "deployment_constraints",
        "国产化": "domestic_stack_required",
        "预算范围": "budget_range",
        "预算周期": "budget_period",
        "硬约束": "hard_constraints",
        "软偏好": "soft_preferences",
        "假设": "assumptions",
    }
    _INTEGER_FIELDS = {
        "user_count",
        "peak_concurrency",
        "latency_slo_ms",
        "min_context_tokens",
        "daily_query_volume",
    }
    _TUPLE_FIELDS = {
        "model_preferences",
        "deployment_constraints",
        "hard_constraints",
        "soft_preferences",
        "assumptions",
    }

    async def extract(self, request: AnalystRequest) -> RequirementDetails:
        payload = (
            request.previous_details.model_dump()
            if request.previous_details is not None
            else {}
        )
        for segment in re.split(r"[；;\n]+", request.redacted_source_input):
            match = re.match(r"\s*([^=：:]+)\s*[=：:]\s*(.+?)\s*$", segment)
            if match is None:
                continue
            field = self._ALIASES.get(match.group(1).strip())
            if field is None:
                continue
            payload[field] = self._parse_value(field, match.group(2).strip())

        try:
            return RequirementDetails.model_validate(payload)
        except ValidationError as error:
            raise AnalystSchemaInvalid(
                "mock provider could not produce valid requirement details"
            ) from error

    def _parse_value(self, field: str, value: str) -> object:
        if field in self._INTEGER_FIELDS:
            match = re.search(r"\d+", value.replace(",", ""))
            return int(match.group()) if match else value
        if field == "availability_target":
            match = re.search(r"\d+(?:\.\d+)?", value)
            return float(match.group()) if match else value
        if field in self._TUPLE_FIELDS:
            return tuple(
                item.strip()
                for item in re.split(r"[|,，、]", value)
                if item.strip()
            )
        if field == "domestic_stack_required":
            normalized = value.casefold()
            if normalized in {"true", "yes", "是", "需要"}:
                return True
            if normalized in {"false", "no", "否", "不需要"}:
                return False
        return value
