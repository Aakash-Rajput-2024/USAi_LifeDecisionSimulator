"""Medium pipeline — light MCDA terminal (D1).

Same scored shape as Career but lighter: smaller question budget (set at confirm)
and the winning-route pre-mortem is skipped. Still ends in the pros/cons closing
frame + journal.
"""

from __future__ import annotations

from . import scored


async def step(session, answer, data, ctx) -> dict:
    return await scored.step(session, answer, data, ctx, do_premortem=False)
