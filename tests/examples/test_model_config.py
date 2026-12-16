from __future__ import annotations

import pytest

from examples.model_config import make_model, real_model_enabled
from loom.models import OpenAICompatibleModel


def test_default_is_scripted_without_credentials(monkeypatch):
    monkeypatch.delenv("LOOM_REAL_MODEL", raising=False)
    monkeypatch.delenv("LOOM_MODEL_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("LOOM_API_KEY", "")
    assert not real_model_enabled()
    assert type(make_model([])).__name__ == "ScriptedModel"


def test_key_auto_selects_real_model(monkeypatch):
    monkeypatch.delenv("LOOM_REAL_MODEL", raising=False)
    monkeypatch.setenv("LOOM_MODEL_API_KEY", "test-secret")
    monkeypatch.setenv("LOOM_MODEL_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("LOOM_MODEL", "auto-model")
    model = make_model([])
    assert isinstance(model, OpenAICompatibleModel)
    assert model.base_url == "https://example.test/v1"
    assert model.model == "auto-model"


def test_blank_mode_and_whitespace_key_are_scripted(monkeypatch):
    monkeypatch.setenv("LOOM_REAL_MODEL", "")
    monkeypatch.setenv("LOOM_MODEL_API_KEY", "   ")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("LOOM_API_KEY", "")
    assert type(make_model([])).__name__ == "ScriptedModel"


def test_zero_forces_scripted_with_key(monkeypatch):
    monkeypatch.setenv("LOOM_REAL_MODEL", "0")
    monkeypatch.setenv("LOOM_MODEL_API_KEY", "test-secret")
    assert type(make_model([])).__name__ == "ScriptedModel"


def test_one_requires_key(monkeypatch):
    monkeypatch.setenv("LOOM_REAL_MODEL", "1")
    monkeypatch.delenv("LOOM_MODEL_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("LOOM_API_KEY", "")
    with pytest.raises(RuntimeError, match="requires"):
        make_model([])


def test_invalid_mode_rejected(monkeypatch):
    monkeypatch.setenv("LOOM_REAL_MODEL", "yes")
    with pytest.raises(RuntimeError, match="0 or 1"):
        make_model([])


def test_one_injects_compatible_model_without_call(monkeypatch):
    monkeypatch.setenv("LOOM_REAL_MODEL", "1")
    monkeypatch.setenv("LOOM_MODEL_API_KEY", "test-secret")
    monkeypatch.setenv("LOOM_MODEL_BASE_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setenv("LOOM_MODEL", "test-model")
    model = make_model([])
    assert isinstance(model, OpenAICompatibleModel)
    assert model.model == "test-model"
    assert model.base_url == "http://127.0.0.1:9/v1"
    assert model.api_key == "test-secret"
