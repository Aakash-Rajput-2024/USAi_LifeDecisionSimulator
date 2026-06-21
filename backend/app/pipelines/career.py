"""Career / Future pipeline — full MCDA terminal (D1).

The original flagship flow, unchanged in shape: hero stream → adaptive per-route
reflection → criteria + hidden factor → WeightDuel reckoning → winner + flip +
assumption → winning-route pre-mortem → pros/cons closing frame → journal.
"""

from __future__ import annotations

from . import scored


async def step(session, answer, data, ctx) -> dict:
    return await scored.step(session, answer, data, ctx, do_premortem=True)
