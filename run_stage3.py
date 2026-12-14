"""Stage 3 matcher run (A2), on SIMULATED data. The test split is not touched.

    python run_stage3.py --run trial --profile hard   # reads data/notegen/trial_hard/ (easy: trial/)
    python run_stage3.py --run full --profile hard    # once the hard pack is shared (L2)

Trains on the run's fit and calibrate parts, chooses the stated-limit threshold on the select part
(fixed-sequence, wide grid, exact-rule matches counted), and compares three methods on the validate
part: exact rules; exact + tolerance rules; exact + LightGBM with the stated limit and the doubt rule.

Writes
  results/stage3_<profile>.json              every number below (committed; stage3_<run>_<profile> for a run other than trial)
  results/stage3_triage_<profile>.json       triage of the validate part's cases against the rules (committed)
  data/out/<run>/<profile>/matches.csv       } the files the dashboard, the safety net and the
  data/out/<run>/<profile>/status.csv        } learning job read (MASTER_INSTRUCTIONS 4b), for the
  data/out/<run>/<profile>/candidates.csv    } validate part; git-ignored
  data/out/<run>/<profile>/model.json        }
"""
from __future__ import annotations

import argparse
import math
import json
import sys
import time
import warnings
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
warnings.filterwarnings("ignore")

from run_m2 import triage_report  # noqa: E402
from src.common.stats import cp_upper  # noqa: E402
from src.matcher.pipeline import unique_above  # noqa: E402
from src.matcher.stage3 import ALPHAS, GRID, METHODS, PROFILES, data_run, fit, predict  # noqa: E402
from src.scorecard.stage3 import score_stage3  # noqa: E402

PART_OF = {"train": "fit", "cal_fit": "calibrate", "cal_select": "select", "valid": "validate"}
KEY_SPLIT = {"train": "train", "cal_fit": "train", "cal_select": "cal", "valid": "cal"}


def limit_report(M) -> dict:
    """Per alpha: the threshold chosen, and whether the limit binds (a threshold above the grid floor)."""
    out = {}
    for a in ALPHAS:
        lam, table = M.thresholds[("lgbm", a)], M.threshold_tables[("lgbm", a)]
        last = table.iloc[-1]          # fixed-sequence stops at the first failure: the loosest threshold tested
        out[str(a)] = {
            "threshold": lam, "grid_floor": float(GRID.min()),
            "certified": lam is not None, "binds": lam is not None and lam > float(GRID.min()),
            "loosest_tested": {"threshold": float(last["lambda"]), "auto_matches": int(last["m"]), "wrong": int(last["k"]),
                               "upper95": float(last["upper"]), "exact_matches": int(last["m_exact"]),
                               "model_matches": int(last["m_model"])},
            "zero_wrong_matches_needed_to_certify": _needed(a),
        }
    return out


def _needed(alpha: float, delta: float = 0.05) -> int:
    """How many automatic matches, all right, certify alpha: with 0 wrong in n the exact one-sided upper
    bound is 1 - delta**(1/n), so n = ceil(ln delta / ln(1 - alpha)) (2,995 for 1 in 1,000)."""
    n = math.ceil(math.log(delta) / math.log(1 - alpha))
    assert cp_upper(0, n, 1 - delta) <= alpha < cp_upper(0, n - 1, 1 - delta)
    return n


def write_outputs(pred: dict, run: str, profile: str) -> Path:
    """The 4b files the dashboard, the safety net and the learning job read."""
    out_dir = REPO / "data" / "out" / run / profile
    out_dir.mkdir(parents=True, exist_ok=True)
    m = pred["matches"][["ours_id", "theirs_id", "stage", "score", "differences"]]
    m = m.assign(stage=m["stage"].where(m["stage"] == "exact", "model"))   # 4b: exact or model (the safety net reads it)
    m.to_csv(out_dir / "matches.csv", index=False)
    pred["status"][["record_id", "source", "status", "reason"]].to_csv(out_dir / "status.csv", index=False)
    pred["candidates"].to_csv(out_dir / "candidates.csv", index=False)
    (out_dir / "model.json").write_text(json.dumps(pred["model"], indent=2), encoding="utf-8")
    return out_dir


def main(run: str, profile: str) -> None:
    t0 = time.time()
    folder = data_run(run, profile)
    print(f"1/5  fitting on data/notegen/{folder}/ (fit, calibrate, select parts) ...")
    M = fit(folder)
    print("     thresholds:", M.fit_report["thresholds"])

    print("2/5  deciding the validate part ...")
    pred = predict(folder, "valid", 0.001, matcher=M)
    st = pred["stage"]
    records = set(st.o["record_id"]) | set(st.t["record_id"])

    print("3/5  scoring the three methods (validate part of the cal split) ...")
    methods = {n: score_stage3(m, s, folder, "cal", records=records, alpha=0.001) for n, (m, s) in pred["methods"].items()}
    lam = M.thresholds[("lgbm", 0.001)]
    p = pred["candidates"]["score"].to_numpy()
    at_lam = int(unique_above(st.cand, p, lam).sum()) if lam is not None else 0

    print("4/5  writing the output files ...")
    out_dir = write_outputs(pred, run, profile)

    parts = {PART_OF[s]: {"ours": int(len(M.domain.stage(s).o)), "theirs": int(len(M.domain.stage(s).t)),
                          "exact_matches": int(len(M.domain.stage(s).exact)),
                          "candidate_pairs": int(len(M.domain.stage(s).cand)), "key_split": KEY_SPLIT[s]}
             for s in PART_OF}
    res = {
        "note": "SIMULATED data. Validate part = second half of the cal split's days. The test split is not scored.",
        "run": run, "profile": profile, "data_folder": f"data/notegen/{folder}", "alpha": 0.001, "delta": 0.05,
        "parts": parts,
        "fit": M.fit_report,
        "limit": limit_report(M),
        "model_matches_on_validate_at_threshold": at_lam,
        "validate": {n: methods[n] for n in METHODS},
        "status_reasons_validate": pred["status"].groupby(["source", "status", "reason"]).size()
                                     .rename("records").reset_index().to_dict("records"),
        "model": pred["model"],
        "feature_importance_gain": {k: float(v) for k, v in M.feature_importance.head(8).items()},
        "seconds": round(time.time() - t0, 1),
    }
    (REPO / "results").mkdir(exist_ok=True)
    tag = profile if run == "trial" else f"{run}_{profile}"     # trial keeps its old names
    path = REPO / "results" / f"stage3_{tag}.json"
    path.write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    print_summary(res, path, out_dir)

    print("\n5/5  triage: name the break type of each case, or say Not sure (fit on calibrate, tau on select) ...")
    tri = {"note": "SIMULATED data. Cases on the validate part: automatic matches with differences, and unpaired "
                   "records. The test split is not scored.", "run": run, "profile": profile} | triage_report(M, ["valid"])
    tri_path = REPO / "results" / f"stage3_triage_{tag}.json"
    tri_path.write_text(json.dumps(tri, indent=2, default=str), encoding="utf-8")
    v = tri["splits"]["valid"]
    pct = lambda x: "-" if x is None else f"{100 * x:.0f}%"  # noqa: E731  (None: no case)
    print(f"tau {tri['tau']}; {v['cases']} cases ({v['real_breaks']} real breaks); model answers "
          f"{pct(v['model_answered_share'])} with {v['model_wrong_answered']} wrong; rules accuracy "
          f"{pct(v['rules_accuracy'])}, model if always answering {pct(v['model_accuracy_if_always_answering'])}; "
          f"real breaks called false alarm {v['real_break_called_false_alarm']} -> {tri_path.relative_to(REPO)}")


def print_summary(r: dict, path: Path, out_dir: Path) -> None:
    print(f"\n=== Stage 3, run {r['run']}, profile {r['profile']} (SIMULATED; validate part) ===")
    for n in METHODS:
        a = r["validate"][n]
        print(f"{n:32s} auto {100 * a['share_of_confirmations_auto_matched']:5.1f}%  wrong {a['wrong_auto_matches']}/"
              f"{a['auto_matches']:<6} up95 {100 * a['wrong_share_upper95']:.3f}%  person "
              f"{100 * a['share_sent_to_person']:5.1f}%  clean {a.get('matched_clean', '-')}  breaks passed as clean "
              f"{a.get('planted_breaks_passed_as_clean', '-')}/{a.get('planted_breaks', '-')}")
    for a, d in r["limit"].items():
        state = ("binds" if d["binds"] else "at the grid floor") if d["certified"] else \
            f"NOT certified ({d['loosest_tested']['auto_matches']} matches, {d['loosest_tested']['wrong']} wrong, at " \
            f"{d['loosest_tested']['threshold']} on the select part; {d['zero_wrong_matches_needed_to_certify']} " \
            f"right ones and none wrong needed)"
        print(f"limit alpha={a}: threshold {d['threshold']}, {state}")
    print(f"done in {r['seconds']} s -> {path.relative_to(REPO)}, {out_dir.relative_to(REPO)}/")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="trial", help="the Stage 3 run folder to read")
    ap.add_argument("--profile", default="easy", choices=PROFILES, help="the difficulty profile the run was built with (H2)")
    args = ap.parse_args()
    main(args.run, args.profile)
