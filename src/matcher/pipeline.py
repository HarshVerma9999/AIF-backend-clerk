"""The matcher end to end, and the three answers: Matched, Not matched, Not sure.

Owner: Atharva Soundankar (Formulation). v0 drafted with Claude Code for the interim
report; made domain-generic in M2 (engine and adapter split). A domain adapter (src/domains/)
reads a split's files, prepares them and gives training labels; this module never names a field.

Input: a split's records, from a domain adapter.
Output, per method: matches (ours_id, theirs_id, stage, score, and differences when the domain
spec lists a field comparison) and a status for every record: "matched", "not_sure" (a person decides) or "unpaired" (no partner: break queue).

Safety rules in code, not in a prompt:
  * If a record has two pairs above the threshold, neither is matched: both become Not sure.
  * Senders (brokers, partners) never seen in training are routed to Not sure (exact rules still apply).
  * The answer key is never read here; training labels come only through the domain adapter,
    which takes them from the scorecard (src.scorecard.labels, purpose="train").
  * The stated limit is on every automatic match, so the exact-rule matches on the calibration
    days count when the threshold is chosen, not only the model's matches (A1).
  * Every automatic match is compared field by field afterwards (compare.differences): it is
    clean, or matched with differences and flagged for triage (A1).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.common.stats import cp_upper
from src.matcher.candidates import candidate_pairs, exact_rules
from src.matcher.compare import differences
from src.matcher.scorer import GRID, PairScorer, select_threshold
from src.matcher.spec import DomainSpec, all_of

STATED_LIMIT = "Exact + LightGBM, stated limit"      # the method the product uses

MU = 0.05          # at or below this probability a pair is "not matched" (set for workload)


class Stage:
    """One split read, prepared, exact-matched and blocked, for one domain."""

    def __init__(self, spec: DomainSpec, ours: pd.DataFrame, theirs: pd.DataFrame, ingest_report: list[dict],
                 prepare=None):
        self.spec, self.ingest_report = spec, ingest_report
        self.o, self.t = prepare(ours, theirs) if prepare else (ours.copy(), theirs.copy())
        self.exact = exact_rules(self.o, self.t, spec)
        lo = self.o[~self.o["record_id"].isin(self.exact["ours_id"])]
        lt = self.t[~self.t["record_id"].isin(self.exact["theirs_id"])]
        self.cand = candidate_pairs(lo, lt, spec)
        empty = pd.Series(False, index=lt.index)
        for f in spec.unresolved_if_empty:
            empty |= lt[f] == ""
        self.unresolved = set(lt.loc[empty, "record_id"])
        self.ours_ids, self.theirs_ids = self.o["record_id"], self.t["record_id"]
        self.segment_of = dict(zip(self.t["record_id"], self.t[spec.segment_field]))


def get_stage(split: str, domain) -> Stage:
    """Stages are read-only after construction; the domain adapter keeps one per split."""
    return domain.stage(split)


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
    """Baselines. Exact rules only, or exact rules plus the domain's classic tolerance rules."""
    matches = stage.exact
    c = stage.cand
    if tolerant:
        ok = c[all_of(c, stage.spec.tolerance_rule)]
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
    seg = stage.spec.segment_field
    c = stage.cand[["ours_id", "theirs_id", seg]].assign(p=p)
    if lam is None:
        hi = c.iloc[0:0]
    else:
        hi = c[(c["p"] >= lam) & ~c[seg].isin(blocked_brokers)]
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


def with_differences(stage: Stage, matches: pd.DataFrame) -> pd.DataFrame:
    """Add the field comparison: '' for a clean match, else the checks that fail.
    A domain whose spec lists no comparison is returned unchanged."""
    if not stage.spec.comparison:
        return matches
    d = differences(matches, stage.o, stage.t, stage.spec.comparison, stage.spec.segment_field)
    return matches.assign(differences=d.values)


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


def _count(cand: pd.DataFrame, p: np.ndarray, y: np.ndarray, lam: float, m_exact: int, k_exact: int) -> dict:
    """Automatic matches at threshold lam and how many are wrong: the model's matches plus the
    exact-rule matches made on the same days, because the limit is on every automatic match."""
    mask = unique_above(cand, p, lam)
    m_model, k_model = int(mask.sum()), int((y[mask] == 0).sum())
    return {"lambda": float(lam), "m": m_exact + m_model, "k": k_exact + k_model,
            "m_model": m_model, "k_model": k_model, "m_exact": m_exact, "k_exact": k_exact}


def select_threshold_on_matches(cand: pd.DataFrame, p: np.ndarray, y: np.ndarray, alpha: float,
                                delta: float = 0.05, grid: np.ndarray = GRID,
                                m_exact: int = 0, k_exact: int = 0):
    """Equation (3) applied to what the limit measures: the automatic matches the system
    actually makes at each threshold (after the one-to-one doubt rule), not every pair,
    plus the exact-rule matches on the same days (m_exact of them, k_exact wrong)."""
    level = 1 - delta / len(grid)
    rows = []
    for lam in grid:
        r = _count(cand, p, y, lam, m_exact, k_exact)
        rows.append({**r, "upper": cp_upper(r["k"], r["m"], level)})
    table = pd.DataFrame(rows)
    ok = table[(table["upper"] <= alpha) & (table["m"] > 0)]
    return (float(ok["lambda"].min()) if len(ok) else None), table


def select_threshold_fixed_sequence(cand: pd.DataFrame, p: np.ndarray, y: np.ndarray, alpha: float,
                                    delta: float = 0.05, grid: np.ndarray = GRID,
                                    m_exact: int = 0, k_exact: int = 0):
    """Fixed-sequence testing (M2). Thresholds are tested from strictest to loosest, each at the
    full level 1 - delta, and testing stops at the first threshold whose upper bound exceeds alpha.
    The order is fixed before the labels are seen, so the family-wise error stays at delta with no
    Bonferroni split. Thresholds with no automatic match carry no evidence and are skipped; which
    ones they are depends only on the scores, never on the labels.

    The exact-rule matches on the same days count at every threshold (m_exact, k_exact). A
    threshold where the model makes no match still has no evidence of its own, so it is
    skipped as before; the exact-rule count alone cannot pass it."""
    rows, chosen = [], None
    for lam in sorted(grid, reverse=True):
        r = _count(cand, p, y, lam, m_exact, k_exact)
        u = cp_upper(r["k"], r["m"], 1 - delta)
        rows.append({**r, "upper": u})
        if r["m_model"] == 0:
            continue
        if u > alpha:
            break
        chosen = float(lam)
    return chosen, pd.DataFrame(rows)


THRESHOLD_METHODS = {"bonferroni": select_threshold_on_matches, "fixed_sequence": select_threshold_fixed_sequence}


class Matcher:
    def __init__(self, domain, alphas=(0.01, 0.005, 0.001), delta: float = 0.05, features: list[str] | None = None,
                 grid: np.ndarray = GRID, threshold_method: str = "bonferroni"):
        self.domain, self.spec = domain, domain.spec
        self.alphas, self.delta = alphas, delta
        self.features = list(features) if features is not None else self.spec.feature_names
        self.grid, self.threshold_method = grid, threshold_method
        self.scorers: dict[str, PairScorer] = {}
        self.thresholds: dict[tuple[str, float], float | None] = {}
        self.threshold_tables: dict[tuple[str, float], pd.DataFrame] = {}
        self.thresholds_pair: dict[tuple[str, float], float | None] = {}
        self.threshold_tables_pair: dict[tuple[str, float], pd.DataFrame] = {}
        self.fit_report: dict = {}

    def fit(self, extra: pd.DataFrame | None = None) -> "Matcher":
        """extra: more labelled pairs for the scorer only (feature columns and y), such as the clerk's
        verdicts (A3). Calibration and the threshold still use only the calibration days."""
        d, seg = self.domain, self.spec.segment_field
        tr = d.stage("train")
        y = d.label_pairs(tr.cand, "train", purpose="train")
        X_tr, y_tr = tr.cand[self.features], y
        if extra is not None and len(extra):
            X_tr = pd.concat([X_tr, extra[self.features]], ignore_index=True)
            y_tr = pd.concat([pd.Series(np.asarray(y)), extra["y"].astype(int)], ignore_index=True)
        self.seen_segments = set(tr.t[seg])
        if extra is not None and seg in extra:      # a sender the clerk has given verdicts on is no longer new
            self.seen_segments |= set(extra[seg])
        cf = d.stage("cal_fit")
        y_cf = d.label_pairs(cf.cand, "cal_fit", purpose="train")
        cs = d.stage("cal_select")
        y_cs = d.label_pairs(cs.cand, "cal_select", purpose="train").to_numpy()
        y_ex = d.label_pairs(cs.exact, "cal_select", purpose="train").to_numpy()
        m_exact, k_exact = int(len(y_ex)), int((y_ex == 0).sum())
        for kind in ("logreg", "lgbm"):
            s = PairScorer(kind).fit(X_tr, y_tr).calibrate(cf.cand[self.features], y_cf)
            self.scorers[kind] = s
            p_cs = s.proba(cs.cand[self.features])
            for a in self.alphas:
                lam, table = THRESHOLD_METHODS[self.threshold_method](
                    cs.cand, p_cs, y_cs, a, self.delta, self.grid, m_exact=m_exact, k_exact=k_exact)
                self.thresholds[(kind, a)] = lam
                self.threshold_tables[(kind, a)] = table
                lam_p, table_p = select_threshold(p_cs, y_cs, a, self.delta)
                self.thresholds_pair[(kind, a)] = lam_p
                self.threshold_tables_pair[(kind, a)] = table_p
        label = self.spec.segment_label
        self.fit_report = {
            "train_pairs": int(len(tr.cand)), "train_positive_pairs": int(y.sum()),
            "train_exact_matches": int(len(tr.exact)),
            "extra_labelled_pairs": int(len(extra)) if extra is not None else 0,
            "cal_fit_pairs": int(len(cf.cand)), "cal_select_pairs": int(len(cs.cand)),
            "cal_select_positive_pairs": int(y_cs.sum()),
            "cal_select_exact_matches": m_exact, "cal_select_exact_wrong": k_exact,
            # a domain whose hold-outs are secret reports only how many senders training saw
            f"seen_{label}": sorted(self.seen_segments) if self.spec.report_segments else len(self.seen_segments),
            "thresholds": {f"{k}@{a}": v for (k, a), v in self.thresholds.items()},
            "thresholds_pair_level": {f"{k}@{a}": v for (k, a), v in self.thresholds_pair.items()},
        }
        self.feature_importance = pd.Series(self.scorers["lgbm"].model.booster_.feature_importance("gain"),
                                            index=self.features).sort_values(ascending=False)
        return self

    def predict(self, split: str, alpha: float = 0.001) -> dict:
        st = self.domain.stage(split)
        held = set(st.t[self.spec.segment_field]) - self.seen_segments
        label = self.spec.segment_label
        p = {k: s.proba(st.cand[self.features]) for k, s in self.scorers.items()}
        out = {
            "Exact rules only": decide_rules(st, tolerant=False),
            "Exact + tolerance rules": decide_rules(st, tolerant=True),
            "Exact + logistic regression, stated limit":
                decide_model(st, p["logreg"], self.thresholds[("logreg", alpha)], held, stage_name="logreg"),
            "Exact + LightGBM, plain 0.5 cut-off":
                decide_model(st, p["lgbm"], 0.5, set(), greedy=True, stage_name="lgbm 0.5"),
            STATED_LIMIT:
                decide_model(st, p["lgbm"], self.thresholds[("lgbm", alpha)], held, stage_name="lgbm"),
            f"Exact + LightGBM, stated limit, held-out {label} not routed":
                decide_model(st, p["lgbm"], self.thresholds[("lgbm", alpha)], set(), stage_name="lgbm"),
            "Exact + LightGBM, limit certified on all pairs (first version)":
                decide_model(st, p["lgbm"], self.thresholds_pair[("lgbm", alpha)], held, stage_name="lgbm"),
        }
        for a in self.alphas:
            out[f"LightGBM limit alpha={a}"] = decide_model(st, p["lgbm"], self.thresholds[("lgbm", a)],
                                                            held, stage_name="lgbm")
        out = {name: (with_differences(st, m), s) for name, (m, s) in out.items()}
        return {"methods": out, "stage": st, "p": p, "held_out": sorted(held)}
