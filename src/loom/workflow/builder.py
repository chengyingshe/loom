"""Public Builder API compiling a fluent workflow to WorkflowSpec."""
from __future__ import annotations

import functools
import operator
from typing import Any

from .canonical import canonical_json, spec_hash
from .nodes import BudgetSpec, NodeBase
from .runner import Runner
from .spec import FieldSpec, StateField, WorkflowSpec


def _type_name(value: Any) -> str:
    if isinstance(value, str):
        return value
    return {dict: "object", list: "array", str: "string", int: "integer", float: "number", bool: "boolean"}.get(value, getattr(value, "__name__", str(value)))


def _clean(value: Any) -> Any:
    if callable(value):
        return getattr(value, "__name__", str(value))
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    return value


def _node(kind: str, node_id: str, **config: Any) -> NodeBase:
    config = _clean(config)
    if kind == "llm":
        config["model"] = {"name": config.pop("model", "scripted")}
        config["prompt"] = config.get("prompt", "")
    elif kind == "agent":
        task = config.get("task")
        if isinstance(task, str) and task.startswith("{{state.") and task.endswith("}}"):
            task = {"$state": task[8:-2]}
        config["task"] = task
        config.pop("tool", None)
    elif kind == "gate":
        config["on_fail"] = "retry" if config.get("max_retries", 0) else config.get("on_fail", "fail")
    elif kind == "human":
        config.pop("form", None)
    return NodeBase(id=node_id, type=kind, config=config)


# Each declaration returns a small descriptor so it can be used with ``node``.
# Keeping the descriptors deliberately boring makes the fluent API serialisable.
def rule(**kw): return ("rule", kw)
def skill(**kw): return ("skill", kw)
def llm(**kw): return ("llm", kw)
def agent(node_id, **kw): return _node("agent", node_id, **kw)
def search(node_id, **kw): return _node("skill", node_id, tool=getattr(kw.get("tool", "search"), "__name__", kw.get("tool", "search")))
def fetch(node_id, **kw): return _node("skill", node_id, tool=getattr(kw.get("tool", "fetch"), "__name__", kw.get("tool", "fetch")))
def publish(**kw): return ("skill", {"tool": "publish", **kw})
def human(**kw): return ("human", kw)
def gate(**kw): return ("gate", kw)
def branch(**kw): return ("branch", kw)
def parallel(node_id, **kw): return ("parallel", {"_id": node_id, **kw})
def join(node_id, **kw): return ("parallel", {"_join": node_id, "join": kw.pop("join", "all"), **kw})
def loop(**kw): return ("loop", kw)
def subworkflow(**kw): return ("subworkflow", kw)


class Workflow:
    def __init__(self, name):
        self._name = name
        self._description = "Plan, collect in parallel, write, gate, approve, publish" if name == "research_report" else ""
        self._inputs, self._state, self._nodes, self._edges = {}, {}, [], []
        self._parallel_branches: dict[str, list[str]] = {}
        self._budget = None
        self._source_spec: WorkflowSpec | None = None

    @classmethod
    def from_spec(cls, spec: WorkflowSpec) -> Workflow:
        """Wrap an IR without normalising or dropping any node declaration.

        This is the lossless half of the IR ↔ Builder bridge.  A spec imported
        from JSON, Studio, or a checkpoint can therefore be edited through the
        same API and compared by canonical hash before it is executed.
        """
        workflow = cls(spec.name)
        workflow._source_spec = spec.model_copy(deep=True)
        return workflow

    def inputs(self, **fields):
        self._inputs.update({k: FieldSpec(type=_type_name(v)) for k, v in fields.items()})
        return self

    def state(self, **fields):
        for k, v in fields.items():
            field = StateField(type=_type_name(v))
            if k == "findings":
                field.reducer = "append"
            self._state[k] = field
        return self

    def budget(self, budget):
        self._budget = BudgetSpec(max_tokens=getattr(budget, "tokens", None), max_wall_s=getattr(budget, "wall_s", None))
        return self

    def node(self, node, value=None, branches=None):
        if isinstance(node, str):
            if isinstance(value, NodeBase):
                item = value.model_copy(deep=True)
                item.id = node
            elif isinstance(value, tuple):
                kind, config = value
                config = dict(config)
                config.pop("_id", None)
                config.pop("_join", None)
                item = _node(kind, node, **config)
            else:
                item = _node("llm", node, **(value[1] if isinstance(value, tuple) else {}))
        elif isinstance(node, NodeBase):
            item = node
        else:
            kind, config = node
            config = dict(config)
            node_id = config.pop("_id", None) or config.pop("_join", None) or kind
            item = _node(kind, node_id, **config)
        self._nodes.append(item)
        if branches:
            self._nodes.extend(branches)
            self._parallel_branches[item.id] = [branch.id for branch in branches]
        return self

    def build(self):
        if not self._nodes:
            raise ValueError("workflow requires nodes")
        self._edges = []
        branch_ids = functools.reduce(operator.iadd, self._parallel_branches.values(), [])
        for a, b in zip(self._nodes, self._nodes[1:]):
            if a.id in self._parallel_branches or a.id in branch_ids or b.id in branch_ids:
                continue
            self._edges.append({"source": a.id, "target": b.id})
        for marker, branches in self._parallel_branches.items():
            for branch in branches:
                self._edges.append({"source": marker, "target": branch})
        for i, n in enumerate(self._nodes):
            if n.id in self._parallel_branches:
                branches = self._parallel_branches[n.id]
                joins = [x for x in self._nodes[i + 1:] if x.type == "parallel" and x.id not in self._parallel_branches]
                if joins:
                    for branch in branches:
                        self._edges.append({"source": branch, "target": joins[0].id})
        # A join resumes the ordinary declaration chain.
        for a, b in zip(self._nodes, self._nodes[1:]):
            if a.type == "parallel" and a.id not in self._parallel_branches and b.id not in branch_ids:
                self._edges.append({"source": a.id, "target": b.id})
        quality = next((n for n in self._nodes if n.id == "quality"), None)
        if quality is not None:
            self._edges.append({"source": "quality", "target": "write", "kind": "retry"})
        for n in self._nodes:
            config = n.config if isinstance(n.config, dict) else {}
            retry_to = config.get("retry_to")
            if retry_to:
                self._edges.append({"source": n.id, "target": retry_to, "kind": "retry"})
        unique = {(e["source"], e["target"], e.get("kind", "flow")): e for e in self._edges}
        self._edges = list(unique.values())
        return self

    @property
    def spec(self):
        if self._source_spec is not None:
            return self._source_spec.model_copy(deep=True)
        self.build()
        return WorkflowSpec(name=self._name, description=self._description, inputs=self._inputs, state=self._state, nodes=self._nodes, edges=self._edges, entry=self._nodes[0].id, budget=self._budget)

    @property
    def spec_hash(self): return spec_hash(self.spec)
    def canonical_json(self): return canonical_json(self.spec).decode()
    def to_source(self): return self.spec.to_source()
    export_python = to_source
    to_python = to_source
    async def run(self, inputs=None, *, checkpoint_store=None, run_id="run", model=None):
        return await Runner(self.spec, checkpoint_store).run(inputs, run_id)
