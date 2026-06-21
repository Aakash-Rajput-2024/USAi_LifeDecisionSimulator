"""Small pipeline — facts + pros/cons, NO scoring (D1).

Hard cap of 3 questions (D10). Probes *why* the user leans each way, then pulls
exact facts via backend-orchestrated web retrieval (D9), and ends in the pros/cons
closing frame. No MCDA, no journal-as-decision — so R2 is trivially safe (there is
no score for a number to corrupt).
"""

from __future__ import annotations

from .. import memory, steps
from ..session import Session

HARD_CAP = 3


async def step(session: Session, answer: str, data, ctx) -> dict:
    st = session.stage
    if st in ("probe", "intake"):
        if session.asked >= HARD_CAP:
            return await _to_facts(session, ctx)
        nq = await ctx.provider.next_question(
            "small",
            memory.transcript_for_prompt(session),
            {
                "asked": session.asked,
                "asked_questions": session.asked_questions,  # never repeat (item 2)
                "name": session.name,
            },
        )
        if nq.done and session.asked >= 1:
            return await _to_facts(session, ctx)
        session.asked += 1
        session.asked_questions.append(nq.question)
        memory.record(session, "assistant", nq.question)
        return steps.question(nq.question, None, session.asked, HARD_CAP)
    if st == "facts":
        return await _to_proscons(session, ctx)
    if st == "proscons":
        session.stage = "done"
        return steps.done(report=None, facts=session.facts, decision=session.text)
    return steps.done()


async def _to_facts(session: Session, ctx) -> dict:
    try:
        claims = await ctx.search.search(session.text)
    except Exception:
        claims = []
    session.facts = claims
    session.stage = "facts"
    return steps.facts(claims)


async def _to_proscons(session: Session, ctx) -> dict:
    pc = await ctx.provider.pros_cons(
        "small", {"decision": session.text, "options": [], "facts": session.facts}
    )
    session.stage = "proscons"
    return steps.pros_cons(
        [o.model_dump() for o in pc.options],
        "Does this help you make up your mind?",
        None,
    )
