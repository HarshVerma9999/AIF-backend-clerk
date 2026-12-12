"""Field comparison after pairing. Plain code, no model.

Owner: Atharva Soundankar (Formulation). Added in the review of the v0 matcher (A1).

Pairing answers "are these two records the same trade?". It does not say the two records
agree. This step compares the fields of every automatic match, so a match is either
clean (every field agrees) or matched with differences (a possible break, for triage).

Which fields are compared, and how, comes from the domain spec (`comparison:` in
config/domains/<name>.yaml); this module names no field. Three kinds of check:

  equal             the two values must be the same
  abs_tol           the two numbers may differ by at most `tol` (one penny on a money amount)
  printed_decimals  the two numbers may differ by at most half a unit in the last decimal
                    printed. A sender that prints a price to d decimals has rounded it, and
                    no more. The readers hand over numbers, not the printed text, so d is read
                    off the numbers: the most decimals any value in its group carries (one price
                    ending in zero, 4.30, shows as 4.3, but the group's other prices still show 2).
                    A group is one sender and, where the spec says so, one currency and printed
                    unit: a broker printing EUR to 2 decimals and pence to 4 is two groups.
                    Our own side is counted the same way, and the coarser side sets the
                    allowance. A price printed in pence and converted to pounds keeps its pence
                    decimals plus two, so the allowance stays half a pence unit.

A fixed allowance of half a penny let small price breaks pass as clean whenever a broker
printed more than two decimals (the Stage 3 sandbox run, 9 December).

It reads only the two sides' records. It never opens the answer key.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MAX_DP = 8            # decimals beyond this are float noise, not printing
EPS = 1e-9


def printed_decimals(x: pd.Series) -> pd.Series:
    """Decimals each number shows when printed in its shortest form (4.312 -> 3, 4.3 -> 1)."""
    s = x.astype(float).round(MAX_DP).map(lambda v: np.format_float_positional(v, trim="-"))
    return s.str.partition(".")[2].str.len()


def decimals_allowance(o: pd.DataFrame, t: pd.DataFrame, theirs_ids: pd.Series, f_ours: str, f_theirs: str,
                       group_fields: list[str]) -> np.ndarray:
    """Half a unit in the last decimal printed, per match (the coarser side wins).

    A group's decimals are counted over all its records in t, not only the matched ones."""
    dp_ours = int(printed_decimals(o[f_ours]).max()) if len(o) else 0
    fields = [f for f in group_fields if f in t.columns]
    group = t[fields].astype(str).agg("|".join, axis=1) if fields else pd.Series("", index=t.index)
    dp_group = printed_decimals(t[f_theirs]).groupby(group.values).max()
    dp_t = theirs_ids.map(dict(zip(t["record_id"], group))).map(dp_group)
    dp = np.minimum(dp_t.fillna(dp_ours).to_numpy(dtype=float), dp_ours)
    return 0.5 * 10.0 ** -dp


def differences(matches: pd.DataFrame, o: pd.DataFrame, t: pd.DataFrame, checks, segment: str = "") -> pd.Series:
    """For each match, the names of the checks that fail, joined by ';' ('' when the match is clean).

    o and t are the prepared records of the whole split; checks is the spec's comparison list."""
    out = np.full(len(matches), "", dtype=object)
    for c in checks:
        f_o, f_t = c.sides()
        a = matches["ours_id"].map(o.set_index("record_id")[f_o]).to_numpy()
        b = matches["theirs_id"].map(t.set_index("record_id")[f_t]).to_numpy()
        if c.kind == "equal":
            bad = a != b
        elif c.kind == "abs_tol":
            bad = np.abs(a.astype(float) - b.astype(float)) > c.tol + EPS
        else:  # printed_decimals
            tol = decimals_allowance(o, t, matches["theirs_id"], f_o, f_t, c.group or [segment])
            bad = np.abs(a.astype(float) - b.astype(float)) > tol + EPS
        out[bad] = np.where(out[bad] == "", c.name, out[bad] + ";" + c.name)
    return pd.Series(out, index=matches.index, dtype=str)
