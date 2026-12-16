from __future__ import annotations

import asyncio
from importlib import import_module

from loom.models import OpenAICompatibleModel

build_workflow = import_module("examples.03_research_workflow").build_workflow


def test_research_workflow_uses_injected_openai_transport():
    calls: list[dict] = []

    def transport(url, payload, key):
        calls.append(payload)
        return {
            "choices": [{"message": {"content": "mock-real-plan"}}],
            "usage": {"prompt_tokens": 2, "completion_tokens": 3},
        }

    model = OpenAICompatibleModel(
        base_url="https://example.test/v1", api_key="fake-key", model="fake-model",
        transport=transport,
    )
    result = asyncio.run(build_workflow().run({"topic": "injection"}, model=model))

    assert len(calls) == 2
    assert [payload["model"] for payload in calls] == ["fake-model", "fake-model"]
    assert result.status == "paused"
    assert result.outputs["plan"]["text"] == "mock-real-plan"
    assert result.outputs["write"]["text"] == "mock-real-plan"
