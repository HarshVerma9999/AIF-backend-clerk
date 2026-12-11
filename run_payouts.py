"""The payout domain end to end on the shared engine (M2), on SIMULATED data. The locked test split is
not touched.

  1. Match our ledger against the partners' payout lines: exact rules, blocking, LightGBM pair scorer,
     isotonic calibration, the stated-limit threshold, and the three answers (same code as trades).
  2. Match each bank batch debit against the payout lines it settles (many-to-one).
  3. Triage the cases left: false alarm, a named break, or Not sure.

Run:  python -m src.payoutsim --run eval    (once: 60 days, about a minute)
      python run_payouts.py
Writes results/payouts_m2.json and results/payouts_m2.md. Nothing printed or written names a partner
or a break type one by one, so the secret hold-outs stay secret (CLAUDE.md rule 8).
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

from src.common.stats import cp_upper  # noqa: E402
from src.domains.payouts import TRIAGE_FEATURES, PayoutDomain  # noqa: E402
from src.matcher.pipeline import Matcher  # noqa: E402
from src.matcher.triage import FALSE_ALARM, NOT_SURE, Triage, build_cases, case_labels  # noqa: E402
from src.scorecard.labels import PAYOUT_ROOT  # noqa: E402
from src.scorecard.payouts import score_batches, score_payouts  # noqa: E402

OUT = REPO / "results"
RUN = "eval"
ALPHA = 0.001
MAIN = "Exact + LightGBM, stated limit"
# Fixed-sequence over a wide grid (the M2 proposal): Bonferroni over 101 thresholds needs about 7,600
# model matches in cal_select to certify 1 in 1,000, and this run has about 3,600.
WIDE = np.round(np.arange(0.10, 1.0001, 0.005), 3)
TABLE = ["Exact rules only", "Exact + tolerance rules", "Exact + logistic regression, stated limit",
         "Exact + LightGBM, plain 0.5 cut-off", MAIN]


def triage_cases(D, M, split, purpose):
    pr = M.predict(split, ALPHA)
    m, s = pr["methods"][MAIN]
    cases = build_cases(pr["stage"], m, s, D.spec)
    st = pr["stage"]
    rec = D.label_records(pd.concat([st.o.record_id, st.t.record_id]), split, purpose)
    return cases, case_labels(cases, rec)


def triage_report(D, M) -> dict:
    fit_c, fit_y = triage_cases(D, M, "cal_fit", "train")
    sel_c, sel_y = triage_cases(D, M, "cal_select", "train")
    T = Triage(TRIAGE_FEATURES).fit(fit_c, fit_y).choose_tau(sel_c, sel_y)
    c, y = triage_cases(D, M, "valid", "evaluate")
    keep = y.notna().values
    c, y = c[keep], y[keep].values
    pr = T.predict(c)
    ans, rules = pr["answer"].values, D.rules_baseline(c)
    answered = ans != NOT_SURE
    k, n = int((ans[answered] != y[answered]).sum()), int(answered.sum())
    return {"tau": T.tau, "classes_seen_in_training": len(T.classes_),   # how many, never which
            "fit_cases": int(fit_y.notna().sum()), "cal_select_cases": int(sel_y.notna().sum()),
            "valid": {"cases": int(len(y)), "real_breaks": int((y != FALSE_ALARM).sum()),
                      "model_answered_share": n / max(1, len(y)), "model_wrong_answered": k,
                      "model_error_answered": k / max(1, n), "model_error_upper95": cp_upper(k, n),
                      "model_accuracy_if_always_answering": float((pr["predicted"].values == y).mean()),
                      "rules_accuracy": float((rules == y).mean()),
                      "real_break_called_false_alarm": int(((ans == FALSE_ALARM) & (y != FALSE_ALARM)).sum())}}


def pct(x: float, dp: int = 1) -> str:
    return f"{100 * x:.{dp}f}%"


def write_md(r: dict) -> str:
    L = ["# Payout domain on the shared engine (SIMULATED data, valid split; test split not scored)", "",
         f"Generated {r['generated_at']} by `python run_payouts.py` on run `{RUN}` ({r['data']['days']} days, "
         f"{r['data']['transfers']:,} transfers). Stated limit alpha = {ALPHA} (1 in 1,000), delta = 0.05; "
         "threshold by fixed-sequence testing over 0.10-1.00 (step 0.005).", "",
         "## Matching our ledger against partner payout lines (seen partners)", "",
         "| Method | auto-matched | wrong / auto | upper 95% | within limit | sent to a person | unpaired |",
         "|---|---|---|---|---|---|---|"]
    for name in TABLE:
        a = r["valid"][name]["seen_partners"]
        L.append(f"| {name} | {pct(a['share_of_confirmations_auto_matched'])} | {a['wrong_auto_matches']} / "
                 f"{a['auto_matches']:,} | {pct(a['wrong_share_upper95'], 3)} | {'yes' if a['within_limit'] else 'NO'} | "
                 f"{pct(a['share_sent_to_person'])} | {pct(a['share_unpaired_to_break_queue'])} |")
    b = r["batches"]
    t = r["triage"]["valid"]
    L += ["", f"Threshold chosen on cal_select: {r['fit']['thresholds']}.", "",
          "## Settlement batches (many-to-one)", "",
          f"{b['batches']} bank batch debits; {b['auto_matched']} matched automatically ({pct(b['share_auto_matched'])}); "
          f"{b['wrong_auto_matches']} planted batch breaks passed as matched (upper 95% {pct(b['wrong_share_upper95'], 3)}); "
          f"{b['flagged_without_planted_break']} flagged with no planted break; {b['partner_lines_with_no_batch']} "
          "valid payout lines on no bank batch. One batch per partner per day is too few to certify a 1-in-1,000 "
          "limit on batches alone: the upper bound is shown, not claimed.", "",
          "## Triage of the cases left", "",
          f"{t['cases']} cases ({t['real_breaks']} real breaks); tau = {r['triage']['tau']}. Answered "
          f"{pct(t['model_answered_share'])}, wrong among answered {pct(t['model_error_answered'], 2)} "
          f"(upper 95% {pct(t['model_error_upper95'], 2)}); model accuracy if always answering "
          f"{pct(t['model_accuracy_if_always_answering'])}; plain rules {pct(t['rules_accuracy'])}; real breaks called "
          f"a false alarm: {t['real_break_called_false_alarm']}.", "",
          "The held-out partner layout and break type are only in the locked test split, so this valid split "
          "does not exercise them; no partner or break type is listed one by one here.", ""]
    return "\n".join(L)


def main() -> None:
    t0 = time.time()
    if not (PAYOUT_ROOT / RUN / "manifest.json").exists():
        sys.exit(f"no payout run {RUN!r}: run  python -m src.payoutsim --run {RUN}  first")
    D = PayoutDomain(RUN)
    print("1/4  matcher: training, calibrating, choosing the stated-limit thresholds ...")
    M = Matcher(D, grid=WIDE, threshold_method="fixed_sequence").fit()
    print("2/4  scoring the valid split ...")
    pred = M.predict("valid", ALPHA)
    valid = {name: score_payouts(m, s, RUN, "valid", alpha=ALPHA) for name, (m, s) in pred["methods"].items()}
    print("3/4  settlement batches (many-to-one) ...")
    decisions, orphans = D.settle("valid")
    batches = score_batches(decisions, RUN, "valid", alpha=ALPHA)
    batches["partner_lines_with_no_batch"] = int(len(orphans))
    for k in ("planted_batch_breaks", "planted_breaks_caught"):    # per break type: one type is held out
        batches.pop(k)
    print("4/4  triage ...")
    triage = triage_report(D, M)
    manifest = json.loads((PAYOUT_ROOT / RUN / "manifest.json").read_text(encoding="utf-8"))
    res = {"generated_at": datetime.now().isoformat(timespec="seconds"), "domain": "payouts", "run": RUN,
           "alpha": ALPHA, "delta": 0.05,
           "note": "SIMULATED data, valid split. The locked test split is not scored; hold-outs are not named.",
           "data": {"days": manifest["days"], "transfers": manifest["transfers"], "window": manifest["window"]},
           "fit": M.fit_report, "valid": valid, "batches": batches, "triage": triage,
           "runtime_seconds": round(time.time() - t0, 1)}
    OUT.mkdir(exist_ok=True)
    (OUT / "payouts_m2.json").write_bytes(json.dumps(res, indent=2, default=str).encode("utf-8"))
    (OUT / "payouts_m2.md").write_bytes(write_md(res).encode("utf-8"))
    print("\n=== Payout results (simulated data, valid split) ===")
    for name in TABLE:
        a = valid[name]["seen_partners"]
        print(f"{name:45s} auto {pct(a['share_of_confirmations_auto_matched']):>6}  wrong {a['wrong_auto_matches']}/"
              f"{a['auto_matches']:,} up95 {pct(a['wrong_share_upper95'], 3):>7}  person {pct(a['share_sent_to_person']):>6}")
    print(f"thresholds: {M.fit_report['thresholds']}")
    print(f"batches: {batches}")
    print(f"triage: {triage['valid']}")
    print(f"done in {time.time() - t0:.0f} s -> results/payouts_m2.json, results/payouts_m2.md")


if __name__ == "__main__":
    main()
