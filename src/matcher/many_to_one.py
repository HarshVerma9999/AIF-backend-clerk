"""Many-to-one matching: one record on one side settles a group of records on the other.

Example: one bank batch debit on our settlement account pays all of a partner's payout lines for a
day, plus the fees it takes there. Plain code decides, as the rules require: the group is found by
its reference, its total is recomputed here, and the answer is
  matched    the one-side amount equals the group's total (within the tolerance) and the dates agree
  break      the group exists but the totals or dates disagree: a person sees it with the difference
  unpaired   no group carries the reference (or the reference is empty): break queue
Group members with a reference that no one-side record carries are reported as unpaired too.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .spec import ManyToOne


def match_groups(one: pd.DataFrame, many: pd.DataFrame, spec: ManyToOne) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(decisions per one-side record, many-side records whose group has no one-side record)."""
    m = many.copy()
    m["_amt"] = sum(m[c].fillna(0).astype(float) for c in spec.many_amounts)
    groups = m.groupby(spec.many_key)
    total = groups["_amt"].sum()
    count = groups.size()
    dates = groups[spec.many_date].agg(lambda s: frozenset(s)) if spec.many_date else None
    rows = []
    for r in one.itertuples(index=False):
        key = getattr(r, spec.one_key)
        amount = spec.one_sign * float(getattr(r, spec.one_amount))
        extra = float(getattr(r, spec.one_extra)) if spec.one_extra and not pd.isna(getattr(r, spec.one_extra)) else 0.0
        if not key or key not in total.index:
            rows.append(dict(one_id=r.record_id, group=key, members=0, one_amount=amount, group_total=np.nan,
                             difference=np.nan, dates_agree=False, status="unpaired"))
            continue
        expected = float(total[key]) + extra
        diff = round(amount - expected, 6)
        dates_ok = True
        if spec.one_date and dates is not None:
            dates_ok = dates[key] == frozenset([getattr(r, spec.one_date)])
        ok = abs(diff) <= spec.tolerance and dates_ok
        rows.append(dict(one_id=r.record_id, group=key, members=int(count[key]), one_amount=amount,
                         group_total=expected, difference=diff, dates_agree=dates_ok,
                         status="matched" if ok else "break"))
    decisions = pd.DataFrame(rows, columns=["one_id", "group", "members", "one_amount", "group_total", "difference",
                                            "dates_agree", "status"])
    orphans = m[~m[spec.many_key].isin(set(one[spec.one_key]))].drop(columns="_amt")
    return decisions, orphans
