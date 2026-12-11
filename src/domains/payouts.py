"""UAE exchange-house payouts adapter: our transfer ledger against each partner's payout reports, and
each bank batch debit against the payout lines it settles (data/payoutsim/<run>/).

What is payout-specific lives here or in config/domains/payouts.yaml: reading a run through the
readers (src/ingest/payouts.py, which never open key/), which split each record is in and the
training labels (both through the scorecard, the only door to the answer key), normalising
references, accounts and names, and the plain-rules triage baseline. The engine is src/matcher/.

The matcher side never imports the payout generator (src/payoutsim), so it cannot see the
hold-outs; tests/test_engine.py checks this.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.ingest.payouts import read_run
from src.matcher.many_to_one import match_groups
from src.matcher.pipeline import Stage
from src.matcher.spec import load_spec
from src.matcher.triage import FALSE_ALARM, KIND
from src.scorecard import labels
from src.scorecard.payouts import score_batches, score_payouts

SPEC = load_spec("payouts")
FEATURES = SPEC.feature_names
TRIAGE_FEATURES = list(SPEC.triage.features)


def _upper_alnum(s: pd.Series) -> pd.Series:
    return s.fillna("").astype(str).str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)


def prepare(ours: pd.DataFrame, theirs: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    o, t = ours.copy(), theirs.copy()
    o["ref_n"] = _upper_alnum(o["record_id"])          # our own reference
    t["ref_n"] = _upper_alnum(t["our_ref"])            # the reference the partner printed
    for d in (o, t):
        d["acct_n"] = _upper_alnum(d["beneficiary_account"])
        d["name_n"] = d["beneficiary_name"].fillna("").map(lambda x: " ".join(str(x).lower().split()))
    return o, t


class PayoutDomain:
    name = "payouts"
    spec = SPEC
    seen_group = "seen_partners"

    def __init__(self, run: str = "eval", root=None):
        self.run = run
        self.root = root or labels.PAYOUT_ROOT
        self._data = None
        self._stages: dict[str, Stage] = {}

    def data(self):
        """Every record of the run, read once: (ours, partner lines, bank entries, statements, report)."""
        if self._data is None:
            self._data = read_run(self.root / self.run)
            self.split_of = labels.payout_splits(self.run)
        return self._data

    def records(self, split: str):
        ours, pay, bank, _, report = self.data()
        pick = lambda d: d[d["record_id"].map(self.split_of) == split].reset_index(drop=True)  # noqa: E731
        return pick(ours), pick(pay), pick(bank), report

    def stage(self, split: str) -> Stage:
        if split not in self._stages:
            ours, pay, _, report = self.records(split)
            self._stages[split] = Stage(SPEC, ours, pay, report, prepare)
        return self._stages[split]

    def settle(self, split: str) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Many-to-one: every bank batch debit of the split against the partner lines it should pay.
        Partner lines are taken from every split, because a batch pays a day, not a split."""
        _, pay_all, bank_all, _, _ = self.data()
        batches = bank_all[bank_all["kind"] == "batch"]
        decisions, orphans = match_groups(batches, pay_all, SPEC.many_to_one)
        in_split = set(batches.loc[batches["record_id"].map(self.split_of) == split, "record_id"])
        orphans = orphans[orphans["record_id"].map(self.split_of) == split]
        return decisions[decisions["one_id"].isin(in_split)].reset_index(drop=True), orphans

    def label_pairs(self, cand: pd.DataFrame, split: str, purpose: str = "train") -> pd.Series:
        return labels.label_pairs_payout(cand, self.run, split, purpose)

    def label_records(self, record_ids: pd.Series, split: str, purpose: str = "train") -> pd.DataFrame:
        return labels.label_records_payout(record_ids, self.run, split, purpose)

    def score(self, matches: pd.DataFrame, status: pd.DataFrame, split: str, alpha: float = 0.001) -> dict:
        return score_payouts(matches, status, self.run, split, alpha=alpha)

    def score_batches(self, split: str, alpha: float = 0.001) -> dict:
        decisions, orphans = self.settle(split)
        return dict(score_batches(decisions, self.run, split, alpha=alpha), partner_lines_with_no_batch=int(len(orphans)))

    def rules_baseline(self, cases: pd.DataFrame) -> np.ndarray:
        """A clerk's spreadsheet rules: the first field that differs names the break."""
        out = []
        for c in cases.itertuples():
            if c.kind != KIND["pair"]:
                out.append("Duplicate" if c.same_side_twins > 0 else "Missing")
            elif c.rate_rel > 0.001:
                out.append("FxRate")
            elif c.pay_rel > 0.001 or (c.fee_missing == 0 and c.fee_rel > 0):
                out.append("Amount")
            elif c.late_days > 0:
                out.append("Late")
            elif c.name_equal == 0 or c.acct_equal == 0:
                out.append("Beneficiary")
            else:
                out.append(FALSE_ALARM)
        return np.array(out, dtype=object)
