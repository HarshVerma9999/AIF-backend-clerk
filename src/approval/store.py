"""The dashboard's database (K3). Owner: Krishna Mathur.

Plain functions over SQLite, shared by the API, the tests and the learning job. A3 reads the `feedback`
table read-only. The file also holds the audit-sample checks and the audit trail. The audit trail is not
built here: it is `src/audit/log.py` from pull request #14 (append-only, a SHA-256 chain over every event),
kept in the same SQLite file, as the team decided on 12 December. The approval gate is the orchestrator's
(`src/agents/orchestrator.py`), reached through `src/api`. Nothing here calls a model or leaves the laptop.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from src.audit.log import AuditLog

REPO = Path(__file__).resolve().parents[2]
DEFAULT_DB = REPO / "data" / "out" / "approval" / "clerk.sqlite"

# The six fixed choices (MASTER_INSTRUCTIONS 2c), spelled as A3 reads them in src/matcher/learn.py.
VERDICTS = ("same_trade", "not_same_trade", "partner_is_other_record", "real_break", "false_alarm", "system_wrong")
# The simulator's break types (config/notegen.yaml), the labels triage learns from.
BREAK_TYPES = ("Price", "Quantity", "Fee", "Date", "Account", "Missing", "Duplicate")
# MASTER_INSTRUCTIONS 4b. Three tasks read this table: change a column only by agreeing in the issue first.
FEEDBACK_COLUMNS = ["case_id", "ours_id", "theirs_id", "verdict", "break_type", "note", "clerk", "time", "model_version"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS feedback (
    case_id TEXT NOT NULL, ours_id TEXT NOT NULL DEFAULT '', theirs_id TEXT NOT NULL DEFAULT '',
    verdict TEXT NOT NULL, break_type TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
    clerk TEXT NOT NULL, time TEXT NOT NULL, model_version TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS audit_checks (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ours_id TEXT NOT NULL, theirs_id TEXT NOT NULL,
    picked_because TEXT NOT NULL, result TEXT NOT NULL, clerk TEXT NOT NULL, time TEXT NOT NULL);
"""


class StoreError(ValueError):
    """A request the store refuses. The message is shown to the clerk as it is."""


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def connect(path: Path | str = DEFAULT_DB) -> sqlite3.Connection:
    """Open (and if needed create) the database, with every table in place, the audit trail included."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    AuditLog(path).close()                                   # creates the trail's table and triggers
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def _db_path(con: sqlite3.Connection) -> Path:
    return Path(con.execute("PRAGMA database_list").fetchone()[2])


# ---------------------------------------------------------------- audit trail (src/audit/log.py)
def append_event(con: sqlite3.Connection, kind: str, actor: str, case_id: str = "", payload: dict | None = None) -> dict:
    """Add one event to the audit trail through src/audit/log.py."""
    log = AuditLog(_db_path(con))
    try:
        return log.append(actor, kind, payload or {}, case_id)
    finally:
        log.close()


def list_events(con: sqlite3.Connection, limit: int = 200) -> list[dict]:
    """The newest events first."""
    log = AuditLog(_db_path(con))
    try:
        return list(reversed(log.events()))[:limit]
    finally:
        log.close()


def verify_chain(con: sqlite3.Connection) -> tuple[bool, int | None, int]:
    """(ok, the first changed row's seq or None, rows checked), from src/audit/log.py's verify()."""
    log = AuditLog(_db_path(con))
    try:
        v = log.verify()
    finally:
        log.close()
    return v["ok"], v["first_bad_seq"], v["checked"]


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


# ---------------------------------------------------------------- audit sample (H3, Net 1)
def record_audit_check(con: sqlite3.Connection, ours_id: str, theirs_id: str, picked_because: str, result: str,
                       clerk: str) -> dict:
    """A person's check of one automatic match picked for the audit sample."""
    if picked_because not in ("random", "lowest_score"):
        raise StoreError("picked_because must be random or lowest_score.")
    if result not in ("confirmed", "rejected"):
        raise StoreError("The result must be confirmed or rejected.")
    clerk = (clerk or "").strip()
    if not clerk:
        raise StoreError("Enter your name before checking a match.")
    row = {"ours_id": ours_id, "theirs_id": theirs_id, "picked_because": picked_because, "result": result,
           "clerk": clerk, "time": now()}
    con.execute("INSERT INTO audit_checks (ours_id, theirs_id, picked_because, result, clerk, time) VALUES (?,?,?,?,?,?)",
                list(row.values()))
    con.commit()
    append_event(con, "audit_check", clerk, "", row)
    return row


def list_audit_checks(con: sqlite3.Connection) -> list[dict]:
    """Every audit check, oldest first."""
    return [dict(r) for r in con.execute("SELECT * FROM audit_checks ORDER BY time, rowid")]


def audit_check_counts(con: sqlite3.Connection, picked_because: str = "random") -> dict:
    """Checks and wrong matches among the random part of the sample: the part the error bound uses."""
    r = con.execute("SELECT COUNT(*) AS n, SUM(result = 'rejected') AS k FROM audit_checks WHERE picked_because = ?",
                    (picked_because,)).fetchone()
    return {"checked": int(r["n"]), "wrong": int(r["k"] or 0)}
