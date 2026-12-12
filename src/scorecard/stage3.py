"""The scorecard for Stage 3 data. Owner: Yash Petkar (evaluation design); added for A2, Yash reviews.

Same measures as the trade scorecard (src/scorecard/metrics.py), from the Stage 3 answer key, which
only the scorecard opens (src/scorecard/labels.py):
  * wrong automatic matches: count, share and the exact 95% Clopper-Pearson upper bound, against the limit,
    and beside the count, of which interchangeable swaps (src/scorecard/swaps.py; they stay in the count)
  * how much was decided automatically, sent to a person, or left unpaired (break queue)
  * matched clean against matched with differences, and where every planted break ended up

A split can be scored in part (records=): the validate part is the second half of the cal split.
The held-out counterparties are not reported here; the one final run on the test split does that (Y3).
"""
from __future__ import annotations

import pandas as pd

from src.common.stats import cp_upper
from src.scorecard.labels import label_pairs_stage3, load_stage3_key
from src.scorecard.metrics import break_outcomes
from src.scorecard.swaps import interchangeable_swaps


def score_stage3(matches: pd.DataFrame, status: pd.DataFrame, run: str, split: str, records=None,
                 final: bool = False, alpha: float = 0.001) -> dict:
    """matches: ours_id, theirs_id, stage (and differences). status: record_id, source, status."""
    right = label_pairs_stage3(matches, run, split, purpose="evaluate", final=final).to_numpy() == 1
    m = matches.assign(wrong=~right)
    th = status[status["source"] == "theirs"]
    k, n, nt = int(m["wrong"].sum()), int(len(m)), max(1, len(th))
    out = {
        "auto_matches": n, "wrong_auto_matches": k,
        "wrong_of_which_interchangeable_swaps": int(interchangeable_swaps(m, m["wrong"], run, split, final).sum()),
        "wrong_share": (k / n) if n else 0.0, "wrong_share_upper95": cp_upper(k, n),
        "within_limit": cp_upper(k, n) <= alpha if n else True,
        "confirmations": int(len(th)),
        "share_of_confirmations_auto_matched": n / nt,
        "share_matched_by_exact_rules": int((m["stage"] == "exact").sum()) / nt,
        "share_sent_to_person": float((th["status"] == "not_sure").mean()) if len(th) else 0.0,
        "share_unpaired_to_break_queue": float((th["status"] == "unpaired").mean()) if len(th) else 0.0,
        "wrong_by_stage": m.groupby("stage")["wrong"].sum().astype(int).to_dict(),
    }
    if "differences" in m.columns:
        n_diff = int((m["differences"] != "").sum())
        key = load_stage3_key(run, split, "evaluate", final)
        if records is not None:
            key = key[key["record_id"].isin(set(records))]
        key = pd.DataFrame({"record_id": key["record_id"], "true_trade_id": key["trade_id"],
                            "break_type": key["break_type"], "held_out_broker": False})
        bo = break_outcomes(m, status, key)["all"]
        out |= {"matched_clean": n - n_diff, "matched_with_differences": n_diff,
                "share_matched_clean": (n - n_diff) / nt, "share_matched_with_differences": n_diff / nt,
                "planted_breaks": bo["planted_breaks"],
                "planted_breaks_passed_as_clean": bo["planted_breaks_passed_as_clean"],
                "trades_without_break_flagged": bo["trades_without_break_flagged"],
                "break_outcomes_by_type": bo["by_type"]}
    return out
