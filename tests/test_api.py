"""Tests for task K3: cases built from the matcher's 4b files, and the dashboard API."""
import json

import pandas as pd
import pytest

from src.api import cases as C

CID = "trial/easy/theirs/T1"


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
    res = tmp / "stage3_easy.json"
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
    rows = C.list_cases(C.load_run(out), book(), "trial", "easy", "not_sure")
    assert [r["case_id"] for r in rows] == [CID]
    assert rows[0]["partner_id"] == "O2" and rows[0]["score"] == 0.71 and rows[0]["n_rivals"] == 1
    assert rows[0]["first_difference"] == "Exec time" and rows[0]["broker"] == "BRK-F"
    assert [r["record_id"] for r in C.list_cases(C.load_run(out), book(), "trial", "easy", "unpaired")] == ["T9"]


def test_case_detail(tmp_path):
    out, _ = write_run(tmp_path)
    d = C.case_detail(C.load_run(out), book(), CID)
    assert d["ours"]["record_id"] == "O2" and d["theirs"]["record_id"] == "T1"
    assert [f["field"] for f in d["fields"] if f["differs"]] == ["exec_time"]
    assert d["rivals"][0]["record_id"] == "O3" and d["rivals"][0]["record"]["quantity"] == "6300"
    assert d["model_version"] == "stage3-test"
    with pytest.raises(KeyError):
        C.case_detail(C.load_run(out), book(), "trial/easy/theirs/NOPE")


def test_missing_files_name_the_command(tmp_path):
    with pytest.raises(FileNotFoundError, match="run_stage3.py"):
        C.load_run(tmp_path)


fastapi = pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from src.api.main import Settings, create_app  # noqa: E402


@pytest.fixture
def client(tmp_path):
    out, res = write_run(tmp_path)
    s = Settings(run="trial", profile="easy", out_dir=out, results_path=res, db_path=tmp_path / "c.sqlite",
                 records=lambda run, profile: book())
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
    assert client.get("/api/cases/trial/easy/theirs/NOPE").status_code == 404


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
    assert client.post("/api/feedback", json=verdict(case_id="trial/easy/theirs/NOPE")).status_code == 404


def test_earlier_note_from_same_broker_is_shown(client):
    client.post("/api/feedback", json=verdict())
    notes = client.get("/api/cases/trial/easy/theirs/T9").json()["notes"]
    assert notes and notes[0]["note"].startswith("Broker F") and notes[0]["clerk"] == "Demo clerk"


def test_missing_output_files_say_what_to_run(tmp_path):
    empty = tmp_path / "none"
    empty.mkdir()
    c = TestClient(create_app(Settings(out_dir=empty, db_path=tmp_path / "c.sqlite", records=lambda run, profile: book())))
    r = c.get("/api/cases")
    assert r.status_code == 503 and "run_stage3.py" in r.json()["detail"]


def test_data_folder_follows_the_profile():
    assert C.data_folder("trial", "easy").name == "trial"
    assert C.data_folder("trial", "hard").name == "trial_hard"
    with pytest.raises(ValueError):
        C.data_folder("trial", "default")


# ---------------------------------------------------------------- approvals through the orchestrator (#14)
from src.api.desk import LABEL, Desk  # noqa: E402


@pytest.fixture(scope="module")
def small_book(tmp_path_factory):
    """A small payouts case book built in a temporary folder, as tests/test_guardrails.py builds it."""
    import yaml
    from src.agents.casebook import CaseBook
    from src.domains.payouts import PayoutDomain
    from src.payoutsim.__main__ import build
    from src.payoutsim.config import CONFIG, RunSize, load
    from src.scorecard import labels
    import src.scorecard.payouts as sp
    root = tmp_path_factory.mktemp("payouts")
    local = root / "l.yaml"
    local.write_text(yaml.safe_dump({"held_out": {"break_type": "Late", "layouts": ["R4"]}}), encoding="utf-8")
    cfg = load(CONFIG, local)
    cfg.runs["small"] = RunSize(days=20, transfers_per_day=150)
    build(cfg, "small", root)
    old = labels.PAYOUT_ROOT, sp.PAYOUT_ROOT
    labels.PAYOUT_ROOT = sp.PAYOUT_ROOT = root
    try:
        return CaseBook.build("payouts", "valid", alpha=0.05, adapter=PayoutDomain("small", root=root),
                              settings={"grid": "wide", "threshold_method": "fixed_sequence"})
    finally:
        labels.PAYOUT_ROOT, sp.PAYOUT_ROOT = old


@pytest.fixture
def desk_client(tmp_path, small_book):
    import copy
    out, res = write_run(tmp_path)

    def fresh():
        b = copy.deepcopy(small_book)
        b.drafts, b.corrections, b.outbox, b.closed = {}, {}, [], {}
        return b
    db = tmp_path / "c.sqlite"
    desk = Desk(db, fresh, n_cases=8, day="2026-12-13")
    s = Settings(run="trial", profile="easy", out_dir=out, results_path=res, db_path=db,
                 records=lambda run, profile: book(), desk=desk)
    return TestClient(create_app(s)), desk


def test_overview_reports_approvals_only_once_loaded(desk_client):
    client, _ = desk_client
    assert client.get("/api/overview").json()["status_row"]["pending_approvals"] is None
    v = client.get("/api/approvals").json()
    assert v["summary"]["label"] == LABEL and v["summary"]["sent"] == 0
    assert client.get("/api/overview").json()["status_row"]["pending_approvals"] == len(v["pending"]) > 0


def test_nothing_is_sent_without_a_named_person(desk_client):
    client, desk = desk_client
    pending = client.get("/api/approvals").json()["pending"]
    first, second = pending[0]["case_id"], pending[1]["case_id"]
    assert client.post(f"/api/approvals/{first}/approve", json={"clerk": " "}).status_code == 422
    assert client.post(f"/api/approvals/{first}/reject", json={"clerk": "Demo clerk", "note": ""}).status_code == 422
    assert desk.orch.book.outbox == []
    assert client.post(f"/api/approvals/{first}/reject", json={"clerk": "Demo clerk", "note": "Wrong cause"}).status_code == 200
    r = client.post(f"/api/approvals/{second}/approve", json={"clerk": "Demo clerk"})
    assert r.status_code == 200 and r.json()["sent"] is True
    assert len(desk.orch.book.outbox) == 1 and desk.orch.book.outbox[0]["approved_by"] == "Demo clerk"
    v = client.get("/api/approvals").json()
    assert {e["kind"] for e in v["decided"]} >= {"rejected", "approved", "sent"} and v["summary"]["sent"] == 1


def test_an_edited_draft_is_what_gets_sent(desk_client):
    client, desk = desk_client
    cid = client.get("/api/approvals").json()["pending"][0]["case_id"]
    client.post(f"/api/approvals/{cid}/approve", json={"clerk": "Demo clerk", "edited_body": "Edited by a person."})
    assert desk.orch.book.outbox[0]["body"] == "Edited by a person."


def test_unknown_draft_is_404(desk_client):
    client, _ = desk_client
    client.get("/api/approvals")
    assert client.post("/api/approvals/NOPE/approve", json={"clerk": "Demo clerk"}).status_code == 404


def test_agent_steps_and_clerk_verdicts_share_one_verified_trail(desk_client):
    client, _ = desk_client
    client.get("/api/approvals")
    client.post("/api/feedback", json=verdict())
    kinds = {e["kind"] for e in client.get("/api/audit-trail", params={"limit": 5000}).json()}
    assert {"case_opened", "routed", "verdict_saved"} <= kinds
    v = client.get("/api/audit-trail/verify").json()
    assert v["ok"] and v["first_bad"] is None and v["checked"] >= 3


# ---------------------------------------------------------------- pull request 3: audit sample, learning, snapshot
def no_desk():
    from src.api.desk import Desk

    def missing():
        raise FileNotFoundError("no case book in this test")
    return Desk(":memory:", missing)


@pytest.fixture
def pr3_client(tmp_path):
    from fastapi.testclient import TestClient
    from src.api.main import Settings, create_app
    out, res = write_run(tmp_path)
    s = Settings(run="trial", profile="easy", out_dir=out, results_path=res, db_path=tmp_path / "c.sqlite",
                 records=lambda run, profile: book(), desk=no_desk(), safety_path=tmp_path / "safety_easy.json",
                 learning_path=tmp_path / "learning.json")
    return TestClient(create_app(s)), out, s


def test_audit_sample_waits_for_h3(pr3_client):
    c, _, _ = pr3_client
    r = c.get("/api/audit-sample").json()
    assert r["available"] is False and "run_safety.py" in r["command"] and r["checked"] == 0 and r["upper95"] is None


def test_audit_check_needs_a_sampled_pair_and_a_name(pr3_client):
    from src.common.stats import cp_upper
    c, out, _ = pr3_client
    pd.DataFrame([{"ours_id": "O1", "theirs_id": "T0", "score": "0.93", "picked_because": "random"}]).to_csv(out / "audit_sample.csv", index=False)
    assert c.post("/api/audit-sample/check", json={"ours_id": "O9", "theirs_id": "T9", "result": "confirmed", "clerk": "Demo clerk"}).status_code == 404
    assert c.post("/api/audit-sample/check", json={"ours_id": "O1", "theirs_id": "T0", "result": "confirmed", "clerk": " "}).status_code == 422
    r = c.post("/api/audit-sample/check", json={"ours_id": "O1", "theirs_id": "T0", "result": "confirmed", "clerk": "Demo clerk"}).json()
    assert r["checked"] == 1 and r["wrong"] == 0 and r["upper95"] == pytest.approx(cp_upper(0, 1))
    assert r["rows"][0]["result"] == "confirmed" and r["alarm"] is False


def test_learning_keeps_real_and_simulated_apart(pr3_client):
    c, out, _ = pr3_client
    assert c.post("/api/feedback", json=verdict()).status_code == 201
    assert c.post("/api/feedback", json=verdict(clerk="simulated")).status_code == 201
    (out / "learning_log.jsonl").write_text(json.dumps({"promoted": False, "reason": "wrong-match limit not met"}) + "\n", encoding="utf-8")
    r = c.get("/api/learning").json()
    assert (r["verdicts_real"], r["verdicts_simulated"]) == (1, 1)
    assert r["rounds"][-1]["promoted"] is False and r["curve"] is None and r["held_count"] is None
    assert "run_learning.py" in r["command"]


def test_snapshot_has_every_page_and_no_answer_key(pr3_client):
    from src.api import snapshot
    _, _, s = pr3_client
    snap = snapshot.build(s)
    assert snapshot.forbidden_keys(snap) == set()
    routes = snap["routes"]
    assert f"/api/cases/{CID}" in routes and routes["/api/health"]["mode"] == "demo"
    assert routes["/api/approvals"]["__error__"] == 503  # demo mode shows the same empty state as live
    assert snapshot.forbidden_keys({"a": [{"split": "test"}]}) == {"split"}


def test_committed_snapshot_has_no_answer_key():
    from src.api import snapshot
    if not snapshot.OUT.exists():
        pytest.skip("no committed snapshot")
    assert snapshot.forbidden_keys(json.loads(snapshot.OUT.read_text(encoding="utf-8"))) == set()
