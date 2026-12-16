"""Shared model selection contract for executable examples."""
from __future__ import annotations

import os
from collections.abc import Iterable
from typing import Any
from urllib.parse import urlsplit

from loom import ScriptedModel


def _configured_key() -> str | None:
    """Return the first non-blank configured key, without exposing it."""
    for name in ("LOOM_MODEL_API_KEY", "OPENAI_API_KEY"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return None


def real_model_enabled() -> bool:
    """Apply the shared automatic/forced real-model selection contract."""
    value = os.environ.get("LOOM_REAL_MODEL", "").strip()
    if value not in {"", "0", "1"}:
        raise RuntimeError("LOOM_REAL_MODEL must be 0 or 1")
    if value == "1" and _configured_key() is None:
        raise RuntimeError("LOOM_REAL_MODEL=1 requires LOOM_MODEL_API_KEY or OPENAI_API_KEY")
    return value == "1" or (value == "" and _configured_key() is not None)


def make_model(scripted_events: Iterable[Any], *, model_name: str | None = None,
               base_url: str | None = None) -> Any:
    """Build the configured provider model or a deterministic scripted model."""
    if real_model_enabled():
        from loom.models import OpenAICompatibleModel
        return OpenAICompatibleModel.from_env() if model_name is None and base_url is None else OpenAICompatibleModel(
            base_url=base_url or os.environ.get("LOOM_MODEL_BASE_URL", "https://api.openai.com/v1"),
            api_key=_configured_key(),
            model=model_name or os.environ.get("LOOM_MODEL", "gpt-4o-mini"),
        )
    return ScriptedModel(list(scripted_events))


def print_model_mode(model: Any) -> None:
    """Print a safe startup line containing no credentials."""
    if isinstance(model, ScriptedModel):
        print("[model] scripted (zero-key deterministic)")
        return
    url = getattr(model, "base_url", "")
    host = urlsplit(url).hostname or "unknown"
    print(f"[model] real: {getattr(model, 'model', 'unknown')} @ {host}")


def print_no_model_mode(label: str = "MCP/Skills demo, no LLM") -> None:
    print(f"[model] none ({label})")


def configured_real_model(*, model_name: str | None = None, base_url: str | None = None) -> Any:
    """Construct a provider model solely to prove configuration injection."""
    return make_model([], model_name=model_name, base_url=base_url)
