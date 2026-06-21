"""Decision journal (Step 7) — zero-config SQLite.

Honest "review & improve" loop: records what was decided, the weights set, and
the flagged assumption, then prompts a revisit. It does NOT claim the model
learns — it just gives the *user* a record to revisit and combats hindsight bias.
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone

DB_PATH = os.environ.get("JOURNAL_DB", os.path.join(os.path.dirname(__file__), "..", "journal.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS journal (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    decision TEXT NOT NULL,
    criteria_json TEXT NOT NULL,
    weights_json TEXT NOT NULL,
    scores_json TEXT NOT NULL,
    winner TEXT NOT NULL,
    assumption TEXT,
    gut_route TEXT,
    next_step TEXT,
    revisit_at TEXT
);
"""


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute(SCHEMA)


def write_entry(entry: dict) -> dict:
    now = datetime.now(timezone.utc)
    revisit_at = (now + timedelta(days=30)).isoformat()
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO journal
              (created_at, decision, criteria_json, weights_json, scores_json,
               winner, assumption, gut_route, next_step, revisit_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                now.isoformat(),
                entry["decision"],
                json.dumps(entry.get("criteria", [])),
                json.dumps(entry.get("weights", {})),
                json.dumps(entry.get("scores", {})),
                entry["winner"],
                entry.get("assumption"),
                entry.get("gut_route"),
                entry.get("next_step"),
                revisit_at,
            ),
        )
        entry_id = cur.lastrowid
    return {"id": entry_id, "created_at": now.isoformat(), "revisit_at": revisit_at}


def list_entries() -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM journal ORDER BY created_at DESC"
        ).fetchall()
    out = []
    for r in rows:
        out.append(
            {
                "id": r["id"],
                "created_at": r["created_at"],
                "decision": r["decision"],
                "criteria": json.loads(r["criteria_json"]),
                "weights": json.loads(r["weights_json"]),
                "scores": json.loads(r["scores_json"]),
                "winner": r["winner"],
                "assumption": r["assumption"],
                "gut_route": r["gut_route"],
                "next_step": r["next_step"],
                "revisit_at": r["revisit_at"],
            }
        )
    return out
