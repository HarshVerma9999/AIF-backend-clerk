"""Stage 3 domain adapter (A2): our fills against each counterparty's fills, data/notegen/<run>/.

Owner: Atharva Soundankar (Formulation).

The engine (src/matcher/) does the matching and names no field; this module says what is Stage 3
specific, the same way src/domains/trades.py and src/domains/payouts.py do for their domains:

  * reading: only through src.ingest.readers.read_stage3, which never opens key/;
  * labels: only through src.scorecard.labels, and only for the train and cal splits;
  * the field roles: config/domains/stage3.yaml.

It never imports the generator or break planter, so it cannot see the hold-outs
(tests/test_stage3_matcher.py checks its imports). src/matcher/stage3.py will be the field-free entry
point for the final test, predict(run, split) (A2 Phase 2).

Four parts by date, all inside train and cal (the test split is not ours to score). The engine's
split names map onto them:

  engine "train"      -> fit        the first 70% of the train split's trade days
  engine "cal_fit"    -> calibrate  the rest of train: the probability calibration is fitted here
  engine "cal_select" -> select     the first half of the cal split's days: the threshold is chosen here
  engine "valid"      -> validate   the rest of cal: results are reported here
  engine "test"       -> the locked test split, staged for the one final run; its labels are refused

Never a feature, key or block (FORBIDDEN): the record ids, the venue trade id and the other
identifiers that line up across the two sides by construction. tests/test_stage3_matcher.py checks it.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.domains.trades import TRADES, norm_account, norm_ref, resolve_instruments
from src.ingest.readers import read_stage3
from src.matcher.pipeline import Stage
from src.matcher.spec import load_spec
from src.matcher.triage import FALSE_ALARM
from src.scorecard import labels

SPEC = load_spec("stage3")
FEATURES = SPEC.feature_names

SETTLEMENT_CHECKS = ["place_of_settlement", "deliverer", "receiver", "settlement_currency"]   # in stage3.yaml
FORBIDDEN = {"record_id", "venue_trade_id", "trade_id", "cpty_trade_ref", "note_id", "settlement_instruction_ref"}

# engine split name -> (Stage 3 split it lies in, part name)
PARTS = {"train": ("train", "fit"), "cal_fit": ("train", "calibrate"),
         "cal_select": ("cal", "select"), "valid": ("cal", "validate")}
CUTS = {"train": (0.7, "fit", "calibrate"), "cal": (0.5, "select", "validate")}


def prepare(ours: pd.DataFrame, theirs: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Normalise accounts and order references; fill a missing ISIN from the security name.

    The instrument list is our own blotter (every ISIN we traded and its name), not the answer key."""
    inst = (ours[["isin", "instrument_desc"]].drop_duplicates("isin")
            .rename(columns={"instrument_desc": "name"}).reset_index(drop=True))
    o, t = ours.copy(), resolve_instruments(theirs, inst)
    o["inst_score"] = 100.0
    for d in (o, t):
        d["acct_n"] = norm_account(d["account"])
        d["ref_n"] = norm_ref(d["client_ref"])
    return o, t


def assign_parts(records: pd.DataFrame, split_of: pd.Series) -> pd.Series:
    """record_id -> part, by trade date. Days are counted over both sides of a split together, so a
    record and its partner fall in the same part unless a break moved one of their dates."""
    split = records["record_id"].map(split_of)
    part = pd.Series("test", index=records.index, dtype=object)
    for sp, (cut, first, second) in CUTS.items():
        m = split == sp
        days = np.sort(records.loc[m, "trade_date"].unique())
        if not len(days):
            continue
        edge = days[min(int(len(days) * cut), len(days) - 1)]
        part[m] = np.where(records.loc[m, "trade_date"] < edge, first, second)
    return pd.Series(part.values, index=records["record_id"].values)


class Stage3Domain:
    name = "stage3"
    spec = SPEC
    seen_group = "seen_counterparties"

    def __init__(self, run: str = "trial", root: Path | None = None):
        self.run = run
        self.root = Path(root) if root else labels.STAGE3_ROOT
        self._data = None
        self._stages: dict[str, Stage] = {}

    def data(self):
        """Every record of the run, read once, with its part: (ours, theirs, notes, report)."""
        if self._data is None:
            ours, theirs, notes, report = read_stage3(self.root / self.run)
            split_of = labels.stage3_splits(self.run)          # only the split leaves the key
            part = assign_parts(pd.concat([ours[["record_id", "trade_date"]], theirs[["record_id", "trade_date"]]]),
                                split_of)
            ours["part"], theirs["part"] = ours["record_id"].map(part), theirs["record_id"].map(part)
            self._data = (ours, theirs, notes, report)
        return self._data

    def stage(self, split: str) -> Stage:
        if split not in self._stages:
            ours, theirs, _, report = self.data()
            part = PARTS[split][1] if split in PARTS else split
            pick = lambda d: d[d["part"] == part].drop(columns="part").reset_index(drop=True)  # noqa: E731
            # ponytail: one candidate search per part; on the full pack, chunk it by days if memory runs short
            self._stages[split] = Stage(SPEC, pick(ours), pick(theirs), report, prepare)
        return self._stages[split]

    def label_pairs(self, cand: pd.DataFrame, split: str, purpose: str = "train") -> pd.Series:
        """1 if the two fills are the same trade, else 0. Refused for the test split (the scorecard raises)."""
        underlying = PARTS[split][0] if split in PARTS else split
        return labels.label_pairs_stage3(cand, self.run, underlying, purpose=purpose)

    def label_records(self, record_ids: pd.Series, split: str, purpose: str = "train") -> pd.DataFrame:
        """record_id, true_trade_id, break_type for triage (A3), through the same door as label_pairs."""
        underlying = PARTS[split][0] if split in PARTS else split
        key = labels.load_stage3_key(self.run, underlying, purpose)
        key = key[key["record_id"].isin(set(record_ids))]
        return pd.DataFrame({"record_id": key["record_id"].values, "true_trade_id": key["trade_id"].values,
                             "break_type": key["break_type"].values})

    def rules_baseline(self, cases: pd.DataFrame) -> np.ndarray:
        """The trade spreadsheet rules (first differing field wins), then the checks only Stage 3 compares:
        a settlement detail that differs is an account break, a venue fee that differs is a fee break."""
        out = TRADES.rules_baseline(cases)
        settle = cases[[f"cmp_{n}" for n in SETTLEMENT_CHECKS]].fillna(False).astype(bool).any(axis=1).to_numpy()
        out = np.where((out == FALSE_ALARM) & settle, "Account", out)
        return np.where((out == FALSE_ALARM) & cases["cmp_venue_fee"].fillna(False).astype(bool).to_numpy(), "Fee", out)
