"""Trade reconciliation adapter: our blotter against broker confirmations (M1 data, data/sim/).

Everything trade-specific the engine used to hard-code lives here or in config/domains/trades.yaml:
reading a split folder, resolving security names to ISINs, normalising accounts and references,
training labels (through the scorecard, the only door to the answer key) and the plain-rules
triage baseline. The engine in src/matcher/ is the same for every domain.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process

from src.common.calendar import REPO
from src.ingest.readers import read_split
from src.matcher.pipeline import Stage
from src.matcher.spec import load_spec
from src.matcher.triage import FALSE_ALARM, KIND
from src.scorecard import labels
from src.scorecard.metrics import score as score_trades
from src.simulator.splits import SIM_ROOT

SPEC = load_spec("trades")
FEATURES = SPEC.feature_names
TRIAGE_FEATURES = list(SPEC.triage.features)
RESOLVE_CUTOFF = 85            # RapidFuzz score needed to resolve a security name to an ISIN

# Standard market abbreviations on contract notes, and words that carry no identity.
_EXPAND = {"GRP": "GROUP", "HLDGS": "HOLDINGS", "INDS": "INDUSTRIES", "TECH": "TECHNOLOGIES",
           "PROPS": "PROPERTIES", "ENG": "ENGINEERING", "RES": "RESOURCES", "INS": "INSURANCE",
           "LOGS": "LOGISTICS", "TEL": "TELECOM", "CHEM": "CHEMICALS", "UTIL": "UTILITIES"}
_NOISE = {"ORD", "SHS", "PLC", "SA", "AG", "SE", "NV", "10P"}


def norm_account(s: pd.Series) -> pd.Series:
    return s.str.replace(r"\D", "", regex=True).str.lstrip("0")


def norm_ref(s: pd.Series) -> pd.Series:
    return s.str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)


def _name_key(s: str) -> str:
    toks = [_EXPAND.get(t, t) for t in re.sub(r"[^A-Z0-9 ]", " ", s.upper()).split()]
    return " ".join(t for t in toks if t not in _NOISE)


def load_instruments() -> pd.DataFrame:
    return pd.read_csv(REPO / "data" / "reference" / "instruments.csv", dtype=str)


def resolve_instruments(theirs: pd.DataFrame, inst: pd.DataFrame) -> pd.DataFrame:
    """Fill a missing ISIN from the security name, with RapidFuzz against the instrument master."""
    t = theirs.copy()
    t["inst_score"] = 100.0
    need = t["isin"] == ""
    if need.any():
        keys = [_name_key(n) for n in inst["name"]]
        cache = {}
        for desc in t.loc[need, "instrument_desc"].unique():
            hit = process.extractOne(_name_key(desc), keys, scorer=fuzz.token_sort_ratio)
            cache[desc] = (inst["isin"].iloc[hit[2]], hit[1]) if hit else ("", 0.0)
        res = t.loc[need, "instrument_desc"].map(cache)
        t.loc[need, "isin"] = [r[0] if r[1] >= RESOLVE_CUTOFF else "" for r in res]
        t.loc[need, "inst_score"] = [float(r[1]) for r in res]
    return t


def prepare(ours: pd.DataFrame, theirs: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    o, t = ours.copy(), resolve_instruments(theirs, load_instruments())
    o["inst_score"] = 100.0
    for d in (o, t):
        d["acct_n"] = norm_account(d["account"])
        d["ref_n"] = norm_ref(d["client_ref"])
    return o, t


class TradeDomain:
    name = "trades"
    spec = SPEC
    seen_group = "seen_brokers"           # the scorecard's block for senders seen in training

    def __init__(self):
        self._stages: dict[str, Stage] = {}

    def stage(self, split: str) -> Stage:
        if split not in self._stages:
            ours, theirs, report = read_split(SIM_ROOT / split)
            self._stages[split] = Stage(SPEC, ours, theirs, report, prepare)
        return self._stages[split]

    def label_pairs(self, cand: pd.DataFrame, split: str, purpose: str = "train") -> pd.Series:
        return labels.label_pairs(cand, split, purpose=purpose)

    def label_records(self, record_ids: pd.Series, split: str, purpose: str = "train") -> pd.DataFrame:
        return labels.label_records(record_ids, split, purpose)

    def score(self, matches: pd.DataFrame, status: pd.DataFrame, split: str, alpha: float = 0.001) -> dict:
        return score_trades(matches, status, split, alpha=alpha)

    def rules_baseline(self, cases: pd.DataFrame) -> np.ndarray:
        """The plain-rules triage a clerk's spreadsheet would do: first differing field wins."""
        out = []
        for c in cases.itertuples():
            if c.kind != KIND["pair"]:
                out.append("Duplicate" if c.same_side_twins > 0 else "Missing")
            elif c.px_rel_unit > 0.0005:
                out.append("Price")
            elif c.qty_rel > 0:
                out.append("Quantity")
            elif c.td_diff > 0 or c.sd_diff > 0:
                out.append("Date")
            elif c.acct_equal == 0:
                out.append("Account")
            elif c.comm_rel > 0.01:
                out.append("Fee")
            else:
                out.append(FALSE_ALARM)
        return np.array(out, dtype=object)


TRADES = TradeDomain()
