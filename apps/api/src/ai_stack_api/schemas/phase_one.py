from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


RequestText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]


class SubmitRequirementBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    command_id: UUID
    expected_run_version: int = Field(ge=1)
    source_input: RequestText


class SubmitClarificationBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    command_id: UUID
    expected_run_version: int = Field(ge=1)
    base_requirement_version: int = Field(ge=1)
    question_id: UUID
    answer: RequestText
