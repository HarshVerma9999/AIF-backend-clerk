"""Net 1, the audit sample: a person checks some automatic matches every day.

Two kinds of pick, kept apart:
  random        every automatic match has the same chance (`share`) of being picked. Only this
                part is a fair sample, so only this part feeds the running count and the bound.
  lowest_score  the lowest-scoring model matches of the day. They are the likeliest to be wrong,
                so a person looks, but they are not a fair sample and never enter the bound.
                (An exact-rule match has no model score, so it is never picked this way.)

The running count gives the share of wrong matches seen so far and an exact (Clopper-Pearson)
upper bound on the true share. The states:
  within the limit   the upper bound is at or under the limit
  not yet shown      no wrong match seen, but too few checks to bring the bound under the limit
  alarm              at least one wrong match seen and the bound is over the limit: automatic
                     matching stops until a person looks
"""
from __future__ import annotations

import hashlib
import math

import pandas as pd

from src.common.stats import cp_upper

SAMPLE_COLUMNS = ["day", "ours_id", "theirs_id", "score", "picked_because"]


def draw(seed, ours_id: str, theirs_id: str) -> float:
    """A number from 0 to 1 fixed by the seed and the pair, so the pick does not depend on row order."""
    return int(hashlib.sha256(f"{seed}|{ours_id}|{theirs_id}".encode()).hexdigest()[:13], 16) / 16 ** 13


def pick(matches: pd.DataFrame, days, share: float = 0.10, lowest: int = 2, seed: int = 0) -> pd.DataFrame:
    """The audit sample: one row per picked match, with the day and why it was picked."""
    if not 0.0 <= share <= 1.0:
        raise ValueError("share must be between 0 and 1")
    m = matches[["ours_id", "theirs_id", "score", "stage"]].copy()
    m["day"] = [str(d) for d in days]
    m["u"] = [draw(seed, o, t) for o, t in zip(m["ours_id"], m["theirs_id"])]
    random = m[m["u"] < share].assign(picked_because="random")
    rest = m[(m["u"] >= share) & (m["stage"] == "model")]
    low = rest.sort_values(["score", "u"]).groupby("day", sort=False).head(lowest).assign(picked_because="lowest_score")
    out = pd.concat([random, low]).sort_values(["day", "picked_because", "u"], ascending=[True, False, True])
    return out[SAMPLE_COLUMNS].reset_index(drop=True)


def checks_needed(limit: float, conf: float = 0.95) -> int:
    """How many random checks, none wrong, bring the upper bound under the limit (2,995 for 1 in 1,000)."""
    return math.ceil(math.log(1 - conf) / math.log(1 - limit))


def state(wrong: int, checked: int, limit: float, conf: float = 0.95) -> str:
    if checked and cp_upper(wrong, checked, conf) <= limit:
        return "within the limit"
    return "alarm" if wrong > 0 else "not yet shown"


def running(checks: pd.DataFrame, limit: float, conf: float = 0.95) -> dict:
    """The running count over the random checks. `checks` has one row per checked match: day and
    wrong (True if the person said the two records are not the same trade)."""
    days, checked, wrong, alarm_day = [], 0, 0, None
    for day, g in checks.sort_values("day").groupby("day", sort=True):
        checked, wrong = checked + len(g), wrong + int(g["wrong"].sum())
        st = state(wrong, checked, limit, conf)
        if st == "alarm" and alarm_day is None:
            alarm_day = str(day)
        days.append({"day": str(day), "checked_today": int(len(g)), "wrong_today": int(g["wrong"].sum()),
                     "checked": checked, "wrong": wrong, "upper95": cp_upper(wrong, checked, conf), "state": st})
    return {"limit": limit, "confidence": conf, "checked": checked, "wrong": wrong,
            "share_wrong": wrong / checked if checked else None,
            "upper95": cp_upper(wrong, checked, conf) if checked else None,
            "state": state(wrong, checked, limit, conf),
            "alarm": alarm_day is not None, "alarm_day": alarm_day,
            "checks_needed_with_none_wrong": checks_needed(limit, conf), "days": days}
