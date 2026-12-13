"""Built-in RSI v0 suite and zero-credential baseline calibration helper."""
from __future__ import annotations

import asyncio
import json
from collections import Counter
from typing import Any, cast

from loom.core import ModelRequest
from loom.models import ScriptedModel
from loom.workflow import NodeBase, WorkflowSpec

from .protocols import Task, ToolSpec
from .tasks import BuiltinTask, public_tasks

_READ_TOOLS = (
    ToolSpec("catalog.lookup", "Read an immutable catalog record"),
    ToolSpec("inventory.read", "Read an inventory snapshot"),
    ToolSpec("calendar.read", "Read calendar availability"),
    ToolSpec("metrics.query", "Query immutable experiment metrics"),
)


class BuiltinSuiteV0:
    """Forty deterministic tasks; sealed declarations load only for evaluation."""

    def __init__(self) -> None:
        self._public = tuple(public_tasks())

    def tasks(self, split: str) -> list[Task]:
        if split not in {"dev", "validation", "sealed"}:
            raise ValueError(f"unknown split: {split}")
        if split == "sealed":
            # Local import keeps sealed declarations out of normal proposer paths.
            from .sealed.tasks import sealed_tasks
            return cast(list[Task], list(sealed_tasks()))
        return cast(list[Task], [task for task in self._public if task.split == split])

    def allowed_tools(self) -> list[ToolSpec]:
        return list(_READ_TOOLS)

    def seed_specs(self) -> list[WorkflowSpec]:
        prompts = (
            "Return concise structured output and preserve requested types.",
            "Plan first; use only approved read tools; then report final state.",
            "Diagnose the smallest code defect and select one allowed patch.",
            "Validate every output field before returning.",
        )
        return [
            WorkflowSpec(
                name=f"rsi_seed_{index + 1}",
                description="Hand-designed RSI v0 calibration seed",
                metadata={"tags": ["rsi", "seed"]},
                nodes=[NodeBase(id="answer", type="llm", config={
                    "model": {"name": "scripted"}, "prompt": {"user": prompt}
                })],
                entry="answer",
            )
            for index, prompt in enumerate(prompts)
        ]

    def composition(self) -> dict[str, dict[str, int]]:
        return {
            split: dict(Counter(task.category for task in self.tasks(split)))
            for split in ("dev", "validation", "sealed")
        }


def scripted_baseline_output(task: Task, seed: int) -> dict[str, Any]:
    """Deterministic calibration policy: deliberately solves 24/40 tasks (60%)."""
    if not isinstance(task, BuiltinTask):
        raise TypeError("builtin baseline only supports BuiltinTask")
    ordinal = int(task.id.rsplit("-", 1)[1])
    # Fixed difficulty bands yield 8 successes per category across the declared splits:
    # dev 4 + validation 2 + sealed 2. This is a calibration policy, not a judge.
    solved = ordinal <= {"dev": 4, "validation": 2, "sealed": 2}[task.split]
    if solved:
        expected = task.expected(seed)
        if task.category == "extraction":
            return {"seed": seed, "answer": expected}
        return {"seed": seed, **expected}
    if task.category == "extraction":
        return {"seed": seed, "answer": {}}
    if task.category == "tool_workflow":
        return {"seed": seed, "tool": "", "key": "", "value": None}
    return {"seed": seed, "patch": "no-op"}


async def _calibrate(suite: BuiltinSuiteV0, seed: int) -> dict[str, Any]:
    tasks = [task for split in ("dev", "validation", "sealed") for task in suite.tasks(split)]
    scripted = [json.dumps(scripted_baseline_output(task, seed), sort_keys=True) for task in tasks]
    model = ScriptedModel(scripted)
    rows = []
    for task in tasks:
        events = [event async for event in model.complete(ModelRequest([
            {"role": "user", "content": json.dumps(task.build_input(seed), sort_keys=True)}
        ]))]
        output = json.loads(events[0].text)
        result = task.check(output)
        rows.append((task.split, task.id, result.success, result.score))
    successes = sum(row[2] for row in rows)
    return {
        "successes": successes, "total": len(rows), "success_rate": successes / len(rows),
        "model_calls": len(model.calls), "rows": rows,
    }


def calibrate_scripted_baseline(suite: BuiltinSuiteV0 | None = None, seed: int = 17) -> dict[str, Any]:
    """Run all tasks through ScriptedModel without credentials or external calls."""
    return asyncio.run(_calibrate(suite or BuiltinSuiteV0(), seed))
