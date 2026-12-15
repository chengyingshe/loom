"""Static Python AST importer for Studio.

The importer deliberately never imports or executes the input module.  It recognizes
LOOM's fluent Builder calls first, then conservative common Python patterns, and
represents anything else as an opaque rule node with a useful report.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from loom.workflow import WorkflowSpec
from loom.workflow.nodes import EdgeSpec, NodeBase


@dataclass
class ImportFinding:
    level: str
    message: str
    lineno: int | None = None
    node_id: str | None = None


@dataclass
class ImportReport:
    findings: list[ImportFinding] = field(default_factory=list)
    recognized: list[str] = field(default_factory=list)
    opaque: list[str] = field(default_factory=list)
    confirmations: list[str] = field(default_factory=list)
    candidate_nodes: int = 0
    recognized_nodes: int = 0
    candidate_edges: int = 0
    recognized_edges: int = 0

    @property
    def node_recognition_rate(self) -> float:
        return self.recognized_nodes / self.candidate_nodes if self.candidate_nodes else 1.0

    @property
    def edge_recognition_rate(self) -> float:
        return self.recognized_edges / self.candidate_edges if self.candidate_edges else 1.0

    @property
    def warnings(self) -> list[ImportFinding]:
        return [item for item in self.findings if item.level == "warning"]

    @property
    def errors(self) -> list[ImportFinding]:
        return [item for item in self.findings if item.level == "error"]

    def add(self, level: str, message: str, node_id: str | None = None, lineno: int | None = None):
        self.findings.append(ImportFinding(level, message, lineno, node_id))


@dataclass
class _Call:
    method: str
    args: ast.Call
    lineno: int


def _name(node: ast.AST | None) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        left = _name(node.value)
        return f"{left}.{node.attr}" if left else node.attr
    return None


def _literal(node: ast.AST | None) -> Any:
    try:
        return ast.literal_eval(node) if node is not None else None
    except (ValueError, TypeError):
        return _name(node) or ast.unparse(node)


def _safe_id(value: str, fallback: str) -> str:
    value = value.lower().replace(" ", "_")
    value = "".join(c if c.isalnum() or c == "_" else "_" for c in value).strip("_")
    return value[:48] or fallback


class StudioImporter:
    def __init__(self, *, name: str | None = None):
        self.name = name
        self.report = ImportReport()
        self._nodes: list[NodeBase] = []
        self._edges: list[EdgeSpec] = []
        self._state: dict[str, Any] = {}
        self._calls: list[_Call] = []
        self._seen_ids: set[str] = set()
        self._parallel_branches: dict[str, list[str]] = {}
        self._branch_ids: set[str] = set()

    def import_source(self, source: str) -> tuple[WorkflowSpec, ImportReport]:
        self.report = ImportReport()
        self._nodes, self._edges, self._state, self._calls, self._seen_ids = [], [], {}, [], set()
        self._parallel_branches, self._branch_ids = {}, set()
        self._serialized_spec = None
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            self.report.add("error", f"syntax error: {exc}", lineno=exc.lineno)
            raise ValueError(f"cannot import Python source: {exc}") from exc

        if self._import_serialized_spec(tree):
            assert self._serialized_spec is not None
            return self._serialized_spec, self.report

        self._collect_builder_calls(tree)
        self._import_builder(tree)
        if not self._nodes:
            self._import_patterns(tree)
        if not self._nodes:
            self._opaque("module", tree, "No recognized workflow pattern; module imported as opaque rule")
        self._connect_linear()
        workflow_name = _safe_id(self.name or self._workflow_name(tree) or "imported_workflow", "imported_workflow")
        spec = WorkflowSpec(
            name=workflow_name,
            metadata={"origin": "import", "created_from": "python-ast"},
            state=self._state,
            nodes=self._nodes,
            edges=self._edges,
            entry=self._nodes[0].id,
        )
        return spec, self.report

    def _import_serialized_spec(self, tree: ast.Module) -> bool:
        """Recognize the executable payload emitted by ``WorkflowSpec.to_source``."""
        for statement in tree.body:
            if not isinstance(statement, ast.Assign) or not isinstance(statement.value, ast.Call):
                continue
            if _name(statement.value.func) != "WorkflowSpec.model_validate" or not statement.value.args:
                continue
            payload = _literal(statement.value.args[0])
            if not isinstance(payload, dict):
                continue
            try:
                self._serialized_spec = WorkflowSpec.model_validate(payload)
            except Exception:
                continue
            self.report.recognized.append("serialized WorkflowSpec")
            self.report.add("info", "recognized exported WorkflowSpec without executing user code")
            return True
        return False

    def _collect_builder_calls(self, tree: ast.AST) -> None:
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                method = _name(node.func)
                if method and (method == "Workflow" or method.startswith(("workflow.", "wf."))):
                    self._calls.append(_Call(method.rsplit(".", 1)[-1], node, getattr(node, "lineno", 0)))

    def _workflow_name(self, tree: ast.Module) -> str | None:
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            value = node
            while isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute):
                value = value.func.value
            if isinstance(value, ast.Call) and _name(value.func) == "Workflow" and value.args:
                return _literal(value.args[0])
        return None

    def _import_builder(self, tree: ast.Module) -> None:
        workflow_vars = {target.id for node in ast.walk(tree) if isinstance(node, ast.Assign)
                         for target in node.targets if isinstance(target, ast.Name)
                         and isinstance(node.value, ast.Call) and _name(node.value.func) == "Workflow"}
        # A Builder chain may be returned directly from a function instead of
        # assigned to ``wf``.  Treat every ``Workflow(...)`` call as a root.
        if any(isinstance(node, ast.Call) and _name(node.func) == "Workflow" for node in ast.walk(tree)):
            workflow_vars.add("Workflow")
        if not workflow_vars:
            return
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)]
        def chain_depth(call: ast.Call) -> int:
            depth, value = 0, call
            while isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute):
                depth += 1
                value = value.func.value
            return depth

        # Fluent calls are nested in the AST (the outermost call is visited first).
        calls.sort(key=lambda item: (getattr(item, "lineno", 0), chain_depth(item)))
        for node in calls:
            receiver = node.func.value
            while isinstance(receiver, ast.Call):
                if not isinstance(receiver.func, ast.Attribute):
                    receiver = receiver.func
                    break
                receiver = receiver.func.value
            receiver_name = _name(receiver)
            if receiver_name not in workflow_vars:
                continue
            method = node.func.attr
            if method == "state":
                for keyword in node.keywords:
                    self._state[keyword.arg] = {"type": _literal(keyword.value) if isinstance(keyword.value, ast.Constant) else "object"}
                self.report.recognized.append("state declaration")
            elif method == "node":
                self._builder_node(node)
            elif method in {"edge", "connect"}:
                self._builder_edge(node)
            elif method in {"budget", "inputs", "outputs"}:
                self.report.recognized.append(f"{method} declaration")
        if self._nodes:
            self.report.add("info", "recognized LOOM Builder API without executing user code")

    def _builder_node(self, call: ast.Call) -> None:
        descriptor = self._descriptor(call.args[0]) if call.args and isinstance(call.args[0], ast.Call) else {}
        node_id = _literal(call.args[0]) if call.args and not isinstance(call.args[0], ast.Call) else descriptor.get("id")
        config = self._descriptor(call.args[1]) if len(call.args) > 1 else descriptor
        if not isinstance(config, dict): config = {}
        node_id = _safe_id(str(node_id or f"node_{len(self._nodes)+1}"), f"node_{len(self._nodes)+1}")
        kind = str(config.pop("type", config.pop("kind", "rule")))
        self._add_node(NodeBase(id=node_id, type=kind, config=config), "Builder node")

        if kind == "gate" and config.get("retry_to"):
            self._edges.append(EdgeSpec(source=node_id, target=str(config["retry_to"]), kind="retry"))
            self.report.candidate_edges += 1
            self.report.recognized_edges += 1

        branches = next((keyword.value for keyword in call.keywords if keyword.arg == "branches"), None)
        if isinstance(branches, ast.List):
            for item in branches.elts:
                branch = self._descriptor(item)
                if not isinstance(branch, dict): continue
                branch_id = _safe_id(str(branch.pop("id", f"node_{len(self._nodes)+1}")), f"node_{len(self._nodes)+1}")
                branch_kind = str(branch.pop("type", "rule"))
                self._add_node(NodeBase(id=branch_id, type=branch_kind, config=branch), "Builder branch")
                self._branch_ids.add(branch_id)
                self._parallel_branches.setdefault(node_id, []).append(branch_id)
                self._edges.append(EdgeSpec(source=node_id, target=branch_id))
                self.report.recognized_edges += 1
                self.report.candidate_edges += 1

    def _descriptor(self, node: ast.AST) -> dict[str, Any] | Any:
        """Decode the small descriptor calls used by the fluent Builder API."""
        if not isinstance(node, ast.Call): return _literal(node)
        name = _name(node.func) or "rule"
        args = [_literal(arg) for arg in node.args]
        keywords = {keyword.arg: _literal(keyword.value) for keyword in node.keywords}
        if name == "llm":
            model = keywords.get("model", "scripted")
            return {"type": "llm", "model": {"name": model}, "prompt": keywords.get("prompt", "")}
        if name == "agent":
            return {"id": args[0] if args else "agent", "type": "agent", "preset": keywords.get("preset"), "task": keywords.get("task"),
                    "tool": keywords.get("tool")}
        if name in {"search", "fetch"}:
            return {"id": args[0] if args else name, "type": "skill", "tool": name, **keywords}
        if name == "publish": return {"type": "skill", "tool": "publish", **keywords}
        if name == "gate": return {"type": "gate", **keywords}
        if name == "human": return {"type": "human", **keywords}
        if name == "parallel":
            return {"type": "parallel", "id": args[0] if args else "parallel", **keywords}
        if name == "join":
            return {"type": "parallel", "id": args[0] if args else "join", "_join": args[0] if args else "join",
                    "join": keywords.get("join", "all")}
        return {"type": "rule", "fn": name, **keywords}

    def _builder_edge(self, call: ast.Call) -> None:
        self.report.candidate_edges += 1
        values = [_literal(arg) for arg in call.args]
        if len(values) >= 2:
            self._edges.append(EdgeSpec(source=str(values[0]), target=str(values[1])))
            self.report.recognized_edges += 1
            self.report.recognized.append("edge declaration")

    def _import_patterns(self, tree: ast.Module) -> None:
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if any(_name(d) == "tool" or (isinstance(d, ast.Call) and _name(d.func) == "tool") for d in node.decorator_list):
                    self._add_node(NodeBase(id=_safe_id(node.name, "skill"), type="skill", config={"tool": node.name}), "@tool function")
                elif node.name.startswith("main") or node.name in {"run", "workflow"}:
                    self._scan_body(node.body)
                else:
                    self._scan_body(node.body)
            elif isinstance(node, ast.Call) and self._is_agent_call(node):
                self._add_node(NodeBase(id=f"agent_{len(self._nodes)+1}", type="agent", config={"agent_ref": _name(node.func) or "Agent"}), "agent construction")

    def _scan_body(self, body: list[ast.stmt]) -> None:
        for statement in body:
            if isinstance(statement, (ast.For, ast.While, ast.AsyncFor)):
                self._scan_body(statement.body)
            if isinstance(statement, ast.If):
                self._add_node(NodeBase(id=f"branch_{len(self._nodes)+1}", type="branch"), "conditional branch")
                self.report.add("warning", "conditional branch requires manual review for exact routing", lineno=statement.lineno)
            elif isinstance(statement, (ast.For, ast.While, ast.AsyncFor)):
                node_id = f"loop_{len(self._nodes)+1}"
                self._add_node(NodeBase(id=node_id, type="loop", config={"body": {}, "max_rounds": 1}), "loop")
                self.report.confirmations.append(f"{node_id}: loop bound could not be proven; max_rounds=1 placeholder")
                self.report.add("warning", "loop has no statically known hard bound", node_id, statement.lineno)
            elif isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call) or isinstance(statement, ast.Assign) and isinstance(statement.value, ast.Call):
                self._scan_call(statement.value)

    def _scan_call(self, call: ast.Call) -> None:
        name = _name(call.func) or "call"
        kind = "llm" if any(token in name.lower() for token in ("complete", "chat", "generate")) else "rule"
        self._add_node(NodeBase(id=f"{kind}_{len(self._nodes)+1}", type=kind, config={"fn": name}), "recognized call" if kind == "llm" else "opaque call")

    def _is_agent_call(self, node: ast.Call) -> bool:
        return (_name(node.func) or "").split(".")[-1] in {"Agent", "simple_agent", "deep_agent", "coding_agent", "research_agent"}

    def _opaque(self, label: str, node: ast.AST, message: str) -> None:
        node_id = _safe_id(label, f"opaque_{len(self._nodes)+1}")
        self._add_node(NodeBase(id=node_id, type="rule", label="opaque", config={"fn": label, "opaque": True, "source": ast.unparse(node)}), "opaque code")
        self.report.opaque.append(node_id)
        self.report.add("warning", message, node_id, getattr(node, "lineno", None))

    def _add_node(self, node: NodeBase, reason: str) -> None:
        self.report.candidate_nodes += 1
        if node.id in self._seen_ids:
            node.id = f"{node.id}_{len(self._nodes)+1}"
        self._seen_ids.add(node.id)
        self._nodes.append(node)
        self.report.recognized_nodes += 1
        self.report.recognized.append(f"{reason}: {node.id}")

    def _connect_linear(self) -> None:
        existing = {(edge.source, edge.target) for edge in self._edges}
        for left, right in zip(self._nodes, self._nodes[1:]):
            if left.id in self._branch_ids and right.id in self._branch_ids:
                continue
            if (left.id, right.id) not in existing:
                self._edges.append(EdgeSpec(source=left.id, target=right.id))
                existing.add((left.id, right.id))
                self.report.candidate_edges += 1
                self.report.recognized_edges += 1
        for node in self._nodes:
            marker = node.config.get("_join") if isinstance(node.config, dict) else None
            if marker and marker in self._parallel_branches:
                for branch_id in self._parallel_branches[marker]:
                    if (branch_id, node.id) not in existing:
                        self._edges.append(EdgeSpec(source=branch_id, target=node.id))
                        existing.add((branch_id, node.id))
                        self.report.candidate_edges += 1
                        self.report.recognized_edges += 1


def import_source(source: str, *, name: str | None = None) -> tuple[WorkflowSpec, ImportReport]:
    return StudioImporter(name=name).import_source(source)


def import_file(path: str | Path, *, name: str | None = None) -> tuple[WorkflowSpec, ImportReport]:
    path = Path(path)
    return import_source(path.read_text(encoding="utf-8"), name=name or path.stem)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: ``python -m loom.studio.importer file.py``."""
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Import Python code into a LOOM WorkflowSpec")
    parser.add_argument("path")
    parser.add_argument("--name")
    args = parser.parse_args(argv)
    spec, report = import_file(args.path, name=args.name)
    print(json.dumps({"spec": spec.model_dump(mode="json", by_alias=True), "report": report.__dict__}, indent=2, default=lambda value: value.__dict__))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
