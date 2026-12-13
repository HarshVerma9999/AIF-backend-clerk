"""The three held-out rows for the final test (task Y3): counterparties, layouts, break type.

Reads which values were held out from key/held_out.json, which only the scorecard opens. The result
holds counts only, never the held-out names.
"""
from __future__ import annotations

import json

import pandas as pd

from src.common.stats import cp_upper

from . import labels
from .metrics import OUTCOMES, break_outcomes
from .swaps import interchangeable_swaps


def holdout_rows(matches: pd.DataFrame, status: pd.DataFrame, run: str, split: str, final: bool = False) -> dict:
    key = labels.load_stage3_key(run, split, "evaluate", final)
    key_dir = labels._stage3_dir(run, split) / "key"
    held = json.loads((key_dir / "held_out.json").read_text(encoding="utf-8"))
    notes = pd.read_csv(key_dir / "note_key.csv", dtype=str)
    layout = key["note_id"].map(dict(zip(notes["note_id"], notes["layout_id"])))
    right = labels.label_pairs_stage3(matches, run, split, purpose="evaluate", final=final).to_numpy() == 1
    wrong_ids = set(matches.loc[~right, "theirs_id"])
    swap_ids = set(matches.loc[interchangeable_swaps(matches, ~right, run, split, final), "theirs_id"])
    matched = set(matches["theirs_id"])
    state = status.drop_duplicates("record_id").set_index("record_id")["status"]

    def confirmations(ids: set) -> dict:
        """What happened to the counterparty's records in this group."""
        n, k = len(ids & matched), len(ids & wrong_ids)
        s = state.reindex(sorted(ids))
        return {"confirmations": len(ids), "auto_matches": n, "wrong_auto_matches": k,
                "wrong_of_which_interchangeable_swaps": len(ids & swap_ids),
                "wrong_share_upper95": cp_upper(k, n) if n else None,
                "sent_to_person": int((s == "not_sure").sum()), "unpaired": int((s == "unpaired").sum())}

    theirs = key[key["source"] == "counterparty"]
    lay = layout[theirs.index]
    planted = key[(key["break_type"] != "") & (key["break_type"] == held.get("break_type"))]
    of_type = key[key["trade_id"].isin(set(planted["trade_id"]))]
    outcome = {o: 0 for o in OUTCOMES} | {"total": 0}
    if len(of_type):
        k = pd.DataFrame({"record_id": of_type["record_id"], "true_trade_id": of_type["trade_id"],
                          "break_type": held["break_type"], "held_out_broker": False})
        outcome = break_outcomes(matches, status, k)["all"]["by_type"][held["break_type"]]
    return {
        "counterparties": confirmations(set(theirs.loc[theirs["counterparty_id"].isin(held["counterparties"]),
                                                       "record_id"])),
        "layouts": confirmations(set(theirs.loc[lay.isin(held["layouts"]), "record_id"])),
        "break_type": outcome,
    }
