"""Thin compatibility entry; the complete application lives in the package."""
from sell_outreach_agent.sell_outreach_agent import main

if __name__ == "__main__":
    raise SystemExit(main())
