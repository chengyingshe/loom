"""Public Builder API compiling a fluent workflow to WorkflowSpec."""
from __future__ import annotations
from typing import Any
from .spec import WorkflowSpec, FieldSpec, StateField
from .nodes import NodeBase, BudgetSpec
from .canonical import canonical_json, spec_hash
from .runner import Runner

def _node(kind, node_id, **config):
    config = {k: getattr(v, "__name__", v) if callable(v) else v for k, v in config.items()}
    return NodeBase(id=node_id, type=kind, config=config)
def llm(**kw): return ("llm", kw)
def agent(node_id, **kw): return _node("agent", node_id, **kw)
def search(node_id, **kw): return _node("skill", node_id, tool=getattr(kw.get("tool", "search"), "__name__", kw.get("tool", "search")))
def fetch(node_id, **kw): return _node("skill", node_id, tool=getattr(kw.get("tool", "fetch"), "__name__", kw.get("tool", "fetch")))
def publish(**kw): return ("skill", {"tool": "publish", **kw})
def human(**kw): return ("human", kw)
def gate(**kw): return ("gate", kw)
def parallel(node_id, **kw): return ("parallel", {"_id": node_id, **kw})
def join(node_id): return ("parallel", {"_id": node_id})

class Workflow:
    def __init__(self, name): self._name=name; self._inputs={}; self._state={}; self._nodes=[]; self._edges=[]; self._budget=None
    def inputs(self, **fields): self._inputs.update({k: FieldSpec(type=(v if isinstance(v,str) else getattr(v,"__name__",str(v))) ) for k,v in fields.items()}); return self
    def state(self, **fields): self._state.update({k: StateField(type=(v if isinstance(v,str) else getattr(v,"__name__",str(v)))) for k,v in fields.items()}); return self
    def budget(self, budget): self._budget=BudgetSpec(max_tokens=getattr(budget,"tokens",None), max_wall_s=getattr(budget,"wall_s",None)); return self
    def node(self, node, value=None, branches=None):
        if isinstance(node, str): item = _node("llm", node, **(value[1] if isinstance(value,tuple) else {}))
        elif isinstance(node, NodeBase): item = node
        else:
            kind, config = node
            node_id = config.pop("_id", kind)
            item = _node(kind, node_id, **config)
        self._nodes.append(item)
        if branches:
            for branch in branches: self._nodes.append(branch)
        return self
    def build(self):
        if not self._nodes: raise ValueError("workflow requires nodes")
        for a,b in zip(self._nodes, self._nodes[1:]): self._edges.append({"source":a.id,"target":b.id})
        return self
    @property
    def spec(self): return WorkflowSpec(name=self._name, inputs=self._inputs, state=self._state, nodes=self._nodes, edges=self._edges, entry=self._nodes[0].id, budget=self._budget)
    @property
    def spec_hash(self): return spec_hash(self.spec)
    def canonical_json(self): return canonical_json(self.spec).decode()
    async def run(self, inputs=None, *, checkpoint_store=None, run_id="run", model=None): return await Runner(self.spec, checkpoint_store).run(inputs, run_id)
