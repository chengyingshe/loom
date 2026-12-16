"""Approval example keeps policy scenarios deterministic with real-model config."""
from __future__ import annotations

import asyncio
from importlib import import_module


def test_approval_scenarios_ignore_real_model_selection(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("LOOM_REAL_MODEL", "1")
    monkeypatch.setenv("LOOM_MODEL_API_KEY", "test-key")
    monkeypatch.setenv("LOOM_MODEL_BASE_URL", "https://example.invalid/v1")
    example = import_module("examples.02_approval_agent")
    example.executed.clear()

    asyncio.run(example.main())

    out = capsys.readouterr().out
    assert "[model] scripted (zero-key deterministic)" in out
    assert "validated_args:" in out
    assert "rejected: The write was rejected." in out
    assert "explore:" in out
