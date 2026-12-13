"""Net 2, the displaced-partner check.

A wrong match uses up a record that belongs to another trade, so that trade's real partner is left
over. For every leftover record we look at the already-matched records in its block (same share,
side and currency). If the leftover fits a matched record as well as, or better than, that record's
current partner, the match is reopened and both go to a person.

What it cannot see: a wrong match whose real partners are both missing or both matched elsewhere.
Nothing is left over, so nothing points at it.
"""
from __future__ import annotations

import pandas as pd

from .fit import block_fits, compare
from .inputs import Inputs

COLUMNS = ["ours_id", "theirs_id", "leftover_id", "leftover_source", "fit_leftover", "fit_current"]


def displaced_partner(inp: Inputs) -> pd.DataFrame:
    """One row per (reopened match, leftover record that fits it at least as well)."""
    m = inp.matches[["ours_id", "theirs_id"]].copy()
    m["fit_current"] = compare(inp.ours, inp.theirs, m)["fit"].to_numpy()
    found = []
    # A leftover record of theirs against our matched records, then the other way round.
    for source, matched_key, left_key in (("theirs", "ours_id", "theirs_id"), ("ours", "theirs_id", "ours_id")):
        left = [r for r in inp.leftover(source) if r in (inp.theirs.index if source == "theirs" else inp.ours.index)]
        if not left:
            continue
        ours = inp.ours.loc[m["ours_id"]] if source == "theirs" else inp.ours.loc[left]
        theirs = inp.theirs.loc[left] if source == "theirs" else inp.theirs.loc[m["theirs_id"]]
        f = block_fits(ours, theirs).rename(columns={left_key: "leftover_id", "fit": "fit_leftover"})
        f = f.merge(m, on=matched_key)
        f = f[f["fit_leftover"] >= f["fit_current"]].assign(leftover_source=source)
        found.append(f[COLUMNS])
    if not found:
        return pd.DataFrame(columns=COLUMNS)
    return pd.concat(found, ignore_index=True).sort_values(COLUMNS[:3]).reset_index(drop=True)
