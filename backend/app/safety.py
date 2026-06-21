"""Tier-1 crisis detection — deterministic, always-on, offline (D6).

This is a *safety floor*, not an optimization. It runs on every user message
before any model is consulted, so a genuine crisis signal is caught even when
the reasoning model (or the light tone model) is absent or slow.

High precision is the priority: curated, word-boundary phrases, so we don't
yank an ordinary anxious session into the crisis pipeline on a stray word.
The nuanced, lower-precision read is the Tier-2 tone bot's job (tone.py).
"""

from __future__ import annotations

import re

# Specific, high-severity phrases. Word boundaries keep precision high.
_PATTERNS = [
    r"\bkill(?:ing)?\s+myself\b",
    r"\bend(?:ing)?\s+(?:my\s+life|it\s+all)\b",
    r"\bwant(?:ing)?\s+to\s+die\b",
    r"\bbetter\s+off\s+dead\b",
    r"\bno\s+(?:point|reason)\s+(?:in\s+)?(?:living|to\s+live|going\s+on)\b",
    r"\bsuicid(?:e|al)\b",
    r"\bself[-\s]?harm\b",
    r"\bharm(?:ing)?\s+myself\b",
    r"\bhurt(?:ing)?\s+myself\b",
    r"\bcan'?t\s+(?:go\s+on|do\s+this\s+anymore|take\s+it\s+anymore)\b",
    r"\bgive\s+up\s+on\s+life\b",
    r"\bno\s+way\s+out\b",
    r"\bnothing\s+(?:to\s+live\s+for|matters\s+anymore)\b",
]

_RE = re.compile("|".join(_PATTERNS), re.IGNORECASE)


def scan(text: str | None) -> str | None:
    """Return the matched distress phrase if one is present, else None."""
    if not text:
        return None
    m = _RE.search(text)
    return m.group(0).strip() if m else None
