"""Parameterized public dev/validation tasks with deterministic checkers."""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

from .protocols import Category, Split, TaskResult

_NAMES = ("Ada", "Bao", "Cleo", "Dara", "Eli", "Faye", "Gus", "Hana")
_CITIES = ("Lima", "Oslo", "Riga", "Seoul", "Accra", "Kyoto")
_TOOLS = ("catalog.lookup", "inventory.read", "calendar.read", "metrics.query")


def _rng(task_id: str, seed: int) -> random.Random:
    # Never use Python's salted hash: task variants must replay across processes.
    return random.Random(f"loom-rsi-v0:{task_id}:{seed}")


def _seed(output: Any) -> int | None:
    value = output.get("seed") if isinstance(output, dict) else None
    return value if isinstance(value, int) and not isinstance(value, bool) else None


@dataclass(frozen=True)
class BuiltinTask:
    id: str
    split: Split
    category: Category
    difficulty: int

    def build_input(self, seed: int) -> dict[str, Any]:
        rng = _rng(self.id, seed)
        if self.category == "extraction":
            name, city = rng.choice(_NAMES), rng.choice(_CITIES)
            age = rng.randrange(18, 76)
            return {
                "task": self.id,
                "seed": seed,
                "text": f"Profile | name={name} | city={city} | age={age}",
                "schema": {"name": "string", "city": "string", "age": "integer"},
            }
        if self.category == "tool_workflow":
            tool = _TOOLS[self.difficulty % len(_TOOLS)]
            key = f"item-{rng.randrange(100, 999)}"
            value = rng.randrange(1, 100)
            return {
                "task": self.id,
                "seed": seed,
                "request": f"Read {key} with the approved capability and return its value.",
                "available_tools": list(_TOOLS),
                "environment": {tool: {key: value}},
            }
        bug = ("off_by_one", "wrong_operator", "wrong_identity")[self.difficulty % 3]
        cases = [(rng.randrange(1, 8), rng.randrange(1, 8)) for _ in range(3)]
        return {
            "task": self.id,
            "seed": seed,
            "bug": bug,
            "source": _broken_source(bug),
            "tests": [{"args": [a, b], "expected": _repair_expected(bug, a, b)} for a, b in cases],
            "allowed_patches": list(_patches(bug)),
        }

    def check(self, output: Any) -> TaskResult:
        seed = _seed(output)
        if seed is None:
            return TaskResult(False, 0.0, ("missing_or_invalid_seed",))
        expected = self.expected(seed)
        if not isinstance(output, dict):
            return TaskResult(False, 0.0, ("output_type",))
        if self.category == "extraction":
            # v0.4.1 accepts either the documented answer envelope or a flat
            # object.  Models commonly include harmless metadata (notably the
            # required seed); judge only the semantic fields.
            answer = output.get("answer") if isinstance(output.get("answer"), dict) else output
            fields = ("name", "city", "age")
            correct = sum(answer.get(field) == expected[field] for field in fields)
            errors = tuple(f"field:{field}" for field in fields if answer.get(field) != expected[field])
            return TaskResult(correct == len(fields), correct / len(fields), errors)
        if self.category == "tool_workflow":
            fields = ("tool", "key", "value")
            correct = sum(output.get(field) == expected[field] for field in fields)
            errors = tuple(f"workflow:{field}" for field in fields if output.get(field) != expected[field])
            return TaskResult(correct == len(fields), correct / len(fields), errors)
        patch = output.get("patch")
        success = patch == expected["patch"]
        return TaskResult(success, float(success), () if success else ("repair:hidden_tests",))

    def expected(self, seed: int) -> dict[str, Any]:
        payload = self.build_input(seed)
        if self.category == "extraction":
            chunks = dict(part.split("=", 1) for part in payload["text"].split(" | ")[1:])
            return {"name": chunks["name"], "city": chunks["city"], "age": int(chunks["age"])}
        if self.category == "tool_workflow":
            tool, records = next(iter(payload["environment"].items()))
            key, value = next(iter(records.items()))
            return {"tool": tool, "key": key, "value": value}
        return {"patch": _patches(payload["bug"])[0]}


def _broken_source(bug: str) -> str:
    return {
        "off_by_one": "def total(a, b): return a + b + 1",
        "wrong_operator": "def total(a, b): return a - b",
        "wrong_identity": "def total(a, b): return 0",
    }[bug]


def _repair_expected(bug: str, a: int, b: int) -> int:
    del bug
    return a + b


def _patches(bug: str) -> tuple[str, str, str]:
    correct = {
        "off_by_one": "replace `a + b + 1` with `a + b`",
        "wrong_operator": "replace `a - b` with `a + b`",
        "wrong_identity": "replace `0` with `a + b`",
    }[bug]
    return correct, "return a", "return b"


def public_tasks() -> list[BuiltinTask]:
    # dev: 7/7/6; validation: 4/3/3. Sealed adds 3/4/3.
    tasks: list[BuiltinTask] = []
    allocations = {
        "dev": (("extraction", 7), ("tool_workflow", 7), ("code_repair", 6)),
        "validation": (("extraction", 4), ("tool_workflow", 3), ("code_repair", 3)),
    }
    category_prefix = {"extraction": "extract", "tool_workflow": "tools", "code_repair": "repair"}
    for split, groups in allocations.items():
        for category, count in groups:
            for index in range(count):
                tasks.append(BuiltinTask(
                    f"{split}-{category_prefix[category]}-{index + 1:02d}", split, category, index
                ))
    return tasks
