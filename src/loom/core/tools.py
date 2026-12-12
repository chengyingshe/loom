"""Tool contract and signature-derived JSON schema."""
import inspect
from dataclasses import dataclass
from typing import Any, Callable, get_type_hints

@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    function: Callable[..., Any]
    side_effect: str = "read"
    requires_approval: bool = False
    idempotent: bool = False
    schema: dict[str, Any] | None = None

    async def call(self, **kwargs: Any) -> Any:
        result = self.function(**kwargs)
        return await result if inspect.isawaitable(result) else result

def tool(*, side_effect: str = "read", name: str | None = None, requires_approval: bool = False, idempotent: bool = False):
    def decorate(fn: Callable[..., Any]) -> Tool:
        hints = get_type_hints(fn)
        properties: dict[str, Any] = {}
        required = []
        for param in inspect.signature(fn).parameters.values():
            annotation = hints.get(param.name, Any)
            properties[param.name] = {"type": _json_type(annotation)}
            if param.default is inspect.Parameter.empty:
                required.append(param.name)
        schema = {"type": "object", "properties": properties, "required": required}
        return Tool(name=name or fn.__name__, description=inspect.getdoc(fn) or "", function=fn, side_effect=side_effect, requires_approval=requires_approval, idempotent=idempotent, schema=schema)
    return decorate

def _json_type(annotation: Any) -> str:
    origin = getattr(annotation, "__origin__", None)
    if annotation is str: return "string"
    if annotation is int: return "integer"
    if annotation is float: return "number"
    if annotation is bool: return "boolean"
    if origin is list: return "array"
    if origin is dict: return "object"
    return "string"
