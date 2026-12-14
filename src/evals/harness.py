"""The eval harness (M3): the same results table for every domain, from one command.

For each domain it fits the shared engine, scores the valid split through the domain's scorecard,
triages what is left, and (payouts) settles the bank batches. Every number comes from a run here;
nothing is typed in. The locked test split is never scored. Nothing it writes names a payout partner
or break type one by one (the payout hold-outs are secret, CLAUDE.md rule 8).
"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.common.stats import cp_upper
from src.matcher.pipeline import Matcher
from src.matcher.scorer import GRID
from src.matcher.triage import FALSE_ALARM, NOT_SURE, Triage, build_cases, case_labels

REPO = Path(__file__).resolve().parents[2]
CONFIG = REPO / "config" / "evals.yaml"
MAIN = "Exact + LightGBM, stated limit"
TABLE = ["Exact rules only", "Exact + tolerance rules", "Exact + logistic regression, stated limit",
         "Exact + LightGBM, plain 0.5 cut-off", MAIN]
GRIDS = {"v0": GRID, "wide": np.round(np.arange(0.10, 1.0001, 0.005), 3)}


def load_config(path: Path = CONFIG) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def domain_settings(name: str, cfg: dict | None = None) -> dict:
    """A domain's settings: the eval domains first, then the agent-only ones (stage3)."""
    cfg = cfg or load_config()
    return cfg["domains"].get(name) or cfg.get("agent_domains", {})[name]


def domain_adapter(name: str, settings: dict):
    if name == "stage3":
        from src.domains.stage3 import Stage3Domain
        from src.matcher.spec import Investigation
        from src.matcher.stage3 import data_run
        D = Stage3Domain(data_run(settings.get("run", "trial"), settings.get("profile", "easy")))
        inv = yaml.safe_load((REPO / "config" / "agents" / "stage3_investigation.yaml").read_text(encoding="utf-8"))
        D.spec = D.spec.model_copy(update={"investigation": Investigation.model_validate(inv)})   # this object only
        return D
    if name == "trades":
        from src.domains.trades import TRADES
        return TRADES
    if name == "payouts":
        from src.domains.payouts import PayoutDomain
        return PayoutDomain(settings.get("run", "eval"))
    raise ValueError(f"unknown domain {name}")


def matching_row(domain: str, method: str, g: dict) -> dict:
    return {"domain": domain, "method": method, "auto_share": g["share_of_confirmations_auto_matched"],
            "auto": g["auto_matches"], "wrong": g["wrong_auto_matches"], "upper95": g["wrong_share_upper95"],
            "within_limit": bool(g["within_limit"]), "person_share": g["share_sent_to_person"],
            "unpaired_share": g["share_unpaired_to_break_queue"],
            "hidden_breaks": g["planted_breaks_hidden_by_wrong_match"], "records": g["confirmations"]}


def _cases(D, M, split: str, purpose: str, alpha: float):
    pr = M.predict(split, alpha)
    m, s = pr["methods"][MAIN]
    cases = build_cases(pr["stage"], m, s, D.spec)
    st = pr["stage"]
    rec = D.label_records(pd.concat([st.o.record_id, st.t.record_id]), split, purpose)
    return cases, case_labels(cases, rec)


def triage_summary(D, M, split: str, alpha: float) -> dict:
    """Fit on cal_fit, choose tau on cal_select, report on the split. Counts only: no class names."""
    fit_c, fit_y = _cases(D, M, "cal_fit", "train", alpha)
    sel_c, sel_y = _cases(D, M, "cal_select", "train", alpha)
    T = Triage(list(D.spec.triage.features), always_to_person=D.spec.triage.always_to_person) \
        .fit(fit_c, fit_y).choose_tau(sel_c, sel_y)
    c, y = _cases(D, M, split, "evaluate", alpha)
    keep = y.notna().values
    c, y = c[keep], y[keep].values
    pr = T.predict(c)
    ans, rules = pr["answer"].values, D.rules_baseline(c)
    answered = ans != NOT_SURE
    k, n = int((ans[answered] != y[answered]).sum()), int(answered.sum())
    unseen = ~np.isin(y, T.classes_)
    return {"tau": T.tau, "cases": int(len(y)), "real_breaks": int((y != FALSE_ALARM).sum()),
            "answered_share": n / max(1, len(y)), "wrong_answered": k, "error": k / max(1, n),
            "upper95": cp_upper(k, n), "model_accuracy": float((pr["predicted"].values == y).mean()) if len(y) else 0.0,
            "rules_accuracy": float((rules == y).mean()) if len(y) else 0.0,
            "real_break_called_false_alarm": int(((ans == FALSE_ALARM) & (y != FALSE_ALARM)).sum()),
            "unseen_type_cases": int(unseen.sum()), "unseen_type_sent_to_person": int((unseen & (ans == NOT_SURE)).sum()),
            "sent_to_person_by_guardrail": int(pr["guardrail"].sum()),
            "real_break_called_false_alarm_without_guardrail": int(((pr["predicted"].values == FALSE_ALARM) & (pr["confidence"].values >= T.tau)
                                                                    & ~pr["unseen_pattern"].values & (y != FALSE_ALARM)).sum())}


def evaluate_domain(name: str, settings: dict, alpha: float, split: str) -> dict:
    t0 = time.time()
    D = domain_adapter(name, settings)
    M = Matcher(D, alphas=(alpha,), grid=GRIDS[settings["grid"]], threshold_method=settings["threshold_method"]).fit()
    pred = M.predict(split, alpha)
    rows = []
    for method in TABLE:
        m, s = pred["methods"][method]
        rows.append(matching_row(name, method, D.score(m, s, split, alpha)[D.seen_group]))
    out = {"domain": name, "split": split, "threshold_method": settings["threshold_method"],
           "threshold": M.thresholds[("lgbm", alpha)], "matching": rows,
           "triage": triage_summary(D, M, split, alpha), "batches": None}
    if D.spec.many_to_one is not None:
        b = D.score_batches(split, alpha)
        # planted counts are per break type, and one break type is held out: keep them out of the output
        out["batches"] = {k: v for k, v in b.items() if k not in ("planted_batch_breaks", "planted_breaks_caught")}
    out["seconds"] = round(time.time() - t0, 1)
    return out


def pct(x: float, dp: int = 1) -> str:
    return f"{100 * x:.{dp}f}%"


def table_md(results: dict) -> str:
    L = ["| Domain | Method | auto-matched | wrong / auto | upper 95% | within 1 in 1,000 | to a person | unpaired | breaks hidden by a wrong match |",
         "|---|---|---|---|---|---|---|---|---|"]
    for d in results["domains"].values():
        for r in d["matching"]:
            L.append(f"| {r['domain']} | {r['method']} | {pct(r['auto_share'])} | {r['wrong']} / {r['auto']:,} | "
                     f"{pct(r['upper95'], 3)} | {'yes' if r['within_limit'] else 'no'} | {pct(r['person_share'])} | "
                     f"{pct(r['unpaired_share'])} | {r['hidden_breaks']} |")
    L += ["", "| Domain | triage cases | real breaks | answered | wrong among answered (upper 95%) | model right | rules right | real breaks called false alarm | sent to a person by the guardrail |",
          "|---|---|---|---|---|---|---|---|---|"]
    for d in results["domains"].values():
        t = d["triage"]
        L.append(f"| {d['domain']} | {t['cases']:,} | {t['real_breaks']:,} | {pct(t['answered_share'])} | "
                 f"{pct(t['error'], 2)} ({pct(t['upper95'], 2)}) | {pct(t['model_accuracy'])} | {pct(t['rules_accuracy'])} | "
                 f"{t['real_break_called_false_alarm']} | {t['sent_to_person_by_guardrail']:,} |")
    for d in results["domains"].values():
        b = d.get("batches")
        if b:
            L += ["", f"{d['domain']} settlement batches: {b['batches']} bank debits, {b['auto_matched']} matched "
                      f"automatically, {b['wrong_auto_matches']} planted batch breaks passed as matched, "
                      f"{b['flagged_without_planted_break']} flagged with no planted break, {b['unpaired']} unpaired."]
    return "\n".join(L)
