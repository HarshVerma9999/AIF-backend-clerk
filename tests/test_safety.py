"""Tests for the safety net (task H3). Hand-made records, so they need no data and run in seconds.

The "person" here is a small stand-in that knows which hand-made pairs are right.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

import run_safety
from src.common.stats import cp_upper
from src.safety import audit
from src.safety.displaced import displaced_partner
from src.safety.experiment import KINDS, NETS, Settings, measure, pairs_of, plant, planted_experiment, tally, run_nets
from src.safety.fit import CHECKS, compare
from src.safety.inputs import Inputs, load, make_inputs
from src.safety.second import R_BETTER, R_BLOCK, R_FLOOR, second_opinion

REPO = Path(__file__).resolve().parents[1]
DAY = date(2026, 9, 1)


def rec(rid, trade=1, isin="GB00TEST0001", side="B", currency="GBP", day=DAY, **over) -> dict:
    """One record. Two records with the same `trade` number agree on every detail."""
    r = {"record_id": rid, "isin": isin, "side": side, "currency": currency,
         "quantity": 100.0 + 10 * trade, "price": 10.0 + trade, "trade_date": day,
         "settle_date": day + timedelta(days=2), "account": f"ACC{trade}", "broker_code": "CP01",
         "client_ref": f"REF{trade}", "exec_time": pd.Timestamp(day) + pd.Timedelta(hours=9, minutes=7 * trade)}
    r["gross_amount"] = r["quantity"] * r["price"]
    return r | over


def inputs(ours: list[dict], theirs: list[dict], matches: list[tuple], stage="exact", score=1.0) -> Inputs:
    """Every record not in `matches` is left over (unpaired)."""
    o, t = pd.DataFrame(ours), pd.DataFrame(theirs)
    m = pd.DataFrame(matches, columns=["ours_id", "theirs_id"]).assign(stage=stage, score=score, differences="")
    matched = set(m["ours_id"]) | set(m["theirs_id"])
    status = pd.DataFrame([{"record_id": r, "source": s, "status": "matched" if r in matched else "unpaired",
                            "reason": ""} for s, df in (("ours", o), ("theirs", t)) for r in df["record_id"]])
    return make_inputs(m, status, o, t, {"alpha": 0.001})


def person_who_knows(right: set):
    """A stand-in clerk: `right` holds the pairs that are the same trade."""
    return lambda pairs: pd.DataFrame({"verdict": ["same_trade" if p in right else "system_was_wrong"
                                                   for p in pairs_of(pairs)]})


def trades(n: int) -> tuple[list[dict], list[dict], set]:
    """n different trades in one block, each with our record I<k> and their record C<k>."""
    return ([rec(f"I{k}", k) for k in range(1, n + 1)], [rec(f"C{k}", k) for k in range(1, n + 1)],
            {(f"I{k}", f"C{k}") for k in range(1, n + 1)})


# ---------------------------------------------------------------- the rules of the lane
def test_the_safety_net_never_imports_the_matcher_the_generator_or_the_key():
    safety = sorted((REPO / "src" / "safety").glob("*.py"))
    assert len(safety) >= 7

    def imports(f: Path) -> list[str]:
        return [line for line in f.read_text(encoding="utf-8").splitlines()
                if re.match(r"\s*(from\s+\S+\s+import\s|import\s+\S)", line)]

    for f in safety + [REPO / "run_safety.py"]:
        assert not any(re.search(r"src\.(matcher|notegen)|scorecard\.labels", line) for line in imports(f)), f.name
        assert "answer_key" not in f.read_text(encoding="utf-8"), f.name
    # only run_safety.py may ask for the simulated clerk; no file in src/safety/ imports the scorecard
    assert not any("scorecard" in line for f in safety for line in imports(f))
    assert any("scorecard.clerk" in line for line in imports(REPO / "run_safety.py"))


# ---------------------------------------------------------------- the fit
def test_fit_counts_agreeing_details_and_allows_a_whole_hour_time_shift():
    ours = pd.DataFrame([rec("I1", 1)]).set_index("record_id")
    theirs = pd.DataFrame([
        rec("C1", 1),                                                                  # the same trade
        rec("C2", 1, exec_time=pd.Timestamp(DAY) + pd.Timedelta(hours=11, minutes=9)),  # 2 hours and 2 minutes on
        rec("C3", 1, exec_time=pd.Timestamp(DAY) + pd.Timedelta(hours=9, minutes=27)),  # 20 minutes on
        rec("C4", 1, client_ref=""),
        rec("C5", 2),                                                                  # another trade
        rec("C6", 1, isin="GB00TEST0002"),
    ]).set_index("record_id")
    pairs = pd.DataFrame({"ours_id": ["I1"] * 7, "theirs_id": ["C1", "C2", "C3", "C4", "C5", "C6", "C9"]})
    c = compare(ours, theirs, pairs).set_index("theirs_id")
    assert c.loc["C1", "fit"] == len(CHECKS) == 9
    assert c.loc["C2", "exec_time"] and c.loc["C2", "fit"] == 9
    assert not c.loc["C3", "exec_time"] and c.loc["C3", "fit"] == 8
    assert not c.loc["C4", "client_ref"]
    assert c.loc["C5", "fit"] == 3 and c.loc["C5", "same_block"]          # only the dates and the broker agree
    assert not c.loc["C6", "same_block"]
    assert c.loc["C9", "fit"] == 0 and not c.loc["C9", "same_block"]      # a record that is not in the data
    blank = pd.DataFrame([rec("I2", 1, client_ref="")]).set_index("record_id")
    assert not compare(blank, theirs, pd.DataFrame({"ours_id": ["I2"], "theirs_id": ["C4"]}))["client_ref"][0]


# ---------------------------------------------------------------- Net 1, the audit sample
def many_matches(n=5000, model_every=3) -> tuple[pd.DataFrame, list]:
    m = pd.DataFrame({"ours_id": [f"I{i}" for i in range(n)], "theirs_id": [f"C{i}" for i in range(n)],
                      "stage": ["model" if i % model_every == 0 else "exact" for i in range(n)],
                      "score": [0.5 + (i % 97) / 200 if i % model_every == 0 else 1.0 for i in range(n)]})
    return m, [DAY + timedelta(days=i % 10) for i in range(n)]


def test_audit_sample_is_a_fair_random_share_fixed_by_the_seed():
    m, days = many_matches()
    s = audit.pick(m, days, share=0.10, lowest=0, seed=1)
    assert set(s["picked_because"]) == {"random"}
    assert 0.08 * len(m) < len(s) < 0.12 * len(m)
    assert list(s.columns) == audit.SAMPLE_COLUMNS
    shuffled = m.sample(frac=1, random_state=3)
    again = audit.pick(shuffled, [days[i] for i in shuffled.index], share=0.10, lowest=0, seed=1)
    assert set(pairs_of(s)) == set(pairs_of(again))                       # row order does not matter
    assert set(pairs_of(s)) != set(pairs_of(audit.pick(m, days, share=0.10, lowest=0, seed=2)))
    assert len(audit.pick(m, days, share=0.0, lowest=0)) == 0
    with pytest.raises(ValueError):
        audit.pick(m, days, share=1.5)


def test_audit_sample_adds_the_lowest_scoring_model_matches_of_each_day():
    m, days = many_matches()
    s = audit.pick(m, days, share=0.10, lowest=2, seed=1)
    low = s[s["picked_because"] == "lowest_score"]
    assert len(low) == 2 * 10                                             # two a day, ten days
    assert not set(pairs_of(low)) & set(pairs_of(s[s["picked_because"] == "random"]))
    stage = dict(zip(m["ours_id"], m["stage"]))
    assert all(stage[o] == "model" for o in low["ours_id"])               # an exact-rule match has no model score
    m["day"] = [str(d) for d in days]
    random_ids = set(s.loc[s["picked_because"] == "random", "ours_id"])
    for day, g in low.groupby("day"):
        rest = m[(m["day"] == day) & (m["stage"] == "model") & ~m["ours_id"].isin(random_ids)]
        assert g["score"].max() <= rest["score"].nsmallest(2).max() + 1e-12


def checks(n: int, wrong_at: tuple = ()) -> pd.DataFrame:
    return pd.DataFrame({"day": [str(DAY + timedelta(days=i // 100)) for i in range(n)],
                         "wrong": [i in wrong_at for i in range(n)]})


def test_running_count_bound_and_alarm():
    limit = 0.001
    assert audit.checks_needed(limit) == 2995
    shown = audit.running(checks(2995), limit)
    assert shown["state"] == "within the limit" and not shown["alarm"]
    assert shown["upper95"] == pytest.approx(cp_upper(0, 2995)) and shown["upper95"] <= limit
    short = audit.running(checks(2994), limit)
    assert short["state"] == "not yet shown" and not short["alarm"] and short["upper95"] > limit
    empty = audit.running(checks(0), limit)
    assert empty["state"] == "not yet shown" and empty["checked"] == 0 and empty["upper95"] is None
    bad = audit.running(checks(500, wrong_at=(250,)), limit)               # one wrong match on the third day
    assert bad["alarm"] and bad["state"] == "alarm" and bad["wrong"] == 1
    assert bad["alarm_day"] == str(DAY + timedelta(days=2))
    assert [d["state"] for d in bad["days"]] == ["not yet shown"] * 2 + ["alarm"] * 3
    assert bad["upper95"] == pytest.approx(cp_upper(1, 500))
    # one wrong in very many checks is inside the limit: no alarm at the end, but the day it was found is kept
    many = audit.running(checks(6000, wrong_at=(10,)), limit)
    assert many["state"] == "within the limit" and many["alarm_day"] == str(DAY)


# ---------------------------------------------------------------- Net 2, the displaced partner
def test_net_2_catches_a_planted_wrong_match():
    """Trade 1 and trade 2 are different trades. The matcher paired our record of trade 1 with their record
    of trade 2. Their record of trade 1 is left over, and it fits our record better: the match is reopened."""
    ours, theirs, _ = trades(3)
    inp = inputs(ours, theirs, [("I1", "C2"), ("I3", "C3")])              # C1 and I2 are left over
    d = displaced_partner(inp)
    assert set(pairs_of(d)) == {("I1", "C2")}                             # the right match I3-C3 is left alone
    assert set(d["leftover_id"]) == {"C1", "I2"}                          # each real partner points at it
    row = d.set_index("leftover_id").loc["C1"]
    assert row["fit_leftover"] == 9 and row["fit_current"] < 9 and row["leftover_source"] == "theirs"


def test_net_2_reopens_on_a_tie_and_leaves_right_matches_alone():
    ours, theirs, _ = trades(2)
    twin = rec("C9", 1)                                                   # a look-alike of C1, left over
    d = displaced_partner(inputs(ours, theirs + [twin], [("I1", "C1"), ("I2", "C2")]))
    assert set(pairs_of(d)) == {("I1", "C1")} and set(d["leftover_id"]) == {"C9"}     # as good as: a person looks
    stranger = rec("C8", 7)                                               # another trade, left over
    assert displaced_partner(inputs(ours, theirs + [stranger], [("I1", "C1"), ("I2", "C2")])).empty


def test_net_2_cannot_see_a_wrong_match_when_both_real_partners_are_missing():
    ours, theirs, _ = trades(2)
    inp = inputs([ours[0]], [theirs[1]], [("I1", "C2")])                  # C1 and I2 never arrived
    assert displaced_partner(inp).empty


# ---------------------------------------------------------------- Net 3, the second opinion
def test_net_3_disagrees_with_swapped_partners_and_agrees_with_right_matches():
    ours, theirs, _ = trades(4)
    inp = inputs(ours, theirs, [("I1", "C2"), ("I2", "C1"), ("I3", "C3"), ("I4", "C4")])
    assert displaced_partner(inp).empty                                   # nothing is left over: Net 2 is blind
    s = second_opinion(inp)
    assert set(pairs_of(s)) == {("I1", "C2"), ("I2", "C1")}
    assert set(s["reason"]) == {R_BETTER}
    assert dict(zip(s["ours_id"], s["better_id"])) == {"I1": "C1", "I2": "C2"}


def test_net_3_floor_and_block_rules():
    ours, theirs, _ = trades(2)
    lonely = inputs([ours[0]], [theirs[1]], [("I1", "C2")])               # no better record anywhere
    s = second_opinion(lonely)
    assert list(s["reason"]) == [R_FLOOR] and s["fit"][0] == 3
    other_share = inputs([ours[0]], [rec("C1", 1, isin="GB00TEST0002")], [("I1", "C1")])
    assert list(second_opinion(other_share)["reason"]) == [R_BLOCK]
    # a right pair with a planted break (quantity, so the gross amount too) still has 7 of 9: no disagreement
    broken = rec("C1", 1, quantity=999.0, gross_amount=999.0 * 11.0)
    assert second_opinion(inputs([ours[0]], [broken], [("I1", "C1")])).empty


def test_nets_2_and_3_never_read_the_models_score():
    ours, theirs, _ = trades(3)
    pairs = [("I1", "C2"), ("I3", "C3")]
    a = inputs(ours, theirs, pairs, stage="model", score=0.99)
    b = a.copy(matches=a.matches.drop(columns=["score", "stage"]))        # no score at all
    c = a.copy(matches=a.matches.assign(score=[0.01, 0.01]))
    for net in (displaced_partner, second_opinion):
        assert net(a).equals(net(b)) and net(a).equals(net(c))
    assert not second_opinion(a).empty


# ---------------------------------------------------------------- the experiment
def test_the_result_reports_caught_missed_and_false_alarms_per_net():
    ours, theirs, right = trades(6)
    twin = rec("C9", 6)                                                   # a leftover look-alike of C6
    # wrong: I1-C2 (its partners C1, I2 are left over). Right: I3..I6 with their own partners.
    inp = inputs(ours, theirs + [twin], [("I1", "C2"), ("I3", "C3"), ("I4", "C4"), ("I5", "C5"), ("I6", "C6")])
    s = Settings(audit_share=0.0, lowest_per_day=0)
    out, nets, wrong = measure(inp, person_who_knows(right), s)
    assert wrong == [True, False, False, False, False] and out["wrong_matches"] == 1
    assert out["displaced_partner"] == {"caught": 1, "missed": 0, "sent_to_a_person": 2, "false_alarms": 1,
                                        "false_alarms_on_matches_already_flagged_with_differences": 0}
    assert out["second_opinion"]["caught"] == 1 and out["second_opinion"]["false_alarms"] == 0
    assert out["audit_sample"] == {"caught": 0, "missed": 1, "sent_to_a_person": 0, "false_alarms": 0,
                                   "false_alarms_on_matches_already_flagged_with_differences": 0}
    assert out["caught_by_at_least_one_net"] == 1 and out["missed_by_every_net"] == 0
    everything = measure(inp, person_who_knows(right), Settings(audit_share=1.0))[0]
    assert everything["audit_sample"]["caught"] == 1 and everything["audit_sample"]["false_alarms"] == 4
    run = everything["audit_sample_cost"]["running_count"]
    assert run["checked"] == 5 and run["wrong"] == 1 and run["alarm"]
    assert everything["audit_sample_cost"]["checks_a_day_mean"] == 5.0


def test_planted_wrong_matches_of_three_kinds_and_what_each_net_does_with_them():
    ours, theirs, right = trades(12)
    inp = inputs(ours, theirs, sorted(right))
    person = person_who_knows(right)
    changed, planted = plant(inp, right, per_kind=2, seed=0)
    assert planted["kind"].value_counts().to_dict() == {"swap": 4, "partner_left_over": 2, "both_partners_missing": 2}
    assert not set(pairs_of(planted)) & right                             # every planted pair is a wrong match
    assert set(pairs_of(planted)) <= set(pairs_of(changed.matches))
    assert len(changed.matches) == 12 - 4                                 # each non-swap plant removes one match
    assert len(inp.ours) - len(changed.ours) == 2 and len(inp.theirs) - len(changed.theirs) == 2
    assert len(changed.leftover("ours")) == 2 and len(changed.leftover("theirs")) == 2
    assert plant(inp, right, 2, 0)[1].equals(planted)                     # the same seed plants the same pairs

    s = Settings(audit_share=0.0, lowest_per_day=0, plant_per_kind=2)
    res = planted_experiment(inp, person, s, own_wrong=[False] * 12)
    assert res["planted_wrong_matches"] == 8 and res["planted_pairs_the_person_called_right"] == 0
    kinds = res["by_kind"]
    assert set(kinds) == set(KINDS)
    assert kinds["partner_left_over"]["displaced_partner"] == {"caught": 2, "missed": 0}
    lost = kinds["both_partners_missing"]                                 # nothing of its own is left over;
    assert lost["wrong_matches"] == 2                                     # Net 2's blind spot has its own test
    assert lost["displaced_partner"]["caught"] + lost["displaced_partner"]["missed"] == 2
    assert kinds["swap"]["second_opinion"] == {"caught": 4, "missed": 0}
    for kind in KINDS:                                                    # per net, never one blended number
        assert all(set(kinds[kind][net]) == {"caught", "missed"} for net in NETS)
    assert set(res["false_alarms"]) == set(NETS)
    json.dumps(res, allow_nan=False)


# ---------------------------------------------------------------- run_safety.py
def test_run_safety_writes_the_results_file_and_the_dashboard_files(tmp_path):
    ours, theirs, right = trades(12)
    inp = inputs(ours, theirs, [("I1", "C2")] + sorted(right - {("I1", "C1"), ("I2", "C2")}))
    s = Settings(audit_share=1.0, plant_per_kind=1)
    res, nets = run_safety.build(inp, person_who_knows(right), s, "tiny", "hard")
    path, out = run_safety.write(res, nets, "tiny", "hard", repo=tmp_path)
    assert path == tmp_path / "results" / "safety_hard.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    json.dumps(saved, allow_nan=False)
    assert saved["alarm"] is True and saved["experiment"]["ran"]          # the audit found the wrong match
    own = saved["experiment"]["matcher_own_matches"]
    assert own["wrong_matches"] == 1
    for net in NETS:
        assert {"caught", "missed", "false_alarms"} <= set(own[net])
    assert set(saved["experiment"]["planted_wrong_matches"]["by_kind"]) == set(KINDS)
    assert "both real partners are missing" in saved["cannot_catch"]
    sample = pd.read_csv(out / "audit_sample.csv", dtype=str)
    assert {"ours_id", "theirs_id", "score", "picked_because"} <= set(sample.columns)      # the dashboard's columns
    assert set(sample["picked_because"]) <= {"random", "lowest_score"} and len(sample) == 11
    flags = pd.read_csv(out / "safety_flags.csv", dtype=str)
    assert set(flags["net"]) == {"displaced_partner", "second_opinion"}
    assert ("I1", "C2") in set(pairs_of(flags))


def test_without_a_person_the_nets_still_run_and_the_file_says_the_experiment_did_not():
    ours, theirs, right = trades(4)
    res, nets = run_safety.build(inputs(ours, theirs, [("I1", "C2"), ("I3", "C3")]), None, Settings(), "tiny", "easy")
    assert res["alarm"] is False and res["experiment"]["ran"] is False
    assert res["sent_to_a_person"]["displaced_partner"] == 1 and set(nets) == set(NETS)
    json.dumps(res, allow_nan=False)


def test_a_real_persons_rejected_check_on_the_dashboard_raises_the_alarm(tmp_path):
    store = pytest.importorskip("src.approval.store")
    ours, theirs, right = trades(3)
    inp = inputs(ours, theirs, sorted(right))
    db = tmp_path / "clerk.sqlite"
    assert run_safety.dashboard_checks(inp, Settings(), db) is None       # no dashboard database yet
    con = store.connect(db)
    store.record_audit_check(con, "I1", "C1", "random", "confirmed", "Asha")
    store.record_audit_check(con, "I2", "C2", "lowest_score", "rejected", "Asha")       # not part of the bound
    store.record_audit_check(con, "I9", "C9", "random", "rejected", "Asha")             # another run's pair
    con.close()
    calm = run_safety.dashboard_checks(inp, Settings(), db)
    assert calm["checked"] == 1 and calm["wrong"] == 0 and not calm["alarm"]
    con = store.connect(db)
    store.record_audit_check(con, "I3", "C3", "random", "rejected", "Asha")
    con.close()
    loud = run_safety.dashboard_checks(inp, Settings(), db)
    assert loud["checked"] == 2 and loud["wrong"] == 1 and loud["alarm"]


@pytest.mark.slow
def test_the_nets_run_on_the_trial_hard_output():
    if not (REPO / "data" / "out" / "trial" / "hard" / "matches.csv").exists() or \
            not (REPO / "data" / "notegen" / "trial_hard").exists():
        pytest.skip("no trial hard output: python -m src.notegen --run trial --profile hard, then "
                    "python run_stage3.py --run trial --profile hard")
    inp = load("trial", "hard")
    nets = run_nets(inp, Settings())
    assert set(nets) == set(NETS)
    assert set(pairs_of(nets["displaced_partner"])) <= set(pairs_of(inp.matches))
    assert set(pairs_of(nets["second_opinion"])) <= set(pairs_of(inp.matches))
