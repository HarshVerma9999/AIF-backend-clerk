"""M2 matcher experiments, on SIMULATED data (validation split and five fresh seeds).
The locked test set is not touched.

  1. Threshold: v0 (Bonferroni, grid 0.50-1.00) vs a wider grid, Bonferroni vs fixed-sequence.
  2. Ablation: the chosen method without rank_in_theirs.
  3. Triage: LightGBM + SHAP vs a plain-rules baseline, Not sure on unseen patterns.

Run:  python run_m2.py   (needs data/sim from python run_all.py)
Writes results/m2_results.json and results/m2_results.md.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

from src.common.stats import cp_upper  # noqa: E402
from src.domains.trades import FEATURES, TRADES, TRIAGE_FEATURES  # noqa: E402
from src.matcher.pipeline import Matcher  # noqa: E402
from src.matcher.triage import FALSE_ALARM, NOT_SURE, Triage, build_cases, case_labels  # noqa: E402
from src.scorecard.labels import label_records  # noqa: E402
from src.scorecard.metrics import score  # noqa: E402

OUT = REPO / "results"
MAIN = "Exact + LightGBM, stated limit"
ALPHAS = (0.01, 0.005, 0.001)
EVAL = ["valid"] + [f"valid_s{i}" for i in range(1, 6)]
WIDE = np.round(np.arange(0.10, 1.0001, 0.005), 3)

VARIANTS = {
    "v0: Bonferroni, grid 0.50-1.00": dict(),
    "Bonferroni, grid 0.10-1.00": dict(grid=WIDE),
    "Fixed-sequence, grid 0.10-1.00": dict(grid=WIDE, threshold_method="fixed_sequence"),
    "Fixed-sequence, no rank_in_theirs": dict(grid=WIDE, threshold_method="fixed_sequence",
                                              features=[f for f in FEATURES if f != "rank_in_theirs"]),
}


def matcher_rows() -> list[dict]:
    rows = []
    for name, kw in VARIANTS.items():
        M = Matcher(TRADES, alphas=ALPHAS, **kw).fit()
        for a in ALPHAS:
            per = [score(*M.predict(s, a)["methods"][MAIN], s, alpha=a) for s in EVAL]
            seen = [r["seen_brokers"] for r in per]
            k = sum(r["wrong_auto_matches"] for r in seen)
            n = sum(r["auto_matches"] for r in seen)
            rows.append({"variant": name, "alpha": a, "threshold": M.thresholds[("lgbm", a)],
                         "valid_auto_share_seen": seen[0]["share_of_confirmations_auto_matched"],
                         "valid_wrong_seen": seen[0]["wrong_auto_matches"],
                         "valid_upper95_seen": seen[0]["wrong_share_upper95"],
                         "pooled_auto_matches_seen": n, "pooled_wrong_seen": k,
                         "pooled_upper95_seen": cp_upper(k, n),
                         "pooled_within_limit": cp_upper(k, n) <= a,
                         "mean_share_auto_seen": float(np.mean([r["share_of_confirmations_auto_matched"] for r in seen])),
                         "mean_share_person_seen": float(np.mean([r["share_sent_to_person"] for r in seen])),
                         "held_out_wrong_valid": per[0]["held_out_brokers"]["wrong_auto_matches"]})
        print(f"  {name}: thresholds {[M.thresholds[('lgbm', a)] for a in ALPHAS]}")
    return rows


def triage_cases(M: Matcher, split: str, purpose: str):
    pr = M.predict(split, 0.001)
    m, s = pr["methods"][MAIN]
    cases = build_cases(pr["stage"], m, s, TRADES.spec)
    rec = label_records(pd.concat([pr["stage"].o.record_id, pr["stage"].t.record_id]), split, purpose)
    return cases, case_labels(cases, rec)


def triage_report(M: Matcher) -> dict:
    fit_c, fit_y = triage_cases(M, "cal_fit", "train")
    sel_c, sel_y = triage_cases(M, "cal_select", "train")
    T = Triage(TRIAGE_FEATURES).fit(fit_c, fit_y).choose_tau(sel_c, sel_y)
    out = {"tau": T.tau, "classes_seen_in_training": [c for c in T.classes_],
           "fit_cases": int(fit_y.notna().sum()), "cal_select_cases": int(sel_y.notna().sum()), "splits": {}}
    for split in EVAL:
        c, y = triage_cases(M, split, "evaluate")
        keep = y.notna().values
        c, y = c[keep], y[keep].values
        pr = T.predict(c)
        ans, rules = pr["answer"].values, TRADES.rules_baseline(c)
        answered = ans != NOT_SURE
        k, n = int((ans[answered] != y[answered]).sum()), int(answered.sum())
        unseen_cls = ~np.isin(y, T.classes_)
        out["splits"][split] = {
            "cases": int(len(y)), "real_breaks": int((y != FALSE_ALARM).sum()),
            "model_answered_share": n / max(1, len(y)), "model_wrong_answered": k,
            "model_error_answered": k / max(1, n), "model_error_upper95": cp_upper(k, n),
            "model_accuracy_if_always_answering": float((pr["predicted"].values == y).mean()),
            "rules_accuracy": float((rules == y).mean()),
            "real_break_called_false_alarm": int(((ans == FALSE_ALARM) & (y != FALSE_ALARM)).sum()),
            "unseen_type_cases": int(unseen_cls.sum()),
            "unseen_type_sent_to_person": int((unseen_cls & (ans == NOT_SURE)).sum()),
            "by_class": pd.crosstab(pd.Series(y, name="truth"), pd.Series(ans, name="answer")).to_dict("index"),
        }
        if split == "valid":
            sv = np.abs(T.shap_values(c)).mean(0)
            out["shap_mean_abs"] = dict(sorted(zip(TRIAGE_FEATURES, sv.round(4).tolist()), key=lambda kv: -kv[1]))
            ra = answered & (ans != FALSE_ALARM)
            if ra.any():
                ex = c[ra].head(5)
                out["example_reasons"] = [{"answer": a, "fields": r} for a, r in
                                          zip(T.predict(ex)["answer"], T.reasons(ex))]
    return out


def write_md(res: dict) -> str:
    L = ["# M2 matcher results (SIMULATED data, validation split + five seeds; test set not scored)", "",
         "## 1-2. Threshold method and ablation (seen brokers, LightGBM, stated limit)", "",
         "| Variant | alpha | threshold | valid auto share | valid wrong | pooled wrong / auto | pooled upper 95% | within limit |",
         "|---|---|---|---|---|---|---|---|"]
    for r in res["matcher"]:
        th = "none" if r["threshold"] is None else f"{r['threshold']:.3f}"
        L.append(f"| {r['variant']} | {r['alpha']} | {th} | {100 * r['valid_auto_share_seen']:.1f}% | "
                 f"{r['valid_wrong_seen']} | {r['pooled_wrong_seen']} / {r['pooled_auto_matches_seen']} | "
                 f"{100 * r['pooled_upper95_seen']:.3f}% | {'yes' if r['pooled_within_limit'] else 'NO'} |")
    t = res["triage"]
    L += ["", f"## 3. Triage (tau = {t['tau']}, classes seen in training: {', '.join(t['classes_seen_in_training'])})", "",
          "| Split | cases | real breaks | answered | error among answered (upper 95%) | model acc. if always answering | rules acc. | real break called false alarm | unseen-type cases sent to person |",
          "|---|---|---|---|---|---|---|---|---|"]
    for s, d in t["splits"].items():
        L.append(f"| {s} | {d['cases']} | {d['real_breaks']} | {100 * d['model_answered_share']:.1f}% | "
                 f"{100 * d['model_error_answered']:.2f}% ({100 * d['model_error_upper95']:.2f}%) | "
                 f"{100 * d['model_accuracy_if_always_answering']:.1f}% | {100 * d['rules_accuracy']:.1f}% | "
                 f"{d['real_break_called_false_alarm']} | {d['unseen_type_sent_to_person']} / {d['unseen_type_cases']} |")
    L += ["", "Mean |SHAP| on valid (predicted class): " +
          ", ".join(f"{k} {v}" for k, v in list(t.get("shap_mean_abs", {}).items())[:8]), ""]
    return "\n".join(L)


def main():
    t0 = time.time()
    print("1/2  matcher variants ...")
    matcher = matcher_rows()
    print("2/2  triage ...")
    M = Matcher(TRADES, alphas=ALPHAS, grid=WIDE, threshold_method="fixed_sequence").fit()
    triage = triage_report(M)
    res = {"note": "SIMULATED data; validation split and five seeds; locked test set not scored.",
           "matcher": matcher, "triage": triage, "seconds": round(time.time() - t0)}
    OUT.mkdir(exist_ok=True)
    (OUT / "m2_results.json").write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    md = write_md(res)
    (OUT / "m2_results.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
