"""WorkflowSpec top-level model."""
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from .nodes import NodeBase, EdgeSpec, BudgetSpec, PolicyRef

class SpecMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")
    author: str | None = None
    tags: list[str] = []
    origin: Literal["builder", "studio", "import", "preset"] = "builder"
    created_from: str | None = None

class FieldSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: str
    schema_: dict[str, Any] | None = Field(default=None, alias="schema")
    default: Any = None
    description: str = ""

class StateField(FieldSpec):
    reducer: str = "replace"
    sensitive: bool = False

class ExtensionRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    version: str
    sha256: str

class WorkflowSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    spec_version: int = 1
    name: str
    description: str = ""
    metadata: SpecMetadata = SpecMetadata()
    inputs: dict[str, FieldSpec] = {}
    outputs: dict[str, FieldSpec] = {}
    state: dict[str, StateField] = {}
    nodes: list[NodeBase]
    edges: list[EdgeSpec] = []
    entry: str
    budget: BudgetSpec | None = None
    policy: PolicyRef | None = None
    extensions: list[ExtensionRef] = []

    @field_validator("name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        import re
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", value):
            raise ValueError("name must match [a-z][a-z0-9_-]{0,63}")
        return value

    @field_validator("nodes")
    @classmethod
    def unique_nodes(cls, value: list[NodeBase]) -> list[NodeBase]:
        ids = [node.id for node in value]
        if len(ids) != len(set(ids)): raise ValueError("node ids must be unique")
        return value

    def node(self, node_id: str) -> NodeBase:
        for node in self.nodes:
            if node.id == node_id: return node
        raise KeyError(node_id)
