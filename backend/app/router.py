"""Query router (D1, D10 / item 1) — the first hop on every query.

A thin, cheap classifier that runs once on the opening text and picks a pipeline
+ a question budget. Crisis is forced immediately if the deterministic safety net
(Tier-1) trips, without waiting for any model. Otherwise the (light-model) LLM
classifies. The user confirms the pick at entry (D10), so a misroute is always
recoverable before the conversation commits.
"""

from __future__ import annotations

from . import safety
from .schemas import RouteDecision

# Soft question budgets per pipeline. Small is a HARD cap of 3 (D10); the others
# are soft targets the pipeline can stop short of (early-stop when "enough").
# Kept deliberately tight so the reflection never overstays its welcome — the
# scored pipelines further scale this down to the number of routes (scored.py).
PIPELINE_BUDGET = {"small": 3, "medium": 4, "career": 6, "crisis": 0}


async def classify(text: str, provider) -> tuple[RouteDecision, int]:
    """Return (decision, budget). Safety net overrides the model to Crisis."""
    signal = safety.scan(text)
    if signal:
        return (
            RouteDecision(pipeline="crisis", rationale=f"a safety signal was detected (“{signal}”)."),
            PIPELINE_BUDGET["crisis"],
        )
    decision = await provider.route(text)
    budget = PIPELINE_BUDGET.get(decision.pipeline, 5)
    return decision, budget
