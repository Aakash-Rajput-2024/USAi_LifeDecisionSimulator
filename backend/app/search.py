"""Web search for the Small pipeline (D9 / item 1).

Backend-orchestrated retrieval, NOT agentic tool-calling: the pipeline decides a
lookup would help and the *backend* runs it, then injects structured results.
This is more reliable than betting on an 8B model emitting clean tool calls, and
the tool is scoped at the module level (only ``small.py`` imports this) — which
satisfies item 9's "each role gets only the tools it needs."

R2: the numbers retrieved here (price, nutrition, specs) are shown as
facts-with-provenance and are *never scored* — the Small pipeline has no MCDA
terminal. The number comes from the tool's structured payload, not the model.

The key lives server-side only. ``MockSearch`` returns canned facts so a clone
with no key still completes a full Small session offline (degrade gracefully).
"""

from __future__ import annotations

import os
import urllib.parse

import httpx

TAVILY_API_KEY = os.environ.get("TAVILY_API_KEY", "")
# auto | tavily | wikipedia | mock
SEARCH_PROVIDER = os.environ.get("SEARCH_PROVIDER", "auto").lower()


class SearchProvider:
    name = "base"

    async def search(self, query: str) -> list[dict]:
        """Return [{"text": str, "source": str}, ...]."""
        raise NotImplementedError


class MockSearch(SearchProvider):
    name = "mock"

    async def search(self, query: str) -> list[dict]:
        q = (query or "").lower()
        if any(w in q for w in ("breakfast", "oat", "egg", "yogurt", "cereal", "food")):
            return [
                {"text": "Plain Greek yogurt: ~10 g protein per 100 g, ~59 kcal.", "source": "demo:nutrition-db"},
                {"text": "Rolled oats: ~13 g protein, ~68 g carbs per 100 g; slow-release energy.", "source": "demo:nutrition-db"},
                {"text": "Two eggs: ~12 g protein, ~140 kcal; high satiety.", "source": "demo:nutrition-db"},
            ]
        if any(w in q for w in ("laptop", "phone", "buy", "which", "price", "vs", "product")):
            return [
                {"text": "Option A: ~$999, 18-hour battery, 1.24 kg.", "source": "demo:specs"},
                {"text": "Option B: ~$1,199, 22-hour battery, 1.51 kg.", "source": "demo:specs"},
                {"text": "Reviewers note Option A wins on portability; B on raw performance.", "source": "demo:reviews"},
            ]
        return [
            {"text": "No live data available offline — here are the trade-offs as you described them.", "source": "demo:offline"},
        ]


class TavilySearch(SearchProvider):
    name = "tavily"

    async def search(self, query: str) -> list[dict]:
        payload = {
            "api_key": TAVILY_API_KEY,
            "query": query,
            "max_results": 4,
            "include_answer": False,
        }
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post("https://api.tavily.com/search", json=payload)
            resp.raise_for_status()
            data = resp.json()
        out = []
        for r in data.get("results", []):
            text = (r.get("content") or "").strip()
            if text:
                out.append({"text": text[:240], "source": r.get("url", "web")})
        return out or await MockSearch().search(query)


class WikipediaSearch(SearchProvider):
    """Free, KEYLESS real web search via the Wikipedia API — so "browse the internet
    for a real person who walked a similar path" works out of the box, with a real,
    citable source URL. On any network/empty failure it degrades to ``MockSearch`` so
    a fully-offline clone still completes (D12)."""

    name = "wikipedia"
    _API = "https://en.wikipedia.org/w/api.php"
    _SUMMARY = "https://en.wikipedia.org/api/rest_v1/page/summary/"
    _UA = {"User-Agent": "LiveThePath/1.0 (hackathon decision-support project)"}

    async def search(self, query: str) -> list[dict]:
        try:
            async with httpx.AsyncClient(timeout=12, headers=self._UA) as client:
                resp = await client.get(
                    self._API,
                    params={
                        "action": "query", "format": "json", "list": "search",
                        "srsearch": query, "srlimit": 3, "srnamespace": 0,
                    },
                )
                resp.raise_for_status()
                hits = resp.json().get("query", {}).get("search", [])
                out: list[dict] = []
                for h in hits[:3]:
                    title = h.get("title", "")
                    if not title:
                        continue
                    slug = urllib.parse.quote(title.replace(" ", "_"))
                    try:
                        s = await client.get(self._SUMMARY + slug)
                        if s.status_code != 200:
                            continue
                        data = s.json()
                        if data.get("type") == "disambiguation":
                            continue
                        extract = (data.get("extract") or "").strip()
                        url = (data.get("content_urls", {}).get("desktop", {}).get("page")
                               or f"https://en.wikipedia.org/wiki/{slug}")
                        if extract:
                            out.append({"text": extract[:320], "source": url})
                    except Exception:
                        continue
                if out:
                    return out
        except Exception:
            pass
        return await MockSearch().search(query)


def resolve_search() -> SearchProvider:
    if SEARCH_PROVIDER == "mock":
        return MockSearch()
    if SEARCH_PROVIDER == "wikipedia":
        return WikipediaSearch()
    if SEARCH_PROVIDER == "tavily" or (SEARCH_PROVIDER == "auto" and TAVILY_API_KEY):
        return TavilySearch()
    # auto, no Tavily key: real keyless web search (Wikipedia), MockSearch fallback.
    return WikipediaSearch()
