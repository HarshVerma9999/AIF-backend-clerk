"""Learning from the clerk's verdicts, in guarded rounds (A3). Owner: Atharva Soundankar.

A person starts a round (run_learning.py); nothing changes while the clerk is working.
  1. Read the verdicts from the `feedback` table (SQLite; columns in MASTER_INSTRUCTIONS 4b).
  2. Turn each fixed-choice verdict into a label on its pair. The free-text note is never used.
  3. Hold every pair whose verdicts contradict each other for a second person; it is not used.
  4. Refit the scorer with the labelled pairs, recalibrate, and choose the threshold again. Calibration
     and the threshold use only the calibration days, which carry no verdict.
  5. Promote the new model only if it passes the stated limit on the calibration days and pairs no fewer
     records on the validation days. Otherwise the old model stays, and the round says why.

The old model is rebuilt from the verdicts it used (those up to its `verdicts_through` time), so no model
file needs to be trusted or kept: the same verdicts give the same model.
"""
from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Callable

import pandas as pd

from src.matcher.pipeline import STATED_LIMIT, Matcher

# The six fixed choices on the dashboard (MASTER_INSTRUCTIONS 2c), and what each says about the pair shown.
VERDICT_LABEL = {
    "same_trade": 1,
    "not_same_trade": 0,
    "partner_is_other_record": 1,   # the row names the right partner: this pair is the same trade
    "real_break": 1,                # the same trade, with a break (break_type says which; triage learns that)
    "false_alarm": 1,               # the same trade, and the difference is not a break
    "system_wrong": 0,              # the pair the system proposed is not the same trade
}
PAIR = ["ours_id", "theirs_id"]


def read_feedback(db) -> pd.DataFrame:
    """Every verdict in the feedback table, oldest first. Opened read-only: the job never writes to the
    clerk's database, and a wrong path is an error, not a new empty file."""
    with closing(sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True)) as con:
        f = pd.read_sql_query("SELECT * FROM feedback ORDER BY time", con, dtype=str)
    return f.fillna("")


def labels(feedback: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(one label per pair: ours_id, theirs_id, y), (the verdicts held for a second person).

    A verdict that names no pair (an unpaired record with no partner given) labels nothing. A pair whose
    verdicts disagree is held whole: nobody can yet say which clerk was right."""
    bad = set(feedback["verdict"]) - set(VERDICT_LABEL)
    if bad:
        raise ValueError(f"not one of the fixed verdicts: {sorted(bad)}")
    f = feedback[(feedback["ours_id"] != "") & (feedback["theirs_id"] != "")]
    f = f.assign(y=f["verdict"].map(VERDICT_LABEL))
    disagree = f.groupby(PAIR)["y"].transform("nunique") > 1
    used = f[~disagree].drop_duplicates(PAIR)[PAIR + ["y"]].reset_index(drop=True)
    return used, f[disagree].drop(columns="y")


def promote(old: dict, new: dict) -> tuple[bool, str]:
    """The promotion rule. old/new: {"certified": the stated limit passed on the calibration days,
    "auto_matches": records paired automatically on the validation days}."""
    if not new["certified"]:
        return False, "the new model does not pass the stated limit on the calibration days; the old model stays"
    if new["auto_matches"] < old["auto_matches"]:
        return False, (f"the new model pairs fewer records on the validation days ({new['auto_matches']} against "
                       f"{old['auto_matches']}); the old model stays")
    return True, (f"the new model passes the stated limit and pairs {new['auto_matches']} records on the "
                  f"validation days (old model: {old['auto_matches']}); promoted")


def _summary(M: Matcher, split: str, alpha: float) -> dict:
    m, _ = M.predict(split, alpha)["methods"][STATED_LIMIT]
    return {"certified": M.thresholds[("lgbm", alpha)] is not None, "threshold": M.thresholds[("lgbm", alpha)],
            "auto_matches": int(len(m)), "model_matches": int((m["stage"] != "exact").sum())}


def learn_round(domain, make: Callable[[object], Matcher], feedback: pd.DataFrame, through: str | None = None,
                verdict_split: str = "valid", check_split: str = "valid", alpha: float = 0.001) -> dict:
    """One guarded round. make(domain) gives an unfitted matcher. through: the time of the newest verdict the
    current model used (None: it used none). Verdicts label pairs of `verdict_split`, the days the clerk saw."""
    st = domain.stage(verdict_split)

    def fit(fb: pd.DataFrame) -> tuple[Matcher, dict]:
        pairs, held = labels(fb)
        rows = st.cand.merge(pairs, on=PAIR)          # the model scores only candidate pairs
        M = make(domain)
        M.fit(extra=rows[M.features + [domain.spec.segment_field, "y"]])   # the sender marks it as seen
        clerks = fb["clerk"].eq("simulated")
        M.fit_report |= {"clerk_verdicts_used": int(len(fb)), "verdicts_through": fb["time"].max() if len(fb) else None}
        return M, {"verdicts": int(len(fb)), "simulated_clerk": int(clerks.sum()), "real_clerk": int((~clerks).sum()),
                   "pairs_labelled": int(len(pairs)), "pairs_used_for_training": int(len(rows)),
                   "pairs_outside_candidates": int(len(pairs) - len(rows)), "verdicts_held": int(len(held))}

    old_fb = feedback[feedback["time"] <= through] if through else feedback.iloc[0:0]
    old, old_info = fit(old_fb)
    new, new_info = fit(feedback)
    o, n = _summary(old, check_split, alpha), _summary(new, check_split, alpha)
    ok, why = promote(o, n)
    return {"alpha": alpha, "promoted": ok, "reason": why, "old": o | old_info, "new": n | new_info,
            "held": labels(feedback)[1], "model": new if ok else old}
