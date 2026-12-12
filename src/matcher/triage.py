"""Triage (M2, RQ3): for every case the matcher leaves, say whether it is a real break or a false
alarm, name the break type, or answer Not sure.

Owner: Atharva Soundankar. Written in M2 with Claude Code; made domain-generic in the engine and
adapter split (features, flags and the duplicate key come from the domain spec).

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

from src.common.stats import cp_upper

from .candidates import key_text, pair_differences
from .features import apply_abs
from .spec import DomainSpec, all_of

FALSE_ALARM = "false_alarm"
NOT_SURE = "not_sure"
KIND = {"pair": 0, "unpaired_theirs": 1, "unpaired_ours": 2}


def comparison_flags(spec: DomainSpec) -> list[str]:
    """One flag per comparison check (A1), when the spec asks triage to use them: cmp_<check name>."""
    return [f"cmp_{c.name}" for c in spec.comparison] if spec.triage.use_comparison else []


def features_of(spec: DomainSpec) -> list[str]:
    return list(spec.triage.features) + comparison_flags(spec)


def flags_of(spec: DomainSpec) -> list[str]:
    return list(spec.triage.flags) + comparison_flags(spec)


def _twins(d: pd.DataFrame, spec: DomainSpec) -> pd.Series:
    """How many other records on the same side look identical (a duplicate's tell)."""
    k = key_text(d, spec.triage.twins)
    return k.map(k.value_counts()) - 1


def build_cases(stage, matches: pd.DataFrame, status: pd.DataFrame, spec: DomainSpec) -> pd.DataFrame:
    o, t = stage.o, stage.t
    FEATURES, FLAGS = features_of(spec), flags_of(spec)
    cols = list(dict.fromkeys(["record_id", spec.segment_field] + spec.source_fields()
                              + spec.triage.twins.fields + [f for f, _ in spec.triage.twins.rounded]))
    keep = ["ours_id", "theirs_id"] + (["differences"] if comparison_flags(spec) else [])
    p = matches[keep].merge(o[cols].add_suffix("_o"), left_on="ours_id", right_on="record_id_o") \
        .merge(t[cols].add_suffix("_t"), left_on="theirs_id", right_on="record_id_t")
    p = apply_abs(pair_differences(p, spec), spec)
    flags = pd.DataFrame({name: all_of(p, conds) for name, conds in spec.triage.flags.items()})
    failed = p["differences"].str.split(";") if comparison_flags(spec) else None
    for c in spec.comparison if comparison_flags(spec) else []:
        flags[f"cmp_{c.name}"] = failed.map(lambda names, n=c.name: n in names).to_numpy()
    p = pd.concat([p, flags], axis=1)
    p = p[flags.any(axis=1)]
    pairs = p.assign(kind=KIND["pair"], same_side_twins=0, n_cand=np.nan, case_id="P:" + p.ours_id + "|" + p.theirs_id,
                     record_id=p.theirs_id)

    n_cand_t = stage.cand.groupby("theirs_id").size()
    n_cand_o = stage.cand.groupby("ours_id").size()
    twins_t = pd.Series(_twins(t, spec).values, index=t.record_id)
    twins_o = pd.Series(_twins(o, spec).values, index=o.record_id)
    un = status[status.status == "unpaired"]
    rows = []
    for src, kind, tw, nc in (("theirs", "unpaired_theirs", twins_t, n_cand_t), ("ours", "unpaired_ours", twins_o, n_cand_o)):
        ids = un.loc[un.source == src, "record_id"]
        rows.append(pd.DataFrame({"record_id": ids.values, "kind": KIND[kind], "same_side_twins": ids.map(tw).values,
                                  "n_cand": ids.map(nc).fillna(0).values, "case_id": ("U:" + ids).values}))
    unp = pd.concat(rows, ignore_index=True)
    for f in FLAGS:
        unp[f] = False
    cols = list(dict.fromkeys(["case_id", "record_id", "ours_id", "theirs_id"] + FEATURES + FLAGS))
    cases = pd.concat([pairs[cols], unp], ignore_index=True)
    # A side with no unpaired record gives empty object columns; pandas 3 keeps that dtype in the concat,
    # and LightGBM refuses object columns. Every triage feature is a number.
    cases[FEATURES] = cases[FEATURES].apply(pd.to_numeric)
    # agg over no rows gives a frame, not a column (a part with no case, as on the hard profile)
    cases["signature"] = cases["kind"].astype(str) + ":" + (
        cases[FLAGS].astype(int).astype(str).agg("".join, axis=1) if len(cases) else "")
    return cases


def case_labels(cases: pd.DataFrame, rec: pd.DataFrame) -> pd.Series:
    """Class of each case from per-record labels (record_id, true_id, break_type; the trade
    domain's true_trade_id is accepted as true_id). A pair of two different underlying items
    (trades, transfers) is a wrong match and gets no class (None)."""
    r = rec.set_index("record_id")
    tid_col = "true_id" if "true_id" in r else "true_trade_id"
    out = []
    for kind, rid, oid, tid in zip(cases.kind, cases.record_id, cases.ours_id, cases.theirs_id):
        if kind == KIND["pair"]:
            if r.at[oid, tid_col] != r.at[tid, tid_col]:
                out.append(None)
                continue
            bt = r.at[tid, "break_type"]
            out.append(FALSE_ALARM if bt in ("", "Missing", "Duplicate") else bt)
        else:
            bt = r.at[rid, "break_type"]
            out.append(bt if bt else FALSE_ALARM)
    return pd.Series(out, index=cases.index)


def rules_baseline(cases: pd.DataFrame, domain) -> np.ndarray:
    """The plain-rules triage a clerk's spreadsheet would do; each domain writes its own rules."""
    return domain.rules_baseline(cases)


class Triage:
    def __init__(self, features: list[str], error_target: float = 0.05, delta: float = 0.05, seed: int = 7,
                 always_to_person: list[str] = ()):
        """always_to_person: flags (e.g. a changed beneficiary name or account) whose cases go to a person
        whatever the model says, as a guardrail in plain code."""
        self.features = list(features)
        self.always_to_person = list(always_to_person)
        self.error_target, self.delta = error_target, delta
        self.model = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.05, num_leaves=31, min_child_samples=20,
                                        random_state=seed, verbose=-1)
        self.tau = 1.0

    def fit(self, cases: pd.DataFrame, y: pd.Series) -> "Triage":
        keep = y.notna()
        self.model.fit(cases.loc[keep, self.features], y[keep])
        self.classes_ = list(self.model.classes_)
        self.seen_signatures = set(cases.loc[keep, "signature"])
        return self

    def choose_tau(self, cases: pd.DataFrame, y: pd.Series, grid=np.round(np.arange(0.30, 1.0001, 0.01), 2)):
        """Fixed-sequence over tau, strictest first: keep loosening while the 95% upper bound on the
        error among accepted cases stays within the target."""
        keep = y.notna().values
        proba = self.model.predict_proba(cases.loc[keep, self.features])
        pred = np.array(self.classes_, dtype=object)[proba.argmax(1)]
        conf = proba.max(1)
        known = cases.loc[keep, "signature"].isin(self.seen_signatures).values & ~self._forced(cases.loc[keep])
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
        proba = self.model.predict_proba(cases[self.features])
        pred = np.array(self.classes_, dtype=object)[proba.argmax(1)]
        conf = proba.max(1)
        known = cases["signature"].isin(self.seen_signatures).values
        forced = self._forced(cases)
        answer = np.where((conf >= self.tau) & known & ~forced, pred, NOT_SURE)
        return pd.DataFrame({"case_id": cases.case_id.values, "predicted": pred, "confidence": conf,
                             "unseen_pattern": ~known, "guardrail": forced, "answer": answer})

    def _forced(self, cases: pd.DataFrame) -> np.ndarray:
        if not self.always_to_person:
            return np.zeros(len(cases), dtype=bool)
        return cases[self.always_to_person].fillna(False).astype(bool).any(axis=1).values

    def shap_values(self, cases: pd.DataFrame) -> np.ndarray:
        """SHAP values for each case's predicted class: shape (cases, features)."""
        sv = shap.TreeExplainer(self.model).shap_values(cases[self.features])
        cls = self.model.predict_proba(cases[self.features]).argmax(1)
        sv = np.stack(sv, axis=-1) if isinstance(sv, list) else np.asarray(sv)
        if sv.ndim == 2:          # two classes: SHAP gives the second class only; the first is its negative
            return sv * np.where(cls == 1, 1, -1)[:, None]
        return sv[np.arange(len(cases)), :, cls]   # (cases, features, classes)

    def reasons(self, cases: pd.DataFrame, k: int = 3) -> list[str]:
        """The k features that pushed hardest toward each case's answer, for the review screen."""
        sv = self.shap_values(cases)
        top = np.argsort(-sv, axis=1)[:, :k]
        return [", ".join(self.features[j] for j in row) for row in top]
