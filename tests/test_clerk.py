"""The simulated clerk (task Y2), on a small hand-made answer key."""
import pandas as pd
import pytest

from src.scorecard import clerk, labels

N = 4000


def _row(rid, source, pair, split="train", break_type="", same="True"):
    return dict(record_id=rid, source=source, pair_record_id=pair, same_trade=same if pair else "False",
                break_type=break_type, split=split)


@pytest.fixture(autouse=True)
def key(tmp_path, monkeypatch):
    """N clean pairs, plus a price break, a missing confirmation and one test-split pair."""
    rows = []
    for i in range(N):
        rows += [_row(f"I{i}", "internal", f"C{i}"), _row(f"C{i}", "counterparty", f"I{i}")]
    rows += [_row("Ib", "internal", "Cb", break_type="Price"), _row("Cb", "counterparty", "Ib", break_type="Price"),
             _row("Im", "internal", "", break_type="Missing"),
             _row("It", "internal", "Ct", split="test"), _row("Ct", "counterparty", "It", split="test")]
    (tmp_path / "toy" / "key").mkdir(parents=True)
    pd.DataFrame(rows).to_csv(tmp_path / "toy" / "key" / "answer_key.csv", index=False)
    monkeypatch.setattr(labels, "STAGE3_ROOT", tmp_path)


def pairs(*p, **extra):
    return pd.DataFrame([dict(ours_id=o, theirs_id=t, **extra) for o, t in p])


def one(cases, **kw):
    return clerk.verdict(cases, "toy", "train", **kw).iloc[0]


def test_right_answers_for_pairs():
    assert one(pairs(("I0", "C0"))).verdict == "same_trade"
    assert one(pairs(("I0", "C0"), differences="price")).verdict == "false_alarm"
    broken = one(pairs(("Ib", "Cb"), differences="price"))
    assert (broken.verdict, broken.break_type) == ("real_break", "Price")
    other = one(pairs(("I0", "C1")))
    assert (other.verdict, other.case_id, other.ours_id, other.theirs_id) == ("partner_is_other_record", "I0|C1", "I0", "C0")
    assert one(pairs(("I0", "C1"), stage="model")).verdict == "system_wrong"
    assert one(pairs(("Im", "C1"))).theirs_id == "C1"      # ours has no partner, theirs does
    assert one(pairs(("Im", "C1"))).ours_id == "I1"


def test_right_answers_for_single_records():
    missing = one(["Im"])
    assert (missing.verdict, missing.break_type, missing.ours_id, missing.theirs_id) == \
        ("real_break", "Missing", "Im", "")
    left_over = one(["C3"])
    assert (left_over.verdict, left_over.ours_id, left_over.theirs_id) == ("partner_is_other_record", "I3", "C3")
    status = pd.DataFrame([dict(record_id="I3", source="ours", status="unpaired", reason="")])
    assert one(status).theirs_id == "C3"


def test_rows_have_the_feedback_shape_and_say_simulated():
    out = clerk.verdict(pairs(("I0", "C0")), "toy", "train", model_version="m1", time="2026-12-12T00:00:00+00:00")
    assert list(out.columns) == clerk.FEEDBACK_COLUMNS
    assert out.iloc[0].clerk == "simulated" and out.iloc[0].model_version == "m1" and out.iloc[0].note == ""
    assert set(out.verdict) <= set(clerk.VERDICTS)


def test_error_rate_makes_about_that_share_wrong_and_the_seed_fixes_which():
    cases = pairs(*[(f"I{i}", f"C{i}") for i in range(N)])
    assert (clerk.verdict(cases, "toy", "train").verdict == "same_trade").all()
    a = clerk.verdict(cases, "toy", "train", error_rate=0.05, seed=1)
    assert 0.04 < (a.verdict == "not_same_trade").mean() < 0.06
    again = clerk.verdict(cases.iloc[::-1], "toy", "train", error_rate=0.05, seed=1)
    assert dict(zip(again.case_id, again.verdict)) == dict(zip(a.case_id, a.verdict))   # order does not matter
    other = clerk.verdict(cases, "toy", "train", error_rate=0.05, seed=2)
    assert (other.verdict != a.verdict).any()
    assert one(pairs(("I0", "C1")), error_rate=1.0).verdict == "same_trade"
    assert one(["Im"], error_rate=1.0).verdict == "false_alarm"


@pytest.mark.parametrize("split", ["test", "t1_slice"])
def test_refuses_the_locked_splits(split):
    with pytest.raises(PermissionError):
        clerk.verdict(pairs(("It", "Ct")), "toy", split)


def test_refuses_records_from_another_split():
    with pytest.raises(ValueError):
        clerk.verdict(pairs(("It", "Ct")), "toy", "train")
