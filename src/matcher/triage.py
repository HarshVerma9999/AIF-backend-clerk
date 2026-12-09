"""Triage (M2, RQ3): for every case the matcher leaves, say whether it is a real break or a false
alarm, name the break type, or answer Not sure.

Owner: Atharva Soundankar. Written in M2 with Claude Code.

A case is
  * a matched pair whose money, date, account or reference fields differ (time alone is not a case), or
  * a record left unpaired (no partner on the other side).

Plain code around a small model, as the rules require:
  * Features are field differences computed in code (candidates.pair_differences), plus two counts.
  * LightGBM names the class. Its top class probability must reach tau, chosen on cal_select so the
    error among accepted answers has a 95% Clopper-Pearson upper bound within the target.
  * SHAP (TreeExplainer) gives the fields behind each answer, for the person who reviews the case.
  * Not sure when the probability is below tau, or when the case's pattern of differing fields was
    never seen in training (so a break type the model never saw is sent to a person, not guessed).
Labels come only through scorecard.labels.label_records(..., purpose="train").
"""
from __future__ import annotations

import lightgbm as lgb
import numpy as np
import pandas as pd
import shap

from src.common.calendar import bday_diff
from src.common.stats import cp_upper
from src.matcher.candidates import pair_differences

FALSE_ALARM = "false_alarm"
NOT_SURE = "not_sure"
FEATURES = ["kind", "qty_rel", "qty_log_ratio", "px_rel", "px_rel_unit", "gross_rel", "comm_rel",
            "comm_theirs_zero", "td_diff", "sd_diff", "acct_equal", "ref_both", "ref_equal", "inst_score",
            "same_side_twins", "n_cand"]
FLAGS = ["d_qty", "d_px", "d_gross", "d_comm", "d_td", "d_sd", "d_acct", "d_ref"]
KIND = {"pair": 0, "unpaired_theirs": 1, "unpaired_ours": 2}
_COLS = ["record_id", "broker_code", "isin", "side", "quantity", "price", "gross_amount", "commission",
         "trade_date", "settle_date", "exec_time", "acct_n", "ref_n", "inst_score"]


def _twins(d: pd.DataFrame) -> pd.Series:
    """How many other records on the same side look identical (a duplicate's tell)."""
    k = d[["broker_code", "isin", "side", "quantity", "trade_date"]].astype(str).agg("|".join, axis=1) \
        + "|" + d["price"].round(4).astype(str)
    return k.map(k.value_counts()) - 1


def build_cases(stage, matches: pd.DataFrame, status: pd.DataFrame) -> pd.DataFrame:
    o, t = stage.o, stage.t
    p = matches[["ours_id", "theirs_id"]].merge(o[_COLS].add_suffix("_o"), left_on="ours_id", right_on="record_id_o") \
        .merge(t[_COLS].add_suffix("_t"), left_on="theirs_id", right_on="record_id_t")
    p["td_diff"] = bday_diff(p["trade_date_o"].values, p["trade_date_t"].values)
    p = pair_differences(p)
    p["td_diff"], p["sd_diff"] = p["td_diff"].abs(), p["sd_diff"].abs()
    flags = pd.DataFrame({"d_qty": p.qty_rel > 0, "d_px": p.px_rel > 1e-9, "d_gross": p.gross_rel > 1e-6,
                          "d_comm": p.comm_rel > 1e-6, "d_td": p.td_diff > 0, "d_sd": p.sd_diff > 0,
                          "d_acct": p.acct_equal == 0, "d_ref": (p.ref_both == 1) & (p.ref_equal == 0)})
    p = pd.concat([p, flags], axis=1)
    p = p[flags.any(axis=1)]
    pairs = p.assign(kind=KIND["pair"], same_side_twins=0, n_cand=np.nan, case_id="P:" + p.ours_id + "|" + p.theirs_id,
                     record_id=p.theirs_id)

    n_cand_t = stage.cand.groupby("theirs_id").size()
    n_cand_o = stage.cand.groupby("ours_id").size()
    twins_t = pd.Series(_twins(t).values, index=t.record_id)
    twins_o = pd.Series(_twins(o).values, index=o.record_id)
    un = status[status.status == "unpaired"]
    rows = []
    for src, kind, tw, nc in (("theirs", "unpaired_theirs", twins_t, n_cand_t), ("ours", "unpaired_ours", twins_o, n_cand_o)):
        ids = un.loc[un.source == src, "record_id"]
        rows.append(pd.DataFrame({"record_id": ids.values, "kind": KIND[kind], "same_side_twins": ids.map(tw).values,
                                  "n_cand": ids.map(nc).fillna(0).values, "case_id": ("U:" + ids).values}))
    unp = pd.concat(rows, ignore_index=True)
    for f in FLAGS:
        unp[f] = False
    cases = pd.concat([pairs[["case_id", "record_id", "ours_id", "theirs_id"] + FEATURES + FLAGS], unp],
                      ignore_index=True)
    cases["signature"] = cases["kind"].astype(str) + ":" + cases[FLAGS].astype(int).astype(str).agg("".join, axis=1)
    return cases


def case_labels(cases: pd.DataFrame, rec: pd.DataFrame) -> pd.Series:
    """Class of each case from per-record labels (record_id, true_trade_id, break_type, is_copy).
    A pair of two different trades is a wrong match and gets no class (None)."""
    r = rec.set_index("record_id")
    out = []
    for kind, rid, oid, tid in zip(cases.kind, cases.record_id, cases.ours_id, cases.theirs_id):
        if kind == KIND["pair"]:
            if r.at[oid, "true_trade_id"] != r.at[tid, "true_trade_id"]:
                out.append(None)
                continue
            bt = r.at[tid, "break_type"]
            out.append(FALSE_ALARM if bt in ("", "Missing", "Duplicate") else bt)
        else:
            bt = r.at[rid, "break_type"]
            out.append(bt if bt else FALSE_ALARM)
    return pd.Series(out, index=cases.index)


def rules_baseline(cases: pd.DataFrame) -> np.ndarray:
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


class Triage:
    def __init__(self, error_target: float = 0.05, delta: float = 0.05, seed: int = 7):
        self.error_target, self.delta = error_target, delta
        self.model = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.05, num_leaves=31, min_child_samples=20,
                                        random_state=seed, verbose=-1)
        self.tau = 1.0

    def fit(self, cases: pd.DataFrame, y: pd.Series) -> "Triage":
        keep = y.notna()
        self.model.fit(cases.loc[keep, FEATURES], y[keep])
        self.classes_ = list(self.model.classes_)
        self.seen_signatures = set(cases.loc[keep, "signature"])
        return self

    def choose_tau(self, cases: pd.DataFrame, y: pd.Series, grid=np.round(np.arange(0.30, 1.0001, 0.01), 2)):
        """Fixed-sequence over tau, strictest first: keep loosening while the 95% upper bound on the
        error among accepted cases stays within the target."""
        keep = y.notna().values
        proba = self.model.predict_proba(cases.loc[keep, FEATURES])
        pred = np.array(self.classes_, dtype=object)[proba.argmax(1)]
        conf = proba.max(1)
        known = cases.loc[keep, "signature"].isin(self.seen_signatures).values
        truth = y[keep].values
        rows, chosen = [], None
        for tau in sorted(grid, reverse=True):
            acc = (conf >= tau) & known
            m, k = int(acc.sum()), int((pred[acc] != truth[acc]).sum())
            u = cp_upper(k, m, 1 - self.delta)
            rows.append({"tau": float(tau), "m": m, "k": k, "upper": u})
            if m == 0:
                continue
            if u > self.error_target:
                break
            chosen = float(tau)
        self.tau = chosen if chosen is not None else 1.01
        self.tau_table = pd.DataFrame(rows)
        return self

    def predict(self, cases: pd.DataFrame) -> pd.DataFrame:
        if not len(cases):
            return pd.DataFrame(columns=["case_id", "predicted", "confidence", "answer"])
        proba = self.model.predict_proba(cases[FEATURES])
        pred = np.array(self.classes_, dtype=object)[proba.argmax(1)]
        conf = proba.max(1)
        known = cases["signature"].isin(self.seen_signatures).values
        answer = np.where((conf >= self.tau) & known, pred, NOT_SURE)
        return pd.DataFrame({"case_id": cases.case_id.values, "predicted": pred, "confidence": conf,
                             "unseen_pattern": ~known, "answer": answer})

    def shap_values(self, cases: pd.DataFrame) -> np.ndarray:
        """SHAP values for each case's predicted class: shape (cases, features)."""
        sv = shap.TreeExplainer(self.model).shap_values(cases[FEATURES])
        cls = self.model.predict_proba(cases[FEATURES]).argmax(1)
        sv = np.stack(sv, axis=-1) if isinstance(sv, list) else np.asarray(sv)
        if sv.ndim == 2:          # two classes: SHAP gives the second class only; the first is its negative
            return sv * np.where(cls == 1, 1, -1)[:, None]
        return sv[np.arange(len(cases)), :, cls]   # (cases, features, classes)

    def reasons(self, cases: pd.DataFrame, k: int = 3) -> list[str]:
        """The k features that pushed hardest toward each case's answer, for the review screen."""
        sv = self.shap_values(cases)
        top = np.argsort(-sv, axis=1)[:, :k]
        return [", ".join(FEATURES[j] for j in row) for row in top]
