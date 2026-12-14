"""The presentation command (src/demo_summary.py) and the Stage 3 domain for the agents.

The run itself needs the trial data (python -m src.notegen --run trial); it writes into a temporary folder,
not results/. Marked slow: about a minute.
"""
from __future__ import annotations

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
HAVE_TRIAL = (REPO / "data" / "notegen" / "trial" / "pdf").exists()


def test_stage3_is_an_agent_domain_but_not_an_eval_domain():
    from src.evals.harness import domain_settings, load_config
    cfg = load_config()
    assert "stage3" not in cfg["domains"]                  # python -m src.evals is unchanged
    assert domain_settings("stage3")["run"] == "trial"
    from src.evals.harness import domain_adapter
    from src.matcher.spec import load_spec
    D = domain_adapter("stage3", domain_settings("stage3"))
    assert D.spec.investigation.break_types == load_spec("trades").investigation.break_types
    assert load_spec("stage3").investigation is None          # the matcher's own spec is untouched


def test_nothing_new_inside_the_frozen_folders():
    """run_final_test.py refuses to run if these folders differ from the tag matcher-frozen, so the reader and
    the agents' Stage 3 rules must live elsewhere."""
    import subprocess
    from run_final_test import FROZEN
    for path in ("src/docreader/contract_notes.py", "config/agents/stage3_investigation.yaml", "src/demo_summary.py"):
        assert not any(path.startswith(f + "/") for f in FROZEN), path
    base = subprocess.run(["git", "merge-base", "HEAD", "origin/main"], cwd=REPO, capture_output=True, text=True)
    if base.returncode == 0:
        changed = subprocess.run(["git", "diff", "--name-only", base.stdout.strip(), "--", *FROZEN], cwd=REPO,
                                 capture_output=True, text=True).stdout.split()
        assert changed == [], changed


@pytest.mark.slow
@pytest.mark.skipif(not HAVE_TRIAL, reason="trial run not generated")
def test_demo_summary_runs_on_trial(tmp_path, monkeypatch):
    import src.demo_summary as ds
    monkeypatch.setattr(ds, "OUT", tmp_path)
    res = ds.run("trial", "easy", model=None, n_cases=100)
    text = (tmp_path / "demo_summary.md").read_text(encoding="utf-8")
    assert "rule-based stand-in, no model" in text
    assert res["model_usage"] == {}
    agents = [g for g in res["rules"] if g["rule"].startswith("agents")]
    assert agents and all(g["passed"] for g in agents)
    d = res["agents"]["day"]
    assert d["sent_without_approval"] == 0 and d["acts_by_agents"] == 0 and d["kill_switch_blocked_approval"]
    assert d["replay_matches"] and d["audit_chain_ok"]
    assert res["reader"]["wrong_values"] == 0
    assert res["reader"]["feed"]["same_answer_as_csv"] == res["reader"]["feed"]["lines_compared"] > 0
    assert res["matching"]["breaks"]["passed_as_clean"] == 0


@pytest.mark.slow
@pytest.mark.skipif(not HAVE_TRIAL, reason="trial run not generated")
def test_model_path_with_a_scripted_model(tmp_path, monkeypatch):
    """The --model ollama path, with a fake model that never gives a valid answer: every agent falls back
    safely (intake to plain rules, no finding -> a person), the usage table counts it, nothing is sent."""
    import src.demo_summary as ds
    from src.agents import roles
    from src.agents.models import ScriptedModel
    monkeypatch.setattr(ds, "OUT", tmp_path)
    before = roles.run_model_agent
    model = ScriptedModel([])                     # answers "" every time
    res = ds.run("trial", "easy", model=model, n_cases=3)
    assert roles.run_model_agent is before        # the counter is taken out again
    u = res["model_usage"]
    assert u["intake"]["asked"] > 0 and u["investigator"]["asked"] > 0
    assert u["investigator"]["valid_answers"] == 0
    assert res["agents"]["bench"]["routed_to_approval"] == 0
    assert res["agents"]["day"]["sent_without_approval"] == 0
    assert all(g["passed"] for g in res["rules"] if g["rule"].startswith("agents"))
    assert "scripted through Ollama" in (tmp_path / "demo_summary.md").read_text(encoding="utf-8")
