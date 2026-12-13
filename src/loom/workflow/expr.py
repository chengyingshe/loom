"""Restricted, deterministic expression compiler."""
import ast
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

FUNCTIONS: dict[str, Callable[..., Any]] = {
    "len": len, "abs": abs, "min": min, "max": max, "round": round,
    "lower": lambda x: x.lower(), "upper": lambda x: x.upper(),
    "contains": lambda x, y: y in x, "startswith": lambda x, y: x.startswith(y),
    "endswith": lambda x, y: x.endswith(y), "is_empty": lambda x: x is None or len(x) == 0,
    "coalesce": lambda *xs: next((x for x in xs if x is not None), None),
}
_ALLOWED_NODES = (ast.Expression, ast.BoolOp, ast.BinOp, ast.UnaryOp, ast.Compare,
                  ast.Call, ast.Name, ast.Attribute, ast.Constant, ast.List,
                  ast.And, ast.Or, ast.Not, ast.USub, ast.Add, ast.Sub, ast.Mult,
                  ast.Div, ast.Mod, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
                  ast.In, ast.NotIn, ast.Load)

@dataclass(frozen=True)
class CompiledExpr:
    source: str
    tree: ast.Expression
    def evaluate(self, *, state: dict, inputs: dict, node: dict) -> Any:
        return _eval(self.tree.body, {"state": state, "inputs": inputs, "node": node})

def compile_expr(source: str) -> CompiledExpr:
    if len(source) > 4096: raise ValueError("expression exceeds 4096 characters")
    try: tree = ast.parse(source, mode="eval")
    except SyntaxError as exc: raise ValueError(f"invalid expression at column {exc.offset}: {exc.msg}") from exc
    for n in ast.walk(tree):
        if not isinstance(n, _ALLOWED_NODES): raise ValueError(f"expression construct is not allowed: {type(n).__name__}")
        if isinstance(n, ast.Attribute) and n.attr.startswith("_"): raise ValueError("dunder/private attributes are forbidden")
        if isinstance(n, ast.Name) and n.id not in {"state", "inputs", "node", *FUNCTIONS}: raise ValueError(f"name is not allowed: {n.id}")
        if isinstance(n, ast.Call) and (not isinstance(n.func, ast.Name) or n.func.id not in FUNCTIONS): raise ValueError("only approved pure functions may be called")
        if isinstance(n, ast.Subscript): raise ValueError("indexing and slicing are forbidden")
    return CompiledExpr(source, tree,)

def _contains(container, item) -> bool:
    if not isinstance(container, (str, list, tuple, set, frozenset, dict)):
        return False
    try:
        return item in container
    except TypeError:
        return False

def _eval(n: ast.AST, env: dict[str, Any]) -> Any:
    if isinstance(n, ast.Constant): return n.value
    if isinstance(n, ast.List): return [_eval(x, env) for x in n.elts]
    if isinstance(n, ast.Name): return env.get(n.id, FUNCTIONS.get(n.id))
    if isinstance(n, ast.Attribute):
        obj = _eval(n.value, env)
        return obj.get(n.attr) if isinstance(obj, dict) else getattr(obj, n.attr)
    if isinstance(n, ast.Call): return FUNCTIONS[n.func.id](*[_eval(x, env) for x in n.args])
    if isinstance(n, ast.UnaryOp): return (not _eval(n.operand, env)) if isinstance(n.op, ast.Not) else -_eval(n.operand, env)
    if isinstance(n, ast.BoolOp):
        vals = [_eval(x, env) for x in n.values]
        return all(vals) if isinstance(n.op, ast.And) else any(vals)
    if isinstance(n, ast.BinOp):
        a, b = _eval(n.left, env), _eval(n.right, env)
        return {ast.Add: lambda: a+b, ast.Sub: lambda: a-b, ast.Mult: lambda: a*b, ast.Div: lambda: a/b, ast.Mod: lambda: a%b}[type(n.op)]()
    if isinstance(n, ast.Compare):
        a = _eval(n.left, env)
        for op, rhs in zip(n.ops, n.comparators):
            b = _eval(rhs, env)
            if isinstance(op, ast.In):
                ok = _contains(b, a)
            elif isinstance(op, ast.NotIn):
                ok = not _contains(b, a)
            else:
                ok = {ast.Eq:a==b, ast.NotEq:a!=b, ast.Lt:a<b, ast.LtE:a<=b, ast.Gt:a>b, ast.GtE:a>=b}[type(op)]
            if not ok: return False
            a = b
        return True
    raise ValueError(f"cannot evaluate {type(n).__name__}")
