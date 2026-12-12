"""Deep research workflow: plan, search in parallel, cite, and synthesize."""
from __future__ import annotations

import asyncio
import os
import re
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from loom import Budget, OpenAICompatibleModel, ScriptedModel, tool
from loom.core import Policy, PolicyMode
from loom.workflow import BudgetSpec, EdgeSpec, NodeBase, Runner, WorkflowSpec

try:
    from ddgs import DDGS
except ImportError:  # pragma: no cover - exercised only without the optional extra
    DDGS = None


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str


class WebSearch:
    """Read-only DuckDuckGo search with a process-wide minimum interval."""
    _lock = threading.Lock()
    _last_call = 0.0

    def __init__(self, *, max_results: int = 5, interval_s: float = 1.0):
        self.max_results, self.interval_s = max_results, interval_s

    def search(self, query: str) -> list[SearchResult]:
        if not query.strip() or DDGS is None:
            return []
        with self._lock:
            delay = self.interval_s - (time.monotonic() - self._last_call)
            if delay > 0:
                time.sleep(delay)
            self.__class__._last_call = time.monotonic()
            try:
                rows = DDGS().text(query, max_results=self.max_results)
                return [SearchResult(str(r.get("title", "")), str(r.get("href", r.get("url", ""))),
                                     str(r.get("body", r.get("snippet", ""))))
                        for r in rows if r.get("href", r.get("url"))]
            except Exception:  # noqa: BLE001 - ddgs provider exceptions vary by backend
                return []


def fetch_page(url: str, *, timeout: float = 8.0, max_chars: int = 12_000) -> str:
    """Fetch readable text; callers can use the search snippet if this fails."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return ""
    try:
        request = Request(url, headers={"User-Agent": "LOOM-deep-research-demo/1.0"})
        with urlopen(request, timeout=timeout) as response:  # nosec B310: validated scheme
            raw = response.read(max_chars * 3).decode("utf-8", errors="replace")
        text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.IGNORECASE | re.DOTALL)
        text = re.sub(r"<[^>]+>", " ", text)
        return re.sub(r"\s+", " ", text).strip()[:max_chars]
    except (OSError, TimeoutError, UnicodeError, ValueError):
        return ""


@tool(side_effect="read")
def web_search(query: str) -> list[dict[str, str]]:
    """Search DuckDuckGo and return title, URL, and summary only."""
    return [asdict(item) for item in WebSearch().search(query)]


@tool(side_effect="read")
def read_web_page(url: str) -> dict[str, str]:
    """Read a web page, falling back to an empty body when unavailable."""
    return {"url": url, "text": fetch_page(url)}


class DeepResearch:
    """Small workflow facade with a deterministic default and optional real model."""

    def __init__(self, *, real_model: bool = False, budget: Budget | None = None,
                 searcher: WebSearch | None = None):
        self.real_model = real_model
        self.budget = budget or Budget(steps=20, tokens=12_000, per_tool=12)
        self.searcher = searcher or WebSearch()
        self.model = self._model()
        self.spec = self._spec()

    def _model(self):
        if self.real_model:
            key = _read_env_value("/home/ubuntu/.tryon-prod.env", "SUB2API_KEY")
            if not key:
                raise RuntimeError("LOOM_REAL_MODEL=1 requires SUB2API_KEY")
            base = _read_env_value("/home/ubuntu/.tryon-prod.env", "SUB2API_BASE_URL") or "https://sub2api.chengying-she.top/v1"
            return OpenAICompatibleModel(base_url=base, api_key=key, model="gpt-5.6-sol")
        return ScriptedModel([{"text": "The evidence supports the report below."}])

    def _spec(self) -> WorkflowSpec:
        nodes = [NodeBase(id="plan", type="agent"), NodeBase(id="search_parallel", type="parallel"),
                 NodeBase(id="evidence", type="agent"), NodeBase(id="synthesize", type="llm")]
        edges = [EdgeSpec(source="plan", target="search_parallel"), EdgeSpec(source="search_parallel", target="evidence"),
                 EdgeSpec(source="evidence", target="synthesize")]
        return WorkflowSpec(name="deep_research", entry="plan", nodes=nodes, edges=edges,
                            budget=BudgetSpec(max_steps=self.budget.steps, max_tokens=self.budget.tokens))

    async def run(self, topic: str, *, run_id: str = "research", checkpoint_store=None):
        policy = Policy(PolicyMode.EXPLORE)
        async def execute(node, state, inputs):
            if node.id == "plan":
                questions = [f"{topic}: current status and definition", f"{topic}: evidence and trade-offs", f"{topic}: limitations and uncertainty"]
                return {"writes": {"questions": questions}, "output": {"questions": questions}}
            if node.id == "search_parallel":
                questions = state.get("questions", [])
                async def one(q):
                    # Search tools are read-only and explicitly policy checked.
                    action = type("Action", (), {"kind": "tool", "name": "web_search", "args": {"side_effect": "read"}})()
                    if policy.check(action) == "deny":
                        return []
                    return [asdict(x) for x in await asyncio.to_thread(self.searcher.search, q)]
                groups = await asyncio.gather(*(one(q) for q in questions))
                return {"writes": {"search_results": groups}, "output": {"result_count": sum(map(len, groups))}}
            if node.id == "evidence":
                evidence = []
                for group in state.get("search_results", []):
                    for item in group:
                        body = await asyncio.to_thread(fetch_page, item["url"])
                        evidence.append({**item, "text": body or item["snippet"]})
                return {"writes": {"evidence": evidence}, "output": {"evidence_count": len(evidence)}}
            prompt = _synthesis_prompt(topic, state.get("evidence", []))
            request = type("Request", (), {"messages": [{"role": "user", "content": prompt}], "tools": []})()
            try:
                events = [event async for event in self.model.complete(request)]
                text = "".join(event.text for event in events if event.kind == "text")
            except (OSError, TimeoutError, ValueError):
                text = ""
            evidence = state.get("evidence", [])
            if not text or not _has_complete_citations(text, evidence):
                text = _fallback_report(topic, evidence, prefix=text)
            return {"writes": {"report": text}, "output": {"report": text}}
        return await Runner(self.spec, checkpoint_store=checkpoint_store, executor=execute).run({"topic": topic}, run_id=run_id)


def _synthesis_prompt(topic: str, evidence: list[dict[str, str]]) -> str:
    lines = [f"Write a detailed Markdown research report about {topic}.", "Use numbered citations [1], [2] matching URLs exactly. Include conclusions and an uncertainty section.", "Evidence:"]
    for i, item in enumerate(evidence, 1):
        lines.append(f"[{i}] {item['title']} — {item['url']}\n{item['text'][:3000]}")
    return "\n".join(lines)


def _has_complete_citations(text: str, evidence: list[dict[str, str]]) -> bool:
    return bool(evidence) and all(item["url"] in text for item in evidence)


def _fallback_report(topic: str, evidence: list[dict[str, str]], prefix: str = "") -> str:
    citations = "\n".join(f"[{i}] [{x['title']}]({x['url']}) — {x['snippet']}" for i, x in enumerate(evidence, 1))
    lead = (prefix.strip() + "\n\n") if prefix.strip() else ""
    return f"{lead}# Research: {topic}\n\n## Conclusion\nEvidence was collected, but no model synthesis was available.\n\n## Uncertainty\nPages may be unavailable or represented only by search summaries.\n\n## Sources\n{citations or 'No sources were returned.'}"


def _read_env_value(path: str, name: str) -> str | None:
    try:
        for line in Path(path).read_text().splitlines():
            if line.startswith(name + "="):
                return line.split("=", 1)[1].strip().strip('"\'')
    except OSError:
        return os.getenv(name)
    return os.getenv(name)


def main() -> None:
    topic = "replayable agent workflows"
    real = os.getenv("LOOM_REAL_MODEL") == "1"
    result = asyncio.run(DeepResearch(real_model=real).run(topic))
    print(result.state.get("report", result.stop_reason or result.status))
    print(f"\n<!-- status={result.status} journal={result.journal_ref} -->")


if __name__ == "__main__":
    main()
