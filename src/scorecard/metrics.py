"""The automatic scorecard. Owner: Yash Petkar (evaluation design).

It takes the matcher's decisions and the answer key and reports, for every method:
  * wrong automatic matches: count, share, and the exact 95% Clopper-Pearson upper bound
  * how much was decided automatically, sent to a person, or left unpaired (break queue)
  * whether any planted break was hidden by a wrong match
  * how many automatic matches are clean and how many are matched with differences
  * where every planted break ended up, and how many passed as clean matches
  * the same split by brokers seen in training and brokers held out
"""
from __future__ import annotations

import pandas as pd

from src.common.stats import cp_upper
from src.scorecard.labels import load_key


def _truth(split: str, final: bool = False):
    key = load_key(split, "evaluate", final)
    tt = dict(zip(key["record_id"], key["true_trade_id"]))
    brk = key.drop_duplicates("true_trade_id").set_index("true_trade_id")["break_type"]
    return key, tt, brk


def true_pair_trades(key: pd.DataFrame) -> set[int]:
    """Trades that exist on both sides (so a correct automatic match is possible)."""
    sides = key.groupby("true_trade_id")["source"].nunique()
    return set(sides[sides == 2].index)


OUTCOMES = ["matched_with_differences", "sent_to_person", "break_queue", "passed_as_clean"]


def break_outcomes(matches: pd.DataFrame, status: pd.DataFrame, key: pd.DataFrame) -> dict:
    """Where each trade ended up, by planted break type, for seen and held-out brokers.

    A trade's records are each: in a clean match, in a match with differences, sent to a
    person, or left without a partner. A planted break has passed as clean only if every
    record of the trade sits in a clean match: nobody would look at it again. Otherwise the
    trade counts under the first of OUTCOMES that any of its records reached."""
    diff = pd.concat([pd.Series(matches["differences"].values, index=matches["ours_id"].values),
                      pd.Series(matches["differences"].values, index=matches["theirs_id"].values)])
    diff = diff[~diff.index.duplicated()]
    st = status.drop_duplicates("record_id").set_index("record_id")["status"]
    k = key[["record_id", "true_trade_id", "break_type", "held_out_broker"]].copy()
    in_match = k["record_id"].map(diff)
    k["state"] = k["record_id"].map(st).map({"not_sure": "sent_to_person", "unpaired": "break_queue"})
    k.loc[in_match.notna(), "state"] = in_match[in_match.notna()].map(
        lambda d: "matched_with_differences" if d else "passed_as_clean")
    k["rank"] = k["state"].map({o: i for i, o in enumerate(OUTCOMES)})
    trades = k.groupby("true_trade_id").agg(break_type=("break_type", "first"),
                                            held_out=("held_out_broker", "first"), rank=("rank", "min"))
    trades["outcome"] = trades["rank"].map(dict(enumerate(OUTCOMES)))

    def table(tr: pd.DataFrame) -> dict:
        planted = tr[tr["break_type"] != ""]
        by_type = {bt: {o: int((g["outcome"] == o).sum()) for o in OUTCOMES} | {"total": int(len(g))}
                   for bt, g in planted.groupby("break_type")}
        clean = tr[tr["break_type"] == ""]
        return {"by_type": by_type, "planted_breaks": int(len(planted)),
                "planted_breaks_passed_as_clean": int((planted["outcome"] == "passed_as_clean").sum()),
                "trades_without_break": int(len(clean)),
                "trades_without_break_flagged": int((clean["outcome"] == "matched_with_differences").sum())}

    return {"all": table(trades), "seen_brokers": table(trades[~trades["held_out"]]),
            "held_out_brokers": table(trades[trades["held_out"]])}


def score(matches: pd.DataFrame, status: pd.DataFrame, split: str, final: bool = False,
          alpha: float = 0.001) -> dict:
    """matches: ours_id, theirs_id, stage (and differences, when the field comparison ran).
    status: record_id, source, status."""
    key, tt, brk = _truth(split, final)
    held = dict(zip(key["record_id"], key["held_out_broker"]))
    m = matches.copy()
    m["t_o"] = m["ours_id"].map(tt)
    m["t_t"] = m["theirs_id"].map(tt)
    m["wrong"] = m["t_o"] != m["t_t"]
    m["held_out"] = m["theirs_id"].map(held)
    m["hides_break"] = m["wrong"] & (m["t_o"].map(brk).ne("") | m["t_t"].map(brk).ne(""))
    th = status[status["source"] == "theirs"]
    n_theirs = len(th)
    pairs = true_pair_trades(key)
    found = set(m.loc[~m["wrong"], "t_t"])

    def block(mm: pd.DataFrame, st: pd.DataFrame, n_true: int) -> dict:
        k, n = int(mm["wrong"].sum()), int(len(mm))
        nt = max(1, len(st))
        compared = {}
        if "differences" in mm.columns:
            n_diff = int((mm["differences"] != "").sum())
            compared = {"matched_clean": n - n_diff, "matched_with_differences": n_diff,
                        "share_matched_clean": (n - n_diff) / nt,
                        "share_matched_with_differences": n_diff / nt}
        return {
            **compared,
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

    th_held = th["record_id"].map(held)
    held_trades = set(key.loc[key["held_out_broker"], "true_trade_id"]) & pairs
    out = {
        "all": block(m, th, len(pairs)),
        "seen_brokers": block(m[~m["held_out"]], th[~th_held], len(pairs - held_trades)),
        "held_out_brokers": block(m[m["held_out"]], th[th_held], len(held_trades)),
        "by_stage": m.groupby("stage")["wrong"].agg(["count", "sum"]).astype(int)
                     .rename(columns={"count": "matches", "sum": "wrong"}).to_dict("index"),
        "n_confirmations": n_theirs,
        "n_true_pairs": len(pairs),
    }
    if "differences" in m.columns:
        for grp, table in break_outcomes(m, status, key).items():
            out[grp]["break_outcomes"] = table
    return out


def diagnostics(stage, split: str) -> dict:
    """Checks on the steps before the model: name-to-ISIN resolution and blocking recall."""
    key = load_key(split, "evaluate").rename(columns={"copy": "copy_kind"})
    orig = key[key["copy_kind"] == "original"]
    po = orig[orig["source"] == "ours"].set_index("true_trade_id")["record_id"]
    pt = orig[orig["source"] == "theirs"].set_index("true_trade_id")["record_id"]
    pairs = pd.DataFrame({"ours": po, "theirs": pt}).dropna()
    o_isin = dict(zip(stage.o["record_id"], stage.o["isin"]))
    t_isin = dict(zip(stage.t["record_id"], stage.t["isin"]))
    named = set(stage.t.loc[stage.t["instrument_desc"].ne("") & stage.t["file_name"].str.contains("avis"),
                            "record_id"])
    pn = pairs[pairs["theirs"].isin(named)]
    left = set(stage.t["record_id"]) - set(stage.exact["theirs_id"])
    lp = pairs[pairs["theirs"].isin(left)]
    cand = set(zip(stage.cand["ours_id"], stage.cand["theirs_id"]))
    hit = sum((o, t) in cand for o, t in zip(lp["ours"], lp["theirs"]))
    return {
        "records_with_name_only": int(len(pn)),
        "name_to_isin_accuracy": float((pn["theirs"].map(t_isin) == pn["ours"].map(o_isin)).mean()) if len(pn) else None,
        "leftover_true_pairs": int(len(lp)),
        "blocking_recall": hit / max(1, len(lp)),
        "candidate_pairs": int(len(stage.cand)),
        "exact_matches": int(len(stage.exact)),
    }


def wrong_match_examples(matches: pd.DataFrame, split: str, limit: int = 5) -> list[dict]:
    key = load_key(split, "evaluate")
    tt = dict(zip(key["record_id"], key["true_trade_id"]))
    info = key.set_index("record_id")
    w = matches[matches["ours_id"].map(tt) != matches["theirs_id"].map(tt)].head(limit)
    out = []
    for _, r in w.iterrows():
        o, t = info.loc[r["ours_id"]], info.loc[r["theirs_id"]]
        out.append({"stage": r["stage"], "ours_trade_break": o["break_type"] or "none",
                    "ours_detail": o["break_detail"], "theirs_trade_break": t["break_type"] or "none",
                    "theirs_detail": t["break_detail"]})
    return out


def data_summary(split: str, manifest: dict, ingest_report: list[dict], final: bool = False) -> dict:
    key, _, _ = _truth(split, final) if split not in {"train", "cal_fit", "cal_select"} else (
        load_key(split, "train"), None, None)
    return {
        "split": split,
        "days": len(manifest["days"]),
        "first_day": manifest["days"][0], "last_day": manifest["days"][-1],
        "true_trades": manifest["true_trades"],
        "records_ours": manifest["records"]["ours"],
        "records_theirs": manifest["records"]["theirs"],
        "breaks_by_type": manifest["breaks_by_type"],
        "lookalikes": manifest["lookalikes_on_broker_side"],
        "brokers": manifest["brokers"],
        "files": len(manifest["files"]),
        "fix_messages_rejected": int(sum(r["rejected"] for r in ingest_report)),
        "true_pairs": len(true_pair_trades(key)),
    }
