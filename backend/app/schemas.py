"""Strict contracts between the LLM layer and everything downstream.

The LLM returns ONLY these shapes — text and labels, never numbers that reach a
score. Pydantic validates every hop; on failure the LLM layer retries/repairs.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

# --------------------------------------------------------------------------- #
# Hop A — decision + routes (the hero hop, thinking streamed live)
# --------------------------------------------------------------------------- #
class Route(BaseModel):
    id: str  # "C1", "C2", ...
    label: str
    description: str
    user_named: bool
    contrast: str | None = None  # salient "how would you feel while ..." beat


class HeroResult(BaseModel):
    decision: str
    deeper_question: str | None = None
    routes: list[Route] = Field(min_length=2, max_length=5)


# --------------------------------------------------------------------------- #
# Hop C — criteria distillation + hidden factor (#1)
# --------------------------------------------------------------------------- #
class Criterion(BaseModel):
    id: str
    name: str
    evidence: str


class HiddenFactor(BaseModel):
    name: str
    why: str


class CriteriaResult(BaseModel):
    criteria: list[Criterion] = Field(min_length=3, max_length=6)
    hidden_factor: HiddenFactor | None = None


# --------------------------------------------------------------------------- #
# Hop D — gut-pull hypothesis (#5 input)
# --------------------------------------------------------------------------- #
class GutResult(BaseModel):
    gut_route: str  # a route id
    reason: str


# --------------------------------------------------------------------------- #
# Hop E — pre-mortem, winning route only (#3, advisory)
# --------------------------------------------------------------------------- #
class FailureMode(BaseModel):
    reason: str
    early_sign: str


class PremortemResult(BaseModel):
    failure_modes: list[FailureMode] = Field(min_length=1, max_length=3)


# --------------------------------------------------------------------------- #
# Hop F — assumption phrasing (grounded in the sensitivity result)
# --------------------------------------------------------------------------- #
class AssumptionResult(BaseModel):
    assumption: str


# --------------------------------------------------------------------------- #
# Router — classify the opening text into one of four pipelines (D1, D10)
# --------------------------------------------------------------------------- #
class RouteDecision(BaseModel):
    pipeline: str  # small | medium | career | crisis
    rationale: str  # one line, shown in the confirm step (text only)


# --------------------------------------------------------------------------- #
# Tone bot — Tier-2 read on the raw transcript (D6 / item 7)
# --------------------------------------------------------------------------- #
class ToneRead(BaseModel):
    severity: str  # calm | tense | distress | crisis
    signals: list[str] = Field(default_factory=list)  # text only
    escalate: bool = False


# --------------------------------------------------------------------------- #
# Adaptive next question (D5 / item 4) — generated after the previous answer
# --------------------------------------------------------------------------- #
class NextQuestion(BaseModel):
    question: str
    done: bool = False  # true => the pipeline has heard enough, stop early


# --------------------------------------------------------------------------- #
# Pros/cons closing frame (D11 / item 6)
# --------------------------------------------------------------------------- #
class ProsConsOption(BaseModel):
    label: str
    pros: list[str] = Field(default_factory=list)
    cons: list[str] = Field(default_factory=list)


class ProsConsResult(BaseModel):
    options: list[ProsConsOption] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Post-lock-in inspiration — a real success story + a closing quote
# --------------------------------------------------------------------------- #
class Exemplar(BaseModel):
    # A real, well-known person likely to have a Wikipedia page who walked a similar
    # path — used to seed the web search so the success story is grounded + citable.
    name: str | None = None


class Inspiration(BaseModel):
    person: str | None = None  # real person from search results, or null
    story: str  # 2-4 sentences, grounded in the search snippets when present
    source: str | None = None  # citation URL when sourced, else null
    relevance: str  # one line: why this maps to the user's chosen path
    quote: str  # motivational, situation-dependent
    quote_author: str | None = None


# --------------------------------------------------------------------------- #
# Crisis reply (D7) — gentle, no scoring, no verdict
# --------------------------------------------------------------------------- #
class CrisisReply(BaseModel):
    message: str


# --------------------------------------------------------------------------- #
# Summary compression (D5)
# --------------------------------------------------------------------------- #
class SummaryResult(BaseModel):
    summary: str
