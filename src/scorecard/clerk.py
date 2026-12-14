"""The simulated clerk: the verdict a careful clerk would give, looked up in the answer key (task Y2).

It lives in the scorecard because only the scorecard may open the key. It answers for the train and
cal splits only; any other split raises the label door's PermissionError. Rows have the shape of the
dashboard's feedback table, with clerk="simulated" so they are never mistaken for a person's.

  verdict(df with ours_id, theirs_id [, differences, stage or status])  -> one row per pair
  verdict(list of record ids, or df with record_id)                     -> one row per record

case_id is "ours|theirs" (or the record id) as the case was shown. When the verdict is
partner_is_other_record, ours_id and theirs_id hold the right pair, so the two can differ from case_id.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone

import pandas as pd

from .labels import load_stage3_key

VERDICTS = ("same_trade", "not_same_trade", "partner_is_other_record", "real_break", "false_alarm", "system_wrong")
FEEDBACK_COLUMNS = ["case_id", "ours_id", "theirs_id", "verdict", "break_type", "note", "clerk", "time",
                    "model_version"]


def _lookup(run: str, split: str):
    """record id -> its partners, its break type ('' if none) and its side."""
    key = load_stage3_key(run, split, purpose="train")
    partners = {r: set() for r in key["record_id"]}
    for rid, other, same in zip(key["record_id"], key["pair_record_id"], key["same_trade"]):
        if same == "True" and other:
            partners[rid].add(other)
            partners.setdefault(other, set()).add(rid)
    return partners, dict(zip(key["record_id"], key["break_type"])), dict(zip(key["record_id"], key["source"]))


def _careful(ours: str, theirs: str, row: dict, partners: dict, breaks: dict):
    """(verdict, ours_id, theirs_id, break_type) for a pair."""
    if theirs in partners[ours]:
        break_type = breaks.get(ours) or breaks.get(theirs) or ""
        if break_type:
            return "real_break", ours, theirs, break_type
        return ("false_alarm" if row.get("differences") else "same_trade"), ours, theirs, ""
    if row.get("stage") or row.get("status") == "matched":      # the system matched it by itself
        return "system_wrong", ours, theirs, ""
    if partners[ours]:
        return "partner_is_other_record", ours, min(partners[ours]), ""
    if partners[theirs]:
        return "partner_is_other_record", min(partners[theirs]), theirs, ""
    return "not_same_trade", ours, theirs, ""


def verdict(pairs_or_records, run: str, split: str, error_rate: float = 0.0, seed: int = 0,
            model_version: str = "", time: str | None = None) -> pd.DataFrame:
    """A careful clerk's verdicts; wrong on about error_rate of the cases, chosen by seed and case id."""
    if not 0.0 <= error_rate <= 1.0:
        raise ValueError("error_rate must be between 0 and 1")
    partners, breaks, source = _lookup(run, split)
    cases = pairs_or_records if isinstance(pairs_or_records, pd.DataFrame) else \
        pd.DataFrame({"record_id": list(pairs_or_records)})
    time = time or datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = []
    for row in cases.fillna("").to_dict("records"):
        is_pair = bool(row.get("ours_id")) and bool(row.get("theirs_id"))
        ids = [row["ours_id"], row["theirs_id"]] if is_pair else \
            [row.get("record_id") or row.get("ours_id") or row.get("theirs_id")]
        unknown = [i for i in ids if i not in source]
        if unknown:
            raise ValueError(f"not in the {split} split of run {run!r}: {unknown}")
        case_id = "|".join(ids)
        draw = int(hashlib.sha256(f"{seed}|{case_id}".encode()).hexdigest()[:13], 16) / 16 ** 13
        wrong = draw < error_rate
        if is_pair:
            answer, ours, theirs, break_type = _careful(*ids, row, partners, breaks)
            if wrong:        # a mistaken clerk gets "same trade or not" the wrong way round
                right_pair = ids[1] in partners[ids[0]]
                answer, ours, theirs, break_type = "not_same_trade" if right_pair else "same_trade", *ids, ""
        else:
            rid = ids[0]
            other = min(partners[rid]) if partners[rid] else ""
            ours, theirs = (rid, other) if source[rid] == "internal" else (other, rid)
            break_type = breaks.get(rid, "")
            if other:
                answer, break_type = "partner_is_other_record", ""
                if wrong:
                    answer, break_type = "real_break", "Missing"
                    ours, theirs = (rid, "") if source[rid] == "internal" else ("", rid)
            elif break_type:
                answer = "real_break"
                if wrong:
                    answer, break_type = "false_alarm", ""
            else:
                raise ValueError(f"the key gives {rid} no partner and no break")
        rows.append([case_id, ours, theirs, answer, break_type, "", "simulated", time, model_version])
    return pd.DataFrame(rows, columns=FEEDBACK_COLUMNS)
