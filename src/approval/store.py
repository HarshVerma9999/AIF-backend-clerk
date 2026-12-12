"""The dashboard's database (K3). Owner: Krishna Mathur.

Plain functions over SQLite, shared by the API, the tests and the learning job. A3 reads the `feedback`
table read-only. It holds the clerk's verdicts, the approval gate (actions wait as pending and run only
after a named person approves; the actions are stubs that only write to the log), the audit-sample checks,
and an append-only audit trail in which each row's SHA-256 covers the row before it. Nothing here calls a
model or leaves the laptop.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_DB = REPO / "data" / "out" / "approval" / "clerk.sqlite"

# The six fixed choices (MASTER_INSTRUCTIONS 2c), spelled as A3 reads them in src/matcher/learn.py.
VERDICTS = ("same_trade", "not_same_trade", "partner_is_other_record", "real_break", "false_alarm", "system_wrong")
# The simulator's break types (config/notegen.yaml), the labels triage learns from.
BREAK_TYPES = ("Price", "Quantity", "Fee", "Date", "Account", "Missing", "Duplicate")
# MASTER_INSTRUCTIONS 4b. Three tasks read this table: change a column only by agreeing in the issue first.
FEEDBACK_COLUMNS = ["case_id", "ours_id", "theirs_id", "verdict", "break_type", "note", "clerk", "time", "model_version"]
GENESIS = "0" * 64

SCHEMA = """
CREATE TABLE IF NOT EXISTS feedback (
    case_id TEXT NOT NULL, ours_id TEXT NOT NULL DEFAULT '', theirs_id TEXT NOT NULL DEFAULT '',
    verdict TEXT NOT NULL, break_type TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
    clerk TEXT NOT NULL, time TEXT NOT NULL, model_version TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, case_id TEXT NOT NULL DEFAULT '',
    draft TEXT NOT NULL, proposed_by TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
    decided_by TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '', time TEXT NOT NULL,
    decided_at TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS audit_checks (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ours_id TEXT NOT NULL, theirs_id TEXT NOT NULL,
    picked_because TEXT NOT NULL, result TEXT NOT NULL, clerk TEXT NOT NULL, time TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, actor TEXT NOT NULL, kind TEXT NOT NULL,
    case_id TEXT NOT NULL DEFAULT '', payload TEXT NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events
    BEGIN SELECT RAISE(ABORT, 'the audit trail is append-only'); END;
CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events
    BEGIN SELECT RAISE(ABORT, 'the audit trail is append-only'); END;
"""


class StoreError(ValueError):
    """A request the store refuses. The message is shown to the clerk as it is."""


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def connect(path: Path | str = DEFAULT_DB) -> sqlite3.Connection:
    """Open (and if needed create) the database, with every table in place."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


# ---------------------------------------------------------------- audit trail
def _hash(prev: str, at: str, actor: str, kind: str, case_id: str, payload: str) -> str:
    body = json.dumps([prev, at, actor, kind, case_id, payload], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def append_event(con: sqlite3.Connection, kind: str, actor: str, case_id: str = "", payload: dict | None = None) -> dict:
    """Add one row to the audit trail. Its hash covers the previous row's hash."""
    p = json.dumps(payload or {}, sort_keys=True, ensure_ascii=False)
    last = con.execute("SELECT hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
    prev = last["hash"] if last else GENESIS
    at = now()
    h = _hash(prev, at, actor, kind, case_id, p)
    cur = con.execute("INSERT INTO events (at, actor, kind, case_id, payload, prev_hash, hash) VALUES (?,?,?,?,?,?,?)",
                      (at, actor, kind, case_id, p, prev, h))
    con.commit()
    return {"seq": cur.lastrowid, "at": at, "actor": actor, "kind": kind, "case_id": case_id,
            "payload": payload or {}, "prev_hash": prev, "hash": h}


def list_events(con: sqlite3.Connection, limit: int = 200) -> list[dict]:
    """The newest events first."""
    rows = con.execute("SELECT * FROM events ORDER BY seq DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) | {"payload": json.loads(r["payload"])} for r in rows]


def verify_chain(con: sqlite3.Connection) -> tuple[bool, int | None, int]:
    """(ok, the first changed row's seq or None, rows checked). Recomputes every hash from the start."""
    prev, n = GENESIS, 0
    for r in con.execute("SELECT * FROM events ORDER BY seq"):
        n += 1
        if r["prev_hash"] != prev or _hash(prev, r["at"], r["actor"], r["kind"], r["case_id"], r["payload"]) != r["hash"]:
            return False, r["seq"], n
        prev = r["hash"]
    return True, None, n


# ---------------------------------------------------------------- the clerk's verdicts
def save_feedback(con: sqlite3.Connection, *, case_id: str, ours_id: str, theirs_id: str, verdict: str, clerk: str,
                  model_version: str, note: str = "", break_type: str = "", time: str | None = None) -> dict:
    """Check one verdict against the fixed choices, save it with its note, and log it."""
    case_id, clerk, break_type = (case_id or "").strip(), (clerk or "").strip(), (break_type or "").strip()
    if not case_id:
        raise StoreError("A verdict needs a case id.")
    if not clerk:
        raise StoreError("Enter your name before saving a verdict.")
    if verdict not in VERDICTS:
        raise StoreError(f"'{verdict}' is not one of the six verdicts.")
    if verdict == "real_break":
        if break_type not in BREAK_TYPES:
            raise StoreError("Choose the break type for a real break.")
    elif break_type:
        raise StoreError("A break type goes only with the verdict real_break.")
    if verdict == "partner_is_other_record" and not (ours_id and theirs_id):
        raise StoreError("Pick the other record that is the partner.")
    row = {"case_id": case_id, "ours_id": ours_id or "", "theirs_id": theirs_id or "", "verdict": verdict,
           "break_type": break_type, "note": (note or "").strip(), "clerk": clerk, "time": time or now(),
           "model_version": model_version or ""}
    con.execute(f"INSERT INTO feedback ({', '.join(FEEDBACK_COLUMNS)}) VALUES ({', '.join('?' * len(FEEDBACK_COLUMNS))})",
                [row[c] for c in FEEDBACK_COLUMNS])
    con.commit()
    append_event(con, "verdict_saved", clerk, case_id,
                 {k: row[k] for k in ("ours_id", "theirs_id", "verdict", "break_type", "model_version")} | {"has_note": bool(row["note"])})
    return row


def list_feedback(con: sqlite3.Connection, case_id: str | None = None) -> list[dict]:
    """Verdicts oldest first, for one case or all."""
    q, args = "SELECT * FROM feedback", []
    if case_id:
        q, args = q + " WHERE case_id = ?", [case_id]
    return [dict(r) for r in con.execute(q + " ORDER BY time, rowid", args)]
