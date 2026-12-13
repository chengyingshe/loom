from __future__ import annotations

import subprocess
import sys

import pytest

from loom.extensions.rsi.suites import (
    BuiltinSuiteV0,
    calibrate_scripted_baseline,
    scripted_baseline_output,
)


def test_suite_has_exact_split_counts():
    suite = BuiltinSuiteV0()
    assert {split: len(suite.tasks(split)) for split in ("dev", "validation", "sealed")} == {
        "dev": 20, "validation": 10, "sealed": 10
    }


def test_suite_has_exact_category_counts():
    suite = BuiltinSuiteV0()
    totals = {category: 0 for category in ("extraction", "tool_workflow", "code_repair")}
    for split in ("dev", "validation", "sealed"):
        for category, count in suite.composition()[split].items():
            totals[category] += count
    assert totals == {"extraction": 14, "tool_workflow": 14, "code_repair": 12}


def test_split_composition_is_preregistered():
    assert BuiltinSuiteV0().composition() == {
        "dev": {"extraction": 7, "tool_workflow": 7, "code_repair": 6},
        "validation": {"extraction": 4, "tool_workflow": 3, "code_repair": 3},
        "sealed": {"extraction": 3, "tool_workflow": 4, "code_repair": 3},
    }


def test_parameterized_variants_are_deterministic_and_change():
    task = BuiltinSuiteV0().tasks("dev")[0]
    assert task.build_input(4) == task.build_input(4)
    assert task.build_input(4) != task.build_input(5)


def test_variants_replay_across_processes():
    code = "from loom.extensions.rsi.suites import BuiltinSuiteV0; import json; print(json.dumps(BuiltinSuiteV0().tasks('dev')[0].build_input(41), sort_keys=True))"
    first = subprocess.check_output([sys.executable, "-c", code], text=True)
    second = subprocess.check_output([sys.executable, "-c", code], text=True)
    assert first == second

@pytest.mark.parametrize("category", ["extraction", "tool_workflow", "code_repair"])
def test_deterministic_checker_accepts_correct_output(category):
    task = next(task for task in BuiltinSuiteV0().tasks("dev") if task.category == category)
    result = task.check(scripted_baseline_output(task, 3))
    assert 0 <= result.score <= 1
    # The first task in each category is in the baseline's solved range.
    assert result.success and result.score == 1


def test_checker_rejects_invalid_output_with_categories():
    task = BuiltinSuiteV0().tasks("dev")[0]
    result = task.check({"answer": {}})
    assert not result.success and result.score == 0 and result.error_categories


def test_partial_extraction_score_is_field_level():
    task = BuiltinSuiteV0().tasks("dev")[0]
    expected = task.expected(9)
    result = task.check({"seed": 9, "answer": {"name": expected["name"]}})
    assert not result.success and result.score == pytest.approx(1 / 3)
    assert set(result.error_categories) == {"field:city", "field:age"}


def test_allowed_tools_are_read_only_and_unique():
    tools = BuiltinSuiteV0().allowed_tools()
    assert tools and len({tool.name for tool in tools}) == len(tools)
    assert all(tool.side_effect == "read" for tool in tools)


def test_four_manual_seed_specs_validate():
    specs = BuiltinSuiteV0().seed_specs()
    assert len(specs) == 4 and len({spec.name for spec in specs}) == 4
    assert all(not spec.validate().errors for spec in specs)


def test_sealed_module_is_lazy_and_separate():
    code = "from loom.extensions.rsi.suites import BuiltinSuiteV0; BuiltinSuiteV0().tasks('dev'); import sys; print('loom.extensions.rsi.suites.sealed.tasks' in sys.modules)"
    assert subprocess.check_output([sys.executable, "-c", code], text=True).strip() == "False"


def test_scripted_baseline_is_calibrated():
    result = calibrate_scripted_baseline(seed=17)
    assert result["total"] == 40
    assert result["successes"] == 24
    assert result["model_calls"] == 40
    assert result["success_rate"] == pytest.approx(0.6)
    assert 0.4 <= result["success_rate"] <= 0.7


def test_unknown_split_rejected():
    with pytest.raises(ValueError, match="unknown split"):
        BuiltinSuiteV0().tasks("train")
