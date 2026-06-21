"""The step protocol (D8 / item 4) + the turn orchestrator.

The backend is a step-server: each turn it hands the frontend one typed Step to
render. ``advance()`` is the spine — it runs the cross-cutting concerns in order
(record → safety → tone → escalation → compress) and then dispatches to the
active pipeline, which returns the next Step.

Pipelines are imported lazily inside ``advance`` to avoid a circular import
(pipelines import this module for the Step constructors).
"""

from __future__ import annotations

from dataclasses import dataclass

from . import memory, safety
from .session import Session

# Steps whose answer is free text the user typed (so it belongs in the transcript
# and must be scanned for distress). Structured steps (criteria_review, scoring)
# carry JSON data, not conversational text.
_FREE_TEXT = {"question", "pros_cons", "crisis", "future"}


@dataclass
class Ctx:
    """Everything a pipeline needs from the outside world."""

    provider: object  # LLMProvider
    search: object  # SearchProvider


# --------------------------------------------------------------------------- #
# Step constructors — the typed envelope
# --------------------------------------------------------------------------- #
def hero() -> dict:
    return {"type": "hero"}


def question(text: str, route_id: str | None, asked: int, budget: int) -> dict:
    return {
        "type": "question",
        "text": text,
        "route_id": route_id,
        "progress": {"asked": asked, "budget": budget},
    }


def criteria_review(criteria: list[dict], hidden_factor: dict | None) -> dict:
    return {"type": "criteria_review", "criteria": criteria, "hidden_factor": hidden_factor}


def future(gut_label: str, decision: str) -> dict:
    """Self-authored future projection: the USER pictures a year into their leading
    path and writes it (not the AI). Cached and fed into the criteria distillation."""
    return {"type": "future", "gut_label": gut_label, "decision": decision}


def scoring(routes: list[dict], criteria: list[dict], gut: dict | None) -> dict:
    return {"type": "scoring", "routes": routes, "criteria": criteria, "gut": gut}


def premortem(failure_modes: list[dict], winner_label: str, assumption: str | None) -> dict:
    return {
        "type": "premortem",
        "failure_modes": failure_modes,
        "winner_label": winner_label,
        "assumption": assumption,
    }


def facts(claims: list[dict]) -> dict:
    return {"type": "facts", "claims": claims}


def pros_cons(options: list[dict], question_text: str, report: dict | None = None) -> dict:
    return {"type": "pros_cons", "options": options, "question": question_text, "report": report}


def lockin(
    winner_label: str,
    assumption: str | None,
    failure_modes: list[dict],
    route_id: str,
    decision: str,
) -> dict:
    """The commit moment: shows the worst case ONE more time before the user locks in,
    so committing isn't followed by a demotivating surprise (feature 3)."""
    return {
        "type": "lockin",
        "winner_label": winner_label,
        "assumption": assumption,
        "failure_modes": failure_modes,
        "route_id": route_id,
        "decision": decision,
    }


def story(person: str | None, story_text: str, source: str | None, relevance: str, route_label: str) -> dict:
    """Post-lock-in affirmation: a real person who walked a similar path (feature 4)."""
    return {
        "type": "story",
        "person": person,
        "story": story_text,
        "source": source,
        "relevance": relevance,
        "route_label": route_label,
    }


def resources(message: str, items: list[dict]) -> dict:
    return {"type": "resources", "message": message, "resources": items}


def crisis(message: str, allow_input: bool = True) -> dict:
    return {"type": "crisis", "message": message, "allow_input": allow_input}


def done(**payload) -> dict:
    return {"type": "done", **payload}


# --------------------------------------------------------------------------- #
# Cross-cutting orchestration
# --------------------------------------------------------------------------- #
def _escalate(session: Session) -> None:
    session.escalated = True  # latched (D7) — never un-set


async def advance(session: Session, answer: str, data: dict | None, ctx: Ctx) -> dict:
    # 1. record a free-text answer to both transcripts
    if answer and session.awaiting in _FREE_TEXT:
        memory.record(session, "user", answer)
        # 2. Tier-1 safety net — deterministic, every turn, offline (D6)
        if safety.scan(answer):
            _escalate(session)
        else:
            # 3. Tier-2 tone bot — light model, on cadence (D6). Deep emotional
            # decision-talk is normal here, so a single fuzzy "distress" read must
            # NOT hijack the session: an explicit "crisis" read escalates at once,
            # but "distress" must repeat (debounce). Tier-1 above stays immediate.
            uturns = sum(1 for t in session.raw if t.role == "user")
            if uturns and uturns % session.tone_every == 0:
                read = await ctx.provider.tone(memory.raw_transcript(session))
                session.tone_reads.append(read.model_dump())
                if read.escalate:
                    session.tone_escalate_streak += 1
                    if read.severity == "crisis" or session.tone_escalate_streak >= 2:
                        _escalate(session)
                else:
                    session.tone_escalate_streak = 0

    # 4. hard re-route into Crisis (D7) — latched, carries the shared memory
    if session.escalated and session.pipeline != "crisis":
        session.pipeline = "crisis"
        session.rerouted = True
        session.stage = "hold"
        session.asked = 0
        session.awaiting = ""

    # 5. compress the window if it has grown past threshold (D5)
    await memory.maybe_compress(session, ctx.provider)

    # 6. dispatch to the active pipeline
    from .pipelines import career, crisis as crisis_pipe, medium, small

    registry = {"career": career, "medium": medium, "small": small, "crisis": crisis_pipe}
    pipeline = registry.get(session.pipeline, career)
    step = await pipeline.step(session, answer, data, ctx)
    session.awaiting = step.get("type", "")
    return step
