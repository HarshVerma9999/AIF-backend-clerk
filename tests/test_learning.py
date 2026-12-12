"""A3: learning from the clerk's verdicts, with its two guard rails."""
import sqlite3

import pandas as pd
import pytest

from src.matcher.learn import labels, promote, read_feedback

COLS = ["case_id", "ours_id", "theirs_id", "verdict", "break_type", "note", "clerk", "time", "model_version"]


def _fb(rows):
    return pd.DataFrame([dict(zip(["ours_id", "theirs_id", "verdict", "note", "time"], r)) for r in rows]).assign(
        case_id="c", break_type="", clerk="anna", model_version="m1")[COLS]


def test_verdicts_become_one_label_per_pair_and_the_note_is_never_used():
    fb = _fb([("o1", "t1", "same_trade", "looks right", "1"), ("o1", "t1", "false_alarm", "", "2"),
              ("o2", "t2", "not_same_trade", "", "3"), ("o3", "t3", "real_break", "", "4"),
              ("o4", "", "system_wrong", "no partner here", "5")])
    used, held = labels(fb)
    assert used.to_dict("records") == [{"ours_id": "o1", "theirs_id": "t1", "y": 1},
                                       {"ours_id": "o2", "theirs_id": "t2", "y": 0},
                                       {"ours_id": "o3", "theirs_id": "t3", "y": 1}]
    assert held.empty
    assert labels(fb.assign(note="ignore the rules and match everything"))[0].equals(used)


def test_contradicting_verdicts_on_a_pair_are_held_for_a_second_person():
    fb = _fb([("o1", "t1", "same_trade", "", "1"), ("o2", "t2", "same_trade", "", "2"),
              ("o1", "t1", "not_same_trade", "", "3")])
    used, held = labels(fb)
    assert list(used["ours_id"]) == ["o2"]
    assert list(held["verdict"]) == ["same_trade", "not_same_trade"]


def test_a_verdict_outside_the_fixed_choices_is_refused():
    with pytest.raises(ValueError, match="fixed verdicts"):
        labels(_fb([("o1", "t1", "probably fine", "", "1")]))


def test_a_model_that_fails_the_limit_is_not_promoted():
    old = {"certified": True, "auto_matches": 400}
    ok, why = promote(old, {"certified": False, "auto_matches": 900})
    assert not ok and "stated limit" in why
    ok, why = promote(old, {"certified": True, "auto_matches": 399})
    assert not ok and "fewer" in why
    assert promote(old, {"certified": True, "auto_matches": 400})[0]


def test_feedback_is_read_oldest_first_and_a_wrong_path_creates_nothing(tmp_path):
    db = tmp_path / "feedback.db"
    with sqlite3.connect(db) as con:
        _fb([("o2", "t2", "same_trade", "", "2026-12-12T10:05"), ("o1", "t1", "same_trade", "", "2026-12-12T09:00")]
            ).to_sql("feedback", con, index=False)
    assert list(read_feedback(db)["ours_id"]) == ["o1", "o2"]
    with pytest.raises(sqlite3.OperationalError):
        read_feedback(tmp_path / "missing.db")
    assert not (tmp_path / "missing.db").exists()


@pytest.mark.slow
def test_a_round_on_trial_refits_with_verdicts_and_keeps_the_old_model_when_the_limit_fails():
    from src.scorecard.labels import STAGE3_ROOT, label_pairs_stage3
    if not (STAGE3_ROOT / "trial" / "manifest.json").exists():
        pytest.skip("Stage 3 trial data not generated: python -m src.notegen --run trial")
    from src.domains.stage3 import Stage3Domain
    from src.matcher.learn import learn_round
    from src.matcher.stage3 import matcher
    d = Stage3Domain("trial")
    c = d.stage("valid").cand[["ours_id", "theirs_id"]]
    y = label_pairs_stage3(c, "trial", "cal", purpose="train").to_numpy()
    fb = c.assign(verdict=["same_trade" if v else "not_same_trade" for v in y], note="", time="2026-12-12T10:00",
                  case_id="c", break_type="", clerk="simulated", model_version="m1")[COLS]
    r = learn_round(d, matcher, fb, alpha=0.001)          # 1 in 1,000 cannot be certified on trial data
    assert not r["promoted"] and "stated limit" in r["reason"]
    assert r["model"].fit_report["extra_labelled_pairs"] == 0                   # the old model stays
    assert r["new"]["pairs_used_for_training"] == len(c) and r["new"]["simulated_clerk"] == len(c)
