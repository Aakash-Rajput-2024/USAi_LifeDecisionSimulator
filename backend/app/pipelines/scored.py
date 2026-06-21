"""Shared scored-flow engine for the Career and Medium pipelines.

Reproduces the original linear flow — explore → criteria → reckoning → (premortem)
→ pros/cons closing frame → journal — but now via the step protocol, with adaptive
questioning (D5/item 4) replacing the old hard-coded reflective templates.

Career and Medium are thin configs over this engine (``do_premortem`` is the only
difference today, D4/D11). The full MCDA terminal lives here; ``mcda`` is the only
place numbers are computed and it never sees the LLM (R2).
"""

from __future__ import annotations

from .. import db, mcda, memory, steps
from ..session import Session

QPER = 2  # questions per route before advancing to the next route


async def step(session: Session, answer: str, data, ctx, *, do_premortem: bool) -> dict:
    st = session.stage
    if st == "explore":
        # One-time route curation: the user opted in to any suggested paths on the
        # thinking screen — we never force the AI's extra options on them.
        if not session.routes_curated:
            _curate_routes(session, data)
            # Scale the question budget to the routes actually kept (≈2/route), so
            # dropping options shortens the reflection instead of dragging it out.
            session.budget = min(session.budget, max(2, len(session.routes)) * QPER)
            session.routes_curated = True
        return await _explore(session, ctx, do_premortem)
    if st == "await_future":
        if answer.strip():
            session.future_vision = answer.strip()  # cached; already in memory (free-text)
        return await _to_criteria(session, ctx)
    if st == "await_criteria":
        if isinstance(data, dict) and data.get("criteria"):
            session.criteria = data["criteria"]
        # Pros/cons now comes BEFORE the comparison (qualitative, no scores yet).
        return await _to_proscons_pre(session, ctx, do_premortem)
    if st == "await_proscons_pre":
        session.stage = "await_scoring"
        return steps.scoring(session.routes, session.criteria, session.gut)
    if st == "await_scoring":
        return await _reckon(session, data, ctx, do_premortem)
    if st == "await_premortem":
        return await _to_lockin(session, ctx)
    if st == "await_lockin":
        return await _to_story(session, data, ctx)
    if st == "await_story":
        return _finish(session)
    return _finish(session)


# --------------------------------------------------------------------------- #
def _curate_routes(session: Session, data) -> None:
    """Keep only the routes the user opted to carry forward (feature: ask before
    adding paths). The user-named routes are always kept; suggested ones are added
    only if the user accepted them. Falls back to all routes if the set is too small."""
    if not isinstance(data, dict):
        return
    kept = data.get("kept_routes")
    if not kept:
        return
    keptset = set(kept)
    filtered = [r for r in session.routes if r["id"] in keptset]
    if len(filtered) >= 2:
        session.routes = filtered


async def _explore(session: Session, ctx, do_premortem: bool) -> dict:
    routes = session.routes
    if session.asked >= session.budget or session.route_cursor >= len(routes):
        return await _to_future(session, ctx)
    route = routes[session.route_cursor]
    pipeline = "career" if do_premortem else "medium"
    nq = await ctx.provider.next_question(
        pipeline,
        memory.transcript_for_prompt(session),
        {
            "route": route,
            "asked": session.asked,
            "budget": session.budget,
            "q_in_route": session.q_in_route,
            "asked_questions": session.asked_questions,  # never repeat (item 2)
            "name": session.name,
        },
    )
    if nq.done:
        return await _to_future(session, ctx)
    session.asked += 1
    session.q_in_route += 1
    if session.q_in_route >= QPER:
        session.q_in_route = 0
        session.route_cursor += 1
    session.asked_questions.append(nq.question)
    memory.record(session, "assistant", nq.question, route.get("id"))
    return steps.question(nq.question, route.get("id"), session.asked, session.budget)


async def _to_future(session: Session, ctx) -> dict:
    """Self-projection (feature: see the future by yourself). We name the path they
    seem to be leaning toward, but the user writes the future — the AI does not."""
    transcript = memory.transcript_for_prompt(session)
    route_ids = [r["id"] for r in session.routes]
    if not session.gut:
        gut = await ctx.provider.gut(transcript, route_ids)
        session.gut = gut.model_dump()
    gut_id = (session.gut or {}).get("gut_route")
    gut_label = next(
        (r["label"] for r in session.routes if r["id"] == gut_id),
        "the path you keep coming back to",
    )
    session.stage = "await_future"
    return steps.future(gut_label, session.decision)


async def _to_criteria(session: Session, ctx) -> dict:
    transcript = memory.transcript_for_prompt(session)
    crit = await ctx.provider.criteria(transcript)
    session.criteria = [c.model_dump() for c in crit.criteria]
    session.hidden_factor = crit.hidden_factor.model_dump() if crit.hidden_factor else None
    if not session.gut:  # already computed at the future step in the normal flow
        route_ids = [r["id"] for r in session.routes]
        gut = await ctx.provider.gut(transcript, route_ids)
        session.gut = gut.model_dump()
    session.stage = "await_criteria"
    return steps.criteria_review(session.criteria, session.hidden_factor)


async def _reckon(session: Session, data, ctx, do_premortem: bool) -> dict:
    data = data or {}
    weights = data.get("weights", {})
    scores = data.get("scores", {})
    gut_route = data.get("gut_route")
    route_ids = [r["id"] for r in session.routes]
    report = mcda.report(route_ids, weights, scores)
    session.weights, session.scores, session.report = weights, scores, report
    if gut_route:
        session.gut = {**(session.gut or {}), "gut_route": gut_route}

    flip = report["flip"]
    crit_name = {c["id"]: c["name"] for c in session.criteria}
    route_label = {r["id"]: r["label"] for r in session.routes}
    asmp = await ctx.provider.assumption(
        {
            "feasible": flip["feasible"],
            "from_name": crit_name.get(flip["from_criterion"], flip["from_criterion"]),
            "to_name": crit_name.get(flip["to_criterion"], flip["to_criterion"]),
            "delta": flip["delta"],
            "winner_label": route_label.get(report["winner"], report["winner"]),
            "challenger_label": route_label.get(flip["challenger"], flip["challenger"]),
            # The factor doing the most work — lets the "no flip" case name a real
            # priority instead of a circular "robust to trade-offs" sentence.
            "dominant_name": crit_name.get(
                report["dominant_factor"]["criterion"], report["dominant_factor"]["criterion"]
            ),
        }
    )
    session.assumption = asmp.assumption

    if do_premortem:
        winner = next((r for r in session.routes if r["id"] == report["winner"]), session.routes[0])
        prem = await ctx.provider.premortem(session.decision, winner["label"], winner.get("description", ""))
        session.premortem = prem.model_dump()
        session.stage = "await_premortem"
        return steps.premortem(session.premortem["failure_modes"], winner["label"], session.assumption)
    return await _to_lockin(session, ctx)


async def _to_proscons_pre(session: Session, ctx, do_premortem: bool) -> dict:
    """Qualitative pros/cons of each route BEFORE the numeric comparison (feature 1).

    Grounded in the route descriptions + the criteria + what the person said — no
    scores exist yet, so R2 (no model-emitted numbers) is trivially safe.
    """
    pipeline = "career" if do_premortem else "medium"
    options = [{"label": r["label"], "description": r.get("description", "")} for r in session.routes]
    pc = await ctx.provider.pros_cons(
        pipeline,
        {
            "decision": session.decision,
            "options": options,
            "criteria": session.criteria,
            "transcript": memory.transcript_for_prompt(session),
            "name": session.name,
            "phase": "pre",
        },
    )
    session.stage = "await_proscons_pre"
    return steps.pros_cons(
        [o.model_dump() for o in pc.options],
        "Here's how each path looks before you weigh them — ready to compare?",
        None,
    )


async def _to_lockin(session: Session, ctx) -> dict:
    """The commit moment: surface the worst case ONE more time, then lock in (feature 3)."""
    report = session.report or {}
    winner = next((r for r in session.routes if r["id"] == report.get("winner")), session.routes[0])
    failure_modes = (session.premortem or {}).get("failure_modes", [])
    session.stage = "await_lockin"
    return steps.lockin(
        winner_label=winner["label"],
        assumption=session.assumption,
        failure_modes=failure_modes,
        route_id=winner["id"],
        decision=session.decision,
    )


def _story_query(decision: str, route_label: str) -> str:
    return f"real person who chose to {route_label} and succeeded — story. Context: {decision}"[:240]


async def _to_story(session: Session, data, ctx) -> dict:
    """After lock-in: browse the web for someone who walked a similar path and thrived,
    and tell their story warmly (feature 4). Degrades to an illustrative story offline."""
    report = session.report or {}
    data = data or {}
    chosen_id = data.get("route_id") or report.get("winner")
    route = next((r for r in session.routes if r["id"] == chosen_id), session.routes[0])
    # The model names a real person who walked a similar path; we look them up so the
    # story is grounded in real facts with a real source (no fabricated citations).
    try:
        ex = await ctx.provider.exemplar(session.decision, route["label"])
        exemplar = (ex.name or "").strip()
    except Exception:
        exemplar = ""
    query = exemplar or _story_query(session.decision, route["label"])
    try:
        results = await ctx.search.search(query)
    except Exception:
        results = []
    insp = await ctx.provider.inspiration(
        {
            "decision": session.decision,
            "route_label": route["label"],
            "name": session.name,
            "results": results,
            "exemplar": exemplar,
        }
    )
    session.inspiration = insp.model_dump()
    session.stage = "await_story"
    return steps.story(insp.person, insp.story, insp.source, insp.relevance, route["label"])


def _next_step(session: Session) -> str | None:
    if not session.report:
        return None
    wl = next((r["label"] for r in session.routes if r["id"] == session.report["winner"]), "this route")
    return (
        f'Before you commit, go close the gap — talk to two people who actually chose '
        f'"{wl}" and ask them the one thing your decision hinges on. Then decide.'
    )


def _finish(session: Session) -> dict:
    journal = None
    if session.report:
        try:
            journal = db.write_entry(
                {
                    "decision": session.decision,
                    "criteria": session.criteria,
                    "weights": session.weights,
                    "scores": session.scores,
                    "winner": session.report["winner"],
                    "assumption": session.assumption,
                    "gut_route": (session.gut or {}).get("gut_route"),
                    "next_step": _next_step(session),
                }
            )
        except Exception:
            journal = None
    winner_label = None
    if session.report:
        winner_label = next(
            (r["label"] for r in session.routes if r["id"] == session.report["winner"]), None
        )
    insp = session.inspiration or {}
    session.stage = "done"
    return steps.done(
        journal=journal,
        report=session.report,
        assumption=session.assumption,
        decision=session.decision,
        winner_label=winner_label,
        next_step=_next_step(session),
        quote=insp.get("quote"),
        quote_author=insp.get("quote_author"),
        name=session.name,
    )
