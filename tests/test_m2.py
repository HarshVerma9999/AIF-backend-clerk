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
