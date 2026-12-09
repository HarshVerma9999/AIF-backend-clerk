"""The matcher end to end, and the three answers: Matched, Not matched, Not sure.

Owner: Atharva Soundankar (Formulation). v0 drafted with Claude Code for the interim
report; Atharva reviews and owns it from milestone M2.

Input: a split folder's files (via the readers) and public reference data.
Output, per method: matches (ours_id, theirs_id, stage, score) and a status for every
record: "matched", "not_sure" (a person decides) or "unpaired" (no partner: break queue).

Safety rules in code, not in a prompt:
  * If a record has two pairs above the threshold, neither is matched: both become Not sure.
  * Brokers never seen in training are routed to Not sure (exact rules still apply).
  * The answer key is never read here; training labels come only through
    scorecard.labels.label_pairs(..., purpose="train").
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.ingest.readers import read_split
from src.matcher.candidates import FEATURES, candidate_pairs, exact_rules, prepare
from src.common.stats import cp_upper
from src.matcher.scorer import GRID, PairScorer, select_threshold
from src.scorecard.labels import label_pairs
from src.simulator.splits import SIM_ROOT

MU = 0.05          # at or below this probability a pair is "not matched" (set for workload)


class Stage:
    """One split read, prepared, exact-matched and blocked."""

    def __init__(self, split: str):
        ours, theirs, self.ingest_report = read_split(SIM_ROOT / split)
        self.o, self.t = prepare(ours, theirs)
        self.exact = exact_rules(self.o, self.t)
        lo = self.o[~self.o["record_id"].isin(self.exact["ours_id"])]
        lt = self.t[~self.t["record_id"].isin(self.exact["theirs_id"])]
        self.cand = candidate_pairs(lo, lt)
        self.unresolved = set(lt.loc[lt["isin"] == "", "record_id"])
        self.ours_ids, self.theirs_ids = self.o["record_id"], self.t["record_id"]
        self.broker_of = dict(zip(self.t["record_id"], self.t["broker_code"]))


_STAGES: dict[str, Stage] = {}


def get_stage(split: str) -> Stage:
    """Stages are read-only after construction, so one per split is reused across fits."""
    if split not in _STAGES:
        _STAGES[split] = Stage(split)
    return _STAGES[split]


def _status(stage: Stage, matches: pd.DataFrame, unsure_t: set, unsure_o: set) -> pd.DataFrame:
    mt, mo = set(matches["theirs_id"]), set(matches["ours_id"])
    cand_t, cand_o = set(stage.cand["theirs_id"]), set(stage.cand["ours_id"])

    def label(ids, matched, unsure, has_cand, extra=set()):
        return np.where(ids.isin(matched), "matched",
                        np.where(ids.isin(unsure | extra), "not_sure", "unpaired"))

    st_t = pd.DataFrame({"record_id": stage.theirs_ids, "source": "theirs",
                         "status": label(stage.theirs_ids, mt, unsure_t, cand_t, stage.unresolved)})
    st_o = pd.DataFrame({"record_id": stage.ours_ids, "source": "ours",
                         "status": label(stage.ours_ids, mo, unsure_o, cand_o)})
    return pd.concat([st_t, st_o], ignore_index=True)


def decide_rules(stage: Stage, tolerant: bool) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Baselines. Exact rules only, or exact rules plus classic tolerance rules."""
    matches = stage.exact
    c = stage.cand
    if tolerant:
        ok = c[(c["qty_rel"] == 0) & (c["px_rel"] <= 0.005) & (c["td_diff"] == 0)
               & (c["acct_equal"] == 1)]
        ok = ok[(ok["theirs_id"].map(ok["theirs_id"].value_counts()) == 1)
                & (ok["ours_id"].map(ok["ours_id"].value_counts()) == 1)]
        matches = pd.concat([matches, pd.DataFrame({"ours_id": ok["ours_id"], "theirs_id": ok["theirs_id"],
                                                    "stage": "tolerance rule", "score": 1.0})],
                            ignore_index=True)
    unsure_t = set(c["theirs_id"]) - set(matches["theirs_id"])
    unsure_o = set(c["ours_id"]) - set(matches["ours_id"])
    return matches, _status(stage, matches, unsure_t, unsure_o)


def decide_model(stage: Stage, p: np.ndarray, lam: float | None, blocked_brokers: set = frozenset(),
                 greedy: bool = False, stage_name: str = "model") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Three answers from calibrated probabilities p (one per candidate pair)."""
    c = stage.cand[["ours_id", "theirs_id", "broker_code"]].assign(p=p)
    if lam is None:
        hi = c.iloc[0:0]
    else:
        hi = c[(c["p"] >= lam) & ~c["broker_code"].isin(blocked_brokers)]
    if greedy:   # the usual practice: best partner wins, one-to-one, no doubt allowed
        hi = hi.sort_values("p", ascending=False)
        used_o, used_t, keep = set(), set(), []
        for o, t in zip(hi["ours_id"], hi["theirs_id"]):
            if o not in used_o and t not in used_t:
                used_o.add(o); used_t.add(t); keep.append(True)
            else:
                keep.append(False)
        uniq = hi[np.array(keep, dtype=bool)] if len(hi) else hi
    else:        # any doubt between two partners -> Not sure for both
        uniq = hi[(hi["theirs_id"].map(hi["theirs_id"].value_counts()) == 1)
                  & (hi["ours_id"].map(hi["ours_id"].value_counts()) == 1)]
    model_m = pd.DataFrame({"ours_id": uniq["ours_id"], "theirs_id": uniq["theirs_id"],
                            "stage": stage_name, "score": uniq["p"]})
    matches = pd.concat([stage.exact, model_m], ignore_index=True)
    mid = c[c["p"] > MU]
    unsure_t = (set(mid["theirs_id"]) | set(hi["theirs_id"])) - set(matches["theirs_id"])
    unsure_o = (set(mid["ours_id"]) | set(hi["ours_id"])) - set(matches["ours_id"])
    return matches, _status(stage, matches, unsure_t, unsure_o)


def unique_above(cand: pd.DataFrame, p: np.ndarray, lam: float) -> np.ndarray:
    """Mask of candidate pairs that become automatic matches at threshold lam
    (above lam, and no rival pair above lam for either record)."""
    hi = p >= lam
    o, t = cand["ours_id"].values, cand["theirs_id"].values
    co = pd.Series(o[hi]).value_counts()
    ct = pd.Series(t[hi]).value_counts()
    mask = hi.copy()
    mask[hi] = (pd.Series(o[hi]).map(co).values == 1) & (pd.Series(t[hi]).map(ct).values == 1)
    return mask


def select_threshold_on_matches(cand: pd.DataFrame, p: np.ndarray, y: np.ndarray, alpha: float,
                                delta: float = 0.05, grid: np.ndarray = GRID):
    """Equation (3) applied to what the limit measures: the automatic matches the system
    actually makes at each threshold (after the one-to-one doubt rule), not every pair."""
    level = 1 - delta / len(grid)
    rows = []
    for lam in grid:
        mask = unique_above(cand, p, lam)
        m, k = int(mask.sum()), int((y[mask] == 0).sum())
        rows.append({"lambda": float(lam), "m": m, "k": k, "upper": cp_upper(k, m, level)})
    table = pd.DataFrame(rows)
    ok = table[(table["upper"] <= alpha) & (table["m"] > 0)]
    return (float(ok["lambda"].min()) if len(ok) else None), table


def select_threshold_fixed_sequence(cand: pd.DataFrame, p: np.ndarray, y: np.ndarray, alpha: float,
                                    delta: float = 0.05, grid: np.ndarray = GRID):
    """Fixed-sequence testing (M2). Thresholds are tested from strictest to loosest, each at the
    full level 1 - delta, and testing stops at the first threshold whose upper bound exceeds alpha.
    The order is fixed before the labels are seen, so the family-wise error stays at delta with no
    Bonferroni split. Thresholds with no automatic match carry no evidence and are skipped; which
    ones they are depends only on the scores, never on the labels."""
    rows, chosen = [], None
    for lam in sorted(grid, reverse=True):
        mask = unique_above(cand, p, lam)
        m, k = int(mask.sum()), int((y[mask] == 0).sum())
        u = cp_upper(k, m, 1 - delta)
        rows.append({"lambda": float(lam), "m": m, "k": k, "upper": u})
        if m == 0:
            continue
        if u > alpha:
            break
        chosen = float(lam)
    return chosen, pd.DataFrame(rows)


THRESHOLD_METHODS = {"bonferroni": select_threshold_on_matches, "fixed_sequence": select_threshold_fixed_sequence}


class Matcher:
    def __init__(self, alphas=(0.01, 0.005, 0.001), delta: float = 0.05, features: list[str] = FEATURES,
                 grid: np.ndarray = GRID, threshold_method: str = "bonferroni"):
        self.alphas, self.delta = alphas, delta
        self.features, self.grid, self.threshold_method = list(features), grid, threshold_method
        self.scorers: dict[str, PairScorer] = {}
        self.thresholds: dict[tuple[str, float], float | None] = {}
        self.threshold_tables: dict[tuple[str, float], pd.DataFrame] = {}
        self.thresholds_pair: dict[tuple[str, float], float | None] = {}
        self.threshold_tables_pair: dict[tuple[str, float], pd.DataFrame] = {}
        self.fit_report: dict = {}

    def fit(self) -> "Matcher":
        tr = get_stage("train")
        y = label_pairs(tr.cand, "train", purpose="train")
        self.seen_brokers = set(tr.t["broker_code"])
        cf = get_stage("cal_fit")
        y_cf = label_pairs(cf.cand, "cal_fit", purpose="train")
        cs = get_stage("cal_select")
        y_cs = label_pairs(cs.cand, "cal_select", purpose="train").to_numpy()
        for kind in ("logreg", "lgbm"):
            s = PairScorer(kind).fit(tr.cand[self.features], y).calibrate(cf.cand[self.features], y_cf)
            self.scorers[kind] = s
            p_cs = s.proba(cs.cand[self.features])
            for a in self.alphas:
                lam, table = THRESHOLD_METHODS[self.threshold_method](cs.cand, p_cs, y_cs, a, self.delta, self.grid)
                self.thresholds[(kind, a)] = lam
                self.threshold_tables[(kind, a)] = table
                lam_p, table_p = select_threshold(p_cs, y_cs, a, self.delta)
                self.thresholds_pair[(kind, a)] = lam_p
                self.threshold_tables_pair[(kind, a)] = table_p
        self.fit_report = {
            "train_pairs": int(len(tr.cand)), "train_positive_pairs": int(y.sum()),
            "train_exact_matches": int(len(tr.exact)),
            "cal_fit_pairs": int(len(cf.cand)), "cal_select_pairs": int(len(cs.cand)),
            "cal_select_positive_pairs": int(y_cs.sum()),
            "seen_brokers": sorted(self.seen_brokers),
            "thresholds": {f"{k}@{a}": v for (k, a), v in self.thresholds.items()},
            "thresholds_pair_level": {f"{k}@{a}": v for (k, a), v in self.thresholds_pair.items()},
        }
        self.feature_importance = pd.Series(self.scorers["lgbm"].model.booster_.feature_importance("gain"),
                                            index=self.features).sort_values(ascending=False)
        return self

    def predict(self, split: str, alpha: float = 0.001) -> dict:
        st = get_stage(split)
        held = set(st.t["broker_code"]) - self.seen_brokers
        p = {k: s.proba(st.cand[self.features]) for k, s in self.scorers.items()}
        out = {
            "Exact rules only": decide_rules(st, tolerant=False),
            "Exact + tolerance rules": decide_rules(st, tolerant=True),
            "Exact + logistic regression, stated limit":
                decide_model(st, p["logreg"], self.thresholds[("logreg", alpha)], held, stage_name="logreg"),
            "Exact + LightGBM, plain 0.5 cut-off":
                decide_model(st, p["lgbm"], 0.5, set(), greedy=True, stage_name="lgbm 0.5"),
            "Exact + LightGBM, stated limit":
                decide_model(st, p["lgbm"], self.thresholds[("lgbm", alpha)], held, stage_name="lgbm"),
            "Exact + LightGBM, stated limit, held-out brokers not routed":
                decide_model(st, p["lgbm"], self.thresholds[("lgbm", alpha)], set(), stage_name="lgbm"),
            "Exact + LightGBM, limit certified on all pairs (first version)":
                decide_model(st, p["lgbm"], self.thresholds_pair[("lgbm", alpha)], held, stage_name="lgbm"),
        }
        for a in self.alphas:
            out[f"LightGBM limit alpha={a}"] = decide_model(st, p["lgbm"], self.thresholds[("lgbm", a)],
                                                            held, stage_name="lgbm")
        return {"methods": out, "stage": st, "p": p, "held_out_brokers": sorted(held)}
