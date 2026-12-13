"""How well two records fit: a plain count of the details that agree. No model, no score.

Two records can be partners only inside one block: the same share (ISIN), side and currency.
Inside a block the fit is how many of nine details agree. Nets 2 and 3 compare fits; neither
reads the model's score.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

BLOCK = ["isin", "side", "currency"]
CHECKS = ["quantity", "price", "gross_amount", "trade_date", "settle_date", "account", "broker_code",
          "client_ref", "exec_time"]
PRICE_REL = 1e-4          # one hundredth of one percent: number noise only
AMOUNT_ABS = 0.01         # one penny or cent on the gross amount
TIME_SECONDS = 300        # five minutes, after taking off any whole hours (another time zone)


def compare(ours: pd.DataFrame, theirs: pd.DataFrame, pairs: pd.DataFrame) -> pd.DataFrame:
    """One row per pair: each check (True if the detail agrees), same_block and fit (0 to 9).
    `ours` and `theirs` are indexed by record_id. A record that is not in the data agrees on nothing."""
    a = ours.reindex(pairs["ours_id"].to_numpy())
    b = theirs.reindex(pairs["theirs_id"].to_numpy())
    known = a.index.isin(ours.index) & b.index.isin(theirs.index)
    out = pd.DataFrame({"ours_id": a.index.to_numpy(), "theirs_id": b.index.to_numpy()})

    def number(c):
        return a[c].to_numpy(float), b[c].to_numpy(float)

    def same(c):
        return a[c].to_numpy(object) == b[c].to_numpy(object)

    with np.errstate(invalid="ignore"):
        x, y = number("quantity")
        out["quantity"] = x == y
        x, y = number("price")
        out["price"] = np.abs(x - y) <= PRICE_REL * np.maximum(np.abs(x), np.abs(y))
        x, y = number("gross_amount")
        out["gross_amount"] = np.abs(x - y) <= AMOUNT_ABS + 1e-9
        for c in ["trade_date", "settle_date", "account", "broker_code"]:
            out[c] = same(c)
        out["client_ref"] = same("client_ref") & (a["client_ref"].to_numpy(object) != "")
        gap = (pd.Series(a["exec_time"].to_numpy()) - pd.Series(b["exec_time"].to_numpy())).dt.total_seconds().abs()
        rest = (gap % 3600).to_numpy(float)
        out["exec_time"] = np.minimum(rest, 3600 - rest) <= TIME_SECONDS
    block = np.ones(len(out), dtype=bool)
    for c in BLOCK:
        block &= same(c)
    out[CHECKS] = out[CHECKS].to_numpy(bool) & known[:, None]
    out["same_block"] = block & known
    out["fit"] = out[CHECKS].sum(axis=1).astype(int)
    return out


def block_fits(ours: pd.DataFrame, theirs: pd.DataFrame) -> pd.DataFrame:
    """ours_id, theirs_id and fit for every pair of records that share a block. Worked one share
    at a time, so a large part does not need all pairs in memory at once."""
    cols = ["record_id", *BLOCK]
    o = ours.reset_index()[cols].rename(columns={"record_id": "ours_id"})
    t = theirs.reset_index()[cols].rename(columns={"record_id": "theirs_id"})
    by_isin = {k: g for k, g in t.groupby("isin", sort=False)}
    parts = []
    for isin, go in o.groupby("isin", sort=False):
        if isin in by_isin:
            pairs = go.merge(by_isin[isin], on=BLOCK)[["ours_id", "theirs_id"]]
            if len(pairs):
                parts.append(compare(ours, theirs, pairs)[["ours_id", "theirs_id", "fit"]])
    if not parts:
        return pd.DataFrame({"ours_id": pd.Series(dtype=str), "theirs_id": pd.Series(dtype=str),
                             "fit": pd.Series(dtype=int)})
    return pd.concat(parts, ignore_index=True)
