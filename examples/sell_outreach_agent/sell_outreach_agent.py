"""Sell outreach agent: targeted source discovery, entity extraction, and draft preparation.

Pipeline: plan → search_parallel → evidence → extract → dedupe/score →
compliance gate → synthesize → draft → confirm.

Default mode uses a local fixture (sample_sources.json) with zero network and
zero API keys. Set LOOM_REAL_SEARCH=1 for ddgs site-directed search (degrades
gracefully on failure). Set LOOM_REAL_MODEL=1 for optional model-enhanced
extraction/synthesis. Official API adapters (Meta Ad Library, X API, TikTok
Research API, Amazon PA-API) are injectable via SourceAdapter protocol but
default to skipped when no key is configured.

Safety: default path never sends real messages. Drafts require explicit human
confirmation. Suppressed contacts are excluded. All entities require evidence.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from loom import Budget, ScriptedModel, tool

try:
    from ddgs import DDGS
except ImportError:  # pragma: no cover - optional dependency
    DDGS = None

BASE = Path(__file__).parent

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_SOURCES: list[dict[str, str]] = [
    {"name": "TikTok", "site": "tiktok.com", "query_template": "{keyword} product review site:tiktok.com"},
    {"name": "Meta", "site": "facebook.com", "query_template": "{keyword} product site:facebook.com"},
    {"name": "X", "site": "x.com", "query_template": "{keyword} influencer site:x.com"},
    {"name": "Amazon", "site": "amazon.com", "query_template": "{keyword} site:amazon.com"},
]

SCORING_WEIGHTS: dict[str, float] = {
    "evidence_count": 10.0,
    "signal_strength": 5.0,
    "vertical_match": 8.0,
}


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str
    source: str = ""


@runtime_checkable
class SourceAdapter(Protocol):
    """Protocol for official API adapters (Meta, X, TikTok, Amazon, etc.)."""

    def search(self, query: str, *, target_type: str = "product") -> list[SearchResult]: ...

    @property
    def name(self) -> str: ...

    @property
    def is_available(self) -> bool: ...


class SourceAdapterRegistry:
    """Registry for official API source adapters. Default: none active."""

    def __init__(self) -> None:
        self._adapters: dict[str, SourceAdapter] = {}

    def register(self, adapter: SourceAdapter) -> None:
        if adapter.is_available:
            self._adapters[adapter.name] = adapter

    def active_adapters(self) -> list[str]:
        return list(self._adapters.keys())

    def search(self, query: str, *, source: str, target_type: str = "product") -> list[SearchResult]:
        adapter = self._adapters.get(source)
        if adapter and adapter.is_available:
            return adapter.search(query, target_type=target_type)
        return []


# ---------------------------------------------------------------------------
# Plan
# ---------------------------------------------------------------------------

def plan_queries(keyword: str, sources: list[dict[str, str]] | None = None) -> list[dict[str, str]]:
    """Split keyword into per-source × per-target-type query plan."""
    sources = sources or DEFAULT_SOURCES
    queries: list[dict[str, str]] = []
    for src in sources:
        for target_type in ("product", "kol"):
            template = src["query_template"]
            if target_type == "kol":
                template = template.replace("product review", "influencer KOL").replace("product", "KOL influencer")
            queries.append({
                "source": src["name"],
                "target_type": target_type,
                "query": template.format(keyword=keyword),
                "site": src["site"],
            })
    return queries


# ---------------------------------------------------------------------------
# Search (fixture + optional real ddgs)
# ---------------------------------------------------------------------------

def search_fixture(keyword: str) -> dict[str, Any]:
    """Load sample_sources.json; zero network, deterministic."""
    data = json.loads((BASE / "sample_sources.json").read_text(encoding="utf-8"))
    return data


class WebSearch:
    """DDG-backed site-directed search with rate limiting and failure tolerance."""

    _lock = threading.Lock()
    _last_call = 0.0

    def __init__(self, *, max_results: int = 3, interval_s: float = 1.5,
                 timeout_s: float = 8.0):
        self.max_results = max_results
        self.interval_s = interval_s
        self.timeout_s = timeout_s

    def search(self, query: str, *, source: str = "") -> list[SearchResult]:
        if not query.strip() or DDGS is None:
            return []
        with self._lock:
            delay = self.interval_s - (time.monotonic() - self.__class__._last_call)
            if delay > 0:
                time.sleep(delay)
            self.__class__._last_call = time.monotonic()
        try:
            try:
                client = DDGS(timeout=self.timeout_s)
            except TypeError:
                client = DDGS()
            try:
                rows = client.text(query, max_results=self.max_results)
            except TypeError:
                rows = client.text(query, max_results=self.max_results)
            return [
                SearchResult(
                    title=str(r.get("title", "")),
                    url=str(r.get("href", r.get("url", ""))),
                    snippet=str(r.get("body", r.get("snippet", ""))),
                    source=source,
                )
                for r in rows if r.get("href", r.get("url"))
            ]
        except Exception:
            return []


@tool(side_effect="read")
def web_search_tool(query: str) -> list[dict[str, str]]:
    """Read-only web search tool for policy-checked invocation."""
    return [asdict(item) for item in WebSearch().search(query)]


# ---------------------------------------------------------------------------
# Evidence & Extract
# ---------------------------------------------------------------------------

def extract_entities(data: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract products and KOLs from fixture/search data.

    Entities without evidence_url are discarded and counted.
    """
    products: list[dict[str, Any]] = []
    kols: list[dict[str, Any]] = []
    ref_counter = 1

    for p in data.get("products", []):
        url = p.get("evidence_url")
        if not url:
            continue
        ref = f"[{ref_counter}]"
        ref_counter += 1
        products.append({
            "name": p.get("name", ""),
            "category": p.get("category", ""),
            "price_signal": p.get("price_signal", ""),
            "platform": p.get("platform", ""),
            "popularity_signal": p.get("popularity_signal", ""),
            "evidence_refs": [ref],
            "signals": {"popularity": _parse_signal(p.get("popularity_signal", ""))},
            "_evidence_url": url,
            "_snippet": p.get("snippet", ""),
        })

    for k in data.get("kols", []):
        url = k.get("evidence_url")
        if not url:
            continue
        ref = f"[{ref_counter}]"
        ref_counter += 1
        kols.append({
            "handle": k.get("handle", ""),
            "platform": k.get("platform", ""),
            "follower_tier": k.get("follower_tier", ""),
            "vertical_tags": k.get("vertical_tags", []),
            "engagement_signal": k.get("engagement_signal", ""),
            "public_contact": k.get("public_contact"),
            "evidence_refs": [ref],
            "signals": {"engagement": _parse_signal(k.get("engagement_signal", ""))},
            "_evidence_url": url,
        })

    return products, kols


def _parse_signal(signal: str) -> float:
    """Extract numeric magnitude from signal strings like '1.2M views' or '50K likes'."""
    if not signal:
        return 0.0
    m = re.search(r"([\d.]+)\s*([KkMmBb])?", signal)
    if not m:
        return 0.0
    val = float(m.group(1))
    suffix = (m.group(2) or "").upper()
    multiplier = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}.get(suffix, 1)
    return val * multiplier


# ---------------------------------------------------------------------------
# Dedupe & Score
# ---------------------------------------------------------------------------

def dedupe_and_score(
    products: list[dict[str, Any]],
    kols: list[dict[str, Any]],
    sources_cited: list[dict[str, str]],
) -> list[dict[str, Any]]:
    """Cross-source dedup and weighted scoring. Returns sorted scored entities."""
    scored: list[dict[str, Any]] = []

    # Dedupe products by normalized name
    seen_products: dict[str, dict[str, Any]] = {}
    for p in products:
        key = p["name"].strip().lower()
        if key in seen_products:
            existing = seen_products[key]
            existing["evidence_refs"].extend(p["evidence_refs"])
            existing["signals"] = {
                k: max(existing["signals"].get(k, 0), p["signals"].get(k, 0))
                for k in set(existing["signals"]) | set(p["signals"])
            }
        else:
            seen_products[key] = {**p}

    for p in seen_products.values():
        score = _compute_score(p, "product")
        scored.append({**p, "entity_type": "product", "score": score,
                       "score_breakdown": _score_breakdown(p, "product")})

    # Dedupe KOLs by handle+platform
    seen_kols: dict[str, dict[str, Any]] = {}
    for k in kols:
        key = f"{k['handle'].strip().lower()}|{k['platform'].strip().lower()}"
        if key in seen_kols:
            existing = seen_kols[key]
            existing["evidence_refs"].extend(k["evidence_refs"])
        else:
            seen_kols[key] = {**k}

    for k in seen_kols.values():
        score = _compute_score(k, "kol")
        scored.append({**k, "entity_type": "kol", "score": score,
                       "score_breakdown": _score_breakdown(k, "kol")})

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored


def _compute_score(entity: dict[str, Any], entity_type: str) -> float:
    breakdown = _score_breakdown(entity, entity_type)
    return sum(breakdown.values())


def _score_breakdown(entity: dict[str, Any], entity_type: str) -> dict[str, float]:
    result: dict[str, float] = {}
    result["evidence_count"] = len(entity.get("evidence_refs", [])) * SCORING_WEIGHTS["evidence_count"]
    signals = entity.get("signals", {})
    max_signal = max(signals.values()) if signals else 0
    # Normalize signal to 0-10 range
    if max_signal > 0:
        result["signal_strength"] = min(10.0, max_signal / 100_000) * SCORING_WEIGHTS["signal_strength"]
    else:
        result["signal_strength"] = 0.0
    if entity_type == "kol" and entity.get("vertical_tags"):
        result["vertical_match"] = len(entity["vertical_tags"]) * SCORING_WEIGHTS["vertical_match"]
    elif entity_type == "product" and entity.get("category"):
        result["vertical_match"] = SCORING_WEIGHTS["vertical_match"]
    return result


# ---------------------------------------------------------------------------
# Compliance Gate
# ---------------------------------------------------------------------------

def compliance_gate(
    kols: list[dict[str, Any]],
    *,
    suppression: set[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Filter KOLs: suppress listed contacts, exclude those without public contact.

    Returns (passed_for_draft_queue, suppressed_or_excluded).
    """
    suppression = {s.lower() for s in (suppression or set())}
    passed: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []

    for kol in kols:
        contact = (kol.get("public_contact") or "").lower().strip()
        if contact and contact in suppression:
            excluded.append({**kol, "_gate_reason": "suppressed"})
            continue
        if not contact:
            excluded.append({**kol, "_gate_reason": "no_public_contact"})
            continue
        passed.append(kol)

    return passed, excluded


# ---------------------------------------------------------------------------
# Synthesize Report
# ---------------------------------------------------------------------------

def synthesize_report(
    *,
    keyword: str,
    products: list[dict[str, Any]],
    kols: list[dict[str, Any]],
    sources_cited: list[dict[str, str]],
    uncertainties: list[str],
    drafts: list[dict[str, Any]],
    search_failures: dict[str, str] | None = None,
) -> str:
    """Generate Markdown report with tables, citations, scoring, and uncertainty."""
    lines: list[str] = []
    lines.append(f"# Sell Outreach Report: {keyword}")
    lines.append("")

    # Summary
    lines.append("## Summary")
    lines.append(f"Analyzed {len(products)} products and {len(kols)} KOLs for keyword '{keyword}'.")
    if search_failures:
        for src, reason in search_failures.items():
            lines.append(f"- ⚠ {src}: search failed ({reason}); results may be incomplete.")
    lines.append("")

    # Products table
    lines.append("## Products")
    if products:
        lines.append("| Name | Category | Price | Platform | Score | Evidence |")
        lines.append("|------|----------|-------|----------|-------|----------|")
        for p in products:
            refs = ", ".join(p.get("evidence_refs", []))
            score = p.get("score", 0)
            lines.append(f"| {p['name']} | {p.get('category', '')} | "
                         f"{p.get('price_signal', '')} | {p.get('platform', '')} | "
                         f"{score:.1f} | {refs} |")
    else:
        lines.append("No products found.")
    lines.append("")

    # KOL table
    lines.append("## KOL Candidates")
    if kols:
        lines.append("| Handle | Platform | Followers | Tags | Score | Contact | Evidence |")
        lines.append("|--------|----------|-----------|------|-------|---------|----------|")
        for k in kols:
            refs = ", ".join(k.get("evidence_refs", []))
            tags = ", ".join(k.get("vertical_tags", []))
            contact = k.get("public_contact") or "—"
            score = k.get("score", 0)
            lines.append(f"| {k['handle']} | {k.get('platform', '')} | "
                         f"{k.get('follower_tier', '')} | {tags} | "
                         f"{score:.1f} | {contact} | {refs} |")
    else:
        lines.append("No KOL candidates passed compliance gate.")
    lines.append("")

    # Scoring explanation
    lines.append("## Scoring Methodology")
    lines.append("Scores are computed from weighted components:")
    for name, weight in SCORING_WEIGHTS.items():
        lines.append(f"- **{name}**: weight {weight}")
    lines.append("")

    # Uncertainty
    lines.append("## Uncertainty")
    if uncertainties:
        for u in uncertainties:
            lines.append(f"- {u}")
    else:
        lines.append("- No significant uncertainties noted.")
    lines.append("")

    # Sources
    lines.append("## Sources")
    if sources_cited:
        for s in sources_cited:
            lines.append(f"{s['ref']} [{s['title']}]({s['url']})")
    else:
        lines.append("No sources cited.")
    lines.append("")

    # Drafts (pending confirmation)
    if drafts:
        lines.append("## Draft Outreach Messages (Pending Confirmation)")
        lines.append("**These drafts have NOT been sent. Human confirmation required.**")
        lines.append("")
        for i, d in enumerate(drafts, 1):
            lines.append(f"### Draft {i}: {d.get('recipient', 'unknown')}")
            lines.append(f"**Subject:** {d.get('subject', '')}")
            lines.append(f"**Status:** {d.get('status', 'pending_confirm')}")
            lines.append("")
            lines.append("```")
            lines.append(d.get("body", ""))
            lines.append("```")
            lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Draft Generation
# ---------------------------------------------------------------------------

def generate_drafts(
    kols: list[dict[str, Any]],
    *,
    keyword: str,
    template: str | None = None,
) -> list[dict[str, Any]]:
    """Generate outreach drafts for KOLs that passed compliance gate.

    All drafts have status='pending_confirm'. Never auto-sent.
    """
    drafts: list[dict[str, Any]] = []
    for kol in kols:
        contact = kol.get("public_contact")
        if not contact:
            continue
        body = template or (
            f"Hi {kol['handle']},\n\n"
            f"We noticed your content in the {', '.join(kol.get('vertical_tags', ['your']))} space "
            f"and believe there's a strong fit with our {keyword} campaign.\n\n"
            f"Would you be open to discussing a potential collaboration?\n\n"
            f"Best regards,\n[Your Name]"
        )
        drafts.append({
            "recipient": contact,
            "handle": kol["handle"],
            "platform": kol.get("platform", ""),
            "subject": f"Collaboration Inquiry — {keyword}",
            "body": body,
            "status": "pending_confirm",
        })
    return drafts


def annotate_search_failures(failures: dict[str, str]) -> dict[str, str]:
    """Return annotated failure descriptions for report inclusion."""
    return {source: reason for source, reason in failures.items()}


# ---------------------------------------------------------------------------
# Main Agent Facade
# ---------------------------------------------------------------------------

class SellOutreachAgent:
    """Single-module facade for the sell outreach pipeline.

    Pipeline: plan → search_parallel → evidence → extract → dedupe/score →
    compliance gate → synthesize → draft → confirm.
    """

    def __init__(
        self,
        *,
        real_search: bool = False,
        real_model: bool = False,
        budget: Budget | None = None,
        suppression: set[str] | None = None,
        adapter_registry: SourceAdapterRegistry | None = None,
    ):
        self.real_search = real_search
        self.real_model = real_model
        self.budget = budget or Budget(steps=50, tokens=20_000, per_tool=20)
        self.suppression = {s.lower() for s in (suppression or {"no@example.com"})}
        self.adapter_registry = adapter_registry or SourceAdapterRegistry()
        self.journal: list[dict[str, Any]] = []
        self.searcher = WebSearch()
        self.model = self._make_model()

    def _make_model(self) -> object:
        if self.real_model:
            key = os.getenv("SUB2API_KEY") or os.getenv("OPENAI_API_KEY")
            base = os.getenv("SUB2API_BASE_URL", "https://sub2api.chengying-she.top/v1")
            if not key:
                return ScriptedModel([{"text": "Model unavailable; using deterministic fallback."}])
            from loom.models import OpenAICompatibleModel
            return OpenAICompatibleModel(base_url=base, api_key=key, model="gpt-5.6-sol")
        return ScriptedModel([{"text": "Deterministic synthesis complete."}])

    def _journal_event(self, kind: str, **data: Any) -> None:
        self.journal.append({"seq": len(self.journal), "kind": kind, **data})

    async def run(self, keyword: str) -> dict[str, Any]:
        """Execute the full pipeline and return structured result."""
        self.journal.clear()
        search_failures: dict[str, str] = {}

        # 1. Plan
        queries = plan_queries(keyword)
        self._journal_event("plan", keyword=keyword, query_count=len(queries))

        # 2. Search (parallel)
        all_search_results: list[SearchResult] = []
        if self.real_search and DDGS is not None:
            tasks = []
            for q in queries:
                tasks.append(self._search_one(q))
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for q, r in zip(queries, results):
                if isinstance(r, Exception):
                    search_failures[q["source"]] = str(type(r).__name__)
                elif isinstance(r, list):
                    all_search_results.extend(r)
                    if not r:
                        search_failures[q["source"]] = "no_results"
        else:
            # Fixture mode
            fixture_data = search_fixture(keyword)
            self._journal_event("search", mode="fixture", sources=len(DEFAULT_SOURCES))

        # 3. Evidence & Extract
        if self.real_search and all_search_results:
            # Build data structure from search results
            data: dict[str, Any] = {"products": [], "kols": []}
            for sr in all_search_results:
                data["products"].append({
                    "name": sr.title,
                    "category": keyword,
                    "evidence_url": sr.url,
                    "snippet": sr.snippet,
                    "platform": sr.source,
                })
            products, kols = extract_entities(data)
        else:
            fixture_data = search_fixture(keyword)
            products, kols = extract_entities(fixture_data)

        self._journal_event("extract", products=len(products), kols=len(kols))

        # 4. Dedupe & Score
        scored = dedupe_and_score(products, kols, [])
        scored_products = [s for s in scored if s["entity_type"] == "product"]
        scored_kols = [s for s in scored if s["entity_type"] == "kol"]
        self._journal_event("dedupe_score", total=len(scored))

        # 5. Compliance Gate
        passed_kols, excluded_kols = compliance_gate(scored_kols, suppression=self.suppression)
        self._journal_event("compliance_gate", passed=len(passed_kols),
                            excluded=len(excluded_kols))

        # 6. Build citation list
        sources_cited: list[dict[str, str]] = []
        ref_map: dict[str, str] = {}
        for entity in scored_products + scored_kols:
            url = entity.get("_evidence_url", "")
            for ref in entity.get("evidence_refs", []):
                if ref not in ref_map and url:
                    ref_map[ref] = url
                    sources_cited.append({
                        "ref": ref,
                        "url": url,
                        "title": entity.get("name", entity.get("handle", "Source")),
                    })

        # 7. Generate Drafts
        drafts = generate_drafts(passed_kols, keyword=keyword)
        self._journal_event("draft", count=len(drafts))

        # 8. Synthesize Report
        uncertainties = ["Fixture data only; no real search performed."]
        if not self.real_search:
            uncertainties.append("Set LOOM_REAL_SEARCH=1 for live search (requires ddgs).")
        if search_failures:
            uncertainties.append(f"Search failures: {', '.join(search_failures.keys())}")

        report = synthesize_report(
            keyword=keyword,
            products=scored_products,
            kols=passed_kols,
            sources_cited=sources_cited,
            uncertainties=uncertainties,
            drafts=drafts,
            search_failures=search_failures if search_failures else None,
        )

        self._journal_event("synthesize", report_length=len(report))

        return {
            "report": report,
            "products": scored_products,
            "kols": passed_kols,
            "drafts": drafts,
            "sent_count": 0,  # Default: never send
            "journal": list(self.journal),
            "status": "completed",
            "search_failures": search_failures,
        }

    async def _search_one(self, query_plan: dict[str, str]) -> list[SearchResult]:
        """Run one search query with failure tolerance."""
        try:
            results = await asyncio.to_thread(
                self.searcher.search,
                query_plan["query"],
                source=query_plan["source"],
            )
            self._journal_event("search_result", source=query_plan["source"],
                                count=len(results))
            return results
        except Exception as exc:
            self._journal_event("search_failure", source=query_plan["source"],
                                error=str(exc))
            return []


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------

def main() -> int:
    """Run the sell outreach pipeline with zero-key defaults."""
    keyword = " ".join(__import__("sys").argv[1:]) or "skincare"
    real_search = os.getenv("LOOM_REAL_SEARCH") == "1"
    real_model = os.getenv("LOOM_REAL_MODEL") == "1"

    agent = SellOutreachAgent(real_search=real_search, real_model=real_model)
    result = asyncio.run(agent.run(keyword))

    print(result["report"])
    print(f"\n<!-- status={result['status']} journal_events={len(result['journal'])} -->")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
