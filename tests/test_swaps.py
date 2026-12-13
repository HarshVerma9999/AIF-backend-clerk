"""Interchangeable swaps (decided 12 December 2026): counted beside the wrong-match count, never instead of it."""
import pandas as pd
import pytest

from src.scorecard import labels
from src.scorecard.stage3 import score_stage3
from src.scorecard.swaps import ECONOMIC_FIELDS, interchangeable_swaps

OURS_FIELDS, THEIRS_FIELDS = ECONOMIC_FIELDS["internal"][1], ECONOMIC_FIELDS["counterparty"][1]


def ours_row(rid, trade, time="2026-06-01T09:00:00Z", **change):
    row = dict(internal_record_id=rid, trade_id=trade, execution_time_utc=time, counterparty_id="CP01",
               account_ref="A-00001", isin="GB00SM000001", side="BUY", quantity="500", price="1.2000",
               price_currency="GBP", settlement_currency="GBP", trade_date="2026-06-01",
               intended_settlement_date="2026-06-03", gross_consideration_signed="-600.00", commission_amount="5.00",
               venue_fee="0.00", transaction_tax_amount="3.00", regulatory_levy_amount="0.00",
               place_of_settlement="SIMCGB2L", deliverer_participant_id="SIMAGB2L",
               receiver_participant_id="SIMOGB2LXXX")
    return row | change


def theirs_row(rid, time="2026-06-01T09:00:00Z", **change):
    row = dict(cpty_record_id=rid, execution_time_utc=time, counterparty_id="CP01", account_ref="A-00001",
               isin="GB00SM000001", side="BUY", quantity="500", price="120.0000", price_unit="MINOR",
               price_currency="GBP", settlement_currency="GBP", trade_date="2026-06-01",
               intended_settlement_date="2026-06-03", gross_consideration_signed="-600.00", commission_amount="5.00",
               venue_fee="0.00", place_of_settlement="SIMCGB2L", deliverer_participant_id="SIMOGB2LXXX",
               receiver_participant_id="SIMAGB2L")
    return row | change


def key_row(rid, source, pair, trade, copy="1", break_type=""):
    return dict(record_id=rid, source=source, pair_record_id=pair, same_trade="True" if pair else "False",
                trade_id=trade, copy=copy, break_type=break_type, split="cal", counterparty_id="CP01")


def write_run(root, ours, theirs, key):
    run = root / "toy"
    for sub in ("internal", "counterparty", "key"):
        (run / sub).mkdir(parents=True, exist_ok=True)
    pd.DataFrame(ours).to_csv(run / "internal" / "fills.csv", index=False)
    pd.DataFrame(theirs).to_csv(run / "counterparty" / "fills.csv", index=False)
    pd.DataFrame(key).to_csv(run / "key" / "answer_key.csv", index=False)


@pytest.fixture
def toy(tmp_path, monkeypatch):
    """T1: one order filled in two equal pieces (I1/C1, I2/C2), told apart only by time.
    T3: a clean trade. T5 and T6: a repeated trade on the same day. C1D: a duplicate copy of C1.
    C7: a confirmation with no partner on our side (a Missing break), identical to C1."""
    monkeypatch.setattr(labels, "STAGE3_ROOT", tmp_path)
    ours = [ours_row("I1", "T1"), ours_row("I2", "T1", time="2026-06-01T09:03:00Z"),
            ours_row("I3", "T3", quantity="900"), ours_row("I5", "T5"), ours_row("I6", "T6")]
    theirs = [theirs_row("C1"), theirs_row("C2", time="2026-06-01T09:04:00Z"), theirs_row("C3", quantity="900"),
              theirs_row("C5"), theirs_row("C6"), theirs_row("C1D"), theirs_row("C7")]
    key = [key_row("I1", "internal", "C1", "T1"), key_row("I2", "internal", "C2", "T1"),
           key_row("I3", "internal", "C3", "T3"), key_row("I5", "internal", "C5", "T5"),
           key_row("I6", "internal", "C6", "T6"),
           key_row("C1", "counterparty", "I1", "T1"), key_row("C2", "counterparty", "I2", "T1"),
           key_row("C3", "counterparty", "I3", "T3"), key_row("C5", "counterparty", "I5", "T5"),
           key_row("C6", "counterparty", "I6", "T6"),
           key_row("C1D", "counterparty", "I1", "T1", copy="2", break_type="Duplicate"),
           key_row("C7", "counterparty", "", "T7", break_type="Missing")]
    write_run(tmp_path, ours, theirs, key)
    return tmp_path, ours, theirs, key


def score(pairs):
    m = pd.DataFrame(pairs, columns=["ours_id", "theirs_id"]).assign(stage="lgbm")
    ids = set(m["ours_id"]) | set(m["theirs_id"])
    status = pd.DataFrame({"record_id": sorted(ids),
                           "source": ["theirs" if i.startswith("C") else "ours" for i in sorted(ids)],
                           "status": "matched"})
    return score_stage3(m, status, "toy", "cal")


def test_identical_swap_counts_in_both_numbers(toy):
    s = score([("I1", "C2"), ("I2", "C1"), ("I3", "C3")])
    assert (s["wrong_auto_matches"], s["wrong_of_which_interchangeable_swaps"]) == (2, 2)
    assert s["wrong_share"] == 2 / 3                     # the headline is unchanged by the new column


def test_right_matches_are_never_swaps(toy):
    s = score([("I1", "C1"), ("I2", "C2"), ("I3", "C3")])
    assert (s["wrong_auto_matches"], s["wrong_of_which_interchangeable_swaps"]) == (0, 0)


@pytest.mark.parametrize("side,field", [("ours", f) for f in OURS_FIELDS] + [("theirs", f) for f in THEIRS_FIELDS])
def test_near_identical_pair_differing_in_one_field_stays_an_ordinary_wrong_match(toy, side, field):
    root, ours, theirs, key = toy
    if side == "ours":
        ours[1] = ours_row("I2", "T1", time="2026-06-01T09:03:00Z", **{field: ours[1][field] + "X"})
    else:
        theirs[1] = theirs_row("C2", time="2026-06-01T09:04:00Z", **{field: theirs[1][field] + "X"})
    write_run(root, ours, theirs, key)
    s = score([("I1", "C2"), ("I2", "C1")])
    assert (s["wrong_auto_matches"], s["wrong_of_which_interchangeable_swaps"]) == (2, 0)


def test_repeated_trade_swap_counts_when_identical(toy):
    s = score([("I5", "C6"), ("I6", "C5")])
    assert (s["wrong_auto_matches"], s["wrong_of_which_interchangeable_swaps"]) == (2, 2)


def test_repeated_trade_at_another_price_is_an_ordinary_wrong_match(toy):
    root, ours, theirs, key = toy
    ours[4] = ours_row("I6", "T6", price="1.2100", gross_consideration_signed="-605.00")
    theirs[4] = theirs_row("C6", price="121.0000", gross_consideration_signed="-605.00")
    write_run(root, ours, theirs, key)
    s = score([("I5", "C6"), ("I6", "C5")])
    assert (s["wrong_auto_matches"], s["wrong_of_which_interchangeable_swaps"]) == (2, 0)


def test_duplicate_copy(toy):
    # pairing a duplicate copy with its own trade's record is right (the label door's rule), so neither count
    s = score([("I1", "C1D")])
    assert (s["wrong_auto_matches"], s["wrong_of_which_interchangeable_swaps"]) == (0, 0)
    # pairing it with the other equal piece swaps two identical fills: wrong, and an interchangeable swap
    s = score([("I2", "C1D")])
    assert (s["wrong_auto_matches"], s["wrong_of_which_interchangeable_swaps"]) == (1, 1)


def test_no_partner_means_no_swap(toy):
    # C7 is identical to C1 but has no record on our side: an ordinary wrong match
    s = score([("I1", "C7")])
    assert (s["wrong_auto_matches"], s["wrong_of_which_interchangeable_swaps"]) == (1, 0)


def test_a_file_missing_an_economic_field_is_refused(toy):
    root, ours, theirs, key = toy
    write_run(root, [{k: v for k, v in r.items() if k != "venue_fee"} for r in ours], theirs, key)
    m = pd.DataFrame({"ours_id": ["I1"], "theirs_id": ["C2"]})
    with pytest.raises(ValueError):
        interchangeable_swaps(m, [True], "toy", "cal")


def test_the_test_split_stays_locked(toy):
    m = pd.DataFrame({"ours_id": ["I1"], "theirs_id": ["C2"]})
    with pytest.raises(PermissionError):
        interchangeable_swaps(m, [True], "toy", "test")
