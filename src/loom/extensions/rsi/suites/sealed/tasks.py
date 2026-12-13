"""Sealed v0 task declarations, physically separate from proposer-visible tasks."""
from __future__ import annotations

from ..tasks import BuiltinTask


def sealed_tasks() -> list[BuiltinTask]:
    groups = (("extraction", "extract", 3), ("tool_workflow", "tools", 4), ("code_repair", "repair", 3))
    return [
        BuiltinTask(f"sealed-{prefix}-{index + 1:02d}", "sealed", category, index + 7)
        for category, prefix, count in groups
        for index in range(count)
    ]
