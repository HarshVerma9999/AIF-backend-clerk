"""Field comparison after pairing. Plain code, no model.

Owner: Atharva Soundankar (Formulation). Added in the review of the v0 matcher.

Pairing answers "are these two records the same trade?". It does not say the two records
agree. This step compares the fields of every automatic match, so a match is either
clean (every field agrees) or matched with differences (a possible break, for triage).

It reads only the two sides' records. It never opens the answer key.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MONEY_TOL = 0.01      # one penny or cent on gross amount and commission
PRICE_TOL = 0.005     # half a penny or cent: a price printed with two decimals

CHECKS = ["quantity", "price", "gross", "commission", "trade_date", "settle_date", "account"]


def differences(matches: pd.DataFrame, o: pd.DataFrame, t: pd.DataFrame) -> pd.Series:
    """For each match, the fields that disagree, joined by ';' ('' when the match is clean).

    o and t are the prepared records (they carry acct_n, the normalised account)."""
    cols = ["record_id", "quantity", "price", "gross_amount", "commission", "trade_date",
            "settle_date", "acct_n"]
    a = matches[["ours_id"]].merge(o[cols], left_on="ours_id", right_on="record_id", how="left")
    b = matches[["theirs_id"]].merge(t[cols], left_on="theirs_id", right_on="record_id", how="left")
    flags = {
        "quantity": a["quantity"].values != b["quantity"].values,
        "price": np.abs(a["price"].values - b["price"].values) > PRICE_TOL + 1e-9,
        "gross": np.abs(a["gross_amount"].values - b["gross_amount"].values) > MONEY_TOL + 1e-9,
        "commission": np.abs(a["commission"].values - b["commission"].values) > MONEY_TOL + 1e-9,
        "trade_date": a["trade_date"].values != b["trade_date"].values,
        "settle_date": a["settle_date"].values != b["settle_date"].values,
        "account": a["acct_n"].values != b["acct_n"].values,
    }
    out = np.full(len(matches), "", dtype=object)
    for name in CHECKS:
        f = flags[name]
        out[f] = np.where(out[f] == "", name, out[f] + ";" + name)
    return pd.Series(out, index=matches.index, dtype=str)
