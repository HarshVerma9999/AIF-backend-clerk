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
