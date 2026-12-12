"""Value references used by Workflow IR."""
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field

class StateRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    state: str = Field(alias="$state")

class ConstRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    const: Any = Field(alias="$const")

class TemplateRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    template: str = Field(alias="$template")

class NodeRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    node: str = Field(alias="$node")
    path: str = ""

class ArtifactRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    artifact: str = Field(alias="$artifact")
    media_type: str | None = None
    bytes: int | None = None
    sha256: str | None = None

ValueRef = StateRef | ConstRef | TemplateRef | NodeRef | ArtifactRef

def value_ref(value: Any) -> ValueRef:
    if isinstance(value, dict):
        for key, cls in (("$state", StateRef), ("$const", ConstRef), ("$template", TemplateRef), ("$node", NodeRef), ("$artifact", ArtifactRef)):
            if key in value:
                return cls.model_validate(value)
    return ConstRef.model_validate({"$const": value})
