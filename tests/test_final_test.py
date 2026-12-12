"""The locked-test script (task Y3): what it refuses, what it never repeats, and the held-out rows.
No test here scores a real test split."""
import json
import subprocess

import pandas as pd
import pytest

import run_final_test as rft
from src.scorecard import labels
from src.scorecard.holdouts import holdout_rows


def test_held_out_rows_count_without_naming(tmp_path, monkeypatch):
    def row(rid, source, pair, cp="CP01", note="", break_type=""):
        return dict(record_id=rid, source=source, pair_record_id=pair, same_trade="True" if pair else "False",
                    break_type=break_type, split="cal", counterparty_id=cp, note_id=note, trade_id="T" + rid[1:])

    key = pd.DataFrame([
        row("I1", "internal", "C1"), row("C1", "counterparty", "I1", cp="CP09", note="N1"),
        row("I2", "internal", "C2"), row("C2", "counterparty", "I2", note="N2"),
        row("I3", "internal", "C3", break_type="Fee"), row("C3", "counterparty", "I3", note="N1", break_type="Fee")])
    (tmp_path / "toy" / "key").mkdir(parents=True)
    key.to_csv(tmp_path / "toy" / "key" / "answer_key.csv", index=False)
    pd.DataFrame({"note_id": ["N1", "N2"], "layout_id": ["L1", "L2"]}).to_csv(
        tmp_path / "toy" / "key" / "note_key.csv", index=False)
    (tmp_path / "toy" / "key" / "held_out.json").write_text(json.dumps(
        {"split": "test", "break_type": "Fee", "layouts": ["L2"], "counterparties": ["CP09"]}))
    monkeypatch.setattr(labels, "STAGE3_ROOT", tmp_path)

    matches = pd.DataFrame({"ours_id": ["I2", "I3"], "theirs_id": ["C2", "C3"], "differences": ["", ""]})
    status = pd.DataFrame({"record_id": ["I1", "C1", "I2", "C2", "I3", "C3"],
                           "status": ["not_sure", "not_sure", "matched", "matched", "matched", "matched"]})
    out = holdout_rows(matches, status, "toy", "cal")
    assert out["counterparties"]["confirmations"] == 1 and out["counterparties"]["sent_to_person"] == 1
    assert out["layouts"]["auto_matches"] == 1 and out["layouts"]["wrong_auto_matches"] == 0
    assert out["break_type"]["total"] == 1 and out["break_type"]["passed_as_clean"] == 1
    assert "CP09" not in json.dumps(out) and "L2" not in json.dumps(out) and "Fee" not in json.dumps(out)


def test_refuses_without_the_tag(monkeypatch):
    def no_tag(*args):
        raise subprocess.CalledProcessError(128, "git")

    monkeypatch.setattr(rft, "git", no_tag)
    with pytest.raises(SystemExit, match="no tag"):
        rft.main(["--confirm-once"])


def test_refuses_when_the_matcher_differs_from_the_tag(monkeypatch):
    monkeypatch.setattr(rft, "git", lambda *a: "abc123" if a[0] == "rev-list" else "src/matcher/stage3.py")
    with pytest.raises(SystemExit, match="differ"):
        rft.main(["--confirm-once"])


def test_refuses_without_the_confirmation(monkeypatch, tmp_path):
    monkeypatch.setattr(rft, "frozen_commit", lambda: "abc123")
    monkeypatch.setattr(rft, "REPO", tmp_path)
    with pytest.raises(SystemExit, match="confirm-once"):
        rft.main([])


def test_refuses_data_built_with_another_profile(monkeypatch, tmp_path):
    (tmp_path / "full").mkdir()
    (tmp_path / "full" / "manifest.json").write_text(json.dumps({"files": {}}))
    monkeypatch.setattr(labels, "STAGE3_ROOT", tmp_path)
    with pytest.raises(SystemExit, match="expected 'hard'"):
        rft.check_run("full", "hard")


def test_the_hard_test_is_scored_once(monkeypatch, tmp_path):
    scored = []

    class Fitted:
        thresholds = {("lgbm", rft.ALPHA): 0.9}

    def fake_score(M, data, split, run, key_split, final):
        scored.append((data, key_split, final))
        return {"verdict": "ok"}

    monkeypatch.setattr(rft, "REPO", tmp_path)
    monkeypatch.setattr(rft, "frozen_commit", lambda: "abc123")
    monkeypatch.setattr(rft, "check_run", lambda run, profile: None)
    monkeypatch.setattr(rft, "fit", lambda run: Fitted())
    monkeypatch.setattr(rft, "score", fake_score)
    rft.main(["--confirm-once"])
    assert scored == [("full_hard", "test", True), ("full_hard_t1", "t1_slice", False)]
    first = (tmp_path / "results" / "final_test.json").read_text()

    scored.clear()
    rft.main(["--confirm-once", "--easy", "e"])                  # later: only the missing stress run
    assert scored == [("e", "test", True)]
    assert (tmp_path / "results" / "final_test.json").read_text() == first

    monkeypatch.setattr(rft, "frozen_commit", lambda: "def456")  # a moved tag cannot buy a second go
    with pytest.raises(SystemExit, match="not run twice"):
        rft.main(["--confirm-once"])


def _folder(root, name, profile, failed_check=False):
    (root / name / "key").mkdir(parents=True)
    (root / name / "manifest.json").write_text(json.dumps({"profile": profile, "files": {}}))
    checks = [{"group": "key", "check": "a check", "passed": not failed_check}]
    (root / name / "key" / "checks.json").write_text(json.dumps({"checks": checks}))


def test_hard_data_must_pass_every_data_check(monkeypatch, tmp_path):
    monkeypatch.setattr(labels, "STAGE3_ROOT", tmp_path)
    _folder(tmp_path, "full_hard", "hard")
    _folder(tmp_path, "full_hard_t1", "hard", failed_check=True)
    with pytest.raises(SystemExit, match="failed a data check"):
        rft.check_run("full_hard", "hard")


def test_a_failed_check_on_a_stress_profile_is_recorded_not_hidden(monkeypatch, tmp_path):
    monkeypatch.setattr(labels, "STAGE3_ROOT", tmp_path)
    _folder(tmp_path, "full", "easy", failed_check=True)
    _folder(tmp_path, "full_medium", "medium")
    assert rft.check_run("full", "easy") == ["full: key: a check"]
    assert rft.check_run("full_medium", "medium") == []
