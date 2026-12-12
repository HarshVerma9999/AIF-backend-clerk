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
