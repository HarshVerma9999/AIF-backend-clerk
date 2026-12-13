"""The safety net (H3) on SIMULATED data: three nets that look for wrong automatic matches.

    python run_stage3.py --run trial --profile hard    # first: the matcher writes its output files
    python run_safety.py --run trial --profile hard

Reads   data/out/<run>/<profile>/matches.csv, status.csv, model.json   (MASTER_INSTRUCTIONS 4b)
        the records, through src.ingest.readers (never the answer key, never src.matcher)
Writes  results/safety_<profile>.json                 every number below (committed)
        data/out/<run>/<profile>/audit_sample.csv     Net 1's picks, for the dashboard's Audit sample page
        data/out/<run>/<profile>/safety_flags.csv     the matches Nets 2 and 3 send to a person

The experiment needs a person's verdict on every automatic match. That person is the simulated clerk
(task Y2, src/scorecard/clerk.py). The matcher's output covers the validate part: the second half of
the cal split's days. The test split is never read.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

from src.safety.audit import SAMPLE_COLUMNS, running  # noqa: E402
from src.safety.experiment import NETS, Settings, measure, pairs_of, planted_experiment, run_nets  # noqa: E402
from src.safety.fit import BLOCK, CHECKS  # noqa: E402
from src.safety.inputs import PROFILES, Inputs, data_folder, load, out_folder  # noqa: E402

DASHBOARD_DB = REPO / "data" / "out" / "approval" / "clerk.sqlite"      # src/approval/store.py (K3)
CANNOT_CATCH = (
    "A wrong match where both real partners are missing and the audit sample did not pick it. Net 2 needs a "
    "leftover record to point at the match. Net 3 needs a better-fitting record in the data, or too few agreeing "
    "details. If neither is there, only the random audit pick can find it, and that is a matter of chance. "
    "Later events (a settlement that fails, a cash statement that does not add up) would be a fourth net; "
    "it is named here but not built.")


def simulated_clerk(folder: str):
    """The stand-in person (Y2), or None while src/scorecard/clerk.py is not in this checkout."""
    try:
        from src.scorecard.clerk import verdict
    except ImportError:
        return None
    return lambda pairs: verdict(pairs, folder, "cal")      # the validate part lies inside the cal split


def dashboard_checks(inp: Inputs, s: Settings, db: Path = DASHBOARD_DB) -> dict | None:
    """The running count from a real person's checks on the dashboard (random picks of this run only)."""
    if not Path(db).exists():
        return None
    try:
        with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as con:
            rows = con.execute("SELECT ours_id, theirs_id, result FROM audit_checks WHERE picked_because = 'random'").fetchall()
    except sqlite3.Error:
        return None
    mine = set(pairs_of(inp.matches))
    rows = {(o, t): r for o, t, r in rows if (o, t) in mine}       # the latest check of a pair wins
    checks = pd.DataFrame({"day": [str(d) for d in inp.day_of([o for o, _ in rows])],
                           "wrong": [r == "rejected" for r in rows.values()]})
    return running(checks, s.limit, s.confidence)


def build(inp: Inputs, person, s: Settings, run: str = "", profile: str = "") -> tuple[dict, dict]:
    """The results file as a dict, and what each net sends to a person."""
    nets = run_nets(inp, s)
    res = {
        "note": "SIMULATED data. The matches are the matcher's decisions on the validate part (second half of the "
                "cal split's days). The test split is not read.",
        "run": run, "profile": profile, "alarm": False,
        "settings": s.as_dict() | {"block": BLOCK, "details_compared": CHECKS},
        "input": {"automatic_matches": int(len(inp.matches)),
                  "exact_rule_matches": int((inp.matches["stage"] == "exact").sum()),
                  "model_matches": int((inp.matches["stage"] == "model").sum()),
                  "leftover_records": len(inp.leftover("ours")) + len(inp.leftover("theirs")),
                  "model_version": inp.model.get("model_version")},
        "sent_to_a_person": {net: len(set(pairs_of(nets[net]))) for net in NETS},
        "second_opinion_reasons": nets["second_opinion"]["reason"].value_counts().to_dict(),
    }
    if person is None:
        res["experiment"] = {"ran": False, "why": "The simulated clerk (task Y2, src/scorecard/clerk.py) is not on "
                                                  "this branch, so no automatic match could be judged right or wrong. "
                                                  "Run this script again once it is merged."}
    else:
        own, nets, wrong = measure(inp, person, s)
        res["experiment"] = {
            "ran": True, "person": "simulated clerk (Y2), careful: error rate 0",
            "per_net_meaning": "caught = wrong matches the net sent to a person; missed = wrong matches it did not "
                               "send; false_alarms = right matches it sent to a person for nothing",
            "matcher_own_matches": own,
            "planted_wrong_matches": planted_experiment(inp, person, s, wrong),
        }
        res["alarm"] = bool(own["audit_sample_cost"]["running_count"]["alarm"])
        res["alarm_source"] = "simulated clerk's checks of the random audit picks, the matcher's own matches"
    real = dashboard_checks(inp, s)
    if real is not None:
        res["dashboard_checks_by_a_real_person"] = real
        if real["alarm"]:
            res["alarm"], res["alarm_source"] = True, "a real person's checks on the dashboard"
    res["cannot_catch"] = CANNOT_CATCH
    return res, nets


def write(res: dict, nets: dict, run: str, profile: str, repo: Path = REPO) -> tuple[Path, Path]:
    out = out_folder(run, profile, repo)
    out.mkdir(parents=True, exist_ok=True)
    nets["audit_sample"][SAMPLE_COLUMNS].to_csv(out / "audit_sample.csv", index=False)
    d, o = nets["displaced_partner"], nets["second_opinion"]
    flags = pd.concat([
        pd.DataFrame({"ours_id": d["ours_id"], "theirs_id": d["theirs_id"], "net": "displaced_partner",
                      "reason": "a leftover record fits as well or better", "other_record": d["leftover_id"]}),
        pd.DataFrame({"ours_id": o["ours_id"], "theirs_id": o["theirs_id"], "net": "second_opinion",
                      "reason": o["reason"], "other_record": o["better_id"]})], ignore_index=True)
    flags.to_csv(out / "safety_flags.csv", index=False)
    (Path(repo) / "results").mkdir(exist_ok=True)
    path = Path(repo) / "results" / f"safety_{profile}.json"
    path.write_text(json.dumps(res, indent=2, default=str) + "\n", encoding="utf-8")
    return path, out


def print_summary(res: dict, path: Path, out: Path) -> None:
    i = res["input"]
    print(f"\n=== Safety net, run {res['run']}, profile {res['profile']} (SIMULATED; validate part) ===")
    print(f"{i['automatic_matches']} automatic matches ({i['exact_rule_matches']} exact rule, {i['model_matches']} "
          f"model), {i['leftover_records']} leftover records")
    print("sent to a person: " + ", ".join(f"{n} {res['sent_to_a_person'][n]}" for n in NETS))
    e = res["experiment"]
    if not e["ran"]:
        print("experiment NOT run: " + e["why"])
    else:
        def line(name: str, t: dict) -> None:
            print(f"{name:26s} wrong {t['wrong_matches']:3d} | " + " | ".join(
                f"{n} caught {t[n]['caught']} missed {t[n]['missed']}" for n in NETS)
                + f" | by any net {t['caught_by_at_least_one_net']}")
        own, pl = e["matcher_own_matches"], e["planted_wrong_matches"]
        line("matcher's own matches", own)
        print("  false alarms: " + ", ".join(f"{n} {own[n]['false_alarms']}" for n in NETS))
        for kind, t in pl["by_kind"].items():
            line("planted: " + kind, t)
        print("  false alarms with the planted matches in: " + ", ".join(f"{n} {pl['false_alarms'][n]}" for n in NETS))
        c = own["audit_sample_cost"]
        r = c["running_count"]
        up = "-" if r["upper95"] is None else f"{100 * r['upper95']:.2f}%"
        print(f"audit sample: {c['checks_a_day_mean']} checks a day on average (max {c['checks_a_day_max']}); random "
              f"part {r['wrong']} wrong in {r['checked']}, upper bound {up}, state: {r['state']}; "
              f"{r['checks_needed_with_none_wrong']} clean checks needed to show the limit")
    print(f"alarm: {res['alarm']}")
    print(f"-> {path.relative_to(REPO)}, {out.relative_to(REPO)}/audit_sample.csv, safety_flags.csv")


def main(run: str, profile: str, s: Settings) -> dict:
    inp = load(run, profile)
    res, nets = build(inp, simulated_clerk(data_folder(run, profile)), s, run, profile)
    path, out = write(res, nets, run, profile)
    print_summary(res, path, out)
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="trial", help="the Stage 3 run that run_stage3.py decided")
    ap.add_argument("--profile", default="easy", choices=PROFILES)
    ap.add_argument("--share", type=float, default=Settings.audit_share, help="Net 1: chance of a random pick")
    ap.add_argument("--lowest", type=int, default=Settings.lowest_per_day, help="Net 1: lowest-score picks a day")
    ap.add_argument("--limit", type=float, default=None, help="the stated limit (default: alpha in model.json)")
    ap.add_argument("--plant", type=int, default=Settings.plant_per_kind, help="planted wrong matches per kind")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    settings = Settings(audit_share=a.share, lowest_per_day=a.lowest, plant_per_kind=a.plant, seed=a.seed)
    if a.limit is not None:
        settings.limit = a.limit
    else:
        model = out_folder(a.run, a.profile) / "model.json"
        if model.exists():
            settings.limit = float(json.loads(model.read_text(encoding="utf-8")).get("alpha") or settings.limit)
    main(a.run, a.profile, settings)
