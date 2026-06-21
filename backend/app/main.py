"""FastAPI app — the seam between the three layers.

* LLM layer       -> /decision/start (SSE hero hop), /criteria, /gut, /premortem, /assumption
* Deterministic   -> /score  (pure MCDA: winner, dominant factor, what-flips-it)
* HITL + journal  -> /journal

The deterministic endpoints never call the LLM; the LLM endpoints never produce
a number that reaches a score.
"""

from __future__ import annotations

import json
from contextlib import asynccontextmanager

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, StreamingResponse
from pydantic import BaseModel

from . import db, mcda, memory, router, steps
from .llm import LLMProvider, resolve_provider
from .search import SearchProvider, resolve_search
from .session import STORE

# Resolved once at startup (auto: Ollama if the model is pulled, else mock).
_provider: LLMProvider | None = None
_search: SearchProvider | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _provider, _search
    db.init_db()
    _provider = await resolve_provider()
    _search = resolve_search()
    yield


app = FastAPI(title="Live the Path", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def provider() -> LLMProvider:
    assert _provider is not None
    return _provider


def _ctx() -> steps.Ctx:
    assert _provider is not None and _search is not None
    return steps.Ctx(provider=_provider, search=_search)


# --------------------------------------------------------------------------- #
# Request models
# --------------------------------------------------------------------------- #
class StartReq(BaseModel):
    text: str


class RouteLite(BaseModel):
    id: str
    label: str
    description: str = ""


class Reflection(BaseModel):
    route_id: str
    question: str
    answer: str


class ReflectionPayload(BaseModel):
    decision: str
    routes: list[RouteLite]
    reflections: list[Reflection] = []


class ScoreReq(BaseModel):
    routes: list[str]
    weights: dict[str, float]
    scores: dict[str, dict[str, float]]


class AssumptionReq(BaseModel):
    feasible: bool
    from_name: str = ""
    to_name: str = ""
    delta: float | None = None
    winner_label: str = ""
    challenger_label: str = ""


class PremortemReq(BaseModel):
    decision: str
    route_label: str
    route_desc: str = ""


class JournalReq(BaseModel):
    decision: str
    criteria: list[dict] = []
    weights: dict[str, float] = {}
    scores: dict[str, dict[str, float]] = {}
    winner: str
    assumption: str | None = None
    gut_route: str | None = None
    next_step: str | None = None


# --- routed-pipeline request models ----------------------------------------- #
class SessionStartReq(BaseModel):
    text: str
    name: str = ""
    why: str = ""


class ConfirmReq(BaseModel):
    session_id: str
    pipeline: str  # may correct the router's pick (D10)


class TurnReq(BaseModel):
    session_id: str
    answer: str = ""  # free-text answer
    data: dict | None = None  # structured answer (criteria list, weights/scores)


def _build_transcript(p: ReflectionPayload) -> str:
    lines = [f"Decision: {p.decision}", "", "Routes:"]
    labels = {r.id: r.label for r in p.routes}
    for r in p.routes:
        lines.append(f"- {r.id} ({r.label}): {r.description}")
    lines.append("")
    lines.append("Reflections:")
    for rf in p.reflections:
        lines.append(f"[{rf.route_id} {labels.get(rf.route_id, '')}]")
        lines.append(f"Q: {rf.question}")
        lines.append(f"A: {rf.answer}")
    return "\n".join(lines)


FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:3000")


# --------------------------------------------------------------------------- #
# Root + health
# --------------------------------------------------------------------------- #
@app.get("/")
async def root():
    # The app lives on the frontend; bounce there instead of a bare 404.
    return RedirectResponse(FRONTEND_URL)


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "provider": provider().name,
        "search": _search.name if _search else "none",
    }


# --------------------------------------------------------------------------- #
# Routed pipelines — the step-server (D1–D11)
# --------------------------------------------------------------------------- #
@app.post("/api/session/start")
async def session_start(req: SessionStartReq):
    """Router classifies the opening text; the user confirms the pick (D10)."""
    s = STORE.create(req.text)
    s.name = req.name.strip()
    s.why = req.why.strip()
    # Cache the user's own reason so criteria distillation + later prompts see it,
    # and fold it into the safety/routing scan (distress can surface in the "why").
    if s.why:
        memory.record(s, "user", f"Why this matters to me: {s.why}")
    classify_text = f"{req.text}\n{s.why}".strip() if s.why else req.text
    decision, budget = await router.classify(classify_text, provider())
    s.pipeline = decision.pipeline
    s.budget = budget
    return {
        "session_id": s.id,
        "detected": decision.pipeline,
        "rationale": decision.rationale,
        "budget": budget,
    }


def _init_pipeline(s) -> None:
    """Set the entry stage for the (possibly user-corrected) pipeline."""
    s.budget = router.PIPELINE_BUDGET.get(s.pipeline, s.budget)
    s.asked = 0
    s.route_cursor = 0
    s.q_in_route = 0
    s.awaiting = ""
    if s.pipeline in ("career", "medium"):
        s.stage = "hero_pending"  # hero SSE runs next
    elif s.pipeline == "small":
        s.stage = "probe"
    else:  # crisis
        s.stage = "hold"


@app.post("/api/session/confirm")
async def session_confirm(req: ConfirmReq):
    s = STORE.get(req.session_id)
    if s is None:
        return {"type": "error", "message": "unknown session"}
    s.pipeline = req.pipeline
    s.confirmed = True
    _init_pipeline(s)
    if s.pipeline in ("career", "medium"):
        return steps.hero()  # frontend opens the hero SSE, then calls /api/turn
    # small / crisis: produce the first step immediately
    return await steps.advance(s, "", None, _ctx())


@app.get("/api/session/{session_id}/hero")
async def session_hero(session_id: str):
    """Streamed hero hop (Career/Medium). Stores decision+routes into the session."""
    s = STORE.get(session_id)

    async def event_stream():
        if s is None:
            yield f"data: {json.dumps({'type': 'error', 'message': 'unknown session'})}\n\n"
            return
        try:
            async for ev in provider().stream_hero(s.text):
                if ev.get("type") == "result":
                    data = ev["data"]
                    s.decision = data.get("decision", "")
                    s.deeper_question = data.get("deeper_question")
                    s.routes = data.get("routes", [])
                    s.stage = "explore"
                yield f"data: {json.dumps(ev)}\n\n"
        except Exception as exc:  # last-resort guard
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@app.post("/api/turn")
async def turn(req: TurnReq):
    """The conversation loop: memory → safety → tone → escalation → next step."""
    s = STORE.get(req.session_id)
    if s is None:
        return {"type": "error", "message": "unknown session"}
    return await steps.advance(s, req.answer, req.data, _ctx())


# --------------------------------------------------------------------------- #
# Hop A — hero hop, streamed thinking (SSE)
# --------------------------------------------------------------------------- #
@app.post("/api/decision/start")
async def decision_start(req: StartReq):
    async def event_stream():
        try:
            async for ev in provider().stream_hero(req.text):
                yield f"data: {json.dumps(ev)}\n\n"
        except Exception as exc:  # last-resort guard
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# --------------------------------------------------------------------------- #
# Hop C — criteria distillation + hidden factor (#1)
# --------------------------------------------------------------------------- #
@app.post("/api/criteria")
async def criteria(p: ReflectionPayload):
    result = await provider().criteria(_build_transcript(p))
    return result.model_dump()


# --------------------------------------------------------------------------- #
# Hop D — gut-pull hypothesis (#5 input)
# --------------------------------------------------------------------------- #
@app.post("/api/gut")
async def gut(p: ReflectionPayload):
    route_ids = [r.id for r in p.routes]
    result = await provider().gut(_build_transcript(p), route_ids)
    return result.model_dump()


# --------------------------------------------------------------------------- #
# Step 4 — deterministic scoring (NO LLM)
# --------------------------------------------------------------------------- #
@app.post("/api/score")
async def score(req: ScoreReq):
    return mcda.report(req.routes, req.weights, req.scores)


# --------------------------------------------------------------------------- #
# Hop F — assumption phrasing (grounded in the flip)
# --------------------------------------------------------------------------- #
@app.post("/api/assumption")
async def assumption(req: AssumptionReq):
    result = await provider().assumption(req.model_dump())
    return result.model_dump()


# --------------------------------------------------------------------------- #
# Hop E — winning-route pre-mortem (#3, advisory)
# --------------------------------------------------------------------------- #
@app.post("/api/premortem")
async def premortem(req: PremortemReq):
    result = await provider().premortem(req.decision, req.route_label, req.route_desc)
    return result.model_dump()


# --------------------------------------------------------------------------- #
# Step 7 — decision journal (#6)
# --------------------------------------------------------------------------- #
@app.post("/api/journal")
async def journal_write(req: JournalReq):
    return db.write_entry(req.model_dump())


@app.get("/api/journal")
async def journal_list():
    return {"entries": db.list_entries()}
