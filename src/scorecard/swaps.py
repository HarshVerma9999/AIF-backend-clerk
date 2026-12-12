"""Interchangeable swaps: the wrong automatic matches that move no money (decided 12 December 2026).

A swap between two look-alike records (two equal pieces of one order, two repeated trades) is still a
wrong automatic match, and the headline count keeps it. This module only says which of those wrong
matches are "interchangeable swaps", reported beside the count as "of which interchangeable swaps".

A wrong match (o, t) is an interchangeable swap only if all of these hold:
  * t has a true partner o* on our side, and o has a true partner t* on the counterparty's side,
    both in the same split (from the answer key);
  * o and o* are equal on every field in ECONOMIC_FIELDS["internal"], as written in internal/fills.csv;
  * t and t* are equal on every field in ECONOMIC_FIELDS["counterparty"], as written in counterparty/fills.csv.
Equal means the same text: no tolerance, no rounding. Each comparison is between two records of one
side, so the two files' different formats never meet. Anything else, a missing partner, a missing row
or any one field different, leaves it an ordinary wrong match. Right matches are never swaps.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import labels

# Every field that sets how much money moves, in which currency, for whom, and where and when it
# settles: size, price, side, instrument, value date and counterparty, then account, trade date,
# currencies, amounts, fees, taxes and the settlement place and participants. Times, references and
# record ids are not economic and are left out on purpose.
ECONOMIC_FIELDS = {
    "internal": ("internal_record_id", [
        "counterparty_id", "account_ref", "isin", "side", "quantity", "price", "price_currency",
        "settlement_currency", "trade_date", "intended_settlement_date", "gross_consideration_signed",
        "commission_amount", "venue_fee", "transaction_tax_amount", "regulatory_levy_amount",
        "place_of_settlement", "deliverer_participant_id", "receiver_participant_id"]),
    "counterparty": ("cpty_record_id", [
        "counterparty_id", "account_ref", "isin", "side", "quantity", "price", "price_unit", "price_currency",
        "settlement_currency", "trade_date", "intended_settlement_date", "gross_consideration_signed",
        "commission_amount", "venue_fee", "place_of_settlement", "deliverer_participant_id",
        "receiver_participant_id"]),
}
FILES = {"internal": "internal/fills.csv", "counterparty": "counterparty/fills.csv"}


def _economics(run: str, split: str, side: str) -> pd.DataFrame:
    """One side's records, economic fields only, as text. A missing column raises (never compare fewer)."""
    id_col, fields = ECONOMIC_FIELDS[side]
    path = labels._stage3_dir(run, split) / FILES[side]
    df = pd.read_csv(path, dtype=str, keep_default_na=False, usecols=[id_col] + fields)
    return df.set_index(id_col)[fields]


def interchangeable_swaps(matches: pd.DataFrame, wrong, run: str, split: str, final: bool = False) -> np.ndarray:
    """One bool per row of matches (ours_id, theirs_id): True for a wrong match that is an interchangeable swap.

    wrong is the scorecard's own wrong-match mask (one bool per row), so the two counts can never disagree
    on which matches are wrong."""
    wrong = np.asarray(wrong, dtype=bool)
    out = np.zeros(len(matches), dtype=bool)
    if not wrong.any():
        return out
    key = labels.load_stage3_key(run, split, "evaluate", final)
    same = key[(key["same_trade"] == "True") & (key["pair_record_id"] != "")]
    partner = dict(zip(same["record_id"], same["pair_record_id"]))
    ours, theirs = _economics(run, split, "internal"), _economics(run, split, "counterparty")

    def equal(table: pd.DataFrame, a: str, b: str) -> bool:
        if a not in table.index or b not in table.index:
            return False
        return table.loc[a].tolist() == table.loc[b].tolist()

    for i, (o, t) in enumerate(zip(matches["ours_id"], matches["theirs_id"])):
        if not wrong[i]:
            continue
        o_star, t_star = partner.get(t), partner.get(o)
        if o_star is None or t_star is None:
            continue
        out[i] = equal(ours, o, o_star) and equal(theirs, t, t_star)
    return out
