"""Field accuracy of the PDF contract-note reader against what was printed. Owner: Yash Petkar.

    python -m src.scorecard.reader --run trial        (also trial_hard, or any data/notegen/<run>)

Truth for a note is the counterparty's own fills (counterparty/fills.csv), the rows the PDF was drawn
from; the layout of each note comes from key/note_key.csv, which only the scorecard opens. Rows are
paired by venue trade id, then in printed order. For each field:

  rows      lines the counterparty printed on the notes read
  read      of those, lines where the reader gave a value
  correct   lines where the value equals the truth (numbers as numbers; prices in major units)
  accuracy  correct / rows      (a field the layout does not print counts as missed)
  precision correct / read      (how often a value the reader gives is right: a wrong value is worse than a blank)

The split of each note is not shown, so the result names no held-out layout. The reader is not trained,
so no split is used to fit anything. Writes results/reader_accuracy_<run>.json and .md.
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
FIELDS = ["note_id", "counterparty_id", "account_ref", "trade_date", "order_id", "venue_trade_id",
          "execution_time_utc", "venue_mic", "isin", "side", "quantity", "price", "gross_consideration_signed",
          "commission_amount", "settlement_currency", "intended_settlement_date", "order_type",
          "place_of_settlement", "deliverer_participant_id", "receiver_participant_id", "trading_capacity",
          "own_group_counterparty"]
NUMERIC = {"quantity", "gross_consideration_signed", "commission_amount"}


def _dec(v) -> Decimal | None:
    try:
        return Decimal(str(v).strip())
    except (InvalidOperation, ValueError):
        return None


def major_price(price, unit) -> Decimal | None:
    p = _dec(price)
    if p is None:
        return None
    return p / 100 if str(unit) == "MINOR" else p


def same(field: str, truth: pd.Series, read: pd.Series) -> bool:
    if field == "price":
        a, b = major_price(truth["price"], truth["price_unit"]), major_price(read["price"], read["price_unit"])
        return a is not None and b is not None and a == b
    a, b = str(truth[field]).strip(), str(read[field]).strip()
    if field in NUMERIC:
        return _dec(a) is not None and _dec(a) == _dec(b)
    if field == "execution_time_utc":
        return bool(a) and bool(b) and pd.Timestamp(a) == pd.Timestamp(b)
    return a == b


def pair_rows(truth: pd.DataFrame, read: pd.DataFrame) -> list[tuple[int, int | None]]:
    """(truth index, read index or None): by venue trade id where it is printed, then in order."""
    pairs, used = [], set()
    by_vt = {v: i for i, v in read["venue_trade_id"].items() if v}
    left = []
    for ti, vt in truth["venue_trade_id"].items():
        ri = by_vt.get(vt) if vt else None
        if ri is not None and ri not in used:
            pairs.append((ti, ri))
            used.add(ri)
        else:
            left.append(ti)
    # without a venue trade id (blank on the harder profiles), pair the lines that agree on the most fields
    rest = [i for i in read.index if i not in used]
    keys = ["execution_time_utc", "quantity", "gross_consideration_signed", "order_id", "isin", "side"]
    agree = sorted(((sum(same(k, truth.loc[ti], read.loc[ri]) for k in keys), ti, ri) for ti in left for ri in rest),
                   key=lambda x: (-x[0], x[1], x[2]))
    done_t, done_r = set(), set()
    for _, ti, ri in agree:
        if ti not in done_t and ri not in done_r:
            pairs.append((ti, ri))
            done_t.add(ti)
            done_r.add(ri)
    pairs += [(ti, None) for ti in left if ti not in done_t]
    return pairs


def score(run_dir: Path, fills: pd.DataFrame, report: list[dict]) -> dict:
    truth_all = pd.read_csv(run_dir / "counterparty" / "fills.csv", dtype=str, keep_default_na=False)
    layout_of = pd.read_csv(run_dir / "key" / "note_key.csv", dtype=str).set_index("note_id")["layout_id"]
    read_notes = [r["file"][:-4] for r in report]
    counts: dict[str, dict] = {}
    rows_out = {"truth_lines": 0, "lines_read": int(len(fills)), "lines_paired": 0}
    by_layout: dict[str, dict] = {}
    for nid in read_notes:
        lay = layout_of[nid]
        t = truth_all[truth_all.note_id == nid].reset_index(drop=True)
        r = fills[fills.note_id == nid].reset_index(drop=True) if len(fills) else fills
        rows_out["truth_lines"] += len(t)
        L = by_layout.setdefault(lay, {"notes": 0, "lines": 0, "cells": 0, "correct": 0, "wrong": 0})
        L["notes"] += 1
        L["lines"] += len(t)
        for ti, ri in pair_rows(t, r) if len(r) else [(i, None) for i in t.index]:
            rows_out["lines_paired"] += ri is not None
            for f in FIELDS:
                c = counts.setdefault(f, {"rows": 0, "read": 0, "correct": 0})
                c["rows"] += 1
                L["cells"] += 1
                if ri is None or not str(r.at[ri, f]).strip():
                    continue
                c["read"] += 1
                ok = same(f, t.loc[ti], r.loc[ri])
                c["correct"] += ok
                L["correct"] += ok
                L["wrong"] += not ok
    for c in counts.values():
        c["accuracy"] = round(c["correct"] / c["rows"], 4) if c["rows"] else None
        c["precision"] = round(c["correct"] / c["read"], 4) if c["read"] else None
    for L in by_layout.values():
        L["accuracy"] = round(L["correct"] / L["cells"], 4) if L["cells"] else None
    printed = [f for f, c in counts.items() if c["read"]]
    tot = {k: sum(counts[f][k] for f in printed) for k in ("rows", "read", "correct")}
    return {"notes": len(read_notes), "rejected_notes": sum(r["rejected"] for r in report), **rows_out,
            "fields": counts, "by_layout": dict(sorted(by_layout.items())),
            "overall_printed_fields": tot | {"accuracy": round(tot["correct"] / tot["rows"], 4) if tot["rows"] else None,
                                             "precision": round(tot["correct"] / tot["read"], 4) if tot["read"] else None},
            "never_read": [f for f, c in counts.items() if not c["read"]]}


def table(res: dict) -> str:
    lines = [f"# PDF reader accuracy: {res['path']} path, run `{res['run']}`", "",
             f"Generated {res['generated']} by `python -m src.scorecard.reader --run {res['run']}`"
             f" ({res['seconds']:.0f} s). Simulated contract notes; truth is the counterparty's own fills file.", "",
             f"- Notes read: {res['notes']} ({res['rejected_notes']} rejected); execution lines: "
             f"{res['truth_lines']} printed, {res['lines_read']} read, {res['lines_paired']} paired.",
             f"- All scored fields (a blank counts as missed): accuracy {res['overall_printed_fields']['accuracy']:.2%}, "
             f"precision {res['overall_printed_fields']['precision']:.2%} (share of values given that are right).",
             f"- Never read (not on the PDF per line): {', '.join(res['never_read']) or 'none'}.", "",
             "| Field | Lines | Read | Correct | Accuracy | Precision |", "|---|---:|---:|---:|---:|---:|"]
    for f, c in res["fields"].items():
        acc = "–" if c["accuracy"] is None else f"{c['accuracy']:.2%}"
        pre = "–" if c["precision"] is None else f"{c['precision']:.2%}"
        lines.append(f"| {f} | {c['rows']} | {c['read']} | {c['correct']} | {acc} | {pre} |")
    lines += ["", "| Layout | Notes | Lines | Wrong values | Accuracy (all fields) |", "|---|---:|---:|---:|---:|"]
    for lay, L in res["by_layout"].items():
        lines.append(f"| {lay} | {L['notes']} | {L['lines']} | {L['wrong']} | {L['accuracy']:.2%} |")
    return "\n".join(lines) + "\n"


def main(run: str) -> dict:
    from src.docreader.contract_notes import read_folder
    run_dir = REPO / "data" / "notegen" / run
    t0 = time.perf_counter()
    fills, report = read_folder(run_dir / "pdf")
    res = {"generated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "run": run, "path": "templates",
           "data": "simulated", **score(run_dir, fills, report)}
    res["seconds"] = time.perf_counter() - t0
    out = REPO / "results" / f"reader_accuracy_{run}.json"
    out.write_text(json.dumps(res, indent=2), encoding="utf-8", newline="\n")
    out.with_suffix(".md").write_text(table(res), encoding="utf-8", newline="\n")
    print(table(res))
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", default="trial")
    main(ap.parse_args().run)
