"""Shared validated core types."""
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class Action(BaseModel):
    model_config = ConfigDict(frozen=True)
    kind: str
    name: str
    args: dict[str, Any] = Field(default_factory=dict)

class StopReason(BaseModel):
    code: str
    message: str = ""
    retryable: bool = False

class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0

Decision = Literal["allow", "deny", "require_approval"]
