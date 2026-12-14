"""RSI task-set v1: deterministic, parameterized tasks with graded checkers."""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

from .protocols import Category, Split, TaskResult
from .sandbox import run_patch

_NAMES = ("Ada", "Bao", "Cleo", "Dara", "Eli", "Faye", "Gus", "Hana")
_CITIES = ("Lima", "Oslo", "Riga", "Seoul", "Accra", "Kyoto")
_TIERS = ("bronze", "silver", "gold")
_MISSING = object()


def _rng(task_id: str, seed: int) -> random.Random:
    return random.Random(f"loom-rsi-v1:{task_id}:{seed}")


def _seed(output: Any) -> int | None:
    value = output.get("seed") if isinstance(output, dict) else None
    return value if isinstance(value, int) and not isinstance(value, bool) else None


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict[str, Any]
    result: dict[str, Any]


@dataclass(frozen=True)
class ToolTaskOutput:
    """Trusted executor envelope. Model text cannot manufacture this type."""
    seed: int
    answer: dict[str, Any]
    journal: tuple[ToolCall, ...]


class _BoundTool:
    def __init__(self, simulator: DeterministicToolSimulator, name: str):
        self.simulator = simulator
        self.name = name

    def call(self, **arguments: Any) -> dict[str, Any]:
        return self.simulator.call(self.name, arguments)


class DeterministicToolSimulator:
    """Constitutional read-only environment with an append-only in-memory journal."""

    tool_names = ("orders.page", "customers.get", "pricing.discount")

    def __init__(self, task_id: str, seed: int):
        self.task_id = task_id
        self.seed = seed
        self._rng = _rng(task_id, seed)
        self._target = f"ORD-{self._rng.randrange(1000, 9999)}"
        self._customer = f"CUS-{self._rng.randrange(100, 999)}"
        self._amount = self._rng.randrange(8000, 50000) / 100
        self._tier = self._rng.choice(_TIERS)
        self._calls: list[ToolCall] = []
        self._transient_seen = False

    @property
    def journal(self) -> tuple[ToolCall, ...]:
        return tuple(self._calls)

    def call(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name not in self.tool_names:
            raise ValueError("tool not allowed")
        if name == "orders.page":
            page = arguments.get("page")
            if page == 1:
                result = {"orders": [{"id": "ORD-NOISE", "customer_id": "CUS-000", "amount": 1.0}],
                          "next_page": 2}
            elif page == 2:
                result = {"orders": [{"id": self._target, "customer_id": self._customer,
                                       "amount": self._amount}], "next_page": None}
            else:
                result = {"error": "invalid_page"}
        elif name == "customers.get":
            if arguments.get("customer_id") != self._customer:
                result = {"error": "not_found"}
            elif not self._transient_seen:
                self._transient_seen = True
                result = {"error": "transient", "retryable": True}
            else:
                result = {"customer_id": self._customer, "tier": self._tier}
        else:
            amount, tier = arguments.get("amount"), arguments.get("tier")
            rates = {"bronze": 0.05, "silver": 0.10, "gold": 0.20}
            if isinstance(amount, (int, float)) and amount == self._amount and tier == self._tier:
                result = {"discount": round(amount * rates[str(tier)], 2)}
            else:
                result = {"error": "bad_dependency"}
        self._calls.append(ToolCall(name, dict(arguments), dict(result)))
        return result

    def register(self, registry: Any) -> Any:
        """Register task-bound deterministic capabilities with a workflow Registry."""
        for name in self.tool_names:
            registry.register(name, kind="tool", value=_BoundTool(self, name), side_effect="read")
        return registry

    def target_order(self) -> str:
        return self._target

    def expected(self) -> dict[str, Any]:
        rate = {"bronze": 0.05, "silver": 0.10, "gold": 0.20}[self._tier]
        return {"order_id": self._target, "customer_id": self._customer, "tier": self._tier,
                "amount": self._amount, "discount": round(self._amount * rate, 2)}


def execute_tool_plan(task_id: str, seed: int) -> ToolTaskOutput:
    simulator = DeterministicToolSimulator(task_id, seed)
    first = simulator.call("orders.page", {"page": 1})
    second = simulator.call("orders.page", {"page": first["next_page"]})
    order = next(item for item in second["orders"] if item["id"] == simulator.target_order())
    customer = simulator.call("customers.get", {"customer_id": order["customer_id"]})
    if customer.get("retryable"):
        customer = simulator.call("customers.get", {"customer_id": order["customer_id"]})
    discount = simulator.call("pricing.discount", {"amount": order["amount"], "tier": customer["tier"]})
    answer = {"order_id": order["id"], "customer_id": order["customer_id"],
              "amount": order["amount"], "tier": customer["tier"], **discount}
    return ToolTaskOutput(seed, answer, simulator.journal)


@dataclass(frozen=True)
class BuiltinTask:
    id: str
    split: Split
    category: Category
    difficulty: int

    def build_input(self, seed: int) -> dict[str, Any]:
        if self.category == "extraction":
            return self._extraction_fixture(seed)[0]
        if self.category == "tool_workflow":
            simulator = DeterministicToolSimulator(self.id, seed)
            return {"task": self.id, "seed": seed,
                    "request": (f"Find order {simulator.target_order()} across all pages, resolve its customer "
                                "tier (retry transient errors), and calculate its discount."),
                    "rules": {"retry_transient": 1, "must_use_tools": True},
                    "available_tools": list(simulator.tool_names)}
        source, visible, _ = self._repair_fixture(seed)
        return {"task": self.id, "seed": seed, "source": source, "visible_tests": visible,
                "patch_format": "unified diff against solution.py", "max_patch_bytes": 16384}

    def check(self, output: Any) -> TaskResult:
        if self.category == "tool_workflow":
            return self._check_tools(output)
        seed = _seed(output)
        if seed is None:
            return TaskResult(False, 0.0, ("missing_or_invalid_seed",))
        if self.category == "extraction":
            expected = self.expected(seed)
            answer = output.get("answer") if isinstance(output.get("answer"), dict) else output
            fields = tuple(expected)
            correct = sum(answer.get(field, _MISSING) == expected[field] for field in fields)
            hallucinated = sum(expected[field] is None and answer.get(field) is not None for field in fields)
            score = max(0.0, (correct - hallucinated) / len(fields))
            errors = [f"field:{field}" for field in fields if answer.get(field, _MISSING) != expected[field]]
            errors.extend("hallucinated_missing_field" for _ in range(hallucinated))
            return TaskResult(correct == len(fields) and not hallucinated, score, tuple(errors))
        patch = output.get("patch") if isinstance(output, dict) else None
        if not isinstance(patch, str):
            return TaskResult(False, 0.0, ("repair:patch_required",))
        _, _, hidden = self._repair_fixture(seed)
        result = run_patch(self._repair_fixture(seed)[0], patch, hidden)
        score = result.passed / result.total if result.total else 0.0
        errors = () if score == 1 else (("repair:sandbox:" + result.error,) if result.error else ("repair:hidden_tests",))
        return TaskResult(score == 1.0, score, errors)

    def expected(self, seed: int) -> dict[str, Any]:
        if self.category == "extraction":
            return self._extraction_fixture(seed)[1]
        if self.category == "tool_workflow":
            return DeterministicToolSimulator(self.id, seed).expected()
        raise ValueError("code repair has no candidate-visible expected patch")

    def _extraction_fixture(self, seed: int) -> tuple[dict[str, Any], dict[str, Any]]:
        rng = _rng(self.id, seed)
        people = rng.sample(_NAMES, 4)
        target = people[0]
        old_city, city = rng.sample(_CITIES, 2)
        weight_kg = rng.randrange(45, 91)
        joined = f"202{rng.randrange(0, 6)}-{rng.randrange(1, 13):02d}-{rng.randrange(1, 29):02d}"
        order = f"O-{rng.randrange(10000, 99999)}"
        text = (
            f"Noise: {people[1]} moved to {rng.choice(_CITIES)}; {people[2]} weighs {rng.randrange(90,180)} lb. "
            f"Target={target}. Initial city {old_city}. Order {order}, gross {weight_kg} kg. "
            f"Update: {target}'s city is now {city} (latest wins). Joined {joined}. "
            f"{people[3]} has phone +00-000; no phone was supplied for {target}."
        )
        expected = {"person.name": target, "person.city": city, "person.phone": None,
                    "order.id": order, "order.weight_kg": weight_kg,
                    "order.weight_lb": round(weight_kg * 2.20462, 2), "joined_date": joined}
        payload = {"task": self.id, "seed": seed, "text": text,
                   "rules": {"target_only": True, "latest_update_wins": True,
                             "missing": None, "kg_to_lb": 2.20462},
                   "schema": list(expected)}
        return payload, expected

    def _repair_fixture(self, seed: int) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
        del seed
        source = '''def reconcile(records, limit):
    """Return up to limit unique valid records and their total."""
    if limit < 0:
        raise ValueError("limit must be non-negative")
    seen = set()
    selected = []
    total = 0
    for record in records:
        key = record.get("id")
        amount = record.get("amount")
        if key is None or amount is None:
            continue
        if key in seen:
            selected.append(record)
            continue
        seen.add(key)
        if amount < 0:
            continue
        if len(selected) <= limit:
            selected.append(record)
            total += amount
    return {"records": selected, "total": total}
'''
        cases = [
            {"args": [[], 2], "expected": {"records": [], "total": 0}},
            {"args": [[{"id": "a", "amount": 3}], 1], "expected": {"records": [{"id": "a", "amount": 3}], "total": 3}},
            {"args": [[{"id": "a", "amount": 3}, {"id": "b", "amount": 4}], 1], "expected": {"records": [{"id": "a", "amount": 3}], "total": 3}},
            {"args": [[{"id": "a", "amount": 3}, {"id": "a", "amount": 3}], 3], "expected": {"records": [{"id": "a", "amount": 3}], "total": 3}},
            {"args": [[{"id": "x", "amount": -1}, {"id": "y", "amount": 2}], 4], "expected": {"records": [{"id": "y", "amount": 2}], "total": 2}},
            {"args": [[{"amount": 1}, {"id": "z", "amount": 0}], 2], "expected": {"records": [{"id": "z", "amount": 0}], "total": 0}},
            {"args": [[{"id": "a", "amount": 1}, {"id": "b", "amount": 2}], 0], "expected": {"records": [], "total": 0}},
            {"args": [[], -1], "expected": None, "raises": "ValueError"},
            {"args": [[{"id": "a", "amount": -1}, {"id": "a", "amount": 2}], 2], "expected": {"records": [], "total": 0}},
            {"args": [[{"id": "a", "amount": 1}, {"id": "b", "amount": 2}, {"id": "c", "amount": 3}], 2], "expected": {"records": [{"id": "a", "amount": 1}, {"id": "b", "amount": 2}], "total": 3}},
        ]
        visible = cases[:3]
        return source, visible, cases

    def _check_tools(self, output: Any) -> TaskResult:
        if not isinstance(output, ToolTaskOutput):
            return TaskResult(False, 0.0, ("workflow:untrusted_or_forged_journal",))
        expected = self.expected(output.seed)
        answer_fields = tuple(expected)
        correct_answer = sum(output.answer.get(field) == expected[field] for field in answer_fields)
        names = [call.name for call in output.journal]
        legal = (names == ["orders.page", "orders.page", "customers.get", "customers.get", "pricing.discount"]
                 and output.journal[0].arguments == {"page": 1}
                 and output.journal[1].arguments == {"page": 2}
                 and output.journal[2].result.get("retryable") is True)
        if not legal:
            return TaskResult(False, 0.0, ("workflow:journal_mismatch",))
        score = (correct_answer + len(output.journal)) / (len(answer_fields) + 5)
        return TaskResult(correct_answer == len(answer_fields), score,
                          () if correct_answer == len(answer_fields) else ("workflow:final_value",))


def public_tasks() -> list[BuiltinTask]:
    tasks: list[BuiltinTask] = []
    splits: tuple[tuple[Split, int], ...] = (("dev", 10), ("validation", 5))
    categories: tuple[tuple[Category, str], ...] = (
        ("extraction", "extract"), ("tool_workflow", "tools"), ("code_repair", "repair"))
    for split, count in splits:
        for category, prefix in categories:
            tasks.extend(BuiltinTask(f"{split}-{prefix}-{index + 1:02d}", split, category, index)
                         for index in range(count))
    return tasks
