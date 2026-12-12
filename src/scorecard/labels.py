"""The only door to the answer key. Owner: Yash Petkar (evaluation design).

  purpose="train"     -> labels for the training and calibration splits only
  purpose="evaluate"  -> the scorecard marks the validation splits
  the locked test     -> refused unless final=True and its checksums still match the lock

The matcher gets training labels through label_pairs(..., purpose="train"). It cannot
get validation or test labels: this module raises before it reads the file.

Stage 3 data (the confirmation-note generator, data/notegen/<run>/) has its own door with the
same rules: label_pairs_stage3() gives labels for the train and cal splits only, the test split
is scored once with final=True after its files are checked against manifest.json, and
stage3_splits() tells the matcher which split each record is in (nothing else from the key).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

from src.common.calendar import REPO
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


# ---------------- Stage 3 ----------------
STAGE3_ROOT = REPO / "data" / "notegen"
STAGE3_TRAINING = {"train", "cal"}
STAGE3_LOCKED = {"test"}


def _stage3_dir(run: str, split: str) -> Path:
    """The main run holds train, cal and test; the T+1 slice is written to <run>_t1/."""
    return STAGE3_ROOT / (f"{run}_t1" if split == "t1_slice" else run)


def check_stage3_files(run_dir: Path) -> bool:
    """True if every file listed in manifest.json still has the SHA-256 it was written with."""
    run_dir = Path(run_dir)
    files = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))["files"]
    return all(hashlib.sha256((run_dir / name).read_bytes()).hexdigest() == digest
               for name, digest in files.items())


def load_stage3_key(run: str, split: str, purpose: str, final: bool = False) -> pd.DataFrame:
    if purpose not in {"train", "evaluate"}:
        raise ValueError(f"purpose must be 'train' or 'evaluate', not {purpose!r}")
    if purpose == "train" and split not in STAGE3_TRAINING:
        raise PermissionError(f"training labels are not available for split {split!r}")
    run_dir = _stage3_dir(run, split)
    if split in STAGE3_LOCKED:
        if not final:
            raise PermissionError("the Stage 3 test split is scored once, for the final report")
        if not check_stage3_files(run_dir):
            raise RuntimeError("Stage 3 files changed since they were written")
    key = pd.read_csv(run_dir / "key" / "answer_key.csv", dtype=str, keep_default_na=False)
    return key[key["split"] == split].reset_index(drop=True)


def label_pairs_stage3(pairs: pd.DataFrame, run: str, split: str, purpose: str = "train",
                       final: bool = False) -> pd.Series:
    """1 if the two fills are the same trade, else 0. pairs needs ours_id and theirs_id.

    A duplicate copy is the same trade as its original (the key marks both same_trade), so a
    pair with either copy is labelled 1; it is the doubt rule's job not to match both.
    """
    key = load_stage3_key(run, split, purpose, final)
    same = key[(key["same_trade"] == "True") & (key["pair_record_id"] != "")]
    theirs_side = same[same["source"] == "counterparty"]
    ours_side = same[same["source"] == "internal"]
    true_pairs = set(zip(theirs_side["pair_record_id"], theirs_side["record_id"]))
    true_pairs |= set(zip(ours_side["record_id"], ours_side["pair_record_id"]))
    return pd.Series([(o, t) in true_pairs for o, t in zip(pairs["ours_id"], pairs["theirs_id"])],
                     index=pairs.index, dtype=int)


def stage3_splits(run: str, t1: bool = False) -> pd.Series:
    """record_id -> split (train, cal, test or t1_slice). Only the split leaves the key."""
    run_dir = STAGE3_ROOT / (f"{run}_t1" if t1 else run)
    key = pd.read_csv(run_dir / "key" / "answer_key.csv", dtype=str, keep_default_na=False,
                      usecols=["record_id", "split"])
    return key.set_index("record_id")["split"]


# ---------------- payouts (second domain, src/payoutsim) ----------------
# Same rules as Stage 3: training labels only for train, cal_fit and cal_select; the test split is
# scored once with final=True after its files are checked against manifest.json; payout_splits()
# tells the matcher which split each record is in, and nothing else from the key.
PAYOUT_ROOT = REPO / "data" / "payoutsim"
PAYOUT_TRAINING = {"train", "cal_fit", "cal_select"}
PAYOUT_LOCKED = {"test"}


def load_payout_key(run: str, split: str, purpose: str, final: bool = False) -> pd.DataFrame:
    if purpose not in {"train", "evaluate"}:
        raise ValueError(f"purpose must be 'train' or 'evaluate', not {purpose!r}")
    if purpose == "train" and split not in PAYOUT_TRAINING:
        raise PermissionError(f"training labels are not available for split {split!r}")
    run_dir = PAYOUT_ROOT / run
    if split in PAYOUT_LOCKED:
        if not final:
            raise PermissionError("the payout test split is scored once, for the final report")
        if not check_stage3_files(run_dir):
            raise RuntimeError("payout files changed since they were written")
    key = pd.read_csv(run_dir / "key" / "answer_key.csv", dtype=str, keep_default_na=False)
    return key[key["split"] == split].reset_index(drop=True)


def payout_splits(run: str) -> pd.Series:
    """record_id -> split. Only the split leaves the key."""
    key = pd.read_csv(PAYOUT_ROOT / run / "key" / "answer_key.csv", dtype=str, keep_default_na=False,
                      usecols=["record_id", "split"])
    return key.set_index("record_id")["split"]


def label_pairs_payout(pairs: pd.DataFrame, run: str, split: str, purpose: str = "train",
                       final: bool = False) -> pd.Series:
    """1 if the partner's payout line pays the transfer in our ledger, else 0 (ours_id, theirs_id).
    Both copies of a duplicate payment pay the same transfer, so both are labelled 1; it is the
    doubt rule's job not to match both."""
    key = load_payout_key(run, split, purpose, final)
    pays = dict(zip(key["record_id"], key["our_ref"]))
    return (pairs["theirs_id"].map(pays) == pairs["ours_id"]).astype(int)


def label_records_payout(record_ids: pd.Series, run: str, split: str, purpose: str = "train",
                         final: bool = False) -> pd.DataFrame:
    """Per record: the transfer it belongs to (true_id) and that transfer's break type ('' if none)."""
    key = load_payout_key(run, split, purpose, final).set_index("record_id")
    k = key.reindex(record_ids.values)
    return pd.DataFrame({"record_id": record_ids.values, "true_id": k["our_ref"].fillna("").values,
                         "break_type": k["break_type"].fillna("").values})
