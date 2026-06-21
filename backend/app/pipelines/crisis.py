"""Crisis pipeline — reflection + resources, NO scoring, NO verdict (D1, D7).

Entered by the router on a safety signal, or re-routed into mid-flow when the
flag latches (D7) — in which case it reads the existing shared memory and
acknowledges what was said instead of restarting. Maximum sensitivity: it never
weighs options, never scores, never recommends. It holds space, then surfaces
support resources.
"""

from __future__ import annotations

from .. import memory, steps
from ..session import Session

HOLD_EXCHANGES = 2  # gentle exchanges before surfacing resources

_RESOURCES = [
    {"label": "Find a helpline in your country — findahelpline.com", "href": "https://findahelpline.com"},
    {"label": "US & Canada: call or text 988", "href": "tel:988"},
    {"label": "UK & ROI — Samaritans: 116 123", "href": "tel:116123"},
]


async def step(session: Session, answer: str, data, ctx) -> dict:
    st = session.stage
    if st in ("hold", "intake"):
        transcript = memory.raw_transcript(session) or session.text
        reply = await ctx.provider.crisis_reply(transcript, session.rerouted)
        memory.record(session, "assistant", reply.message)
        session.rerouted = False  # acknowledge the slow-down only once
        session.asked += 1
        if session.asked >= HOLD_EXCHANGES:
            session.stage = "resources"
        return steps.crisis(reply.message, allow_input=True)
    if st == "resources":
        session.stage = "done"
        return steps.resources(
            "There's no decision to force today. If anything feels unsafe, please reach "
            "out — you deserve support, and you don't have to sort this alone.",
            _RESOURCES,
        )
    return steps.done()
