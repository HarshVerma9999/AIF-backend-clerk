"""The scorecard for the payout domain. Owner: Yash Petkar (evaluation design).

Same measures as the trade scorecard (src/scorecard/metrics.py), from the payout answer key:
  * wrong automatic matches (a partner line matched to a transfer it does not pay): count, share and
    the exact 95% Clopper-Pearson upper bound, against the stated limit
  * how much was decided automatically, sent to a person, or left unpaired
  * whether any planted break was hidden by a wrong match
  * seen against held-out partners (the held-out partner is never named here)
and for settlement batches (many-to-one): batches matched automatically, planted batch-total breaks
caught, and batch breaks wrongly passed as matched, with the same upper bound.
"""
from __future__ import annotations

import json

import pandas as pd

from src.common.stats import cp_upper
from src.scorecard.labels import PAYOUT_ROOT, load_payout_key


def _held_partners(run: str) -> set:
    """Partners whose report layout is held out (from key/, which only the scorecard opens)."""
    key_dir = PAYOUT_ROOT / run / "key"
    held = json.loads((key_dir / "held_out.json").read_text(encoding="utf-8")).get("layouts") or []
    files = pd.read_csv(key_dir / "file_key.csv", dtype=str, keep_default_na=False)
    return set(files.loc[files["layout_id"].isin(held), "partner_id"])


def score_payouts(matches: pd.DataFrame, status: pd.DataFrame, run: str, split: str, final: bool = False,
                  alpha: float = 0.001) -> dict:
    """matches: ours_id, theirs_id, stage. status: record_id, source, status."""
    key = load_payout_key(run, split, "evaluate", final)
    key = key[key["source"] != "bank"]
    tt = dict(zip(key["record_id"], key["our_ref"]))
    ledger = key[key["source"] == "ours"]
    brk = dict(zip(ledger["our_ref"], ledger["break_type"]))
    held_p = _held_partners(run)
    held = {r: p in held_p for r, p in zip(key["record_id"], key["partner_id"])}
    m = matches.copy()
    m["t_o"] = m["ours_id"].map(tt)
    m["t_t"] = m["theirs_id"].map(tt)
    m["wrong"] = m["t_o"] != m["t_t"]
    m["held_out"] = m["theirs_id"].map(held).fillna(False).astype(bool)
    m["hides_break"] = m["wrong"] & (m["t_o"].map(brk).fillna("").ne("") | m["t_t"].map(brk).fillna("").ne(""))
    th = status[status["source"] == "theirs"]
    paid = set(key.loc[key["source"] == "partner", "our_ref"])
    pairs = set(ledger["our_ref"]) & paid           # transfers on both sides
    found = set(m.loc[~m["wrong"], "t_t"])

    def block(mm: pd.DataFrame, st: pd.DataFrame, n_true: int) -> dict:
        k, n = int(mm["wrong"].sum()), int(len(mm))
        nt = max(1, len(st))
        return {
            "auto_matches": n, "wrong_auto_matches": k,
            "wrong_share": (k / n) if n else 0.0, "wrong_share_upper95": cp_upper(k, n),
            "within_limit": cp_upper(k, n) <= alpha if n else True,
            "share_of_confirmations_auto_matched": n / nt,
            "share_matched_by_exact_rules": int((mm["stage"] == "exact").sum()) / nt,
            "share_matched_after_exact": int((mm["stage"] != "exact").sum()) / nt,
            "confirmations": int(len(st)),
            "share_sent_to_person": float((st["status"] == "not_sure").mean()) if len(st) else 0.0,
            "share_unpaired_to_break_queue": float((st["status"] == "unpaired").mean()) if len(st) else 0.0,
            "true_pairs_found_automatically": len(found & set(mm.loc[~mm["wrong"], "t_t"])) / max(1, n_true),
            "planted_breaks_hidden_by_wrong_match": int(mm["hides_break"].sum()),
        }

    th_held = th["record_id"].map(held).fillna(False).astype(bool)
    held_pairs = {r for r in pairs if r in {tt[x] for x, h in held.items() if h}}
    return {
        "all": block(m, th, len(pairs)),
        "seen_partners": block(m[~m["held_out"]], th[~th_held], len(pairs - held_pairs)),
        "held_out_partners": block(m[m["held_out"]], th[th_held], len(held_pairs)),
        "by_stage": m.groupby("stage")["wrong"].agg(["count", "sum"]).astype(int)
                     .rename(columns={"count": "matches", "sum": "wrong"}).to_dict("index"),
        "n_confirmations": int(len(th)),
        "n_true_pairs": len(pairs),
    }


def score_batches(decisions: pd.DataFrame, run: str, split: str, final: bool = False, alpha: float = 0.001) -> dict:
    """decisions: one_id, status (matched / break / unpaired), from the many-to-one matcher."""
    key = load_payout_key(run, split, "evaluate", final)
    bt = dict(zip(key["record_id"], key["break_type"]))
    d = decisions.assign(planted=decisions["one_id"].map(bt).fillna("").eq("BatchTotal"))
    auto = d[d["status"] == "matched"]
    k, n = int(auto["planted"].sum()), int(len(auto))
    return {
        "batches": int(len(d)), "auto_matched": n, "share_auto_matched": n / max(1, len(d)),
        "wrong_auto_matches": k, "wrong_share_upper95": cp_upper(k, n), "within_limit": cp_upper(k, n) <= alpha if n else True,
        "planted_batch_breaks": int(d["planted"].sum()),
        "planted_breaks_caught": int((d["planted"] & (d["status"] == "break")).sum()),
        "flagged_without_planted_break": int((~d["planted"] & (d["status"] != "matched")).sum()),
        "unpaired": int((d["status"] == "unpaired").sum()),
    }
