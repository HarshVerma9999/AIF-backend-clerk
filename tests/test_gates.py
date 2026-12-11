"""Regression gates (M3). Fast: no model is fitted here.   Run:  python -m pytest -q tests/test_gates.py

  * the pass rules fail when a result crosses them (the stated limit, hidden breaks, automation, triage,
    batches), and pass when it does not;
  * the committed results/eval_results.json was produced by python -m src.evals and passes every rule,
    against the committed baseline, so a commit that makes the numbers worse fails here;
  * the full harness (slow, needs the data) reproduces the committed table.
"""
import copy
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.evals.gates import baseline_of, check  # noqa: E402
from src.evals.harness import MAIN, load_config  # noqa: E402

CFG = load_config()
RESULTS = REPO / "results" / "eval_results.json"
BASELINE = REPO / "results" / "eval_baseline.json"


def _result(upper95=0.0005, hidden=0, auto=0.95, t_upper=0.02, missed=1, batch_wrong=0):
    row = {"domain": "x", "method": MAIN, "auto_share": auto, "auto": 6000, "wrong": 0, "upper95": upper95,
           "within_limit": upper95 <= 0.001, "person_share": 0.04, "unpaired_share": 0.01, "hidden_breaks": hidden,
           "records": 6300}
    d = {"domain": "x", "matching": [row], "triage": {"upper95": t_upper, "real_break_called_false_alarm": missed},
         "batches": {"wrong_auto_matches": batch_wrong}}
    return {"alpha": 0.001, "split": "valid", "domains": {"x": d}}


def _failed(results, baseline=None):
    return {g["rule"].split(":")[0] for g in check(results, baseline, CFG["pass_rules"], CFG["alpha"]) if not g["passed"]}


def test_a_clean_result_passes_every_rule():
    assert _failed(_result()) == set()


@pytest.mark.parametrize("kw,rule", [
    (dict(upper95=0.0011), "limit"),            # one bound just over 1 in 1,000
    (dict(t_upper=0.06), "triage"),
    (dict(missed=6), "triage"),
    (dict(batch_wrong=1), "batches"),
])
def test_each_rule_fails_when_crossed(kw, rule):
    assert rule in _failed(_result(**kw))


def test_automation_is_held_to_the_saved_baseline():
    base = baseline_of(_result(auto=0.95))
    assert "automation" not in _failed(_result(auto=0.935), base)      # within the 2-point drop
    assert "automation" in _failed(_result(auto=0.925), base)          # beyond it


def test_the_limit_rule_is_the_stated_limit():
    assert CFG["alpha"] == 0.001 and CFG["pass_rules"]["limit_upper95_max"] == 0.001


@pytest.mark.skipif(not RESULTS.exists(), reason="run python -m src.evals first")
def test_committed_eval_results_pass_every_rule():
    res = json.loads(RESULTS.read_text(encoding="utf-8"))
    base = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.exists() else None
    gates = check(res, base, CFG["pass_rules"], CFG["alpha"])
    assert all(g["passed"] for g in gates), [g for g in gates if not g["passed"]]
    assert set(res["domains"]) == {"trades", "payouts"}
    for d in res["domains"].values():               # the same table for both domains
        assert [r["method"] for r in d["matching"]] == [r["method"] for r in res["domains"]["trades"]["matching"]]


@pytest.mark.skipif(not RESULTS.exists(), reason="run python -m src.evals first")
def test_committed_results_name_no_payout_partner_or_break_type():
    text = json.dumps(json.loads(RESULTS.read_text(encoding="utf-8"))["domains"]["payouts"])
    for word in ("P1", "P2", "P3", "P4", "R1", "R2", "R3", "R4", "FxRate", "Beneficiary", "BatchTotal", "Late"):
        assert f'"{word}"' not in text


@pytest.mark.slow
def test_full_harness_reproduces_the_committed_table(tmp_path, monkeypatch):
    """Refits both domains (minutes; needs data/sim and data/payoutsim/eval)."""
    from src.evals import __main__ as ev
    if not (REPO / "data" / "sim").exists() or not (REPO / "data" / "payoutsim" / "eval").exists():
        pytest.skip("needs python run_all.py and python -m src.payoutsim --run eval")
    committed = json.loads(RESULTS.read_text(encoding="utf-8"))
    monkeypatch.setattr(ev, "OUT", tmp_path)
    monkeypatch.setattr(ev, "BASELINE", BASELINE)
    assert ev.main([]) == 0
    fresh = json.loads((tmp_path / "eval_results.json").read_text(encoding="utf-8"))
    for name in committed["domains"]:
        a, b = copy.deepcopy(committed["domains"][name]), copy.deepcopy(fresh["domains"][name])
        a.pop("seconds"), b.pop("seconds")
        assert a == b, name
