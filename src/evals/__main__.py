"""python -m src.evals [--domains trades payouts] [--save-baseline]

One command: the same results table for every domain, then the pass rules. Exits 1 if any rule fails.
Needs the data: python run_all.py (trades, data/sim/) and python -m src.payoutsim --run eval (payouts).
Writes results/eval_results.json and results/eval_table.md; --save-baseline also writes
results/eval_baseline.json, the automation floor later runs are held to.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime

from .gates import baseline_of, check
from .harness import REPO, evaluate_domain, load_config, table_md

OUT = REPO / "results"
BASELINE = OUT / "eval_baseline.json"


def main(argv=None) -> int:
    cfg = load_config()
    ap = argparse.ArgumentParser()
    ap.add_argument("--domains", nargs="+", default=list(cfg["domains"]))
    ap.add_argument("--save-baseline", action="store_true")
    a = ap.parse_args(argv)
    t0 = time.time()
    results = {"generated_at": datetime.now().isoformat(timespec="seconds"), "alpha": cfg["alpha"],
               "delta": cfg["delta"], "split": cfg["split"],
               "note": "SIMULATED data, valid split. The locked test split is not scored; payout hold-outs are not named.",
               "domains": {}}
    for name in a.domains:
        print(f"evaluating {name} ...", flush=True)
        results["domains"][name] = evaluate_domain(name, cfg["domains"][name], cfg["alpha"], cfg["split"])
    baseline = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.exists() else None
    if a.save_baseline:
        baseline = baseline_of(results)
        BASELINE.write_bytes(json.dumps(baseline, indent=2).encode("utf-8"))
    gates = check(results, baseline, cfg["pass_rules"], cfg["alpha"])
    results["gates"] = gates
    results["all_passed"] = all(g["passed"] for g in gates)
    results["runtime_seconds"] = round(time.time() - t0, 1)
    OUT.mkdir(exist_ok=True)
    (OUT / "eval_results.json").write_bytes(json.dumps(results, indent=2, default=str).encode("utf-8"))
    md = ["# Eval harness: both domains on the shared engine (SIMULATED data, valid split)", "",
          f"Generated {results['generated_at']} by `python -m src.evals`. Stated limit alpha = {cfg['alpha']} "
          f"(1 in 1,000), delta = {cfg['delta']}. Main method: LightGBM with the stated limit; seen senders only.", "",
          table_md(results), "", "## Pass rules", "", "| Domain | Rule | Value | Limit | Result |", "|---|---|---|---|---|"]
    for g in gates:
        limit = "" if g["limit"] is None else f"{g['limit']:.6g}"
        note = f" ({g['note']})" if g["note"] else ""
        md.append(f"| {g['domain']} | {g['rule']} | {g['value']:.6g} | {limit} | {'PASS' if g['passed'] else 'FAIL'}{note} |")
    (OUT / "eval_table.md").write_bytes(("\n".join(md) + "\n").encode("utf-8"))
    print("\n" + table_md(results) + "\n")
    for g in gates:
        lim = "" if g["limit"] is None else f" (limit {g['limit']:.6g})"
        print(f"[{'PASS' if g['passed'] else 'FAIL'}] {g['domain']}: {g['rule']} = {g['value']:.6g}{lim}"
              + (f"  {g['note']}" if g["note"] else ""))
    print("\nALL RULES PASSED" if results["all_passed"] else "\nSOME RULES FAILED")
    return 0 if results["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
