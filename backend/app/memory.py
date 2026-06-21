"""Rolling memory (D5 / items 3 & 5).

Two retention policies over the same turns:

* ``summary`` + ``window``  — the *summary loop*. Each answer appends to the
  window (free, no LLM). The next-question prompt is conditioned on
  ``summary + window`` so it always "feels heard" from the recent verbatim
  turns. Only when the window grows past a threshold do we spend one light-model
  call to fold the oldest turns into ``summary`` — compression is occasional,
  not per-turn.
* ``raw``  — the *tone transcript*. The same turns, never trimmed, never
  compressed. Fed to the tone bot (tone.py).
"""

from __future__ import annotations

import os

from .session import Session, Turn

WINDOW_CHARS = int(os.environ.get("MEMORY_WINDOW_CHARS", "1400"))
KEEP_RECENT = int(os.environ.get("MEMORY_KEEP_RECENT", "4"))


def record(session: Session, role: str, text: str, route_id: str | None = None) -> None:
    """Append a turn to BOTH transcripts (window + raw)."""
    if not (text and text.strip()):
        return
    t = Turn(role=role, text=text.strip(), route_id=route_id)
    session.window.append(t)
    session.raw.append(t)


def _fmt(turns: list[Turn]) -> str:
    out = []
    for t in turns:
        who = "User" if t.role == "user" else "Guide"
        out.append(f"{who}: {t.text}")
    return "\n".join(out)


def transcript_for_prompt(session: Session) -> str:
    """summary + recent window — what every adaptive next-question is conditioned on."""
    parts: list[str] = []
    if session.summary:
        parts.append("Summary of earlier conversation:\n" + session.summary)
    if session.window:
        parts.append("Most recent exchange:\n" + _fmt(session.window))
    if not parts:
        parts.append(f"The decision: {session.text}")
    return "\n\n".join(parts)


def raw_transcript(session: Session) -> str:
    """The full, never-trimmed transcript — for the tone bot (item 5)."""
    return _fmt(session.raw)


async def maybe_compress(session: Session, provider) -> None:
    """Fold the oldest window turns into ``summary`` only when it grows too large."""
    size = sum(len(t.text) for t in session.window)
    if size <= WINDOW_CHARS or len(session.window) <= KEEP_RECENT:
        return
    keep = session.window[-KEEP_RECENT:]
    fold = session.window[:-KEEP_RECENT]
    try:
        session.summary = await provider.compress(session.summary, _fmt(fold))
    except Exception:
        # Never let compression break a session; fall back to a cheap concat.
        prefix = (session.summary + "\n") if session.summary else ""
        session.summary = (prefix + _fmt(fold))[-WINDOW_CHARS:]
    session.window = keep
