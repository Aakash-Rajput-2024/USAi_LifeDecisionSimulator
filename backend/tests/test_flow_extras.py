"""Coverage for the warmth/arc additions: question caching (no repeats), the
post-lock-in inspiration role, and worst-case-before-lock-in per pipeline.

Offline-only (MockProvider + MockSearch), driven with ``asyncio.run`` to match
the no-pytest-asyncio convention of the rest of the suite."""

from __future__ import annotations

import asyncio

from app import memory, router, steps
from app.llm import MockProvider
from app.search import MockSearch
from app.session import Session


def run(coro):
    return asyncio.run(coro)


def _ctx():
    return steps.Ctx(provider=MockProvider(), search=MockSearch())


def _seed_hero(s: Session) -> None:
    hero = MockProvider()._flagship_hero()
    s.decision = hero.decision
    s.routes = hero.model_dump()["routes"]
    s.stage = "explore"


def _answer_for(s: Session, step: dict):
    t = step["type"]
    if t == "question":
        return "because it genuinely matters to me", None
    if t == "criteria_review":
        return "", {"criteria": s.criteria}
    if t == "scoring":
        weights = {c["id"]: round(100 / len(s.criteria)) for c in s.criteria}
        scores = {
            c["id"]: {r["id"]: round(100 / len(s.routes)) for r in s.routes}
            for c in s.criteria
        }
        return "", {"weights": weights, "scores": scores, "gut_route": s.routes[0]["id"]}
    return "", None


def _drive(s: Session, first: dict, max_steps: int = 40) -> list[dict]:
    c = _ctx()
    seen = [first]
    step = first
    for _ in range(max_steps):
        if step["type"] == "done":
            return seen
        ans, data = _answer_for(s, step)
        step = run(steps.advance(s, ans, data, c))
        seen.append(step)
    raise AssertionError("session did not terminate")


# --------------------------------------------------------------------------- #
def test_questions_are_cached_and_never_repeat():
    s = Session(id="q1", text="should I take a drop or enroll now", name="Aakash")
    s.pipeline, s.budget = "career", 8
    _seed_hero(s)
    first = run(steps.advance(s, "", None, _ctx()))
    _drive(s, first)
    # Every question we posed was recorded, and none was repeated (feature 2).
    assert s.asked_questions, "expected questions to be cached"
    assert len(s.asked_questions) == len(set(s.asked_questions))


def test_inspiration_offline_is_warm_and_safe():
    insp = run(MockProvider().inspiration({"route_label": "Take a full drop", "name": "Aakash"}))
    assert insp.quote and insp.quote_author  # a real attributed quote
    assert "Aakash" in insp.story  # personalised
    assert insp.person is None and insp.source is None  # no fabricated citation offline


def test_inspiration_handles_empty_search_results():
    insp = run(MockProvider().inspiration({"route_label": "Enroll now", "name": "", "results": []}))
    assert insp.story and insp.relevance  # degrades gracefully, never raises


def _lockin_step(seen: list[dict]) -> dict:
    return next(x for x in seen if x["type"] == "lockin")


def test_routes_are_opt_in_not_forced():
    # The flagship hero offers C4 the user did not name; if they don't keep it,
    # it never enters the decision (feature: ask before adding paths).
    s = Session(id="r1", text="drop or enroll", name="A")
    s.pipeline, s.budget = "career", 8
    _seed_hero(s)
    assert any(not r["user_named"] for r in s.routes)  # a suggested path exists
    first = run(steps.advance(s, "", {"kept_routes": ["C1", "C2", "C3"]}, _ctx()))
    assert first["type"] == "question"
    assert [r["id"] for r in s.routes] == ["C1", "C2", "C3"]
    assert s.routes_curated is True


def test_future_vision_is_self_authored_and_cached():
    s = Session(id="f1", text="quit my job to start a company", name="A")
    s.pipeline, s.budget = "career", 8
    _seed_hero(s)
    c = _ctx()
    step = run(steps.advance(s, "", None, c))
    for _ in range(30):
        if step["type"] == "future":
            break
        step = run(steps.advance(s, "because it genuinely matters", None, c))
    assert step["type"] == "future"
    assert step["gut_label"]  # names the path they're leaning toward
    nxt = run(steps.advance(s, "An ordinary Tuesday I wake up calmer and build things I care about.", None, c))
    assert "ordinary Tuesday" in s.future_vision  # cached
    assert nxt["type"] == "criteria_review"  # future precedes criteria


def test_tone_does_not_escalate_on_ordinary_decision_anxiety():
    # Fear, dread, and "scared of picking wrong" are healthy deliberation, not a
    # crisis — they must NOT latch the session into Crisis (precision guard).
    p = MockProvider()
    calm = run(p.tone("I'm scared of regret and feel anxious about picking the wrong one"))
    assert calm.escalate is False
    # Genuine hopelessness still escalates.
    hard = run(p.tone("I feel completely trapped and hopeless, I want to give up on life"))
    assert hard.escalate is True


def test_why_is_recorded_and_feeds_safety():
    # The cached "why" lands in the transcript criteria are distilled from.
    s = Session(id="w1", text="should I switch teams", name="A")
    s.why = "because I feel stuck and undervalued"
    memory.record(s, "user", f"Why this matters to me: {s.why}")
    assert "undervalued" in memory.transcript_for_prompt(s)
    # Distress in the "why" must still latch Crisis (safety scans text + why).
    dec, _ = run(router.classify("which offer should I take\nhonestly I want to die", MockProvider()))
    assert dec.pipeline == "crisis"


def test_lockin_shows_worst_case_for_career_but_not_medium():
    # Career: the worst case is recapped at the commit moment.
    sc = Session(id="lc", text="quit my job to start a business", name="Ada")
    sc.pipeline, sc.budget = "career", 8
    _seed_hero(sc)
    seen_c = _drive(sc, run(steps.advance(sc, "", None, _ctx())))
    assert _lockin_step(seen_c)["failure_modes"], "career lock-in should recap the worst case"

    # Medium: lighter — lock-in carries no premortem recap.
    sm = Session(id="lm", text="which side project should I commit to this month", name="Ada")
    sm.pipeline, sm.budget = "medium", 5
    _seed_hero(sm)
    seen_m = _drive(sm, run(steps.advance(sm, "", None, _ctx())))
    assert _lockin_step(seen_m)["failure_modes"] == []


def test_offline_search_and_exemplar_degrade_gracefully(monkeypatch):
    # Mock provider never names an exemplar (offline → illustrative story).
    assert run(MockProvider().exemplar("x", "y")).name is None
    # Wikipedia search must fall back to canned facts when the network is down.
    from app import search as searchmod

    class _FailClient:
        def __init__(self, *a, **k): ...
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def get(self, *a, **k): raise RuntimeError("no network")

    monkeypatch.setattr(searchmod.httpx, "AsyncClient", _FailClient)
    res = run(searchmod.WikipediaSearch().search("oats breakfast"))
    assert isinstance(res, list) and res and "text" in res[0]  # canned MockSearch facts


def test_ollama_falls_back_to_heavy_when_light_model_missing(monkeypatch):
    # If the light model isn't pulled, the call must run on the heavy model (real
    # LLM) rather than dropping to the deterministic mock.
    from app import llm

    p = llm.OllamaProvider(model="heavy", tone_model="light")

    class _Resp:
        status_code = 200
        def __init__(self, payload): self._p = payload
        def raise_for_status(self): ...
        def json(self): return self._p

    class _Client:
        def __init__(self, *a, **k): ...
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def post(self, url, json=None):
            if json["model"] != "heavy":
                raise RuntimeError("model 'light' not found")
            return _Resp({"message": {"content": '{"ok": true}'}})

    monkeypatch.setattr(llm.httpx, "AsyncClient", _Client)
    out = run(p._chat_json("sys", "user", {"type": "object"}, model="light"))
    assert out == {"ok": True}            # answered on the heavy model
    assert "light" in p._prefer_heavy     # remembered, so it skips the dead model next time
