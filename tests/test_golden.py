"""Golden cases (M3): hand-written records with known answers, through the engine's plain-code parts.
Cases are in tests/golden/cases.yaml.   Run:  python -m pytest -q tests/test_golden.py
"""
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.common.contracts import PAYOUT_COLUMNS, RECORD_COLUMNS  # noqa: E402
from src.matcher.many_to_one import match_groups  # noqa: E402
from src.matcher.pipeline import Stage, decide_model, decide_rules  # noqa: E402
from src.matcher.triage import build_cases  # noqa: E402

CASES = yaml.safe_load((REPO / "tests" / "golden" / "cases.yaml").read_text(encoding="utf-8"))


def _frame(rows: list[dict], columns: list[str]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    for c in df.columns:
        if c.endswith("_date"):
            df[c] = [date.fromisoformat(str(x)) if x is not None else None for x in df[c]]
    if "exec_time" in df:
        df["exec_time"] = pd.to_datetime(df["exec_time"])
    for c in columns:
        if c not in df:
            df[c] = None if c.endswith("_date") else (np.nan if c in ("partner_fee", "charges") else "")
    df["partner_fee"] = df["partner_fee"].astype(float) if "partner_fee" in df else np.nan
    return df


def _stage(case) -> Stage:
    if case["domain"] == "payouts":
        from src.domains.payouts import SPEC, prepare
        cols = PAYOUT_COLUMNS
    else:
        from src.domains.trades import SPEC, prepare
        cols = RECORD_COLUMNS
    return Stage(SPEC, _frame(case["ours"], cols), _frame(case["theirs"], cols), [], prepare)


def _pairs(df: pd.DataFrame) -> set:
    return {f"{o}|{t}" for o, t in zip(df["ours_id"], df["theirs_id"])}


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_golden_case(case):
    exp = case["expect"]
    if "batches" in exp:
        from src.domains.payouts import SPEC
        d, _ = match_groups(_frame(case["one"], []), _frame(case["many"], []), SPEC.many_to_one)
        assert dict(zip(d["one_id"], d["status"])) == exp["batches"], case["why"]
        return
    st = _stage(case)
    if "exact" in exp:
        assert _pairs(st.exact) == set(exp["exact"]), case["why"]
    cand = _pairs(st.cand)
    for pair in exp.get("candidates_include", []):
        assert pair in cand, (pair, case["why"])
    for pair in exp.get("not_candidates", []):
        assert pair not in cand, (pair, case["why"])
    for pair, feats in exp.get("features", {}).items():
        row = st.cand[(st.cand.ours_id + "|" + st.cand.theirs_id) == pair].iloc[0]
        for name, want in feats.items():
            assert row[name] == pytest.approx(want), (pair, name, case["why"])
    if "tolerance" in exp:
        m, _ = decide_rules(st, tolerant=True)
        assert _pairs(m[m["stage"] == "tolerance rule"]) == set(exp["tolerance"]), case["why"]
    if "model" in exp:
        spec = exp["model"]
        key = st.cand.ours_id + "|" + st.cand.theirs_id
        p = key.map(spec["probabilities"]).fillna(0.0).to_numpy()
        _, status = decide_model(st, p, spec["threshold"], set(spec.get("blocked", [])))
        got = dict(zip(status["record_id"], status["status"]))
        assert {r: got[r] for r in spec["status"]} == spec["status"], case["why"]
    for pair, flags in exp.get("flags", {}).items():
        o, t = pair.split("|")
        m = pd.DataFrame({"ours_id": [o], "theirs_id": [t], "stage": ["golden"], "score": [1.0]})
        status = pd.DataFrame({"record_id": [o, t], "source": ["ours", "theirs"], "status": ["matched", "matched"]})
        cases = build_cases(st, m, status, st.spec)
        row = cases[cases.case_id == f"P:{o}|{t}"].iloc[0]
        on = [f for f in st.spec.triage.flags if bool(row[f])]
        assert on == flags, (pair, on, case["why"])
