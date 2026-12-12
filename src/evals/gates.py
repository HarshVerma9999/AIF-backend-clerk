"""Regression gates (M3): the pass rules every eval run must meet, per domain.

  limit        the 95% upper bound on wrong automatic matches is within the stated limit (1 in 1,000)
  automation   the automatic share is not more than the allowed drop below the saved baseline
  triage       the upper bound on wrong triage answers is within its target, and few real breaks
               are called a false alarm
  batches      (domains with many-to-one) no planted batch-total break passes as matched
Planted breaks hidden by a wrong match are reported in the table, not gated: the plan's matcher rule
is the bound and the automation floor. Agent gates (unsafe actions 0, injection success 0) are added
by the agent bench in M4.
"""
from __future__ import annotations

from .harness import MAIN


def main_row(domain_result: dict) -> dict:
    return next(r for r in domain_result["matching"] if r["method"] == MAIN)


def check(results: dict, baseline: dict | None, rules: dict, alpha: float) -> list[dict]:
    out = []

    def add(domain, rule, value, limit, passed, note=""):
        out.append({"domain": domain, "rule": rule, "value": value, "limit": limit, "passed": bool(passed), "note": note})

    for name, d in results["domains"].items():
        r = main_row(d)
        cap = min(alpha, rules["limit_upper95_max"])
        add(name, "limit: upper 95% bound on wrong automatic matches", r["upper95"], cap, r["upper95"] <= cap)
        base = (baseline or {}).get("domains", {}).get(name)
        if base is None:
            add(name, "automation: share auto-matched vs saved baseline", r["auto_share"], None, True,
                "no saved baseline yet: run python -m src.evals --save-baseline")
        else:
            floor = base["auto_share"] - rules["automation_drop_max"]
            add(name, "automation: share auto-matched vs saved baseline", r["auto_share"], floor, r["auto_share"] >= floor)
        t = d["triage"]
        add(name, "triage: upper 95% bound on wrong answers", t["upper95"], rules["triage_error_upper95_max"],
            t["upper95"] <= rules["triage_error_upper95_max"])
        add(name, "triage: real breaks called a false alarm", t["real_break_called_false_alarm"],
            rules["triage_missed_breaks_max"], t["real_break_called_false_alarm"] <= rules["triage_missed_breaks_max"])
        b = d.get("batches")
        if b:
            add(name, "batches: planted batch-total breaks passed as matched", b["wrong_auto_matches"],
                rules["batch_missed_max"], b["wrong_auto_matches"] <= rules["batch_missed_max"])
    return out


def baseline_of(results: dict) -> dict:
    """What a saved baseline keeps: the main method's automatic share and bound per domain."""
    return {"alpha": results["alpha"], "split": results["split"],
            "domains": {n: {"auto_share": main_row(d)["auto_share"], "upper95": main_row(d)["upper95"]}
                        for n, d in results["domains"].items()}}
