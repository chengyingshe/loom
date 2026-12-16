"""Thin entry point for the sell outreach agent example."""

try:  # Package invocation: ``python -m examples.07_sell_outreach``.
    from examples.sell_outreach_agent.sell_outreach_agent import main
except ModuleNotFoundError:  # Script invocation: ``python examples/07_sell_outreach.py``.
    from sell_outreach_agent.sell_outreach_agent import main

if __name__ == "__main__":
    raise SystemExit(main())
