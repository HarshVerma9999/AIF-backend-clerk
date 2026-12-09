"""The only door to the answer key. Owner: Yash Petkar (evaluation design).

  purpose="train"     -> labels for the training and calibration splits only
  purpose="evaluate"  -> the scorecard marks the validation splits
  the locked test     -> refused unless final=True and its checksums still match the lock

The matcher gets training labels through label_pairs(..., purpose="train"). It cannot
get validation or test labels: this module raises before it reads the file.
"""
from __future__ import annotations

import pandas as pd

from src.simulator.splits import SIM_ROOT, check_lock

TRAINING_SPLITS = {"train", "cal_fit", "cal_select"}
LOCKED_SPLITS = {"test"}


def load_key(split: str, purpose: str, final: bool = False) -> pd.DataFrame:
    if purpose == "train" and split not in TRAINING_SPLITS:
        raise PermissionError(f"training labels are not available for split {split!r}")
    if split in LOCKED_SPLITS:
        if not final:
            raise PermissionError("the test set is locked; it is scored once, for the final report")
        if not check_lock():
            raise RuntimeError("the locked test files changed since they were locked")
    key = pd.read_csv(SIM_ROOT / split / "answer_key.csv", dtype=str, keep_default_na=False)
    key["true_trade_id"] = key["true_trade_id"].astype(int)
    key["held_out_broker"] = key["held_out_broker"] == "True"
    return key


def label_records(record_ids: pd.Series, split: str, purpose: str = "train") -> pd.DataFrame:
    """Per record: its trade id and the trade's break type ('' if none).
    For the triage classifier (M2); same guard as label_pairs."""
    key = load_key(split, purpose).set_index("record_id")
    k = key.reindex(record_ids.values)
    return pd.DataFrame({"record_id": record_ids.values, "true_trade_id": k["true_trade_id"].values,
                         "break_type": k["break_type"].fillna("").values})


def label_pairs(pairs: pd.DataFrame, split: str, purpose: str = "train") -> pd.Series:
    """1 if the two records are the same trade, else 0. pairs needs ours_id and theirs_id."""
    key = load_key(split, purpose)
    tt = dict(zip(key["record_id"], key["true_trade_id"]))
    return (pairs["ours_id"].map(tt) == pairs["theirs_id"].map(tt)).astype(int)
