"""Model adapters."""
from .openai_compatible import OpenAICompatibleModel
from .scripted import ScriptedModel

__all__ = ["OpenAICompatibleModel", "ScriptedModel"]
