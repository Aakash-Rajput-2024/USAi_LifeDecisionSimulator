"""The four distinct decision pipelines (D3).

Each module exposes ``async def step(session, answer, data, ctx) -> dict`` and
advances the session's stage cursor, returning the next Step. They share the
substrate (memory, tone, provider, mcda) but own their sequence + terminal (D4).
Career and Medium are thin configs over the shared scored engine (``scored.py``);
Small and Crisis are genuinely distinct.
"""
