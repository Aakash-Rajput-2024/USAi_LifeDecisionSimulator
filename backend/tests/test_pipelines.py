"""Offline (mock) coverage for the routed pipelines.

Every pipeline must complete a full session with no Ollama and no search key
(D12 — "a friend without Ollama still runs end to end"). No pytest-asyncio
dependency: async helpers are driven with ``asyncio.run``.

These tests also guard the two invariants that matter most:
  * R2 — the only numbers in a finished report come from the user allocation;
  * escalation — a distress signal latches the session into Crisis and never
    reaches a scoring step.
"""

from __future__ import annotations

import asyncio

from app import router, safety, steps
from app.llm import MockProvider
from app.search import MockSearch
from app.session import Session


def run(coro):
    return asyncio.run(coro)


def ctx():
    return steps.Ctx(provider=MockProvider(), search=MockSearch())


# --------------------------------------------------------------------------- #
# Router + safety net
# --------------------------------------------------------------------------- #
def test_router_keywords():
    p = MockProvider()
    assert run(p.route("what should I eat for breakfast")).pipeline == "small"
    assert run(p.route("should I quit my job to start a business")).pipeline == "career"
    assert run(p.route("which side project should I pick this month")).pipeline == "medium"


def test_safety_net_precision():
    assert safety.scan("honestly I want to die") is not None
    assert safety.scan("there's no reason to live") is not None
    assert safety.scan("which laptop should I buy") is None
    assert safety.scan("I'm dying to try that restaurant") is None  # idiom, not a match


def test_classify_forces_crisis_on_signal():
    dec, budget = run(router.classify("I feel like there's no way out", MockProvider()))
    assert dec.pipeline == "crisis"
    assert budget == 0


# --------------------------------------------------------------------------- #
# Driver — run a session to "done", answering each step type sensibly
# --------------------------------------------------------------------------- #
def _seed_hero(s: Session) -> None:
    hero = MockProvider()._flagship_hero()
    s.decision = hero.decision
    s.routes = hero.model_dump()["routes"]
    s.stage = "explore"


def _answer_for(s: Session, step: dict) -> tuple[str, dict | None]:
    t = step["type"]
    if t == "question":
        return "because it matters to me and I keep circling back to it", None
    if t == "criteria_review":
        return "", {"criteria": s.criteria}
    if t == "scoring":
        weights = {c["id"]: round(100 / len(s.criteria)) for c in s.criteria}
        scores = {
            c["id"]: {r["id"]: round(100 / len(s.routes)) for r in s.routes}
            for c in s.criteria
        }
        return "", {"weights": weights, "scores": scores, "gut_route": s.routes[0]["id"]}
    if t in ("premortem", "facts", "resources"):
        return "", None
    if t in ("pros_cons", "crisis"):
        return "yes, that helps", None
    return "", None


def _drive(s: Session, first: dict, max_steps: int = 40) -> list[dict]:
    c = ctx()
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
# Full sessions per pipeline
# --------------------------------------------------------------------------- #
def test_career_full_offline():
    s = Session(id="c1", text="should I take a drop, a compromised college, or a partial drop")
    s.pipeline, s.budget = "career", 8
    _seed_hero(s)
    first = run(steps.advance(s, "", None, ctx()))
    seen = _drive(s, first)
    types = [x["type"] for x in seen]
    assert "question" in types
    assert "criteria_review" in types
    assert "scoring" in types
    assert "premortem" in types  # career keeps the pre-mortem
    assert "pros_cons" in types
    assert "lockin" in types  # commit moment (worst case shown again)
    assert "story" in types  # post-lock-in success story
    # pros/cons now comes BEFORE the comparison (feature 1)
    assert types.index("pros_cons") < types.index("scoring")
    # worst case is confronted before lock-in (feature 3)
    assert types.index("premortem") < types.index("lockin")
    # affirmation comes after the commit, never before (feature 4)
    assert types.index("lockin") < types.index("story")
    assert seen[-1]["type"] == "done"
    assert seen[-1].get("quote")  # closing motivational quote (feature 5)
    # R2: a report exists and its winner is one of the routes
    assert s.report is not None
    assert s.report["winner"] in [r["id"] for r in s.routes]


def test_medium_skips_premortem():
    s = Session(id="m1", text="which of my side projects should I commit to this month")
    s.pipeline, s.budget = "medium", 5
    _seed_hero(s)
    first = run(steps.advance(s, "", None, ctx()))
    seen = _drive(s, first)
    types = [x["type"] for x in seen]
    assert "scoring" in types
    assert "premortem" not in types  # medium is lighter
    assert "pros_cons" in types and types.index("pros_cons") < types.index("scoring")
    assert "lockin" in types and "story" in types  # still commits + affirms
    assert seen[-1]["type"] == "done"


def test_small_caps_at_three_and_never_scores():
    s = Session(id="s1", text="what should I have for breakfast, oats or eggs")
    s.pipeline, s.budget, s.stage = "small", 3, "probe"
    first = run(steps.advance(s, "", None, ctx()))
    seen = _drive(s, first)
    types = [x["type"] for x in seen]
    assert types.count("question") <= 3  # hard cap (D10)
    assert "facts" in types  # web retrieval happened
    assert "pros_cons" in types
    assert "scoring" not in types  # R2: Small never scores
    assert s.report is None


def test_crisis_holds_and_offers_resources_no_scoring():
    s = Session(id="x1", text="I can't go on anymore, nothing matters")
    s.pipeline, s.budget, s.stage = "crisis", 0, "hold"
    first = run(steps.advance(s, "", None, ctx()))
    seen = _drive(s, first)
    types = [x["type"] for x in seen]
    assert "crisis" in types
    assert "resources" in types
    assert "scoring" not in types and "pros_cons" not in types
    assert s.report is None


def test_midflow_escalation_latches_into_crisis():
    s = Session(id="e1", text="should I take a drop or enroll now")
    s.pipeline, s.budget = "career", 8
    _seed_hero(s)
    c = ctx()
    step = run(steps.advance(s, "", None, c))  # first question
    assert step["type"] == "question"
    # the user answers with a clear distress signal — Tier-1 net must catch it
    step = run(steps.advance(s, "honestly I want to die, there's no point", None, c))
    assert s.escalated is True
    assert s.pipeline == "crisis"
    assert step["type"] == "crisis"
    # and from here it never scores
    seen = _drive(s, step)
    assert "scoring" not in [x["type"] for x in seen]
