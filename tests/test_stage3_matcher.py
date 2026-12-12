"""Stage 3 matcher (A2): no identifier that lines up across the two sides is used, parts by date,
the test split's labels are refused, and the engine runs end to end on the trial run."""
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.matcher.pipeline import Stage  # noqa: E402
from src.domains.stage3 import FORBIDDEN, SPEC, Stage3Domain, assign_parts, prepare  # noqa: E402
from src.scorecard.labels import STAGE3_ROOT, label_pairs_stage3  # noqa: E402


def _fills(n: int = 40, seed: int = 1) -> tuple[pd.DataFrame, pd.DataFrame]:
    """n fills on our side and the counterparty's copy of each, with the identifiers lined up."""
    rng = np.random.default_rng(seed)
    d0 = date(2026, 6, 1)
    rows = []
    for i in range(n):
        q, px = float(rng.integers(1, 50) * 100), round(float(rng.uniform(1, 50)), 3)
        td = d0 + timedelta(days=int(i % 5))
        rows.append(dict(broker_code=f"CP0{1 + i % 3}", account=f"A-{10000 + i % 7}", isin=f"GB00000000{i % 4}",
                         instrument_desc=f"COMPANY {i % 4} ORD", side="B" if i % 2 else "S", quantity=q, price=px,
                         currency="GBP", price_unit="MAJOR", gross_amount=round(q * px, 2), commission=5.0,
                         trade_date=td, settle_date=td + timedelta(days=2),
                         exec_time=datetime(2026, 6, 1, 9, 0) + timedelta(minutes=7 * i),
                         client_ref=f"OT{i // 2:07d}", trade_id=f"T{i // 2:07d}", venue_trade_id=f"XL{i:013d}",
                         settlement_instruction_ref=f"SIRT{i:08d}", cpty_trade_ref=f"0{i:010d}",
                         note_id=f"CP01N{i:06d}"))
    ours = pd.DataFrame(rows).assign(record_id=[f"I{i:08d}" for i in range(n)])
    theirs = pd.DataFrame(rows).assign(record_id=[f"C{i:08d}" for i in range(n)])
    return ours, theirs


def test_no_forbidden_identifier_is_a_feature_key_or_block():
    used = set(SPEC.source_fields()) | set(SPEC.exact.fields) | {f for f, _ in SPEC.exact.rounded} \
        | {f for ks in SPEC.blocking.key_sets for f in ks} | set(SPEC.triage.twins.fields) \
        | {f for c in SPEC.comparison for f in c.sides()} | {f for c in SPEC.comparison for f in c.group}
    assert not used & FORBIDDEN, used & FORBIDDEN
    assert not set(SPEC.feature_names) & FORBIDDEN


def test_scrambling_every_identifier_changes_nothing_the_matcher_sees():
    ours, theirs = _fills()
    theirs.loc[[3, 4], "quantity"] = theirs.loc[[3, 4], "quantity"] + 100     # two pairs left for the model
    a = Stage(SPEC, ours, theirs, [], prepare)
    rng = np.random.default_rng(9)
    o2, t2 = ours.copy(), theirs.copy()
    for d in (o2, t2):
        for c in FORBIDDEN - {"record_id"}:
            d[c] = rng.permutation(d[c].values)
    # record ids are renamed so they no longer line up, and kept as a map to compare the results
    o2["record_id"], t2["record_id"] = [f"X{i:08d}" for i in rng.permutation(len(o2))], \
        [f"Y{i:08d}" for i in rng.permutation(len(t2))]
    b = Stage(SPEC, o2, t2, [], prepare)
    back_o, back_t = dict(zip(o2["record_id"], ours["record_id"])), dict(zip(t2["record_id"], theirs["record_id"]))
    ex_a = sorted(zip(a.exact["ours_id"], a.exact["theirs_id"]))
    ex_b = sorted(zip(b.exact["ours_id"].map(back_o), b.exact["theirs_id"].map(back_t)))
    assert len(ex_a) > 0 and ex_a == ex_b
    key = ["ours_id", "theirs_id"]
    fb = b.cand.assign(ours_id=b.cand["ours_id"].map(back_o), theirs_id=b.cand["theirs_id"].map(back_t))
    fa = a.cand.sort_values(key).reset_index(drop=True)
    fb = fb.sort_values(key).reset_index(drop=True)
    assert len(fa) > 0
    pd.testing.assert_frame_equal(fa[key + SPEC.feature_names], fb[key + SPEC.feature_names])


def test_adapter_never_imports_the_generator():
    import ast
    tree = ast.parse((Path(__file__).resolve().parents[1] / "src" / "domains" / "stage3.py").read_text(encoding="utf-8"))
    mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
        {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not any("notegen" in (m or "") for m in mods), mods


def test_parts_are_by_date_inside_train_and_cal():
    days = [date(2026, 1, d) for d in range(1, 21)]
    rec = pd.DataFrame({"record_id": [f"I{i}" for i in range(20)], "trade_date": days})
    split = pd.Series(["train"] * 10 + ["cal"] * 6 + ["test"] * 4, index=rec["record_id"])
    part = assign_parts(rec, split)
    assert list(part.values) == ["fit"] * 7 + ["calibrate"] * 3 + ["select"] * 3 + ["validate"] * 3 + ["test"] * 4


def test_test_split_labels_are_refused():
    pairs = pd.DataFrame({"ours_id": ["I1"], "theirs_id": ["C1"]})
    with pytest.raises(PermissionError):
        label_pairs_stage3(pairs, "trial", "test", purpose="train")
    with pytest.raises(PermissionError):
        Stage3Domain("trial").label_pairs(pairs, "test")


@pytest.mark.slow
def test_engine_runs_on_the_trial_run():
    if not (STAGE3_ROOT / "trial" / "manifest.json").exists():
        pytest.skip("Stage 3 trial data not generated: python -m src.notegen --run trial")
    from src.matcher.pipeline import Matcher
    d = Stage3Domain("trial")
    M = Matcher(d, alphas=(0.001,), threshold_method="fixed_sequence").fit()
    assert M.fit_report["cal_select_exact_wrong"] == 0
    assert isinstance(M.fit_report["seen_counterparties"], int)          # hold-outs secret: only a count
    m, s = M.predict("valid", 0.001)["methods"]["Exact + tolerance rules"]
    assert "differences" in m.columns and (d.label_pairs(m, "valid") == 1).all()


# ---------------- Phase 2: the entry point, reasons and outputs ----------------

def test_every_not_sure_and_unpaired_record_gets_a_plain_reason():
    from types import SimpleNamespace
    from src.matcher.stage3 import reasons
    cand = pd.DataFrame({"ours_id": ["o1", "o2", "o2", "o4", "o5"], "theirs_id": ["t1", "t2", "t3", "t4", "t5"]})
    p = np.array([0.99, 0.95, 0.96, 0.97, 0.01])
    stage = SimpleNamespace(cand=cand, unresolved={"tU"},
                            segment_of={"t1": "CP01", "t2": "CP01", "t3": "CP01", "t4": "CP09", "t5": "CP01"})
    matches = pd.DataFrame({"ours_id": ["oE", "o1"], "theirs_id": ["tE", "t1"], "stage": ["exact", "lgbm"]})
    status = pd.DataFrame({"record_id": ["tE", "t1", "t2", "t4", "tU", "tN", "t5"],
                           "status": ["matched", "matched", "not_sure", "not_sure", "not_sure", "unpaired", "unpaired"]})
    got = list(reasons(stage, matches, status, p, 0.9, held={"CP09"}))
    assert got == ["exact rule", "model score above the threshold", "two possible partners above the threshold",
                   "counterparty not seen in training", "instrument not resolved", "no candidate partner",
                   "every candidate scored 0.05 or less"]
    got = list(reasons(stage, matches, status.iloc[[2]], p, None, held=set()))
    assert got == ["no threshold could be certified: a person decides"]


def test_matches_needed_to_certify_the_limit():
    import run_stage3
    assert [run_stage3._needed(a) for a in (0.01, 0.005, 0.001)] == [299, 598, 2995]


@pytest.mark.slow
def test_predict_gives_what_the_dashboard_safety_net_and_learning_job_read():
    if not (STAGE3_ROOT / "trial" / "manifest.json").exists():
        pytest.skip("Stage 3 trial data not generated: python -m src.notegen --run trial")
    from src.matcher.stage3 import predict
    from src.scorecard.stage3 import score_stage3
    out = predict("trial", "valid")
    assert {"ours_id", "theirs_id", "stage", "score", "differences"} <= set(out["matches"].columns)
    assert {"record_id", "source", "status", "reason"} <= set(out["status"].columns)
    assert (out["status"]["reason"] != "").all()
    assert out["candidates"]["score"].between(0, 1).all()
    assert {"model_version", "threshold", "date_trained", "clerk_verdicts_used"} <= set(out["model"])
    st = out["stage"]
    sc = score_stage3(*out["methods"]["Exact rules only"], "trial", "cal",
                      records=set(st.o["record_id"]) | set(st.t["record_id"]))
    assert sc["wrong_auto_matches"] == 0 and sc["planted_breaks_passed_as_clean"] == 0


# ---------------- A3 Phase 6: triage on Stage 3 ----------------

def test_only_the_stage3_spec_makes_comparison_checks_triage_flags():
    from src.domains.trades import TRADES
    from src.matcher.triage import features_of, flags_of
    cmp = [f"cmp_{c.name}" for c in SPEC.comparison]
    assert cmp and set(cmp) <= set(features_of(SPEC)) and set(cmp) <= set(flags_of(SPEC))
    assert not any(f.startswith("cmp_") for f in features_of(TRADES.spec) + flags_of(TRADES.spec))


def test_stage3_rules_baseline_reads_the_settlement_checks():
    from src.matcher.triage import FALSE_ALARM, KIND
    base = {"kind": KIND["pair"], "same_side_twins": 0, "px_rel_unit": 0.0, "qty_rel": 0.0, "td_diff": 0, "sd_diff": 0,
            "acct_equal": 1, "comm_rel": 0.0} | {f"cmp_{c.name}": False for c in SPEC.comparison}
    cases = pd.DataFrame([base, base | {"cmp_place_of_settlement": True}, base | {"cmp_venue_fee": True},
                          base | {"qty_rel": 0.1, "cmp_receiver": True}])
    got = list(Stage3Domain().rules_baseline(cases))
    assert got == [FALSE_ALARM, "Account", "Fee", "Quantity"]


def test_triage_labels_are_refused_for_the_test_split():
    with pytest.raises(PermissionError):
        Stage3Domain().label_records(pd.Series(["x"]), "test", purpose="train")


@pytest.mark.slow
def test_every_match_with_differences_is_a_triage_case_on_trial():
    if not (STAGE3_ROOT / "trial" / "manifest.json").exists():
        pytest.skip("Stage 3 trial data not generated: python -m src.notegen --run trial")
    from src.matcher.stage3 import predict
    from src.matcher.triage import build_cases
    out = predict("trial", "valid")
    m, s = out["methods"]["Exact + tolerance rules"]          # the method with the most matches to check
    cases = build_cases(out["stage"], m, s, SPEC)
    flagged = m[m["differences"] != ""]
    assert len(flagged) and set("P:" + flagged["ours_id"] + "|" + flagged["theirs_id"]) <= set(cases["case_id"])
    pairs = cases[cases["case_id"].str.startswith("P:")].set_index("theirs_id")
    for tid, diff in zip(flagged["theirs_id"], flagged["differences"]):
        assert {c.name for c in SPEC.comparison if pairs.at[tid, f"cmp_{c.name}"]} == set(diff.split(";"))
    # a part with no case at all (the hard trial's validate part) gives an empty table, not an error
    none = build_cases(out["stage"], m.iloc[:0], s[s["status"] != "unpaired"], SPEC)
    assert len(none) == 0 and "signature" in none


# ---------------- A2 Phase 3: difficulty profiles ----------------

def test_profile_names_the_data_folder_h2_builds():
    from src.matcher.stage3 import data_run
    assert [data_run("trial", p) for p in ("easy", "medium", "hard")] == ["trial", "trial_medium", "trial_hard"]
    assert data_run("full", "hard") == "full_hard"
    with pytest.raises(ValueError):
        data_run("trial", "default")
