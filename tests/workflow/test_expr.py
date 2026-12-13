import pytest

from loom.workflow.expr import compile_expr


def test_expression_evaluates():
    assert compile_expr("len(state.items) > 1 and lower(state.kind) == 'x'").evaluate(state={"items":[1,2],"kind":"X"}, inputs={}, node={}) is True

def test_expression_rejects_code():
    for source in ["__import__('os')", "state.__class__", "state.items[0]", "open('x')"]:
        with pytest.raises(ValueError): compile_expr(source)
