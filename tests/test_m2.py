"""M2 matcher pieces: fixed-sequence threshold, triage label guard, Not sure on unseen patterns."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.matcher.pipeline import select_threshold_fixed_sequence  # noqa: E402
from src.domains.trades import TRIAGE_FEATURES as FEATURES  # noqa: E402
from src.matcher.triage import NOT_SURE, Triage  # noqa: E402


def test_fixed_sequence_stops_at_first_failure():
    # 1000 one-to-one pairs. Scores 0.9+ are all right; below 0.9 every pair is wrong.
    n = 1000
    cand = pd.DataFrame({"ours_id": [f"o{i}" for i in range(n)], "theirs_id": [f"t{i}" for i in range(n)]})
    p = np.r_[np.full(800, 0.95), np.full(200, 0.60)]
    y = np.r_[np.ones(800, int), np.zeros(200, int)]
    lam, table = select_threshold_fixed_sequence(cand, p, y, alpha=0.01, grid=np.array([0.5, 0.7, 0.9, 1.0]))
    assert lam == 0.7                       # 0.7 still holds only the 800 right pairs; 0.5 fails
    assert table["lambda"].iloc[0] == 1.0   # strictest first
    assert table["m"].iloc[0] == 0          # no matches at 1.0: skipped, not a failure


def test_fixed_sequence_none_when_strictest_fails():
    cand = pd.DataFrame({"ours_id": ["o1", "o2"], "theirs_id": ["t1", "t2"]})
    lam, _ = select_threshold_fixed_sequence(cand, np.array([0.99, 0.99]), np.array([0, 0]), alpha=0.01,
                                             grid=np.array([0.5, 0.9]))
    assert lam is None


def test_triage_labels_refused_outside_training_splits():
    from src.scorecard.labels import label_records
    with pytest.raises(PermissionError):
        label_records(pd.Series(["x"]), "valid", purpose="train")
    with pytest.raises(PermissionError):
        label_records(pd.Series(["x"]), "test", purpose="train")


def test_triage_sends_unseen_pattern_to_a_person():
    rng = np.random.default_rng(0)
    X = pd.DataFrame(rng.random((200, len(FEATURES))), columns=FEATURES)
    X["signature"] = "0:10000000"
    X["case_id"] = [f"c{i}" for i in range(len(X))]
    y = pd.Series(np.where(X["qty_rel"] > 0.5, "Quantity", "false_alarm"))
    T = Triage(FEATURES).fit(X, y)
    T.tau = 0.0
    new = X.head(3).copy()
    new["signature"] = "0:00000010"          # a pattern of differing fields never seen in training
    assert (T.predict(new)["answer"] == NOT_SURE).all()
    assert (T.predict(X.head(3))["answer"] != NOT_SURE).all()
    assert len(T.reasons(X.head(3))) == 3     # SHAP gives fields for each case


# ---------------- A1: field comparison after pairing, and the limit on every automatic match ----------------

def _records(prefix, prices, broker="BRK1", **over):
    from datetime import date
    base = dict(quantity=100.0, gross_amount=431.20, commission=5.0, trade_date=date(2026, 10, 20),
                settle_date=date(2026, 10, 22), acct_n="42", broker_code=broker)
    return pd.DataFrame([dict(record_id=f"{prefix}{i}", price=p, **{**base, **over}) for i, p in enumerate(prices)])


def _differences(m, o, t):
    from src.domains.trades import SPEC
    from src.matcher.compare import differences
    return differences(m, o, t, SPEC.comparison, SPEC.segment_field)


def test_field_comparison_flags_what_disagrees():
    o = _records("T", [4.312, 4.312])
    t = _records("B", [4.31, 4.31])                                   # broker prints two decimals
    t.loc[1, ["quantity", "gross_amount"]] = [10.0, 43.12]
    m = pd.DataFrame({"ours_id": ["T0", "T1"], "theirs_id": ["B0", "B1"]})
    assert list(_differences(m, o, t)) == ["", "quantity;gross"]       # rounding to 2 decimals is clean


def test_price_check_uses_the_decimals_the_broker_printed():
    # The broker prints four decimals (one price ends in zeros and shows fewer). A 0.003 gap is
    # far more than its rounding, so it is a break; the old fixed half-penny allowance passed it.
    o = _records("T", [4.3123, 4.3150, 2.5000])
    t = _records("B", [4.3123, 4.3120, 2.5])
    m = pd.DataFrame({"ours_id": ["T0", "T1", "T2"], "theirs_id": ["B0", "B1", "B2"]})
    assert list(_differences(m, o, t)) == ["", "price", ""]
    # A second broker printing two decimals keeps its own, wider allowance in the same split.
    t2 = pd.concat([t, _records("C", [4.31], broker="BRK2")], ignore_index=True)
    o2 = pd.concat([o, _records("U", [4.3123])], ignore_index=True)
    m2 = pd.DataFrame({"ours_id": ["T1", "U0"], "theirs_id": ["B1", "C0"]})
    assert list(_differences(m2, o2, t2)) == ["price", ""]


def test_one_broker_printing_two_currencies_keeps_two_allowances():
    # B1 prints GBP to four decimals and EUR to two. A EUR price rounded to two decimals is clean,
    # even though the same broker's GBP prices carry four.
    o = pd.concat([_records("T", [4.3123]), _records("U", [7.1234], currency="EUR")], ignore_index=True)
    t = pd.concat([_records("B", [4.3123], currency="GBP"), _records("C", [7.12], currency="EUR")], ignore_index=True)
    m = pd.DataFrame({"ours_id": ["U0"], "theirs_id": ["C0"]})
    assert list(_differences(m, o, t)) == [""]


def test_stated_limit_counts_exact_rule_matches():
    from src.matcher.pipeline import select_threshold_on_matches
    n = 4000
    cand = pd.DataFrame({"ours_id": [f"T{i}" for i in range(n)], "theirs_id": [f"B{i}" for i in range(n)]})
    p, y = np.full(n, 0.9), np.ones(n, dtype=int)
    lam, table = select_threshold_on_matches(cand, p, y, alpha=0.001, m_exact=6000, k_exact=0)
    assert lam == 0.5 and table.iloc[0]["m"] == 10000
    lam_bad, table_bad = select_threshold_on_matches(cand, p, y, alpha=0.001, m_exact=6000, k_exact=30)
    assert lam_bad is None and table_bad.iloc[0]["k"] == 30           # wrong exact matches count against it


def test_fixed_sequence_counts_exact_rule_matches():
    n = 1000
    cand = pd.DataFrame({"ours_id": [f"o{i}" for i in range(n)], "theirs_id": [f"t{i}" for i in range(n)]})
    p, y = np.full(n, 0.95), np.ones(n, dtype=int)
    grid = np.array([0.5, 0.9, 1.0])
    lam, _ = select_threshold_fixed_sequence(cand, p, y, alpha=0.01, grid=grid)
    assert lam == 0.5                                                 # 1000 right model matches pass
    lam, table = select_threshold_fixed_sequence(cand, p, y, alpha=0.01, grid=grid, m_exact=1000, k_exact=40)
    assert lam is None                                                # 40 wrong exact matches in 2000: over 1%
    assert table["m"].iloc[0] == 1000 and table["m_model"].iloc[0] == 0   # 1.0: no model match, skipped


def test_break_outcomes_say_where_each_planted_break_went():
    from src.scorecard.metrics import break_outcomes
    key = pd.DataFrame({"record_id": ["o1", "t1", "o2", "t2", "o3", "t3", "o4"],
                        "true_trade_id": [1, 1, 2, 2, 3, 3, 4],
                        "break_type": ["", "", "Price", "Price", "Quantity", "Quantity", "Missing"],
                        "held_out_broker": [False] * 7})
    matches = pd.DataFrame({"ours_id": ["o1", "o2", "o3"], "theirs_id": ["t1", "t2", "t3"],
                            "differences": ["", "", "quantity"]})
    status = pd.DataFrame({"record_id": key["record_id"], "status": ["matched"] * 6 + ["unpaired"]})
    out = break_outcomes(matches, status, key)["all"]
    assert out["planted_breaks"] == 3 and out["planted_breaks_passed_as_clean"] == 1   # the Price break
    assert out["by_type"]["Quantity"]["matched_with_differences"] == 1
    assert out["by_type"]["Missing"]["break_queue"] == 1
    assert out["trades_without_break_flagged"] == 0


def test_only_the_trades_spec_compares_fields():
    from src.matcher.spec import load_spec
    assert load_spec("payouts").comparison == []      # payouts: data only for now (decision of 12 Dec)
    assert [c.name for c in load_spec("trades").comparison] == [
        "quantity", "price", "gross", "commission", "trade_date", "settle_date", "account"]
