"""Executable-spec contract: example 03 runs with zero keys and reports failures."""
from __future__ import annotations

import asyncio
from importlib import import_module

import pytest

from loom import ScriptedModel

example = import_module("examples.03_research_workflow")


@pytest.fixture(autouse=True)
def _forced_scripted_env(monkeypatch):
    monkeypatch.setenv("LOOM_REAL_MODEL", "0")
    monkeypatch.delenv("LOOM_MODEL_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


def test_zero_key_scripted_run_pauses_for_human(capsys):
    asyncio.run(example.main())
    out = capsys.readouterr().out
    assert "paused run" in out
    assert "failed" not in out


def test_failed_run_prints_stop_reason(monkeypatch, capsys):
    monkeypatch.setattr(example, "make_model", lambda events: ScriptedModel([]))
    asyncio.run(example.main())
    out = capsys.readouterr().out
    assert "failed run" in out
    assert "model_exhausted" in out
