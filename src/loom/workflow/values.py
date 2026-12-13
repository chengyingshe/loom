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
    if isinstance(value, (StateRef, ConstRef, TemplateRef, NodeRef, ArtifactRef)):
        return value
    if isinstance(value, dict):
        for key, cls in (("$state", StateRef), ("$const", ConstRef), ("$template", TemplateRef), ("$node", NodeRef), ("$artifact", ArtifactRef)):
            if key in value:
                return cls.model_validate(value)
    return ConstRef.model_validate({"$const": value})


def resolve_ref(ref: Any, *, state: dict[str, Any], inputs: dict[str, Any] | None = None,
                outputs: dict[str, Any] | None = None) -> Any:
    """Resolve a ValueRef without exposing a mutable global state object."""
    raw = ref.model_dump(by_alias=True) if hasattr(ref, "model_dump") else ref
    if not isinstance(raw, dict):
        return raw
    if "$const" in raw: return raw["$const"]
    if "$state" in raw: return state.get(raw["$state"])
    if "$template" in raw:
        import re
        context = {**(inputs or {}), **state}
        return re.sub(r"\\{\\{\\s*([^}]+?)\\s*\\}\\}", lambda m: str(context.get(m.group(1).removeprefix("state."), "")), raw["$template"])
    if "$node" in raw:
        value = (outputs or {}).get(raw["$node"])
        for part in raw.get("path", "").split(".") if raw.get("path") else []:
            value = value.get(part) if isinstance(value, dict) else None
        return value
    # Artifacts are opaque references at workflow level; consumers resolve them.
    if "$artifact" in raw: return raw
    return raw
