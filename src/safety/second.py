"""Net 3, the second opinion: an independent simple checker.

It never reads the model's score. For every automatic match it asks two plain questions:
  1. Do enough details agree? The two records must share a block (same share, side and currency)
     and agree on at least FLOOR of the nine details in fit.CHECKS.
  2. Is this the best partner? If any other record, matched or not, fits one of the two strictly
     better than its current partner does, the checker disagrees.
Where it disagrees, the pair goes to a person.

What it cannot see: a wrong match between two look-alike records when no better partner is in the
data. A tie between look-alikes is not a disagreement (Net 2 handles a tie with a leftover record).
"""
from __future__ import annotations

import pandas as pd

from .fit import CHECKS, block_fits, compare
from .inputs import Inputs

FLOOR = 5
COLUMNS = ["ours_id", "theirs_id", "fit", "reason", "better_id"]
R_BLOCK = "share, side or currency differs"
R_FLOOR = f"fewer than {FLOOR} of {len(CHECKS)} details agree"
R_BETTER = "another record fits better"


def _best_other(fits: pd.DataFrame, m: pd.DataFrame, mine: str, other: str) -> pd.DataFrame:
    """For each matched record on side `mine`: the best-fitting record that is not its partner."""
    f = fits.merge(m[[mine, other]].rename(columns={other: "partner"}), on=mine)
    f = f[f[other] != f["partner"]].sort_values(["fit", other], ascending=[False, True])
    return f.groupby(mine, sort=False).head(1)[[mine, other, "fit"]].rename(
        columns={other: f"better_{mine}", "fit": f"best_{mine}"})


def second_opinion(inp: Inputs, floor: int = FLOOR) -> pd.DataFrame:
    """One row per automatic match the checker disagrees with, and why."""
    m = inp.matches[["ours_id", "theirs_id"]].copy()
    c = compare(inp.ours, inp.theirs, m)
    m["fit"], m["same_block"] = c["fit"].to_numpy(), c["same_block"].to_numpy()
    in_ours, in_theirs = inp.ours.index.isin(m["ours_id"]), inp.theirs.index.isin(m["theirs_id"])
    # every pair in a block where at least one of the two records is matched
    fits = pd.concat([block_fits(inp.ours[in_ours], inp.theirs),
                      block_fits(inp.ours[~in_ours], inp.theirs[in_theirs])], ignore_index=True)
    m = m.merge(_best_other(fits, m, "ours_id", "theirs_id"), on="ours_id", how="left")
    m = m.merge(_best_other(fits, m, "theirs_id", "ours_id"), on="theirs_id", how="left")
    rows = []
    for r in m.to_dict("records"):
        best_o, best_t = r["best_ours_id"], r["best_theirs_id"]
        best_o, best_t = (-1 if pd.isna(best_o) else best_o), (-1 if pd.isna(best_t) else best_t)
        if not r["same_block"]:
            reason, better = R_BLOCK, ""
        elif max(best_o, best_t) > r["fit"]:
            reason, better = R_BETTER, r["better_ours_id"] if best_o >= best_t else r["better_theirs_id"]
        elif r["fit"] < floor:
            reason, better = R_FLOOR, ""
        else:
            continue
        rows.append([r["ours_id"], r["theirs_id"], int(r["fit"]), reason, better])
    return pd.DataFrame(rows, columns=COLUMNS)
