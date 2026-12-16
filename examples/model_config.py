"""Shared model selection contract for executable examples."""
from __future__ import annotations

import os
from collections.abc import Iterable
from typing import Any
from urllib.parse import urlsplit

from loom import ScriptedModel


def real_model_enabled() -> bool:
    """Validate LOOM_REAL_MODEL and return whether provider calls are enabled."""
    value = os.environ.get("LOOM_REAL_MODEL")
    if value is None:
        return False
    if value not in {"0", "1"}:
        raise RuntimeError("LOOM_REAL_MODEL must be 0 or 1")
    if value == "1" and not (os.environ.get("LOOM_MODEL_API_KEY") or os.environ.get("OPENAI_API_KEY")):
        raise RuntimeError("LOOM_REAL_MODEL=1 requires LOOM_MODEL_API_KEY or OPENAI_API_KEY")
    return value == "1"


def make_model(scripted_events: Iterable[Any], *, model_name: str | None = None,
               base_url: str | None = None) -> Any:
    """Build the configured provider model or a deterministic scripted model."""
    if real_model_enabled():
        from loom.models import OpenAICompatibleModel
        return OpenAICompatibleModel(
            base_url=base_url or os.environ.get("LOOM_MODEL_BASE_URL", "https://api.openai.com/v1"),
            api_key=os.environ.get("LOOM_MODEL_API_KEY") or os.environ.get("OPENAI_API_KEY"),
            model=model_name or os.environ.get("LOOM_MODEL", "gpt-4o-mini"),
        )
    return ScriptedModel(list(scripted_events))


def print_model_mode(model: Any) -> None:
    """Print a safe startup line containing no credentials."""
    if isinstance(model, ScriptedModel):
        print("model_mode: scripted/none")
        return
    url = getattr(model, "base_url", "")
    host = urlsplit(url).hostname or "unknown"
    print(f"model_mode: {getattr(model, 'model', 'unknown')}@{host}")


def configured_real_model(*, model_name: str | None = None, base_url: str | None = None) -> Any:
    """Construct a provider model solely to prove configuration injection."""
    return make_model([], model_name=model_name, base_url=base_url)
