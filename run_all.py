"""One command rebuilds every interim number and chart.

    python run_all.py            # uses the data on disk, or generates it (fixed seeds)
    python run_all.py --regen    # regenerate all data from the fixed seeds first

Writes results/interim_results.json, results/results_tables.md and results/figures/*.png.
Every number in the interim report and slides comes from this run. The locked test set is
generated and checksummed, but NOT scored: it is scored once, for the final report.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
warnings.filterwarnings("ignore")

from src.common.stats import cp_upper                          # noqa: E402
from src.ingest.readers import read_split                      # noqa: E402
from src.matcher.pipeline import Matcher, decide_model          # noqa: E402
from src.scorecard import figures                               # noqa: E402
from src.scorecard.metrics import (data_summary, diagnostics, score,  # noqa: E402
                                   wrong_match_examples)
from src.simulator.splits import ROBUSTNESS_SEEDS, SIM_ROOT, check_lock, generate  # noqa: E402

ALPHA = 0.001
OUT = REPO / "results"
MAIN = "Exact + LightGBM, stated limit"
TABLE_METHODS = ["Exact rules only", "Exact + tolerance rules",
                 "Exact + logistic regression, stated limit",
                 "Exact + LightGBM, plain 0.5 cut-off", MAIN]
NOT_ROUTED = "Exact + LightGBM, stated limit, held-out brokers not routed"
SEED_METHODS = TABLE_METHODS + [NOT_ROUTED]


def pct(x: float, dp: int = 1) -> str:
    return f"{100 * x:.{dp}f}%"


def main(regen: bool) -> None:
    t0 = time.time()
    OUT.mkdir(exist_ok=True)
    (OUT / "figures").mkdir(exist_ok=True)
    print("1/6  data: generating or loading the simulated splits ...")
    manifests = generate(force=regen)

    print("2/6  matcher: training, calibrating, choosing the stated-limit thresholds ...")
    M = Matcher().fit()

    print("3/6  scoring the validation split ...")
    pred = M.predict("valid", ALPHA)
    st = pred["stage"]
    valid = {name: score(m, s, "valid", alpha=ALPHA) for name, (m, s) in pred["methods"].items()}

    print("4/6  risk-coverage curves and threshold tables ...")
    grid = np.round(np.arange(0.30, 1.0001, 0.01), 2)
    held = set(pred["held_out_brokers"])
    curves = {}
    for kind in ("lgbm", "logreg"):
        rows = []
        for lam in grid:
            m, s = decide_model(st, pred["p"][kind], float(lam), held)
            a = score(m, s, "valid", alpha=ALPHA)["seen_brokers"]
            rows.append({"lambda": float(lam), "coverage": a["share_of_confirmations_auto_matched"],
                         "wrong": a["wrong_auto_matches"], "m": a["auto_matches"],
                         "wrong_share": a["wrong_share"], "upper95": a["wrong_share_upper95"]})
        curves[kind] = rows

    print("5/6  robustness: five fresh seeds ...")
    seeds, seeds_by_group = {}, {}
    for i, sd in enumerate(ROBUSTNESS_SEEDS, start=1):
        split = f"valid_s{i}"
        pr = M.predict(split, ALPHA)
        sc = {n: score(*pr["methods"][n], split, alpha=ALPHA) for n in SEED_METHODS}
        seeds[split] = {"seed": sd, **{n: sc[n]["all"] for n in SEED_METHODS}}
        seeds_by_group[split] = {n: {g: sc[n][g] for g in ("seen_brokers", "held_out_brokers")}
                                 for n in SEED_METHODS}

    print("6/6  data summaries, diagnostics, tables and figures ...")
    data = {}
    for split in ["train", "cal_fit", "cal_select", "valid"]:
        rep = st.ingest_report if split == "valid" else read_split(SIM_ROOT / split)[2]
        data[split] = data_summary(split, manifests[split], rep)
    test_man = manifests["test"]
    data["test"] = {"split": "test", "days": len(test_man["days"]), "first_day": test_man["days"][0],
                    "last_day": test_man["days"][-1], "true_trades": test_man["true_trades"],
                    "records_ours": test_man["records"]["ours"],
                    "records_theirs": test_man["records"]["theirs"],
                    "locked": True, "lock_checksums_match": check_lock(), "scored": False}

    results = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "alpha": ALPHA, "delta": 0.05, "mu": 0.05,
        "note": "All results are on SIMULATED data, validation split. The locked test set is not scored.",
        "data": data,
        "ingest_report_valid": st.ingest_report,
        "fit": M.fit_report,
        "valid": valid,
        "held_out_brokers": pred["held_out_brokers"],
        "seeds": seeds,
        "seeds_pooled": {n: {"auto_matches": sum(d[n]["auto_matches"] for d in seeds.values()),
                             "wrong": sum(d[n]["wrong_auto_matches"] for d in seeds.values()),
                             "upper95": cp_upper(sum(d[n]["wrong_auto_matches"] for d in seeds.values()),
                                                 sum(d[n]["auto_matches"] for d in seeds.values())),
                             "mean_share_auto": float(np.mean([d[n]["share_of_confirmations_auto_matched"]
                                                               for d in seeds.values()])),
                             "mean_share_person": float(np.mean([d[n]["share_sent_to_person"]
                                                                 for d in seeds.values()]))}
                         for n in SEED_METHODS},
        "seeds_pooled_by_group": {n: {g: pool_group(seeds_by_group, n, g)
                                      for g in ("seen_brokers", "held_out_brokers")}
                                  for n in SEED_METHODS},
        "seeds_by_group": seeds_by_group,
        "curves": curves,
        "threshold_table_lgbm_matches": M.threshold_tables[("lgbm", ALPHA)].to_dict("records"),
        "threshold_table_lgbm_pairs": M.threshold_tables_pair[("lgbm", ALPHA)].to_dict("records"),
        "threshold_table_logreg_matches": M.threshold_tables[("logreg", ALPHA)].to_dict("records"),
        "feature_importance_gain": {k: float(v) for k, v in M.feature_importance.items()},
        "diagnostics_valid": diagnostics(st, "valid"),
        "wrong_match_examples_valid": {n: wrong_match_examples(pred["methods"][n][0], "valid")
                                       for n in TABLE_METHODS},
        "calibration_valid": figures.calibration_points(M, st, "valid"),
        "runtime_seconds": None,
    }
    results["runtime_seconds"] = round(time.time() - t0, 1)
    (OUT / "interim_results.json").write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    write_tables(results)
    figures.make_all(results, OUT / "figures")
    print_summary(results)


def pool_group(by_group: dict, n: str, g: str) -> dict:
    """Pool the five seeds for one method and one broker group."""
    m = sum(d[n][g]["auto_matches"] for d in by_group.values())
    k = sum(d[n][g]["wrong_auto_matches"] for d in by_group.values())
    return {"auto_matches": m, "wrong": k, "upper95": cp_upper(k, m),
            "confirmations": sum(d[n][g]["confirmations"] for d in by_group.values()),
            "mean_share_auto": float(np.mean([d[n][g]["share_of_confirmations_auto_matched"]
                                              for d in by_group.values()])),
            "mean_share_person": float(np.mean([d[n][g]["share_sent_to_person"] for d in by_group.values()]))}


def write_tables(r: dict) -> None:
    L = ["# Interim results (simulated data, validation split)", "",
         f"Generated {r['generated_at']} by `python run_all.py`. Stated limit alpha = {r['alpha']} "
         f"(1 in 1,000 automatic matches), delta = {r['delta']}.", "",
         "## Matching: every method on the same validation days", "",
         "Matched automatically = matched clean + matched with differences. A plain field comparison after pairing "
         "decides which; a match with differences is flagged for triage.", "",
         "| Method | Matched automatically | of which clean | with differences | Wrong automatic matches | 95% upper bound | Within limit | Sent to a person | No partner (break queue) | Breaks hidden by a wrong match |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for n in TABLE_METHODS + ["Exact + LightGBM, stated limit, held-out brokers not routed",
                              "Exact + LightGBM, limit certified on all pairs (first version)"]:
        a = r["valid"][n]["all"]
        L.append(f"| {n} | {pct(a['share_of_confirmations_auto_matched'])} | {pct(a['share_matched_clean'])} | "
                 f"{pct(a['share_matched_with_differences'])} | {a['wrong_auto_matches']} of "
                 f"{a['auto_matches']:,} | {pct(a['wrong_share_upper95'], 3)} | "
                 f"{'yes' if a['within_limit'] else 'no'} | {pct(a['share_sent_to_person'])} | "
                 f"{pct(a['share_unpaired_to_break_queue'], 2)} | {a['planted_breaks_hidden_by_wrong_match']} |")
    for n in ["Exact + tolerance rules", MAIN]:
        b = r["valid"][n]["seen_brokers"]["break_outcomes"]
        L += ["", f"## Where each planted break ended up: {n}, seen brokers", "",
              "A break has passed as clean only if every record of the trade sits in a clean match.", "",
              "| Planted break | Trades | Matched with differences | Sent to a person | No partner (break queue) | Passed as clean |",
              "|---|---|---|---|---|---|"]
        for bt, v in sorted(b["by_type"].items(), key=lambda kv: -kv[1]["total"]):
            L.append(f"| {bt} | {v['total']:,} | {v['matched_with_differences']:,} | {v['sent_to_person']:,} | "
                     f"{v['break_queue']:,} | {v['passed_as_clean']:,} |")
        L.append(f"| Total | {b['planted_breaks']:,} | | | | {b['planted_breaks_passed_as_clean']:,} |")
        L.append("")
        L.append(f"Trades with no planted break that were flagged with differences (lookalikes for triage): "
                 f"{b['trades_without_break_flagged']:,} of {b['trades_without_break']:,}.")
    t0 = r["threshold_table_lgbm_matches"][0]
    L += ["", "## What the stated limit was certified on (calibration-selection days, threshold 0.50)", "",
          "| Automatic matches | Count | Wrong |", "|---|---|---|",
          f"| Exact rules | {t0['m_exact']:,} | {t0['k_exact']} |",
          f"| Model (after the doubt rule) | {t0['m_model']:,} | {t0['k_model']} |",
          f"| All automatic matches | {t0['m']:,} | {t0['k']} |", "",
          f"Clopper-Pearson upper bound at delta / 101: {pct(t0['upper'], 3)} (limit {pct(r['alpha'], 1)})."]
    L += ["", "## Seen brokers vs held-out brokers (LightGBM, stated limit)", "",
          "| Policy | Brokers | Matched automatically | Wrong | 95% upper bound |", "|---|---|---|---|---|"]
    for n, label in [(MAIN, "held-out brokers sent to a person"),
                     ("Exact + LightGBM, stated limit, held-out brokers not routed", "limit applied to held-out brokers too")]:
        for grp in ["seen_brokers", "held_out_brokers"]:
            a = r["valid"][n][grp]
            L.append(f"| {label} | {grp.replace('_', ' ')} | {pct(a['share_of_confirmations_auto_matched'])} | "
                     f"{a['wrong_auto_matches']} of {a['auto_matches']:,} | {pct(a['wrong_share_upper95'], 3)} |")
    L += ["", "## Robustness: five fresh seeds", "",
          "| Seed | Method | Matched automatically | Wrong | 95% upper bound |", "|---|---|---|---|---|"]
    for split, d in r["seeds"].items():
        for n in ["Exact + tolerance rules", MAIN]:
            a = d[n]
            L.append(f"| {d['seed']} | {n} | {pct(a['share_of_confirmations_auto_matched'])} | "
                     f"{a['wrong_auto_matches']} of {a['auto_matches']:,} | {pct(a['wrong_share_upper95'], 3)} |")
    L += ["", "## Five fresh seeds pooled, by broker group", "",
          "| Method | Brokers | Mean share matched automatically | Wrong | 95% upper bound |",
          "|---|---|---|---|---|"]
    for n in SEED_METHODS:
        for g in ("seen_brokers", "held_out_brokers"):
            a = r["seeds_pooled_by_group"][n][g]
            L.append(f"| {n} | {g.replace('_', ' ')} | {pct(a['mean_share_auto'])} | {a['wrong']} of "
                     f"{a['auto_matches']:,} | {pct(a['upper95'], 3)} |")
    (OUT / "results_tables.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def print_summary(r: dict) -> None:
    print("\n=== Interim results (simulated data, validation split) ===")
    for n in TABLE_METHODS:
        a = r["valid"][n]["all"]
        print(f"{n:45s} auto {pct(a['share_of_confirmations_auto_matched']):>6}  wrong "
              f"{a['wrong_auto_matches']:>2}/{a['auto_matches']:<6,} up95 {pct(a['wrong_share_upper95'], 3):>7}  "
              f"person {pct(a['share_sent_to_person']):>6}")
    print("thresholds:", r["fit"]["thresholds"])
    print("diagnostics:", r["diagnostics_valid"])
    print(f"locked test checksums match: {r['data']['test']['lock_checksums_match']} (not scored)")
    print(f"done in {r['runtime_seconds']} s -> results/interim_results.json, results/figures/")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--regen", action="store_true", help="regenerate all simulated data first")
    main(ap.parse_args().regen)
