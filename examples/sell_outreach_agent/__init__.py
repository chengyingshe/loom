"""Sell outreach agent: targeted source discovery and draft preparation."""
from .sell_outreach_agent import (
    SearchResult,
    SellOutreachAgent,
    SourceAdapter,
    SourceAdapterRegistry,
    compliance_gate,
    dedupe_and_score,
    extract_entities,
    generate_drafts,
    plan_queries,
    search_fixture,
    synthesize_report,
)

__all__ = [
    "SearchResult",
    "SellOutreachAgent",
    "SourceAdapter",
    "SourceAdapterRegistry",
    "compliance_gate",
    "dedupe_and_score",
    "extract_entities",
    "generate_drafts",
    "plan_queries",
    "search_fixture",
    "synthesize_report",
]
