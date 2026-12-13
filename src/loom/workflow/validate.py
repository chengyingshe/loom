"""Build-time static validation for WorkflowSpec."""
from dataclasses import dataclass, field
from .expr import compile_expr
from .registry import Registry

@dataclass
class ValidationIssue:
    level: str
    code: str
    message: str
    path: str = ""

@dataclass
class ValidationResult:
    issues: list[ValidationIssue] = field(default_factory=list)
    @property
    def errors(self): return [x for x in self.issues if x.level == "error"]
    @property
    def warnings(self): return [x for x in self.issues if x.level == "warning"]
    @property
    def valid(self): return not self.errors
    def raise_for_errors(self):
        if self.errors: raise ValueError("; ".join(x.message for x in self.errors))

def validate(spec, registry: Registry | None = None) -> ValidationResult:
    result = ValidationResult()
    registry = registry or Registry()
    nodes = {n.id: n for n in spec.nodes}
    def error(code, message, path=""): result.issues.append(ValidationIssue("error", code, message, path))
    def warning(code, message, path=""): result.issues.append(ValidationIssue("warning", code, message, path))
    if spec.entry not in nodes: error("entry_missing", f"entry node does not exist: {spec.entry}", "entry")
    for edge in spec.edges:
        if edge.source not in nodes: error("edge_source", f"unknown edge source: {edge.source}", "edges")
        if edge.target not in nodes: error("edge_target", f"unknown edge target: {edge.target}", "edges")
    reachable = {spec.entry} if spec.entry in nodes else set()
    changed = True
    while changed:
        changed = False
        for e in spec.edges:
            if e.source in reachable and e.target in nodes and e.target not in reachable:
                reachable.add(e.target); changed = True
    if nodes and not any(n.id not in {e.source for e in spec.edges} for n in nodes.values()):
        error("no_terminal", "workflow has no terminal node", "nodes")
    for node in nodes.values():
        import re
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", node.id): error("node_id", f"invalid node id: {node.id}", f"nodes.{node.id}")
        if node.id not in reachable: error("unreachable", f"node is unreachable: {node.id}", f"nodes.{node.id}")
        if node.when:
            try: compile_expr(node.when)
            except ValueError as exc: error("expression", str(exc), f"nodes.{node.id}.when")
        if node.type == "agent" and node.budget is None: error("agent_budget", f"agent requires budget: {node.id}")
        config = node.config
        if node.type == "rule" and config and registry.get(config.fn, "rule") is None: error("registry", f"unregistered rule: {config.fn}")
        if node.type == "skill" and config:
            cap = registry.get(config.tool, "tool")
            if cap is None: error("registry", f"unregistered tool: {config.tool}")
            elif config.approval == "never" and cap.side_effect != "read": error("approval", f"approval=never requires read-only tool: {config.tool}")
        if node.type == "agent" and config:
            ref = config.preset or config.agent_ref
            if registry.get(ref, "agent") is None: error("registry", f"unregistered agent: {ref}")
        for field in node.reads + node.writes:
            if field not in spec.state: error("state_field", f"unknown state field: {field}", f"nodes.{node.id}")
    for name in spec.outputs:
        if name not in spec.state: error("output_state", f"output is not a state field: {name}", f"outputs.{name}")
    for edge in spec.edges:
        if edge.when:
            try: compile_expr(edge.when)
            except ValueError as exc: error("expression", str(exc), "edges")
    return result
