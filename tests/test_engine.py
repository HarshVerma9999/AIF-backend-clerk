"""Checks for the engine and adapter split (M2).   Run:  python -m pytest -q tests/test_engine.py

The trade numbers themselves are checked by rerunning run_all.py and run_m2.py against the files in
results/ (see DECISIONS.md); these tests cover the generic parts and the payout domain end to end.
"""
import ast
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.matcher.features import one_feature, prescore  # noqa: E402
from src.matcher.many_to_one import match_groups  # noqa: E402
from src.matcher.spec import DOMAINS, DomainSpec, Feature, load_spec  # noqa: E402


def test_both_domains_load_and_name_their_own_fields():
    trades, payouts = load_spec("trades"), load_spec("payouts")
    assert trades.feature_names[:3] == ["qty_rel", "qty_log_ratio", "px_rel"]
    assert "pay_rel" in payouts.feature_names and payouts.many_to_one is not None
    assert not payouts.report_segments and trades.report_segments


def test_spec_refuses_unknown_features_and_kinds():
    data = yaml.safe_load((DOMAINS / "trades.yaml").read_text(encoding="utf-8"))
    data["blocking"]["prescore"].append({"feature": "no_such_feature"})
    with pytest.raises(ValueError, match="unknown feature no_such_feature"):
        DomainSpec.model_validate(data)
    data = yaml.safe_load((DOMAINS / "trades.yaml").read_text(encoding="utf-8"))
    data["features"][0]["kind"] = "magic"
    with pytest.raises(ValueError, match="unknown kind magic"):
        DomainSpec.model_validate(data)


def test_engine_names_no_field_of_any_domain():
    """The engine reads field names only from a spec: no trade or payout field is written in its code."""
    words = {"broker_code", "isin", "quantity", "commission", "trade_date", "acct_n", "ref_n", "partner_id",
             "payout_amount", "aed_amount", "batch_ref", "beneficiary_name", "price", "side"}
    for f in (REPO / "src" / "matcher").glob("*.py"):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        literals = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}   # not methods: pandas has .isin()
        assert not words & literals, (f.name, words & literals)
        assert not words & names, (f.name, words & names)


def test_generic_features_match_the_hand_formulas():
    p = pd.DataFrame({"q_o": [100.0, 50.0], "q_t": [90.0, 50.0], "px_o": [2.0, 1.5], "px_t": [200.0, 1.5],
                      "f_o": [0.5, 3.0], "f_t": [0.0, np.nan], "d_o": [date(2026, 12, 7), date(2026, 12, 7)],
                      "d_t": [date(2026, 12, 9), date(2026, 12, 4)], "n_o": ["Imran Khan", "A"], "n_t": ["KHAN IMRAN", "A"]})
    f = lambda **kw: one_feature(p, Feature(name="x", **kw))  # noqa: E731
    assert f(kind="rel_max", field="q").tolist() == [0.1, 0.0]
    assert f(kind="rel_ours_units", field="px", params={"factor": 100}).tolist() == [0.0, 0.0]   # pounds vs pence
    assert f(kind="rel_floor", field="f", params={"floor": 1, "fill": 0}).tolist() == [0.5, 1.0]
    assert f(kind="theirs_missing", field="f").tolist() == [0, 1]
    assert f(kind="day_diff", fields=["d", "d"]).tolist() == [2, -3]
    assert f(kind="name_similarity", field="n").tolist() == [1.0, 1.0]   # word order and case ignored
    assert f(kind="bday_diff", field="d").tolist() == [2, -1]           # UK business days


def test_prescore_sums_terms_in_spec_order():
    spec = load_spec("trades")
    p = pd.DataFrame({"qty_rel": [0.1], "px_rel_unit": [0.01], "time_mod_hour": [90.0], "td_diff": [-2],
                      "ref_equal": [0], "acct_equal": [1]})
    assert prescore(p, spec).iloc[0] == 2 * 0.1 + 20 * 0.01 + 60 / 30 + 0.5 * 2 + 0.5 * 1 + 0.5 * 0


def test_many_to_one_matches_breaks_and_unpaired():
    spec = load_spec("payouts").many_to_one
    many = pd.DataFrame({"record_id": ["a", "b", "c", "d"], "batch_ref": ["B1", "B1", "B2", "B9"],
                         "payout_amount": [100.0, 50.0, 70.0, 5.0], "partner_fee": [1.0, np.nan, 2.0, 0.0],
                         "payout_date": [date(2026, 12, 7)] * 4})
    one = pd.DataFrame({"record_id": ["x", "y", "z"], "batch_ref": ["B1", "B2", "B3"],
                        "amount_signed": [-156.0, -80.0, -10.0], "charges": [5.0, 0.0, 0.0],
                        "booking_date": [date(2026, 12, 7)] * 3})
    d, orphans = match_groups(one, many, spec)
    assert list(d.status) == ["matched", "break", "unpaired"]
    assert d.difference.iloc[1] == pytest.approx(8.0)
    assert list(orphans.record_id) == ["d"]


def _imports(path: Path) -> set:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            out.add("." * n.level + (n.module or ""))
    return out


def test_matcher_and_payout_adapter_never_import_a_generator():
    for f in list((REPO / "src" / "matcher").glob("*.py")) + [REPO / "src" / "domains" / "payouts.py"]:
        bad = [m for m in _imports(f) if "payoutsim" in m or "notegen" in m or m.endswith("simulator.generate")
               or m.endswith("simulator.world")]
        assert not bad, (f.name, bad)
        assert "answer_key" not in f.read_text(encoding="utf-8"), f.name


def test_payout_domain_end_to_end_on_a_small_run(tmp_path, monkeypatch):
    """A 20-day run built in a temporary folder with made-up hold-outs: the engine fits, matches with no
    wrong automatic match, settles every batch and triages what is left."""
    from src.payoutsim.__main__ import build
    from src.payoutsim.config import CONFIG, RunSize, load
    from src.scorecard import labels
    from src.domains.payouts import TRIAGE_FEATURES, PayoutDomain
    from src.matcher.pipeline import Matcher
    from src.matcher.triage import Triage, build_cases, case_labels
    from src.scorecard.payouts import score_batches, score_payouts

    local = tmp_path / "l.yaml"
    local.write_text(yaml.safe_dump({"held_out": {"break_type": "Late", "layouts": ["R4"]}}), encoding="utf-8")
    cfg = load(CONFIG, local)
    cfg.runs["small"] = RunSize(days=20, transfers_per_day=150)
    build(cfg, "small", tmp_path)
    monkeypatch.setattr(labels, "PAYOUT_ROOT", tmp_path)
    monkeypatch.setattr("src.scorecard.payouts.PAYOUT_ROOT", tmp_path)
    D = PayoutDomain("small", root=tmp_path)
    M = Matcher(D, alphas=(0.05,), grid=np.round(np.arange(0.10, 1.0001, 0.005), 3), threshold_method="fixed_sequence").fit()
    assert isinstance(M.fit_report["seen_partners"], int)        # a count, never the names
    pr = M.predict("valid", 0.05)
    sc = score_payouts(*pr["methods"]["Exact + LightGBM, stated limit"], "small", "valid", alpha=0.05)
    assert sc["all"]["wrong_auto_matches"] == 0 and sc["all"]["share_of_confirmations_auto_matched"] > 0.9
    d, orphans = D.settle("valid")
    assert len(d) and not len(orphans)
    assert score_batches(d, "small", "valid")["unpaired"] == 0
    m, s = pr["methods"]["Exact + LightGBM, stated limit"]
    cases = build_cases(pr["stage"], m, s, D.spec)
    rec = D.label_records(pd.concat([pr["stage"].o.record_id, pr["stage"].t.record_id]), "valid", "evaluate")
    y = case_labels(cases, rec)
    T = Triage(TRIAGE_FEATURES).fit(cases, y)
    assert len(T.predict(cases)) == len(cases)
    with pytest.raises(PermissionError):
        D.label_pairs(pr["stage"].cand, "valid", purpose="train")
