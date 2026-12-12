"""Stage 3 entry point (A2): the one call the final test makes, and what the other parts read.

Owner: Atharva Soundankar (Formulation).

    from src.matcher.stage3 import predict
    out = predict("full_hard", "test") # matches, status (with a reason), candidates, model card
                                       # (the run is the data folder: data_run("full", "hard"))

predict() fits the matcher on the run's four training parts (fit, calibrate, select; see
src/domains/stage3.py) and decides the records of one split. The labels it trains on come through
the scorecard, for the train and cal splits only; the split it predicts is never labelled here.

The method is the M2 choice: exact rules, then LightGBM with the stated limit, the threshold chosen by
fixed-sequence testing on a wide grid, counting the exact-rule matches too (A1), the doubt rule, and
counterparties never seen in training sent to a person. Every automatic match carries the field
comparison (clean, or the checks that differ).

Like the rest of src/matcher/, this module names no field: what each field means comes from the
domain spec, config/domains/stage3.yaml.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime

import numpy as np
import pandas as pd

from src.domains.stage3 import Stage3Domain
from src.matcher.pipeline import MU, STATED_LIMIT, Matcher

MAIN = STATED_LIMIT
METHODS = ["Exact rules only", "Exact + tolerance rules", MAIN]
ALPHAS = (0.01, 0.005, 0.001)
GRID = np.round(np.arange(0.10, 1.0001, 0.005), 3)       # the M2 wide grid
PROFILES = ("easy", "medium", "hard")


def data_run(run: str, profile: str) -> str:
    """The folder a run was built in (H2): easy is <run> itself, medium and hard are <run>_<profile>."""
    if profile not in PROFILES:
        raise ValueError(f"profile must be one of {PROFILES}, not {profile!r}")
    return run if profile == "easy" else f"{run}_{profile}"


def matcher(domain) -> Matcher:
    """The M2 choice, not yet fitted (the learning job refits it with the clerk's verdicts)."""
    return Matcher(domain, alphas=ALPHAS, grid=GRID, threshold_method="fixed_sequence")


def fit(run: str, root=None) -> Matcher:
    """The matcher, trained, calibrated and with its thresholds chosen on the run's training parts."""
    return matcher(Stage3Domain(run, root)).fit()


def reasons(stage, matches: pd.DataFrame, status: pd.DataFrame, p: np.ndarray, lam: float | None,
            held: set) -> pd.Series:
    """One plain reason per record, in the order of `status`, for the clerk's queue."""
    c = stage.cand[["ours_id", "theirs_id"]].assign(p=p)
    hi = c[c["p"] >= lam] if lam is not None else c.iloc[0:0]
    seg = hi["theirs_id"].map(stage.segment_of)
    held_ids = set(hi.loc[seg.isin(held), "theirs_id"]) | set(hi.loc[seg.isin(held), "ours_id"])
    above = set(hi["theirs_id"]) | set(hi["ours_id"])
    has_cand = set(c["theirs_id"]) | set(c["ours_id"])
    how = dict(zip(matches["theirs_id"], matches["stage"])) | dict(zip(matches["ours_id"], matches["stage"]))

    def one(rid: str, st: str) -> str:
        if st == "matched":
            return "exact rule" if how.get(rid) == "exact" else "model score above the threshold"
        if st == "not_sure":
            if rid in stage.unresolved:
                return "instrument not resolved"
            if rid in held_ids:
                return "counterparty not seen in training"
            if rid in above:
                return "two possible partners above the threshold"
            if lam is None:
                return "no threshold could be certified: a person decides"
            return f"score between {MU} and the threshold"
        return "no candidate partner" if rid not in has_cand else f"every candidate scored {MU} or less"

    return pd.Series([one(r, s) for r, s in zip(status["record_id"], status["status"])], index=status.index)


def model_card(M: Matcher, alpha: float) -> dict:
    lam = M.thresholds[("lgbm", alpha)]
    clerk_verdicts, through = M.fit_report.get("clerk_verdicts_used", 0), M.fit_report.get("verdicts_through")
    ident = json.dumps({"run": M.domain.run, "features": M.features, "thresholds": M.fit_report["thresholds"],
                        "verdicts": clerk_verdicts, "through": through}, sort_keys=True)
    return {"model_version": "stage3-" + hashlib.sha256(ident.encode()).hexdigest()[:10],
            "method": MAIN, "alpha": alpha, "threshold": lam, "threshold_method": "fixed_sequence",
            "grid": [float(GRID.min()), float(GRID.max())], "date_trained": datetime.now().isoformat(timespec="seconds"),
            "clerk_verdicts_used": clerk_verdicts, "verdicts_through": through, "features": M.features}


def predict(run: str, split: str = "test", alpha: float = 0.001, matcher: Matcher | None = None, root=None) -> dict:
    """Decisions on one split: matches, status (with reason), every scored candidate pair, the model card,
    and the two baselines (exact rules; exact plus tolerance rules) for comparison."""
    M = matcher or fit(run, root)
    pr = M.predict(split, alpha)
    st, lam = pr["stage"], M.thresholds[("lgbm", alpha)]
    m, s = pr["methods"][MAIN]
    s = s.assign(reason=reasons(st, m, s, pr["p"]["lgbm"], lam, set(pr["held_out"])).values)
    cand = st.cand[["ours_id", "theirs_id"]].assign(score=pr["p"]["lgbm"])
    return {"matches": m, "status": s, "candidates": cand, "model": model_card(M, alpha),
            "methods": {n: pr["methods"][n] for n in METHODS}, "stage": st, "matcher": M}
