# K3 pull request 1: store, API and Review queue. Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The clerk opens the Review queue on trial data, compares the two records, picks one of six verdicts, types a note and presses Enter. The verdict lands in the SQLite `feedback` table that A3's learning job reads.

**Architecture:** `src/approval/store.py` holds all database code as plain functions over SQLite (feedback, approval gate, audit checks, hash-chained audit trail). `src/api/cases.py` builds cases from the matcher's 4b output files plus the records read through `src.ingest.readers.read_stage3`. `src/api/main.py` is a small FastAPI app over both. `dashboard/` is a Vite + React + TypeScript + Tailwind app in FinCopilot's design system, with the Review queue as its first real page.

**Tech stack:** Python 3, SQLite (stdlib), pandas, FastAPI, uvicorn, httpx (tests), pytest. Node 20+, Vite 5, React 18, react-router-dom 6, Tailwind 3.4, lucide-react, class-variance-authority, clsx, tailwind-merge.

**Spec:** `dashboard/SPEC.md`. **Branch:** `krishna/k3-pr1-review` from a fresh `main`. **Pull request:** `[K3] Store, API and Review queue (live mode)`, first line `Part of #22`.

## Global constraints

- Free tools only. No language model anywhere in `src/api`, `src/approval` or `dashboard/`.
- The dashboard never imports `src.matcher` and never opens `key/`, hold-outs or the test split. The only exception is the one test that checks the verdict codes and that `read_feedback` can read our table.
- `feedback` columns, exactly, in this order: `case_id, ours_id, theirs_id, verdict, break_type, note, clerk, time, model_version`.
- Verdict codes, exactly as in `src/matcher/learn.py`: `same_trade, not_same_trade, partner_is_other_record, real_break, false_alarm, system_wrong`.
- Break types, exactly as in `config/notegen.yaml`: `Price, Quantity, Fee, Date, Account, Missing, Duplicate`. Only with `real_break`.
- `time` is UTC ISO to the second, `YYYY-MM-DDTHH:MM:SS`, set by the server.
- The default database is `data/out/approval/clerk.sqlite`, already git-ignored under `data/out/`.
- Change only files in Krishna's lane: `src/approval/`, `src/api/`, `dashboard/`, `tests/test_dashboard_store.py`, `tests/test_api.py`, `docs/explain/`.
- Every page carries a "Simulated data" badge. Use the words case, break, not sure and approval gate. Sentence case, plain English.
- Light theme only. FinCopilot light tokens (spec section 4).
- `fastapi`, `uvicorn` and `httpx` are not yet in `requirements.txt` (Harsh's file). `tests/test_api.py` uses `pytest.importorskip`, so CI stays green until Harsh adds them.

## File structure

| File | Responsibility |
|---|---|
| `src/approval/__init__.py` | Package marker |
| `src/approval/store.py` | Schema, feedback, approval gate, audit checks, hash-chained events, `verify_chain` |
| `src/approval/__main__.py` | `python3 -m src.approval verify [--db PATH]` |
| `src/api/__init__.py` | Package marker |
| `src/api/cases.py` | Load the 4b files, `RecordBook`, case ids, partners, `compare_records`, `list_cases`, `case_detail` |
| `src/api/main.py` | `Settings`, `create_app`, endpoints for health, overview, cases and feedback |
| `tests/test_dashboard_store.py` | Store tests |
| `tests/test_api.py` | Cases and API tests on small fixture files |
| `dashboard/package.json`, `index.html`, `vite.config.ts`, `tsconfig.json`, `tailwind.config.ts`, `postcss.config.js`, `.gitignore` | Front-end setup |
| `dashboard/src/index.css` | FinCopilot light tokens and utilities |
| `dashboard/src/main.tsx`, `src/App.tsx` | Entry and routes |
| `dashboard/src/lib/utils.ts`, `src/lib/api.ts` | `cn()`, API types and calls |
| `dashboard/src/components/ui/{button,card,badge,page-header}.tsx` | FinCopilot primitives |
| `dashboard/src/components/app-shell.tsx`, `src/components/clerk.tsx` | Shell, the clerk's name |
| `dashboard/src/pages/Review.tsx`, `src/pages/Placeholder.tsx` | Review queue; pages arriving in later pull requests |
| `dashboard/README.md` | The two commands for live mode |

---

### Task 1: Store, part 1. Feedback and the hash-chained audit trail

**Files:**
- Create: `src/approval/__init__.py`, `src/approval/store.py`
- Test: `tests/test_dashboard_store.py`

**Interfaces:**
- Produces: `DEFAULT_DB: Path`, `VERDICTS: tuple[str,...]`, `BREAK_TYPES: tuple[str,...]`, `FEEDBACK_COLUMNS: list[str]`, `class StoreError(ValueError)`, `now() -> str`, `connect(path=DEFAULT_DB) -> sqlite3.Connection`, `save_feedback(con, *, case_id, ours_id, theirs_id, verdict, clerk, model_version, note="", break_type="", time=None) -> dict`, `list_feedback(con, case_id=None) -> list[dict]`, `append_event(con, kind, actor, case_id="", payload=None) -> dict`, `list_events(con, limit=200) -> list[dict]`, `verify_chain(con) -> tuple[bool, int | None, int]` returning (ok, first bad seq, events checked).

- [ ] **Step 1: Branch from fresh main**

```bash
cd ~/Desktop/AIF-clone && git checkout main && git pull && git checkout -b krishna/k3-pr1-review
git checkout krishna/k3-dashboard-spec -- dashboard/SPEC.md dashboard/prototype/landing-hero.html dashboard/plans
```

- [ ] **Step 2: Write the failing tests**

Create `tests/test_dashboard_store.py`:

```python
"""Tests for task K3: the dashboard's SQLite store (src/approval/store.py)."""
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from src.approval import store

REPO = Path(__file__).resolve().parents[1]


def save(con, **kw):
    row = dict(case_id="trial/default/theirs/T1", ours_id="O2", theirs_id="T1", verdict="same_trade",
               clerk="Demo clerk", model_version="stage3-test", note="")
    row.update(kw)
    return store.save_feedback(con, **row)


def test_verdict_and_note_are_saved(tmp_path):
    con = store.connect(tmp_path / "c.sqlite")
    save(con, note="Broker F prints time to the minute. Same fill.")
    rows = store.list_feedback(con)
    assert len(rows) == 1
    assert rows[0]["verdict"] == "same_trade"
    assert rows[0]["note"] == "Broker F prints time to the minute. Same fill."
    assert rows[0]["model_version"] == "stage3-test"
    assert len(rows[0]["time"]) == 19 and rows[0]["time"][10] == "T"
    assert [e["kind"] for e in store.list_events(con)] == ["verdict_saved"]


def test_feedback_columns_match_master_instructions(tmp_path):
    con = store.connect(tmp_path / "c.sqlite")
    cols = [r[1] for r in con.execute("PRAGMA table_info(feedback)")]
    assert cols == ["case_id", "ours_id", "theirs_id", "verdict", "break_type", "note", "clerk", "time", "model_version"]
    assert cols == store.FEEDBACK_COLUMNS


def test_verdict_codes_match_the_learning_job():
    from src.matcher.learn import VERDICT_LABEL  # the one allowed look at A3's code: the codes must agree
    assert set(store.VERDICTS) == set(VERDICT_LABEL)


def test_learning_job_reads_what_the_dashboard_saves(tmp_path):
    from src.matcher.learn import read_feedback
    path = tmp_path / "c.sqlite"
    con = store.connect(path)
    save(con)
    save(con, case_id="trial/default/theirs/T2", theirs_id="T2", verdict="real_break", break_type="Quantity")
    con.close()
    df = read_feedback(path)
    assert len(df) == 2
    assert list(df.columns) == store.FEEDBACK_COLUMNS
    assert set(df["verdict"]) == {"same_trade", "real_break"}


@pytest.mark.parametrize("kw, msg", [
    ({"verdict": "looks fine"}, "six verdicts"),
    ({"verdict": "real_break"}, "break type"),
    ({"verdict": "same_trade", "break_type": "Price"}, "only with"),
    ({"clerk": "  "}, "your name"),
    ({"case_id": ""}, "case id"),
    ({"verdict": "partner_is_other_record", "ours_id": ""}, "partner"),
])
def test_bad_verdicts_are_refused(tmp_path, kw, msg):
    con = store.connect(tmp_path / "c.sqlite")
    with pytest.raises(store.StoreError, match=msg):
        save(con, **kw)
    assert store.list_feedback(con) == []


def test_chain_is_intact_after_normal_use(tmp_path):
    con = store.connect(tmp_path / "c.sqlite")
    for i in range(3):
        save(con, case_id=f"trial/default/theirs/T{i}", theirs_id=f"T{i}")
    assert store.verify_chain(con) == (True, None, 3)


def test_the_trail_refuses_updates(tmp_path):
    con = store.connect(tmp_path / "c.sqlite")
    save(con)
    with pytest.raises(sqlite3.DatabaseError):
        con.execute("UPDATE events SET actor = 'someone else'")


def test_a_changed_row_breaks_the_chain(tmp_path):
    con = store.connect(tmp_path / "c.sqlite")
    for i in range(3):
        save(con, case_id=f"trial/default/theirs/T{i}", theirs_id=f"T{i}")
    con.execute("DROP TRIGGER events_no_update")          # someone goes around the guard
    con.execute("UPDATE events SET payload = '{\"verdict\": \"not_same_trade\"}' WHERE seq = 2")
    con.commit()
    ok, bad, checked = store.verify_chain(con)
    assert not ok and bad == 2 and checked == 2
```

- [ ] **Step 3: Run the tests and see them fail**

Run: `python3 -m pytest -q tests/test_dashboard_store.py`
Expected: errors with `ModuleNotFoundError: No module named 'src.approval'`.

- [ ] **Step 4: Write the store**

Create `src/approval/__init__.py`:

```python
"""The dashboard's database and approval gate (K3). See store.py."""
```

Create `src/approval/store.py`:

```python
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
```

- [ ] **Step 5: Run the tests and see them pass**

Run: `python3 -m pytest -q tests/test_dashboard_store.py`
Expected: `13 passed`. The parametrized test counts as six.

- [ ] **Step 6: Commit**

```bash
git add src/approval/__init__.py src/approval/store.py tests/test_dashboard_store.py dashboard/SPEC.md dashboard/prototype dashboard/plans
git commit -m "[K3] Store: feedback table and hash-chained audit trail"
```

---

### Task 2: Store, part 2. Approval gate, audit checks and the verify command

**Files:**
- Modify: `src/approval/store.py` (append the functions below)
- Create: `src/approval/__main__.py`
- Test: `tests/test_dashboard_store.py` (append)

**Interfaces:**
- Consumes: `connect`, `append_event`, `list_events`, `verify_chain`, `StoreError`, `now` from Task 1.
- Produces: `propose_action(con, kind, draft, proposed_by, case_id="") -> dict`, `get_action(con, action_id) -> dict`, `approve_action(con, action_id, clerk) -> dict`, `reject_action(con, action_id, clerk, reason) -> dict`, `list_actions(con, status=None) -> list[dict]`, `record_audit_check(con, ours_id, theirs_id, picked_because, result, clerk) -> dict`, `audit_check_counts(con, picked_because="random") -> dict` with keys `checked` and `wrong`. Also the CLI `python3 -m src.approval verify [--db PATH]`, which exits 0 when the chain is intact and 1 when it is broken.

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_dashboard_store.py`:

```python
def test_no_action_runs_without_approval(tmp_path):
    con = store.connect(tmp_path / "c.sqlite")
    a = store.propose_action(con, "broker_query", "Please confirm the quantity for OR-61190.", "triage")
    assert a["status"] == "pending"
    assert "action_run" not in [e["kind"] for e in store.list_events(con)]
    done = store.approve_action(con, a["id"], "Demo clerk")
    assert done["status"] == "approved" and done["decided_by"] == "Demo clerk"
    kinds = [e["kind"] for e in store.list_events(con)]
    assert kinds[:2] == ["action_run", "action_approved"]          # newest first
    with pytest.raises(store.StoreError, match="already approved"):
        store.approve_action(con, a["id"], "Demo clerk")


def test_approval_needs_a_named_person(tmp_path):
    con = store.connect(tmp_path / "c.sqlite")
    a = store.propose_action(con, "close_case", "Close case NS-03 as matched.", "triage")
    with pytest.raises(store.StoreError, match="named person"):
        store.approve_action(con, a["id"], " ")
    assert store.get_action(con, a["id"])["status"] == "pending"


def test_rejection_needs_a_reason(tmp_path):
    con = store.connect(tmp_path / "c.sqlite")
    a = store.propose_action(con, "close_case", "Close case NS-03 as matched.", "triage")
    with pytest.raises(store.StoreError, match="reason"):
        store.reject_action(con, a["id"], "Demo clerk", "")
    r = store.reject_action(con, a["id"], "Demo clerk", "Quantity differs")
    assert r["status"] == "rejected" and r["reason"] == "Quantity differs"
    assert "action_run" not in [e["kind"] for e in store.list_events(con)]


def test_audit_checks_are_counted(tmp_path):
    con = store.connect(tmp_path / "c.sqlite")
    store.record_audit_check(con, "O1", "T1", "random", "confirmed", "Demo clerk")
    store.record_audit_check(con, "O2", "T2", "random", "rejected", "Demo clerk")
    store.record_audit_check(con, "O3", "T3", "lowest_score", "rejected", "Demo clerk")
    assert store.audit_check_counts(con) == {"checked": 2, "wrong": 1}
    with pytest.raises(store.StoreError):
        store.record_audit_check(con, "O4", "T4", "random", "maybe", "Demo clerk")


def test_verify_command(tmp_path):
    path = tmp_path / "c.sqlite"
    con = store.connect(path)
    save(con)
    con.close()
    ok = subprocess.run([sys.executable, "-m", "src.approval", "verify", "--db", str(path)], cwd=REPO,
                        capture_output=True, text=True)
    assert ok.returncode == 0 and "intact" in ok.stdout
    con = sqlite3.connect(path)
    con.execute("DROP TRIGGER events_no_update")
    con.execute("UPDATE events SET actor = 'someone else' WHERE seq = 1")
    con.commit()
    con.close()
    bad = subprocess.run([sys.executable, "-m", "src.approval", "verify", "--db", str(path)], cwd=REPO,
                         capture_output=True, text=True)
    assert bad.returncode == 1 and "broken at event #1" in bad.stdout
```

- [ ] **Step 2: Run them and see them fail**

Run: `python3 -m pytest -q tests/test_dashboard_store.py`
Expected: the five new tests fail with `AttributeError: module 'src.approval.store' has no attribute 'propose_action'`, and the verify test fails with `No module named src.approval.__main__`.

- [ ] **Step 3: Add the approval gate and audit checks**

Append to `src/approval/store.py`:

```python
# ---------------------------------------------------------------- the approval gate
def propose_action(con: sqlite3.Connection, kind: str, draft: str, proposed_by: str, case_id: str = "") -> dict:
    """A proposed action waits as pending. Nothing runs until a named person approves it."""
    if not (draft or "").strip():
        raise StoreError("An action needs a draft.")
    cur = con.execute("INSERT INTO actions (kind, case_id, draft, proposed_by, time) VALUES (?,?,?,?,?)",
                      (kind, case_id, draft.strip(), proposed_by, now()))
    con.commit()
    append_event(con, "action_proposed", proposed_by, case_id, {"action_id": cur.lastrowid, "kind": kind})
    return get_action(con, cur.lastrowid)


def get_action(con: sqlite3.Connection, action_id: int) -> dict:
    r = con.execute("SELECT * FROM actions WHERE id = ?", (action_id,)).fetchone()
    if r is None:
        raise StoreError(f"There is no action {action_id}.")
    return dict(r)


def list_actions(con: sqlite3.Connection, status: str | None = None) -> list[dict]:
    q, args = "SELECT * FROM actions", []
    if status:
        q, args = q + " WHERE status = ?", [status]
    return [dict(r) for r in con.execute(q + " ORDER BY id DESC", args)]


def _decide(con: sqlite3.Connection, action_id: int, clerk: str, status: str, reason: str = "") -> dict:
    a = get_action(con, action_id)
    if a["status"] != "pending":
        raise StoreError(f"Action {action_id} is already {a['status']}.")
    con.execute("UPDATE actions SET status = ?, decided_by = ?, reason = ?, decided_at = ? WHERE id = ?",
                (status, clerk, reason, now(), action_id))
    con.commit()
    return get_action(con, action_id)


def approve_action(con: sqlite3.Connection, action_id: int, clerk: str) -> dict:
    """A named person approves; then the stub runs. The stub only writes to the log: nothing leaves the laptop."""
    clerk = (clerk or "").strip()
    if not clerk:
        raise StoreError("Only a named person can approve an action.")
    a = _decide(con, action_id, clerk, "approved")
    append_event(con, "action_approved", clerk, a["case_id"], {"action_id": action_id})
    append_event(con, "action_run", "stub", a["case_id"],
                 {"action_id": action_id, "kind": a["kind"], "effect": "logged only; nothing left the laptop"})
    return a


def reject_action(con: sqlite3.Connection, action_id: int, clerk: str, reason: str) -> dict:
    clerk, reason = (clerk or "").strip(), (reason or "").strip()
    if not clerk:
        raise StoreError("Only a named person can reject an action.")
    if not reason:
        raise StoreError("Give a reason for rejecting the action.")
    a = _decide(con, action_id, clerk, "rejected", reason)
    append_event(con, "action_rejected", clerk, a["case_id"], {"action_id": action_id, "reason": reason})
    return a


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


def audit_check_counts(con: sqlite3.Connection, picked_because: str = "random") -> dict:
    """Checks and wrong matches among the random part of the sample: the part the error bound uses."""
    r = con.execute("SELECT COUNT(*) AS n, SUM(result = 'rejected') AS k FROM audit_checks WHERE picked_because = ?",
                    (picked_because,)).fetchone()
    return {"checked": int(r["n"]), "wrong": int(r["k"] or 0)}
```

Create `src/approval/__main__.py`:

```python
"""python3 -m src.approval verify [--db PATH]: prove that no audit-trail row was changed."""
from __future__ import annotations

import argparse
import sys

from src.approval.store import DEFAULT_DB, connect, verify_chain


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m src.approval")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify", help="check that no audit-trail row was changed")
    v.add_argument("--db", default=str(DEFAULT_DB), help="the dashboard's SQLite file")
    args = ap.parse_args(argv)
    ok, bad, n = verify_chain(connect(args.db))
    if ok:
        print(f"Audit trail intact: {n} events checked.")
        return 0
    print(f"Audit trail broken at event #{bad}: that row or the one before it was changed.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run the tests and see them pass**

Run: `python3 -m pytest -q tests/test_dashboard_store.py`
Expected: `18 passed`.

- [ ] **Step 5: Commit**

```bash
git add src/approval/store.py src/approval/__main__.py tests/test_dashboard_store.py
git commit -m "[K3] Store: approval gate, audit checks and the verify command"
```

---

### Task 3: Cases from the matcher's output files

**Files:**
- Create: `src/api/__init__.py`, `src/api/cases.py`
- Test: `tests/test_api.py` (cases part)

**Interfaces:**
- Produces: `STATUSES = ("not_sure", "unpaired")`, `FIELDS: list[tuple[str, str]]`, `@dataclass RunFiles(status, matches, candidates: DataFrame, model: dict)`, `out_dir(run, profile) -> Path`, `load_run(folder) -> RunFiles` (raises `FileNotFoundError` naming the command), `class RecordBook(ours_df, theirs_df)` with `.get(source, record_id) -> dict | None` (every value a string), `stage3_records(run) -> RecordBook`, `make_case_id(run, profile, source, record_id) -> str`, `parse_case_id(cid) -> tuple[str, str, str, str]` (raises `ValueError`), `partners(rf, source, record_id) -> list[dict]` (keys `record_id`, `score`; highest first), `compare_records(ours, theirs) -> list[dict]` (keys `field`, `label`, `ours`, `theirs`, `differs`, `why`), `list_cases(rf, records, run, profile, status="not_sure") -> list[dict]`, `case_detail(rf, records, cid, notes=()) -> dict` (raises `KeyError` for an unknown case).

- [ ] **Step 1: Write the failing tests**

Create `tests/test_api.py`:

```python
"""Tests for task K3: cases built from the matcher's 4b files, and the dashboard API."""
import json

import pandas as pd
import pytest

from src.api import cases as C

CID = "trial/default/theirs/T1"


def write_run(tmp):
    out = tmp / "out"
    out.mkdir()
    pd.DataFrame([
        {"record_id": "T1", "source": "theirs", "status": "not_sure", "reason": "two possible partners above the threshold"},
        {"record_id": "O1", "source": "ours", "status": "matched", "reason": "exact rule"},
        {"record_id": "T9", "source": "theirs", "status": "unpaired", "reason": "no candidate partner"},
    ]).to_csv(out / "status.csv", index=False)
    pd.DataFrame([{"ours_id": "O1", "theirs_id": "T0", "stage": "exact", "score": "1.0", "differences": ""}]).to_csv(out / "matches.csv", index=False)
    pd.DataFrame([{"ours_id": "O2", "theirs_id": "T1", "score": "0.71"},
                  {"ours_id": "O3", "theirs_id": "T1", "score": "0.66"}]).to_csv(out / "candidates.csv", index=False)
    (out / "model.json").write_text(json.dumps({"model_version": "stage3-test"}), encoding="utf-8")
    res = tmp / "stage3_default.json"
    res.write_text(json.dumps({"validate": {"Exact rules only": {"auto_matches": 1}}, "limit": {"0.001": {"certified": False}}}), encoding="utf-8")
    return out, res


def book():
    base = {"isin": "GB00B7Q2M914", "side": "BUY", "price": 412.5, "currency": "GBP", "trade_date": "2026-12-11",
            "settle_date": "2026-12-14", "client_ref": "OR-58213", "account": "ACC-1", "commission": "", "gross_amount": "",
            "broker_code": "BRK-F"}
    ours = pd.DataFrame([base | {"record_id": "O2", "quantity": "3600", "exec_time": pd.Timestamp("2026-12-11 10:42:17")},
                         base | {"record_id": "O3", "quantity": "6300", "exec_time": pd.Timestamp("2026-12-11 10:42:17")}])
    theirs = pd.DataFrame([base | {"record_id": "T1", "quantity": "3600", "exec_time": pd.Timestamp("2026-12-11 10:42:00")},
                           base | {"record_id": "T9", "quantity": "800", "exec_time": pd.Timestamp("2026-12-11 15:02:40")}])
    return C.RecordBook(ours, theirs)


def test_case_ids_round_trip():
    cid = C.make_case_id("trial", "hard", "ours", "IN-00017")
    assert cid == "trial/hard/ours/IN-00017"
    assert C.parse_case_id(cid) == ("trial", "hard", "ours", "IN-00017")
    with pytest.raises(ValueError):
        C.parse_case_id("trial/hard/nobody/IN-1")


def test_record_book_gives_strings():
    r = book().get("theirs", "T1")
    assert r["exec_time"] == "2026-12-11 10:42:00" and r["price"] == "412.5" and r["commission"] == ""


@pytest.mark.parametrize("field, a, b, why", [
    ("exec_time", "2026-12-11 10:42:17", "2026-12-11 10:42:00", "cut to the minute"),
    ("exec_time", "2026-12-11 09:31:07", "2026-12-11 10:31:07", "exactly 1 hour apart, time zone?"),
    ("exec_time", "2026-12-11 14:05:09", "2026-12-11 14:05:23", "14 s apart"),
    ("quantity", "1250", "1520", "same digits, order differs"),
    ("price", "412.5", "412.55", "differs by 0.05"),
    ("client_ref", "OR-60742", "", "missing on one side"),
])
def test_differences_get_a_plain_reason(field, a, b, why):
    row = next(f for f in C.compare_records({field: a}, {field: b}) if f["field"] == field)
    assert row["differs"] and row["why"] == why


def test_equal_numbers_are_not_a_difference():
    row = next(f for f in C.compare_records({"price": "412.50"}, {"price": "412.5"}) if f["field"] == "price")
    assert not row["differs"]


def test_cases_list(tmp_path):
    out, _ = write_run(tmp_path)
    rows = C.list_cases(C.load_run(out), book(), "trial", "default", "not_sure")
    assert [r["case_id"] for r in rows] == [CID]
    assert rows[0]["partner_id"] == "O2" and rows[0]["score"] == 0.71 and rows[0]["n_rivals"] == 1
    assert rows[0]["first_difference"] == "Exec time" and rows[0]["broker"] == "BRK-F"
    assert [r["record_id"] for r in C.list_cases(C.load_run(out), book(), "trial", "default", "unpaired")] == ["T9"]


def test_case_detail(tmp_path):
    out, _ = write_run(tmp_path)
    d = C.case_detail(C.load_run(out), book(), CID)
    assert d["ours"]["record_id"] == "O2" and d["theirs"]["record_id"] == "T1"
    assert [f["field"] for f in d["fields"] if f["differs"]] == ["exec_time"]
    assert d["rivals"][0]["record_id"] == "O3" and d["rivals"][0]["record"]["quantity"] == "6300"
    assert d["model_version"] == "stage3-test"
    with pytest.raises(KeyError):
        C.case_detail(C.load_run(out), book(), "trial/default/theirs/NOPE")


def test_missing_files_name_the_command(tmp_path):
    with pytest.raises(FileNotFoundError, match="run_stage3.py"):
        C.load_run(tmp_path)
```

- [ ] **Step 2: Run them and see them fail**

Run: `python3 -m pytest -q tests/test_api.py`
Expected: an error with `ModuleNotFoundError: No module named 'src.api'`.

- [ ] **Step 3: Write the cases module**

Create `src/api/__init__.py`:

```python
"""The dashboard's back end (K3). See main.py and cases.py."""
```

Create `src/api/cases.py`:

```python
"""Cases for the clerk's review queue (K3). Owner: Krishna Mathur.

Built from the files the matcher wrote (MASTER_INSTRUCTIONS 4b) and from the records read through
src.ingest.readers.read_stage3. Plain code only: it never imports the matcher and never opens the answer key.
The 4b files cover the validation days, so nothing from the test split reaches the dashboard.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
STATUSES = ("not_sure", "unpaired")
SOURCES = ("ours", "theirs")
# The shared record fields the clerk compares, in the order shown.
FIELDS = [("isin", "Instrument"), ("side", "Side"), ("quantity", "Quantity"), ("price", "Price"),
          ("currency", "Currency"), ("trade_date", "Trade date"), ("settle_date", "Settlement date"),
          ("exec_time", "Exec time"), ("client_ref", "Order ref"), ("account", "Account"),
          ("commission", "Commission"), ("gross_amount", "Gross amount")]


@dataclass
class RunFiles:
    status: pd.DataFrame
    matches: pd.DataFrame
    candidates: pd.DataFrame
    model: dict


def out_dir(run: str, profile: str) -> Path:
    return REPO / "data" / "out" / run / profile


def load_run(folder: Path | str) -> RunFiles:
    """The four 4b files of one run. A missing file names the command that writes it."""
    folder = Path(folder)
    missing = [n for n in ("status.csv", "matches.csv", "candidates.csv", "model.json") if not (folder / n).exists()]
    if missing:
        raise FileNotFoundError(f"Missing {', '.join(missing)} in {folder}. "
                                "Write them with: python3 run_stage3.py --run <run> --profile <profile>")
    read = lambda n: pd.read_csv(folder / n, dtype=str, keep_default_na=False)  # noqa: E731
    return RunFiles(read("status.csv"), read("matches.csv"), read("candidates.csv"),
                    json.loads((folder / "model.json").read_text(encoding="utf-8")))


def _text(v) -> str:
    """Every value as the clerk reads it: dates as ISO, blanks as empty."""
    if v is None:
        return ""
    try:
        if pd.isna(v):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(v, datetime):
        return v.isoformat(sep=" ")
    if hasattr(v, "isoformat"):
        return v.isoformat()
    if isinstance(v, float):
        return f"{v:.10g}"
    return str(v)


class RecordBook:
    """Both sides' records by id, every value a string."""

    def __init__(self, ours: pd.DataFrame, theirs: pd.DataFrame):
        self._by = {"ours": self._index(ours), "theirs": self._index(theirs)}

    @staticmethod
    def _index(df: pd.DataFrame) -> dict:
        return {str(r["record_id"]): {k: _text(v) for k, v in r.items()} for r in df.to_dict("records")}

    def get(self, source: str, record_id: str) -> dict | None:
        return self._by.get(source, {}).get(str(record_id))


def stage3_records(run: str) -> RecordBook:
    """The records of data/notegen/<run>/, through Yash's reader (which never opens key/)."""
    from src.ingest.readers import read_stage3
    ours, theirs, _, _ = read_stage3(REPO / "data" / "notegen" / run)
    return RecordBook(ours, theirs)


def make_case_id(run: str, profile: str, source: str, record_id: str) -> str:
    return f"{run}/{profile}/{source}/{record_id}"


def parse_case_id(cid: str) -> tuple[str, str, str, str]:
    parts = (cid or "").split("/", 3)
    if len(parts) != 4 or parts[2] not in SOURCES or not parts[3]:
        raise ValueError(f"Not a case id: {cid}")
    return parts[0], parts[1], parts[2], parts[3]


def _other(source: str) -> str:
    return "theirs" if source == "ours" else "ours"


def partners(rf: RunFiles, source: str, record_id: str) -> list[dict]:
    """Every scored candidate partner of one record, highest score first."""
    me, other = ("ours_id", "theirs_id") if source == "ours" else ("theirs_id", "ours_id")
    c = rf.candidates[rf.candidates[me] == record_id]
    c = c.assign(_s=pd.to_numeric(c["score"], errors="coerce").fillna(0.0)).sort_values("_s", ascending=False, kind="stable")
    return [{"record_id": r[other], "score": round(float(r["_s"]), 4)} for r in c.to_dict("records")]


def _num(s: str) -> float | None:
    try:
        return float(str(s).replace(",", ""))
    except ValueError:
        return None


def _why(field: str, a: str, b: str) -> str:
    """A plain reason for one difference, so the clerk sees at a glance what kind it is."""
    if not a or not b:
        return "missing on one side"
    if field == "exec_time":
        try:
            ta, tb = datetime.fromisoformat(a), datetime.fromisoformat(b)
        except ValueError:
            return "differs"
        d = abs((ta - tb).total_seconds())
        if d < 60 and (ta.second == 0 or tb.second == 0):
            return "cut to the minute"
        if d and d % 3600 == 0:
            h = int(d // 3600)
            return f"exactly {h} hour{'s' if h > 1 else ''} apart, time zone?"
        return f"{int(d)} s apart" if d < 3600 else f"{d / 60:.0f} min apart"
    na, nb = _num(a), _num(b)
    if field == "quantity" and na is not None and nb is not None and na.is_integer() and nb.is_integer() \
            and sorted(str(int(na))) == sorted(str(int(nb))):
        return "same digits, order differs"
    if na is not None and nb is not None:
        return f"differs by {abs(na - nb):.10g}"
    return "differs"


def compare_records(ours: dict | None, theirs: dict | None) -> list[dict]:
    """Field by field. Numbers compare as numbers, so 412.50 and 412.5 are equal."""
    out = []
    for f, label in FIELDS:
        a, b = (ours or {}).get(f, ""), (theirs or {}).get(f, "")
        na, nb = _num(a), _num(b)
        same = (na == nb) if (na is not None and nb is not None) else (a == b)
        out.append({"field": f, "label": label, "ours": a, "theirs": b, "differs": not same,
                    "why": "" if same else _why(f, a, b)})
    return out


def _pair(records: RecordBook, source: str, me: dict, top: dict | None) -> tuple[dict | None, dict | None]:
    them = records.get(_other(source), top["record_id"]) if top else None
    return (me, them) if source == "ours" else (them, me)


def list_cases(rf: RunFiles, records: RecordBook, run: str, profile: str, status: str = "not_sure") -> list[dict]:
    """The queue: lowest score first, cases with no candidate last."""
    if status not in STATUSES:
        raise ValueError(f"status must be one of {', '.join(STATUSES)}")
    out = []
    for r in rf.status[rf.status["status"] == status].to_dict("records"):
        src, rid = r["source"], r["record_id"]
        me = records.get(src, rid) or {"record_id": rid}
        ps = partners(rf, src, rid)
        top = ps[0] if ps else None
        ours, theirs = _pair(records, src, me, top)
        diffs = [f["label"] for f in compare_records(ours, theirs) if f["differs"]] if (ours and theirs) else []
        out.append({"case_id": make_case_id(run, profile, src, rid), "record_id": rid, "source": src, "status": status,
                    "reason": r["reason"], "broker": me.get("broker_code", ""), "score": top["score"] if top else None,
                    "partner_id": top["record_id"] if top else "", "first_difference": diffs[0] if diffs else "",
                    "n_rivals": max(len(ps) - 1, 0)})
    out.sort(key=lambda c: (c["score"] is None, c["score"] or 0.0))
    return out


def case_detail(rf: RunFiles, records: RecordBook, cid: str, notes=()) -> dict:
    """One case: both records, the fields that differ, the rival partners and earlier notes."""
    _, _, src, rid = parse_case_id(cid)
    row = rf.status[(rf.status["source"] == src) & (rf.status["record_id"] == rid)]
    if row.empty:
        raise KeyError(cid)
    r = row.iloc[0]
    me = records.get(src, rid) or {"record_id": rid}
    ps = partners(rf, src, rid)
    top = ps[0] if ps else None
    ours, theirs = _pair(records, src, me, top)
    return {"case_id": cid, "status": r["status"], "reason": r["reason"], "source": src, "record_id": rid,
            "broker": me.get("broker_code", ""), "ours": ours, "theirs": theirs, "score": top["score"] if top else None,
            "fields": compare_records(ours, theirs) if (ours and theirs) else [],
            "rivals": [p | {"record": records.get(_other(src), p["record_id"])} for p in ps[1:5]],
            "model_version": rf.model.get("model_version", ""), "notes": list(notes)}
```

- [ ] **Step 4: Run the tests and see them pass**

Run: `python3 -m pytest -q tests/test_api.py`
Expected: `12 passed`. The parametrized test counts as six.

- [ ] **Step 5: Commit**

```bash
git add src/api/__init__.py src/api/cases.py tests/test_api.py
git commit -m "[K3] Cases from the matcher's output files, with plain field comparison"
```

---

### Task 4: The FastAPI app

**Files:**
- Create: `src/api/main.py`
- Test: `tests/test_api.py` (append the API part)

**Interfaces:**
- Consumes: everything from Tasks 1 to 3.
- Produces: `@dataclass Settings(run="trial", profile="default", out_dir=None, results_path=None, db_path=store.DEFAULT_DB, records=stage3_records)` with `Settings.from_env()`, `create_app(settings) -> FastAPI`, and the module-level `app`. Endpoints:
  - `GET /api/health` returns `{ok, mode, run, profile, model_version, data}`.
  - `GET /api/overview` returns `{run, profile, counts{source:{status:int}}, validate, limit, model, source_file}`.
  - `GET /api/cases?status=` returns a list of `list_cases` rows.
  - `GET /api/cases/{case_id}` returns `case_detail` plus `history`.
  - `POST /api/feedback` returns 201 with the saved row, 422 for a refused verdict and 404 for an unknown case.
  - `GET /api/feedback?case_id=` returns a list.
  - Missing data gives 503 with the command to run.

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_api.py`:

```python
fastapi = pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from src.api.main import Settings, create_app  # noqa: E402


@pytest.fixture
def client(tmp_path):
    out, res = write_run(tmp_path)
    s = Settings(run="trial", profile="default", out_dir=out, results_path=res, db_path=tmp_path / "c.sqlite",
                 records=lambda run: book())
    return TestClient(create_app(s))


def verdict(**kw):
    body = {"case_id": CID, "ours_id": "O2", "theirs_id": "T1", "verdict": "same_trade",
            "note": "Broker F prints time to the minute. Same fill.", "clerk": "Demo clerk"}
    body.update(kw)
    return body


def test_health(client):
    h = client.get("/api/health").json()
    assert h["ok"] and h["data"] == "simulated" and h["model_version"] == "stage3-test"


def test_overview_counts(client):
    o = client.get("/api/overview").json()
    assert o["counts"]["theirs"]["not_sure"] == 1 and o["counts"]["theirs"]["unpaired"] == 1
    assert o["limit"]["0.001"]["certified"] is False


def test_api_lists_and_opens_cases(client):
    rows = client.get("/api/cases", params={"status": "not_sure"}).json()
    assert [r["case_id"] for r in rows] == [CID]
    d = client.get(f"/api/cases/{CID}").json()
    assert d["theirs"]["record_id"] == "T1" and d["history"] == []
    assert client.get("/api/cases", params={"status": "maybe"}).status_code == 422
    assert client.get("/api/cases/trial/default/theirs/NOPE").status_code == 404


def test_api_saves_verdict_and_note(client):
    r = client.post("/api/feedback", json=verdict())
    assert r.status_code == 201
    saved = r.json()
    assert saved["model_version"] == "stage3-test" and saved["note"].startswith("Broker F")
    rows = client.get("/api/feedback", params={"case_id": CID}).json()
    assert len(rows) == 1 and rows[0]["verdict"] == "same_trade"
    assert client.get(f"/api/cases/{CID}").json()["history"][0]["clerk"] == "Demo clerk"


def test_api_refuses_a_verdict_outside_the_six(client):
    r = client.post("/api/feedback", json=verdict(verdict="looks fine"))
    assert r.status_code == 422 and "six verdicts" in r.json()["detail"]
    assert client.get("/api/feedback").json() == []


def test_api_refuses_real_break_without_type(client):
    r = client.post("/api/feedback", json=verdict(verdict="real_break"))
    assert r.status_code == 422 and "break type" in r.json()["detail"]
    assert client.post("/api/feedback", json=verdict(verdict="real_break", break_type="Quantity")).status_code == 201


def test_api_refuses_unknown_case(client):
    assert client.post("/api/feedback", json=verdict(case_id="trial/default/theirs/NOPE")).status_code == 404


def test_earlier_note_from_same_broker_is_shown(client):
    client.post("/api/feedback", json=verdict())
    notes = client.get("/api/cases/trial/default/theirs/T9").json()["notes"]
    assert notes and notes[0]["note"].startswith("Broker F") and notes[0]["clerk"] == "Demo clerk"


def test_missing_output_files_say_what_to_run(tmp_path):
    empty = tmp_path / "none"
    empty.mkdir()
    c = TestClient(create_app(Settings(out_dir=empty, db_path=tmp_path / "c.sqlite", records=lambda run: book())))
    r = c.get("/api/cases")
    assert r.status_code == 503 and "run_stage3.py" in r.json()["detail"]
```

- [ ] **Step 2: Install the API packages locally and see the tests fail**

```bash
python3 -m pip install fastapi uvicorn httpx
python3 -m pytest -q tests/test_api.py
```

Expected: the new tests error with `ModuleNotFoundError: No module named 'src.api.main'`.

- [ ] **Step 3: Write the app**

Create `src/api/main.py`:

```python
"""The dashboard's back end (K3). Owner: Krishna Mathur. Start it with:

    python3 -m uvicorn src.api.main:app --reload

It reads the matcher's output files (data/out/<run>/<profile>/), the results files and the records, and keeps
the clerk's verdicts in SQLite (src/approval/store.py). Settings come from CLERK_RUN, CLERK_PROFILE and
CLERK_DB. Plain code only: nothing here calls a model or sends anything anywhere.
"""
from __future__ import annotations

import json
import os
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from src.api.cases import (STATUSES, RecordBook, case_detail, list_cases, load_run, out_dir, parse_case_id,
                           stage3_records)
from src.approval import store

REPO = Path(__file__).resolve().parents[2]


@dataclass
class Settings:
    run: str = "trial"
    profile: str = "default"
    out_dir: Path | None = None
    results_path: Path | None = None
    db_path: Path = store.DEFAULT_DB
    records: Callable[[str], RecordBook] = stage3_records

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(run=os.environ.get("CLERK_RUN", "trial"), profile=os.environ.get("CLERK_PROFILE", "default"),
                   db_path=Path(os.environ.get("CLERK_DB", str(store.DEFAULT_DB))))

    def folder(self) -> Path:
        return self.out_dir or out_dir(self.run, self.profile)

    def results(self) -> Path:
        return self.results_path or REPO / "results" / f"stage3_{self.profile}.json"


class FeedbackIn(BaseModel):
    case_id: str
    ours_id: str = ""
    theirs_id: str = ""
    verdict: str
    break_type: str = ""
    note: str = ""
    clerk: str


def earlier_notes(con, records: RecordBook, case_id: str, broker: str, limit: int = 3) -> list[dict]:
    """The newest notes clerks left on other cases from the same broker."""
    out = []
    for f in reversed(store.list_feedback(con)):
        if not f["note"] or f["case_id"] == case_id:
            continue
        try:
            _, _, src, rid = parse_case_id(f["case_id"])
        except ValueError:
            continue
        r = records.get(src, rid)
        if broker and r and r.get("broker_code") == broker:
            out.append({k: f[k] for k in ("note", "clerk", "time", "verdict", "case_id")})
        if len(out) >= limit:
            break
    return out


def create_app(settings: Settings | None = None) -> FastAPI:
    s = settings or Settings.from_env()
    app = FastAPI(title="Counterfoil clerk API", version="0.1")
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                       allow_methods=["*"], allow_headers=["*"])
    cache: dict = {}

    def run_files():
        try:
            return load_run(s.folder())
        except FileNotFoundError as e:
            raise HTTPException(503, str(e))

    def records() -> RecordBook:
        if "records" not in cache:
            try:
                cache["records"] = s.records(s.run)
            except FileNotFoundError as e:
                raise HTTPException(503, f"{e}. Build the data with: python3 -m src.notegen --run {s.run}")
        return cache["records"]

    def has_case(rf, cid: str) -> bool:
        try:
            _, _, src, rid = parse_case_id(cid)
        except ValueError:
            return False
        return not rf.status[(rf.status["source"] == src) & (rf.status["record_id"] == rid)].empty

    @app.get("/api/health")
    def health():
        try:
            model = load_run(s.folder()).model.get("model_version", "")
        except FileNotFoundError:
            model = ""
        return {"ok": True, "mode": "live", "run": s.run, "profile": s.profile, "model_version": model, "data": "simulated"}

    @app.get("/api/overview")
    def overview():
        rf = run_files()
        counts = {src: {st: int(n) for st, n in g.groupby("status").size().items()} for src, g in rf.status.groupby("source")}
        path = s.results()
        res = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        return {"run": s.run, "profile": s.profile, "counts": counts, "validate": res.get("validate"),
                "limit": res.get("limit"), "model": rf.model, "source_file": path.name}

    @app.get("/api/cases")
    def cases(status: str = Query("not_sure")):
        if status not in STATUSES:
            raise HTTPException(422, f"status must be one of {', '.join(STATUSES)}")
        return list_cases(run_files(), records(), s.run, s.profile, status)

    @app.get("/api/cases/{case_id:path}")
    def case(case_id: str):
        rf, rec = run_files(), records()
        if not has_case(rf, case_id):
            raise HTTPException(404, f"There is no case {case_id} in this run.")
        _, _, src, rid = parse_case_id(case_id)
        broker = (rec.get(src, rid) or {}).get("broker_code", "")
        with closing(store.connect(s.db_path)) as con:
            notes = earlier_notes(con, rec, case_id, broker)
            history = store.list_feedback(con, case_id)
        return case_detail(rf, rec, case_id, notes) | {"history": history}

    @app.post("/api/feedback", status_code=201)
    def feedback(body: FeedbackIn):
        rf = run_files()
        if not has_case(rf, body.case_id):
            raise HTTPException(404, f"There is no case {body.case_id} in this run.")
        with closing(store.connect(s.db_path)) as con:
            try:
                return store.save_feedback(con, model_version=rf.model.get("model_version", ""), **body.model_dump())
            except store.StoreError as e:
                raise HTTPException(422, str(e))

    @app.get("/api/feedback")
    def feedback_list(case_id: str | None = None):
        with closing(store.connect(s.db_path)) as con:
            return store.list_feedback(con, case_id)

    return app


app = create_app()
```

- [ ] **Step 4: Run the tests and see them pass**

Run: `python3 -m pytest -q tests/test_api.py tests/test_dashboard_store.py`
Expected: `39 passed`: 21 in `test_api.py` and 18 in `test_dashboard_store.py`.

- [ ] **Step 5: Run the whole suite as CI does**

Run: `python3 -m pytest -q -m "not slow"`
Expected: everything passes. The new API tests skip themselves where `fastapi` isn't installed.

- [ ] **Step 6: Commit**

```bash
git add src/api/main.py tests/test_api.py
git commit -m "[K3] FastAPI app: health, overview, cases and feedback"
```

---

### Task 5: Dashboard setup, design tokens and the app shell

**Files:**
- Create: `dashboard/package.json`, `dashboard/index.html`, `dashboard/vite.config.ts`, `dashboard/tsconfig.json`, `dashboard/tailwind.config.ts`, `dashboard/postcss.config.js`, `dashboard/.gitignore`, `dashboard/src/main.tsx`, `dashboard/src/App.tsx`, `dashboard/src/index.css`, `dashboard/src/lib/utils.ts`, `dashboard/src/components/ui/button.tsx`, `dashboard/src/components/ui/card.tsx`, `dashboard/src/components/ui/badge.tsx`, `dashboard/src/components/ui/page-header.tsx`, `dashboard/src/components/clerk.tsx`, `dashboard/src/components/app-shell.tsx`, `dashboard/src/pages/Placeholder.tsx`, `dashboard/src/pages/Review.tsx` (a stub in this task)

**Interfaces:**
- Produces: `cn(...classes)`; `Button` (variants `default | secondary | ghost | outline | danger`, sizes `default | sm | lg | icon`); `Card`; `Badge` (variants `default | accent | positive | warning | danger | outline`); `PageHeader({title, description, children})`; `EmptyState({icon, title, description})`; `useClerk(): [string, (name: string) => void]`; `ClerkGate({children})`; `AppShell` with an `<Outlet/>`. Routes: `/` redirects to `/app/review`; `/app` redirects to `review`; `overview`, `audit-sample`, `approvals`, `learning` and `audit-trail` show `Placeholder`.

- [ ] **Step 1: Write the setup files**

`dashboard/package.json`:

```json
{
  "name": "counterfoil-dashboard",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc --noEmit && vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "class-variance-authority": "0.7.0",
    "clsx": "2.1.1",
    "lucide-react": "0.451.0",
    "react": "18.3.1",
    "react-dom": "18.3.1",
    "react-router-dom": "6.28.0",
    "tailwind-merge": "2.5.4"
  },
  "devDependencies": {
    "@types/node": "20.16.11",
    "@types/react": "18.3.11",
    "@types/react-dom": "18.3.0",
    "@vitejs/plugin-react": "4.3.4",
    "autoprefixer": "10.4.20",
    "postcss": "8.4.47",
    "tailwindcss": "3.4.13",
    "typescript": "5.6.3",
    "vite": "5.4.11"
  }
}
```

`dashboard/index.html`:

```html
<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Counterfoil clerk</title>
    <link rel="preconnect" href="https://fonts.googleapis.com" />
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet" />
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

`dashboard/vite.config.ts`:

```ts
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": path.resolve(__dirname, "src") } },
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8000" } },
});
```

`dashboard/tsconfig.json`:

```json
{
  "compilerOptions": {
    "target": "ES2020",
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "moduleResolution": "bundler",
    "jsx": "react-jsx",
    "strict": true,
    "noEmit": true,
    "skipLibCheck": true,
    "isolatedModules": true,
    "baseUrl": ".",
    "paths": { "@/*": ["src/*"] }
  },
  "include": ["src"]
}
```

`dashboard/tailwind.config.ts` (FinCopilot's, without the animate plugin):

```ts
import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",
        card: { DEFAULT: "hsl(var(--card))", foreground: "hsl(var(--card-foreground))" },
        muted: { DEFAULT: "hsl(var(--muted))", foreground: "hsl(var(--muted-foreground))" },
        border: "hsl(var(--border))",
        input: "hsl(var(--input))",
        ring: "hsl(var(--ring))",
        primary: { DEFAULT: "hsl(var(--primary))", foreground: "hsl(var(--primary-foreground))" },
        accent: { DEFAULT: "hsl(var(--accent))", foreground: "hsl(var(--accent-foreground))" },
        positive: "hsl(var(--positive))",
        warning: "hsl(var(--warning))",
        danger: "hsl(var(--danger))",
      },
      borderRadius: { lg: "var(--radius)", md: "calc(var(--radius) - 4px)", sm: "calc(var(--radius) - 8px)" },
      fontFamily: { sans: ["Inter", "system-ui", "sans-serif"], mono: ["JetBrains Mono", "ui-monospace", "monospace"] },
      boxShadow: {
        card: "0 1px 2px hsl(var(--shadow) / 0.06), 0 8px 24px -12px hsl(var(--shadow) / 0.18)",
        glow: "0 0 0 1px hsl(var(--accent) / 0.25), 0 8px 30px -8px hsl(var(--accent) / 0.25)",
      },
    },
  },
  plugins: [],
} satisfies Config;
```

`dashboard/postcss.config.js`:

```js
export default { plugins: { tailwindcss: {}, autoprefixer: {} } };
```

`dashboard/.gitignore`:

```
dist/
```

`dashboard/src/index.css` (FinCopilot's light tokens):

```css
@tailwind base;
@tailwind components;
@tailwind utilities;

@layer base {
  :root {
    --radius: 0.85rem;
    --background: 210 40% 98%;
    --foreground: 222 47% 11%;
    --card: 0 0% 100%;
    --card-foreground: 222 47% 11%;
    --muted: 214 32% 95%;
    --muted-foreground: 215 19% 42%;
    --border: 214 32% 89%;
    --input: 214 32% 89%;
    --ring: 160 84% 39%;
    --primary: 222 47% 11%;
    --primary-foreground: 210 40% 98%;
    --accent: 160 84% 36%;
    --accent-foreground: 0 0% 100%;
    --positive: 160 84% 34%;
    --warning: 32 95% 44%;
    --danger: 0 74% 48%;
    --shadow: 222 47% 30%;
  }
  * { @apply border-border; }
  body { @apply bg-background text-foreground antialiased; font-feature-settings: "cv11", "ss01"; }
  @media (prefers-reduced-motion: reduce) { *, *::before, *::after { transition: none !important; animation: none !important; } }
}

@layer utilities {
  .tabular { font-variant-numeric: tabular-nums; }
  .grid-bg {
    background-image: linear-gradient(to right, hsl(var(--border) / 0.5) 1px, transparent 1px),
      linear-gradient(to bottom, hsl(var(--border) / 0.5) 1px, transparent 1px);
    background-size: 44px 44px;
    mask-image: radial-gradient(ellipse 80% 60% at 50% 0%, #000 40%, transparent 100%);
  }
}
```

- [ ] **Step 2: Write the primitives (copied from FinCopilot)**

`dashboard/src/lib/utils.ts`:

```ts
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
```

`dashboard/src/components/ui/button.tsx`:

```tsx
import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg text-sm font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:pointer-events-none disabled:opacity-50 active:scale-[0.98] [&_svg]:size-4 [&_svg]:shrink-0 cursor-pointer",
  {
    variants: {
      variant: {
        default: "bg-accent text-accent-foreground shadow-sm hover:brightness-110 hover:shadow-glow",
        secondary: "bg-card text-foreground border border-border hover:bg-muted",
        ghost: "text-muted-foreground hover:bg-muted hover:text-foreground",
        outline: "border border-border bg-transparent hover:bg-muted text-foreground",
        danger: "bg-danger text-white hover:brightness-110",
      },
      size: { default: "h-10 px-4 py-2", sm: "h-8 px-3 text-xs", lg: "h-12 px-6 text-base", icon: "h-10 w-10" },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof buttonVariants> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(({ className, variant, size, ...props }, ref) => (
  <button ref={ref} className={cn(buttonVariants({ variant, size, className }))} {...props} />
));
Button.displayName = "Button";
```

`dashboard/src/components/ui/card.tsx`:

```tsx
import * as React from "react";
import { cn } from "@/lib/utils";

export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("rounded-xl border border-border bg-card text-card-foreground shadow-card", className)} {...props} />;
}
```

`dashboard/src/components/ui/badge.tsx`:

```tsx
import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva("inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium", {
  variants: {
    variant: {
      default: "border-transparent bg-muted text-muted-foreground",
      accent: "border-accent/30 bg-accent/10 text-accent",
      positive: "border-positive/30 bg-positive/10 text-positive",
      warning: "border-warning/30 bg-warning/10 text-warning",
      danger: "border-danger/30 bg-danger/10 text-danger",
      outline: "border-border text-muted-foreground",
    },
  },
  defaultVariants: { variant: "default" },
});

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
```

`dashboard/src/components/ui/page-header.tsx`:

```tsx
import * as React from "react";
import { cn } from "@/lib/utils";

export function PageHeader({ title, description, children, className }: { title: string; description?: string; children?: React.ReactNode; className?: string }) {
  return (
    <div className={cn("flex flex-col gap-3 border-b border-border pb-5 sm:flex-row sm:items-end sm:justify-between", className)}>
      <div>
        <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">{title}</h1>
        {description && <p className="mt-1 max-w-2xl text-sm text-muted-foreground">{description}</p>}
      </div>
      {children && <div className="flex items-center gap-2">{children}</div>}
    </div>
  );
}

export function EmptyState({ icon: Icon, title, description }: { icon: React.ComponentType<{ className?: string }>; title: string; description: string }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card/40 px-6 py-16 text-center">
      <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-muted"><Icon className="h-5 w-5 text-muted-foreground" /></div>
      <p className="text-sm font-medium text-foreground">{title}</p>
      <p className="mt-1 max-w-sm text-sm text-muted-foreground">{description}</p>
    </div>
  );
}
```

- [ ] **Step 3: Write the clerk's name, the shell, routes and placeholders**

`dashboard/src/components/clerk.tsx`:

```tsx
import { useState, type FormEvent, type ReactNode } from "react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

const KEY = "counterfoil.clerk";

export function useClerk(): [string, (name: string) => void] {
  const [name, setName] = useState(() => localStorage.getItem(KEY) ?? "");
  const save = (n: string) => { localStorage.setItem(KEY, n); setName(n); };
  return [name, save];
}

export function ClerkGate({ children }: { children: ReactNode }) {
  const [name, setName] = useClerk();
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  if (name) return <>{children}</>;
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!draft.trim()) { setError("Enter your name first."); return; }
    setName(draft.trim());
  };
  return (
    <div className="grid min-h-dvh place-items-center bg-background p-6">
      <Card className="w-full max-w-sm p-6">
        <h1 className="text-lg font-semibold">Who is reviewing?</h1>
        <p className="mt-1 text-sm text-muted-foreground">Your name goes with every verdict, so the report can tell a person's verdicts from the simulated clerk's.</p>
        <form onSubmit={submit} className="mt-4 space-y-2">
          <label htmlFor="clerk" className="text-sm font-medium">Your name</label>
          <input id="clerk" value={draft} onChange={(e) => { setDraft(e.target.value); setError(""); }} placeholder="Krishna Mathur"
            className="flex h-10 w-full rounded-lg border border-input bg-background px-3.5 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" />
          {error && <p className="text-xs text-danger">{error}</p>}
          <Button type="submit" className="w-full">Start reviewing</Button>
        </form>
      </Card>
    </div>
  );
}
```

`dashboard/src/components/app-shell.tsx`:

```tsx
import { NavLink, Outlet } from "react-router-dom";
import { CheckCheck, FlaskConical, GraduationCap, LayoutDashboard, Link2, ListChecks, ShieldCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { useClerk } from "@/components/clerk";
import { cn } from "@/lib/utils";

const NAV = [
  { to: "/app/overview", label: "Overview", icon: LayoutDashboard },
  { to: "/app/review", label: "Review queue", icon: ListChecks },
  { to: "/app/audit-sample", label: "Audit sample", icon: ShieldCheck },
  { to: "/app/approvals", label: "Approvals", icon: CheckCheck },
  { to: "/app/learning", label: "Learning", icon: GraduationCap },
  { to: "/app/audit-trail", label: "Audit trail", icon: Link2 },
];

function Logo() {
  return (
    <svg viewBox="0 0 32 32" className="h-7 w-7" aria-hidden>
      <defs><linearGradient id="cf-g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="hsl(var(--accent))" /><stop offset="1" stopColor="#0B8BC9" /></linearGradient></defs>
      <rect x="1.5" y="1.5" width="29" height="29" rx="8" fill="url(#cf-g)" opacity="0.14" />
      <rect x="1.5" y="1.5" width="29" height="29" rx="8" fill="none" stroke="url(#cf-g)" strokeWidth="1.5" />
      <rect x="7" y="10" width="18" height="12" rx="2.5" fill="none" stroke="url(#cf-g)" strokeWidth="2" />
      <line x1="18.5" y1="10" x2="18.5" y2="22" stroke="url(#cf-g)" strokeWidth="2" strokeDasharray="2 1.6" />
    </svg>
  );
}

export function AppShell() {
  const [clerk, setClerk] = useClerk();
  return (
    <div className="flex min-h-dvh bg-background">
      <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 flex-col border-r border-border bg-card/40 lg:flex">
        <div className="flex h-16 items-center gap-2 px-5"><Logo /><span className="text-[15px] font-semibold tracking-tight">Counter<span className="text-accent">foil</span></span></div>
        <nav className="mt-2 flex flex-col gap-1 px-3" aria-label="Main">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} className={({ isActive }) => cn(
              "flex items-center gap-3 rounded-lg border px-3 py-2.5 text-sm font-medium transition-colors",
              isActive ? "border-accent/30 bg-accent/10 text-foreground [&_svg]:text-accent" : "border-transparent text-muted-foreground hover:bg-muted hover:text-foreground")}>
              <Icon className="h-[18px] w-[18px]" />{label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto p-4">
          <div className="rounded-lg border border-border bg-muted/40 p-3 text-xs text-muted-foreground">
            <p className="font-medium text-foreground">Demo workspace</p>
            <p className="mt-0.5">Simulated data only. A person approves every action.</p>
          </div>
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-border bg-background/80 px-4 backdrop-blur-md sm:px-6">
          <span className="text-sm text-muted-foreground">Trial run · default profile</span>
          <div className="flex items-center gap-2">
            <Badge variant="warning"><FlaskConical className="h-3.5 w-3.5" />Simulated data</Badge>
            <button onClick={() => { setClerk(""); window.location.reload(); }} title="Change reviewer"
              className="rounded-lg border border-border px-3 py-1.5 text-xs font-medium text-muted-foreground hover:bg-muted hover:text-foreground">{clerk}</button>
          </div>
        </header>
        <main className="min-w-0 flex-1 p-4 sm:p-6"><Outlet /></main>
      </div>
    </div>
  );
}
```

`dashboard/src/pages/Placeholder.tsx`:

```tsx
import { Hammer } from "lucide-react";
import { EmptyState, PageHeader } from "@/components/ui/page-header";

export default function Placeholder({ title }: { title: string }) {
  return (
    <div className="space-y-6">
      <PageHeader title={title} />
      <EmptyState icon={Hammer} title="This page arrives in the next pull request" description="The Review queue works now. Overview, Approvals and Audit trail come next, then Audit sample and Learning." />
    </div>
  );
}
```

`dashboard/src/pages/Review.tsx` (a stub, replaced in Task 6):

```tsx
import { PageHeader } from "@/components/ui/page-header";

export default function Review() {
  return <PageHeader title="Review queue" description="Cases the system would not decide by itself." />;
}
```

`dashboard/src/App.tsx`:

```tsx
import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/app-shell";
import { ClerkGate } from "@/components/clerk";
import Review from "@/pages/Review";
import Placeholder from "@/pages/Placeholder";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/app/review" replace />} />
      <Route path="/app" element={<ClerkGate><AppShell /></ClerkGate>}>
        <Route index element={<Navigate to="review" replace />} />
        <Route path="review" element={<Review />} />
        <Route path="overview" element={<Placeholder title="Overview" />} />
        <Route path="audit-sample" element={<Placeholder title="Audit sample" />} />
        <Route path="approvals" element={<Placeholder title="Approvals" />} />
        <Route path="learning" element={<Placeholder title="Learning" />} />
        <Route path="audit-trail" element={<Placeholder title="Audit trail" />} />
      </Route>
    </Routes>
  );
}
```

`dashboard/src/main.tsx`:

```tsx
import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "@/App";
import "@/index.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter><App /></BrowserRouter>
  </React.StrictMode>,
);
```

- [ ] **Step 4: Install and build**

```bash
cd ~/Desktop/AIF-clone/dashboard && npm install && npm run build
```

Expected: `tsc` reports no errors, and Vite prints `✓ built in …`, writing `dist/`.

- [ ] **Step 5: Commit**

```bash
cd ~/Desktop/AIF-clone && git add dashboard/package.json dashboard/package-lock.json dashboard/index.html dashboard/vite.config.ts dashboard/tsconfig.json dashboard/tailwind.config.ts dashboard/postcss.config.js dashboard/.gitignore dashboard/src
git commit -m "[K3] Dashboard setup: FinCopilot tokens, primitives and app shell"
```

---

### Task 6: The Review queue page

**Files:**
- Create: `dashboard/src/lib/api.ts`
- Modify: `dashboard/src/pages/Review.tsx` (replace the stub)

**Interfaces:**
- Consumes: the API from Task 4 (through the Vite proxy at `/api`); `useClerk`, `Card`, `Badge`, `Button`, `PageHeader`, `EmptyState` from Task 5.
- Produces: `type Verdict`; `VERDICTS: {code: Verdict; label: string}[]`; `BREAK_TYPES`; types `CaseRow`, `FieldDiff`, `CaseDetail`, `FeedbackRow`; `api.cases(status)`, `api.caseDetail(id)`, `api.saveFeedback(body)`, `api.feedback()`; `class ApiError`.

- [ ] **Step 1: Write the API client**

`dashboard/src/lib/api.ts`:

```ts
export type Verdict = "same_trade" | "not_same_trade" | "partner_is_other_record" | "real_break" | "false_alarm" | "system_wrong";

export const VERDICTS: { code: Verdict; label: string }[] = [
  { code: "same_trade", label: "Same trade" },
  { code: "not_same_trade", label: "Not the same trade" },
  { code: "partner_is_other_record", label: "Partner is another record" },
  { code: "real_break", label: "Real break of this type" },
  { code: "false_alarm", label: "False alarm" },
  { code: "system_wrong", label: "The system was wrong" },
];

export const BREAK_TYPES = ["Price", "Quantity", "Fee", "Date", "Account", "Missing", "Duplicate"] as const;

export type CaseStatus = "not_sure" | "unpaired";

export interface CaseRow {
  case_id: string; record_id: string; source: "ours" | "theirs"; status: CaseStatus; reason: string;
  broker: string; score: number | null; partner_id: string; first_difference: string; n_rivals: number;
}
export interface FieldDiff { field: string; label: string; ours: string; theirs: string; differs: boolean; why: string }
export type RecordFields = Record<string, string>;
export interface FeedbackRow {
  case_id: string; ours_id: string; theirs_id: string; verdict: Verdict; break_type: string;
  note: string; clerk: string; time: string; model_version: string;
}
export interface CaseDetail {
  case_id: string; status: CaseStatus; reason: string; source: "ours" | "theirs"; record_id: string; broker: string;
  ours: RecordFields | null; theirs: RecordFields | null; score: number | null; fields: FieldDiff[];
  rivals: { record_id: string; score: number; record: RecordFields | null }[];
  model_version: string; notes: { note: string; clerk: string; time: string; verdict: Verdict; case_id: string }[];
  history: FeedbackRow[];
}
export interface FeedbackIn {
  case_id: string; ours_id: string; theirs_id: string; verdict: Verdict; break_type: string; note: string; clerk: string;
}

export class ApiError extends Error {}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...init });
  } catch {
    throw new ApiError("Can't reach the clerk API. Start it with: python3 -m uvicorn src.api.main:app --reload");
  }
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new ApiError(typeof body.detail === "string" ? body.detail : `The API answered ${r.status}.`);
  }
  return r.json() as Promise<T>;
}

export const api = {
  cases: (status: CaseStatus) => call<CaseRow[]>(`/api/cases?status=${status}`),
  caseDetail: (id: string) => call<CaseDetail>(`/api/cases/${id}`),
  saveFeedback: (body: FeedbackIn) => call<FeedbackRow>("/api/feedback", { method: "POST", body: JSON.stringify(body) }),
  feedback: () => call<FeedbackRow[]>("/api/feedback"),
};
```

- [ ] **Step 2: Write the page**

Replace `dashboard/src/pages/Review.tsx`:

```tsx
import { useCallback, useEffect, useMemo, useState, type KeyboardEvent as ReactKeyboardEvent, type ReactNode } from "react";
import { AlertTriangle, ArrowLeftRight, Check, CircleCheck, Inbox, StickyNote } from "lucide-react";
import { api, ApiError, BREAK_TYPES, VERDICTS, type CaseDetail, type CaseRow, type CaseStatus, type FeedbackRow, type Verdict } from "@/lib/api";
import { useClerk } from "@/components/clerk";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState, PageHeader } from "@/components/ui/page-header";
import { cn } from "@/lib/utils";

type Tab = CaseStatus | "done";
const TABS: { id: Tab; label: string }[] = [
  { id: "not_sure", label: "Not sure" },
  { id: "unpaired", label: "Not matched" },
  { id: "done", label: "Done today" },
];
const today = () => new Date().toISOString().slice(0, 10);
const shortId = (cid: string) => cid.split("/").slice(2).join("/");
const verdictLabel = (v: string) => VERDICTS.find((x) => x.code === v)?.label ?? v;

function Kbd({ children }: { children: ReactNode }) {
  return <span className="rounded border border-border bg-muted px-1 font-mono text-[11px] text-muted-foreground">{children}</span>;
}

export default function Review() {
  const [clerk] = useClerk();
  const [tab, setTab] = useState<Tab>("not_sure");
  const [cases, setCases] = useState<CaseRow[]>([]);
  const [doneRows, setDoneRows] = useState<FeedbackRow[]>([]);
  const [decided, setDecided] = useState<Record<string, string>>({});
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<CaseDetail | null>(null);
  const [loadError, setLoadError] = useState("");
  const [verdict, setVerdict] = useState<Verdict | null>(null);
  const [breakType, setBreakType] = useState("");
  const [partner, setPartner] = useState("");
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoadError("");
    try {
      if (tab === "done") {
        const rows = await api.feedback();
        setDoneRows(rows.filter((r) => r.time.startsWith(today())).reverse());
      } else {
        const rows = await api.cases(tab);
        setCases(rows);
        setSelected((cur) => (cur && rows.some((r) => r.case_id === cur) ? cur : rows[0]?.case_id ?? null));
      }
    } catch (e) {
      setLoadError(e instanceof ApiError ? e.message : String(e));
    }
  }, [tab]);
  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    setVerdict(null); setBreakType(""); setPartner(""); setNote(""); setDetail(null);
    if (!selected) return;
    api.caseDetail(selected).then(setDetail).catch((e) => setLoadError(e instanceof ApiError ? e.message : String(e)));
  }, [selected]);

  const open = useMemo(() => cases.filter((c) => !decided[c.case_id]), [cases, decided]);
  const move = useCallback((step: number) => {
    if (!cases.length) return;
    const i = Math.max(0, cases.findIndex((c) => c.case_id === selected));
    setSelected(cases[(i + step + cases.length) % cases.length].case_id);
  }, [cases, selected]);

  const pick = (v: Verdict) => { setVerdict(v); setMsg(null); };

  async function save() {
    if (!detail) return;
    if (!verdict) { setMsg({ ok: false, text: "Pick a verdict first." }); return; }
    if (verdict === "real_break" && !breakType) { setMsg({ ok: false, text: "Choose the break type first." }); return; }
    if (verdict === "partner_is_other_record" && !partner) { setMsg({ ok: false, text: "Pick the record that is the partner." }); return; }
    let ours_id = detail.ours?.record_id ?? "";
    let theirs_id = detail.theirs?.record_id ?? "";
    if (verdict === "partner_is_other_record") { if (detail.source === "theirs") ours_id = partner; else theirs_id = partner; }
    setSaving(true);
    try {
      const row = await api.saveFeedback({ case_id: detail.case_id, ours_id, theirs_id, verdict, note,
        break_type: verdict === "real_break" ? breakType : "", clerk });
      setDecided((d) => ({ ...d, [detail.case_id]: verdictLabel(row.verdict) }));
      setMsg({ ok: true, text: `Saved to feedback: ${shortId(row.case_id)}, “${verdictLabel(row.verdict)}” · ${row.time.slice(11, 16)} UTC · model ${row.model_version}` });
      const next = open.find((c) => c.case_id !== detail.case_id);
      if (next) setTimeout(() => setSelected(next.case_id), 900);
    } catch (e) {
      setMsg({ ok: false, text: e instanceof ApiError ? e.message : "Couldn't save. Try again." });
    } finally {
      setSaving(false);
    }
  }

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const t = e.target as HTMLElement;
      if (t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.tagName === "INPUT") return;
      if (e.key === "j") { move(1); e.preventDefault(); }
      if (e.key === "k") { move(-1); e.preventDefault(); }
      const n = Number(e.key);
      if (n >= 1 && n <= 6) { pick(VERDICTS[n - 1].code); e.preventDefault(); }
      if (e.key === "Escape") { setVerdict(null); setMsg(null); }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [move]);

  const onNoteKey = (e: ReactKeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); save(); }
  };

  return (
    <div className="space-y-5">
      <PageHeader title="Review queue" description="Cases the system would not decide by itself. Your verdict and note go into the feedback table." />
      <div className="flex gap-5 border-b border-border">
        {TABS.map((t) => (
          <button key={t.id} onClick={() => setTab(t.id)}
            className={cn("-mb-px border-b-2 px-1 pb-2 text-sm", tab === t.id ? "border-foreground font-medium text-foreground" : "border-transparent text-muted-foreground hover:text-foreground")}>
            {t.label}{t.id !== "done" && tab === t.id && <span className="ml-1.5 font-mono text-xs text-muted-foreground">{open.length}</span>}
          </button>
        ))}
      </div>

      {loadError && <Card className="border-danger/30 bg-danger/5 p-4 text-sm text-danger"><p>{loadError}</p><Button size="sm" variant="secondary" className="mt-2" onClick={load}>Retry</Button></Card>}

      {tab === "done" ? (
        doneRows.length ? (
          <Card className="overflow-hidden">
            <table className="w-full text-left text-sm">
              <thead className="text-xs text-muted-foreground"><tr><th className="p-3 font-medium">Case</th><th className="p-3 font-medium">Verdict</th><th className="p-3 font-medium">Note</th><th className="p-3 font-medium">Time (UTC)</th></tr></thead>
              <tbody>{doneRows.map((r, i) => (
                <tr key={i} className="border-t border-border/60"><td className="p-3 font-mono text-xs">{shortId(r.case_id)}</td><td className="p-3">{verdictLabel(r.verdict)}{r.break_type && ` · ${r.break_type}`}</td><td className="p-3 text-muted-foreground">{r.note}</td><td className="p-3 font-mono text-xs">{r.time.slice(11)}</td></tr>
              ))}</tbody>
            </table>
          </Card>
        ) : <EmptyState icon={Inbox} title="No verdicts yet today" description="Verdicts you save appear here." />
      ) : !cases.length && !loadError ? (
        <EmptyState icon={CircleCheck} title="Nothing waiting" description="No case in this tab for this run." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-[300px_minmax(0,1fr)]">
          <Card className="max-h-[75vh] overflow-y-auto">
            <div className="flex items-center justify-between p-3 text-xs text-muted-foreground"><span>Lowest score first</span><span><Kbd>J</Kbd> <Kbd>K</Kbd></span></div>
            {cases.map((c) => (
              <button key={c.case_id} onClick={() => setSelected(c.case_id)}
                className={cn("block w-full border-t border-border/60 p-3 text-left", c.case_id === selected ? "bg-accent/10" : "hover:bg-muted/60")}>
                <div className="flex items-center gap-2"><span className="font-mono text-xs font-medium">{c.record_id}</span><span className="flex-1" />
                  {decided[c.case_id] ? <Badge variant="positive"><Check className="h-3 w-3" />{decided[c.case_id]}</Badge> : <span className="font-mono text-xs text-muted-foreground">{c.score ?? "–"}</span>}</div>
                <div className="mt-0.5 text-xs text-muted-foreground">{c.reason} · {c.broker}</div>
                {c.first_difference && <div className="mt-1 text-xs text-warning"><AlertTriangle className="mr-1 inline h-3 w-3" />{c.first_difference}</div>}
              </button>
            ))}
          </Card>

          <Card className="p-5">
            {!detail ? <p className="text-sm text-muted-foreground">Loading case…</p> : (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-base font-semibold">{shortId(detail.case_id)}</span>
                  <Badge variant={detail.status === "not_sure" ? "warning" : "danger"}>{detail.status === "not_sure" ? "Not sure" : "Not matched"}</Badge>
                  <span className="text-sm text-muted-foreground">{detail.reason}</span><span className="flex-1" />
                  <span className="font-mono text-xs text-muted-foreground">score {detail.score ?? "–"} · {detail.broker}</span>
                </div>

                <table className="w-full table-fixed text-left text-sm">
                  <thead className="text-xs text-muted-foreground"><tr><th className="w-[28%] pb-2 font-medium">Field</th><th className="pb-2 font-medium">Our booking</th><th className="pb-2 font-medium">Broker confirmation</th></tr></thead>
                  <tbody>
                    {detail.fields.length ? detail.fields.map((f) => (
                      <tr key={f.field} className="border-t border-border/60 align-top">
                        <td className="py-1.5 text-muted-foreground">{f.label}</td>
                        <td className="py-1.5 font-mono text-[13px]">{f.ours || "–"}</td>
                        <td className={cn("py-1.5 font-mono text-[13px]", f.differs && "font-semibold text-warning")}>
                          {f.differs && <AlertTriangle className="mr-1 inline h-3.5 w-3.5" aria-label="differs" />}{f.theirs || "–"}
                          {f.differs && <div className="font-sans text-xs font-normal text-warning/90">{f.why}</div>}
                        </td>
                      </tr>
                    )) : (
                      <tr className="border-t border-border/60"><td colSpan={3} className="py-3 text-sm text-muted-foreground">No candidate partner was found for this record.</td></tr>
                    )}
                  </tbody>
                </table>

                {detail.rivals.length > 0 && (
                  <div className="rounded-lg bg-muted/60 p-3 text-sm"><ArrowLeftRight className="mr-1.5 inline h-4 w-4 text-muted-foreground" />Other possible partners:{" "}
                    {detail.rivals.map((r) => <span key={r.record_id} className="ml-2 font-mono text-xs">{r.record_id} <span className="text-muted-foreground">({r.score})</span></span>)}</div>
                )}
                {detail.notes.length > 0 && (
                  <div className="rounded-lg border border-dashed border-border p-3 text-sm"><div className="mb-1 text-xs text-muted-foreground"><StickyNote className="mr-1 inline h-3.5 w-3.5" />Earlier notes on this broker's cases</div>
                    {detail.notes.map((n, i) => <p key={i}>“{n.note}” <span className="text-xs text-muted-foreground">{n.clerk} · {n.time.slice(0, 10)}</span></p>)}</div>
                )}
                {detail.history.length > 0 && <p className="text-xs text-muted-foreground">Already decided: {detail.history.map((h) => `${verdictLabel(h.verdict)} by ${h.clerk}`).join("; ")}</p>}

                <div>
                  <p className="mb-2 text-sm text-muted-foreground">Your verdict</p>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    {VERDICTS.map((v, i) => (
                      <button key={v.code} onClick={() => pick(v.code)} aria-pressed={verdict === v.code}
                        className={cn("flex items-center gap-2 rounded-lg border px-3 py-2 text-left text-sm", verdict === v.code ? "border-foreground bg-foreground text-background" : "border-border bg-card hover:bg-muted")}>
                        <Kbd>{i + 1}</Kbd>{v.label}
                      </button>
                    ))}
                  </div>
                </div>
                {verdict === "real_break" && (
                  <label className="block text-sm"><span className="text-muted-foreground">Break type</span>
                    <select value={breakType} onChange={(e) => { setBreakType(e.target.value); setMsg(null); }} className="mt-1 h-10 w-full rounded-lg border border-input bg-background px-3 text-sm">
                      <option value="">Choose the break type</option>{BREAK_TYPES.map((b) => <option key={b}>{b}</option>)}
                    </select></label>
                )}
                {verdict === "partner_is_other_record" && (
                  <label className="block text-sm"><span className="text-muted-foreground">The record that is the partner</span>
                    <select value={partner} onChange={(e) => { setPartner(e.target.value); setMsg(null); }} className="mt-1 h-10 w-full rounded-lg border border-input bg-background px-3 text-sm">
                      <option value="">Choose a record</option>{detail.rivals.map((r) => <option key={r.record_id} value={r.record_id}>{r.record_id} (score {r.score})</option>)}
                    </select></label>
                )}
                <label className="block text-sm"><span className="text-muted-foreground">Note for the next clerk. Enter saves the verdict and the note.</span>
                  <textarea value={note} onChange={(e) => setNote(e.target.value)} onKeyDown={onNoteKey} rows={2} placeholder="Same fill; broker prints time to the minute"
                    className="mt-1 w-full resize-none rounded-lg border border-input bg-background p-2.5 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" /></label>
                <div className="flex items-center gap-3">
                  <Button onClick={save} disabled={saving}>{saving ? "Saving…" : "Save verdict"}</Button>
                  <p role="status" className={cn("text-sm", msg?.ok ? "text-positive" : "text-danger")}>{msg?.text}</p>
                </div>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 3: Build**

Run: `cd ~/Desktop/AIF-clone/dashboard && npm run build`
Expected: no TypeScript errors, `✓ built`.

- [ ] **Step 4: Check it live on trial data**

```bash
cd ~/Desktop/AIF-clone && python3 -m src.notegen --run trial && python3 run_stage3.py --run trial
python3 -m uvicorn src.api.main:app --reload        # terminal 1
cd dashboard && npm run dev                          # terminal 2, open http://localhost:5173
```

Expected, checked in the browser:
- The name form appears. After a name, the Review queue lists the not-sure cases from `data/out/trial/default/status.csv`, lowest score first.
- Opening a case shows both records, with differing fields marked and a reason.
- Saving without a verdict shows "Pick a verdict first."
- Pressing 1, typing a note and pressing Enter shows "Saved to feedback: …" and moves to the next case.
- "Done today" lists the verdict.
- `python3 -m src.approval verify` prints `Audit trail intact: N events checked.`

- [ ] **Step 5: Commit**

```bash
cd ~/Desktop/AIF-clone && git add dashboard/src/lib/api.ts dashboard/src/pages/Review.tsx
git commit -m "[K3] Review queue page: cases, side-by-side records, verdicts and notes"
```

---

### Task 7: README, explainer and the pull request

**Files:**
- Create: `dashboard/README.md`, `docs/explain/k3.md`

- [ ] **Step 1: Write `dashboard/README.md`**

````markdown
# Counterfoil dashboard (K3)

The clerk's review screen. Simulated data only. Design and plan: `SPEC.md`, `plans/`.

## Live mode on trial data: two commands

First build the trial data and the matcher's output once:

```bash
python3 -m src.notegen --run trial && python3 run_stage3.py --run trial
```

Then, in two terminals from the repository root:

```bash
python3 -m uvicorn src.api.main:app --reload
```

```bash
cd dashboard && npm install && npm run dev
```

Open http://localhost:5173. Verdicts and notes go to `data/out/approval/clerk.sqlite` (git-ignored).
Check the audit trail with `python3 -m src.approval verify`. The learning job reads the same file:
`python3 run_learning.py --run trial --db data/out/approval/clerk.sqlite`.

Settings: `CLERK_RUN` (default `trial`), `CLERK_PROFILE` (default `default`), `CLERK_DB`.

## Keyboard

J and K move between cases, 1 to 6 pick a verdict, Enter in the note saves, Esc clears.
````

- [ ] **Step 2: Write `docs/explain/k3.md`**

```markdown
# K3, part 1: the store, the API and the Review queue, explained

## What it does
The clerk opens the Review queue, sees each Not sure case with our booking and the broker's confirmation side by side, picks one of six verdicts, types a note and presses Enter. The verdict and note go into the SQLite `feedback` table with the case, the clerk's name, the time and the model version. Atharva's learning job reads that table in guarded rounds.

## Why it is needed
The system says Not sure when it can't safely decide. A person must then decide, and the system needs that decision as a label to learn from. The free-text note helps the next clerk; it is never fed to the model.

## How it was checked
- 18 store tests: a verdict and note are saved; a verdict outside the six codes, a real break without a type and a missing name are refused; no action runs before a named person approves; rejection needs a reason; a changed audit-trail row breaks the chain; the verdict codes match A3's; A3's `read_feedback` reads our table.
- 21 API and case tests: cases come lowest score first; differing fields get a plain reason; the API saves and refuses as the store does; an unknown case gives 404; missing output files name the command to run.
- Checked live on trial data in the browser.

## What it cannot do
- It shows only the validation days the matcher wrote; it never shows the test split.
- The reason for a difference ("cut to the minute") is a plain hint from comparing two values, not a diagnosis.
- In demo mode (next pull requests) nothing is saved to the server.

## Five questions an examiner might ask
1. **Why fixed verdicts and a free note?** A model needs a label, not a sentence. The note is for people.
2. **How do you know a verdict wasn't changed later?** Every save also writes a hash-chained event; `python3 -m src.approval verify` recomputes the chain and names the first changed row.
3. **Can the dashboard approve or send anything by itself?** No. Actions wait as pending; only a named person can approve; the action is a stub that only writes to the log.
4. **How are real and simulated verdicts kept apart?** The `clerk` column: the simulated clerk writes `simulated`, a person writes their name.
5. **Does the dashboard see the answer key?** No. It reads only the matcher's output files and the records through Yash's reader, which never opens `key/`.
```

- [ ] **Step 3: Full check**

```bash
cd ~/Desktop/AIF-clone && git fetch origin && git rebase origin/main
python3 -m pytest -q -m "not slow"
cd dashboard && npm run build && cd ..
```

Expected: all tests pass and the build succeeds. Copy the printed lines into the pull request.

- [ ] **Step 4: Commit, push and open the pull request**

```bash
git add dashboard/README.md docs/explain/k3.md
git commit -m "[K3] Dashboard README and explainer for part 1"
git push -u origin krishna/k3-pr1-review
gh pr create -R HarshVerma9999/AIF-backend-clerk --base main --title "[K3] Store, API and Review queue (live mode)" --body-file /tmp/k3-pr1-body.md
```

Write `/tmp/k3-pr1-body.md` first. It starts with `Part of #22`. It pastes the test and build output and asks Harsh to add `fastapi`, `uvicorn` and `httpx` to `requirements.txt`. It tells Atharva that `run_learning.py --db data/out/approval/clerk.sqlite` now has a real table to read. It leaves "In my words" for Krishna and ends with the attribution line.

---

## Later pull requests (separate plans, written after this one merges)

- **PR 2:** Overview, Approvals and Audit trail pages (spec 3.3, 3.6, 3.8). Endpoints `/api/approvals*` and `/api/audit-trail*` over the store functions already built in Task 2.
- **PR 3:** Landing page (R3F port of `dashboard/prototype/landing-hero.html`), the Audit sample and Learning pages with empty states, demo mode, `python3 -m src.api.snapshot` and its column test, and the Vercel config.
- **PR 4:** Screenshots to `final-submission/figures/`, the full `docs/explain/k3.md`, and the Vercel link on #22.
