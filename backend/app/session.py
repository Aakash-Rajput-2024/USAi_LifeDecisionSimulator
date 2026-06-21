"""Server-side session state — the home for everything that must persist and
evolve across a multi-turn, variable-length conversation.

Why this exists (D2): the conversational pipelines are stateful, but the
deterministic ``/api/score`` path stays pure and stateless. That split is the
R2 boundary made physical — the math layer never sees a session.

The store is an in-memory ``dict`` keyed by ``session_id`` (single-user localhost
demo; restart-loses-state is accepted, D2). Everything goes through the
``SessionStore`` interface, so a SQLite-backed store can be swapped in later
without touching callers.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field


@dataclass
class Turn:
    """One conversational turn. Both transcripts (item 5) are made of these."""

    role: str  # "assistant" (a question/message) | "user" (an answer)
    text: str
    route_id: str | None = None


@dataclass
class Session:
    id: str
    text: str = ""  # the original opening text
    name: str = ""  # what the user asked to be called — used to personalise warmly
    why: str = ""  # the user's own reason this decision matters (cached, feeds criteria)

    # --- routing (D1, D10) ---
    pipeline: str = "career"  # small | medium | career | crisis
    budget: int = 8  # question budget (Small=3 hard cap; others soft target)
    confirmed: bool = False  # entry confirmation passed?
    rerouted: bool = False  # arrived in crisis via mid-flow escalation?

    # --- escalation (D7) — latched, never un-set ---
    escalated: bool = False

    # --- rolling memory (D5) ---
    summary: str = ""  # compressed older turns
    window: list[Turn] = field(default_factory=list)  # recent verbatim turns
    raw: list[Turn] = field(default_factory=list)  # full, never trimmed (tone)

    # --- conversation cursor ---
    stage: str = "intake"
    asked: int = 0  # questions asked so far
    asked_questions: list[str] = field(default_factory=list)  # every question we've posed
    route_cursor: int = 0  # which route we're probing (scored pipelines)
    q_in_route: int = 0
    awaiting: str = ""  # the type of the step the user is answering
    tone_every: int = 2  # run the tone bot every N free-text answers
    tone_reads: list[dict] = field(default_factory=list)
    tone_escalate_streak: int = 0  # consecutive distress reads (debounce false positives)

    # --- decision artefacts (scored pipelines) ---
    decision: str = ""
    deeper_question: str | None = None
    routes: list[dict] = field(default_factory=list)
    routes_curated: bool = False  # user opted-in to suggested paths (never forced)
    future_vision: str = ""  # the user's own picture of a year into their leading path
    criteria: list[dict] = field(default_factory=list)
    hidden_factor: dict | None = None
    gut: dict | None = None
    weights: dict = field(default_factory=dict)
    scores: dict = field(default_factory=dict)
    report: dict | None = None
    assumption: str | None = None
    premortem: dict | None = None

    # --- light pipelines ---
    facts: list[dict] = field(default_factory=list)

    # --- post-lock-in affirmation (success story + closing quote) ---
    inspiration: dict | None = None

    created_at: float = field(default_factory=time.time)


class SessionStore:
    """In-memory session store. Swap for SQLite behind this same interface."""

    def __init__(self) -> None:
        self._d: dict[str, Session] = {}

    def create(self, text: str) -> Session:
        sid = uuid.uuid4().hex[:12]
        s = Session(id=sid, text=text)
        self._d[sid] = s
        return s

    def get(self, sid: str) -> Session | None:
        return self._d.get(sid)

    def drop(self, sid: str) -> None:
        self._d.pop(sid, None)


STORE = SessionStore()
