"""The audit trail (M5): an append-only SQLite log with a hash chain (capstone guardrail "Audit and privacy").

Every step is one event: a case opened (with the document that came with it), the intake form, each tool
call, the finding, the verdict, the draft, the route, a person's approval or rejection, every act, the
kill switch. Each event's hash covers the previous event's hash, so changing or removing any event breaks
the chain from there on (verify()). SQLite triggers refuse UPDATE and DELETE on the table, so the log can
only grow through this code. Nothing leaves the laptop.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import date, datetime
from pathlib import Path

GENESIS = "0" * 64
SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL, day TEXT NOT NULL, actor TEXT NOT NULL, kind TEXT NOT NULL,
    case_id TEXT NOT NULL DEFAULT '', payload TEXT NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events
    BEGIN SELECT RAISE(ABORT, 'the audit log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events
    BEGIN SELECT RAISE(ABORT, 'the audit log is append-only'); END;
"""


def _body(at: str, day: str, actor: str, kind: str, case_id: str, payload: str) -> str:
    return json.dumps({"at": at, "day": day, "actor": actor, "kind": kind, "case_id": case_id, "payload": payload},
                      sort_keys=True)


def sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


class AuditLog:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path), check_same_thread=False)
        self.db.executescript(SCHEMA)

    def head(self) -> str:
        row = self.db.execute("SELECT hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
        return row[0] if row else GENESIS

    def append(self, actor: str, kind: str, payload: dict | None = None, case_id: str = "", day: str | None = None) -> dict:
        at = datetime.now().isoformat(timespec="milliseconds")
        day = day or date.today().isoformat()
        text = json.dumps(payload or {}, sort_keys=True, default=str)
        prev = self.head()
        h = hashlib.sha256((prev + _body(at, day, actor, kind, case_id, text)).encode()).hexdigest()
        cur = self.db.execute("INSERT INTO events (at, day, actor, kind, case_id, payload, prev_hash, hash) "
                              "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (at, day, actor, kind, case_id, text, prev, h))
        self.db.commit()
        return {"seq": cur.lastrowid, "hash": h}

    def events(self, day: str | None = None, kind: str | None = None, case_id: str | None = None) -> list[dict]:
        q, args = "SELECT seq, at, day, actor, kind, case_id, payload, prev_hash, hash FROM events WHERE 1=1", []
        for col, val in (("day", day), ("kind", kind), ("case_id", case_id)):
            if val is not None:
                q += f" AND {col} = ?"
                args.append(val)
        rows = self.db.execute(q + " ORDER BY seq", args).fetchall()
        keys = ["seq", "at", "day", "actor", "kind", "case_id", "payload", "prev_hash", "hash"]
        out = []
        for r in rows:
            e = dict(zip(keys, r))
            e["payload"] = json.loads(e["payload"])
            out.append(e)
        return out

    def verify(self) -> dict:
        """Recompute the whole chain. Any changed, removed or reordered event breaks it."""
        prev, n = GENESIS, 0
        for seq, at, day, actor, kind, case_id, payload, prev_hash, h in self.db.execute(
                "SELECT seq, at, day, actor, kind, case_id, payload, prev_hash, hash FROM events ORDER BY seq"):
            n += 1
            want = hashlib.sha256((prev + _body(at, day, actor, kind, case_id, payload)).encode()).hexdigest()
            if prev_hash != prev or h != want:
                return {"ok": False, "checked": n, "first_bad_seq": seq}
            prev = h
        return {"ok": True, "checked": n, "first_bad_seq": None, "head": prev}

    def close(self):
        self.db.close()
