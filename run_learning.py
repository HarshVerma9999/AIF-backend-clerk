"""One guarded learning round from the clerk's verdicts (A3). A person starts it; it is never run while
the clerk is working.

    python run_learning.py --run trial --profile hard --db path/to/feedback.db   # the stated limit, 1 in 1,000
    python run_learning.py --run trial --db path/to/feedback.db --alpha 0.01

Reads every verdict in the `feedback` table, refits the matcher with them, and promotes the new model only
if it passes the stated limit on the calibration days and pairs no fewer records on the validation days
(src/matcher/learn.py). If promoted, the 4b files in data/out/<run>/<profile>/ are rewritten from the new
model. Either way the round is appended to learning_log.jsonl there, and the verdicts held for a second
person are written to held_for_second_person.csv.

The experiment (Phase 5) proves it learns, on SIMULATED data, inside the train and cal splits only:

    python run_learning.py --experiment                       # all three profiles -> results/learning.json
    python run_learning.py --experiment --profile hard --new CP02

One counterparty is treated as new: its records are taken out of the fit, calibrate and select days, so
the matcher has never seen it and sends all its cases to the clerk. The simulated clerk (task Y2) gives
verdicts on its cases from the fit days in rounds (100, 300, 1,000 cases in all), and each round is one
guarded learning round. After each round we measure, on the validate days, the share of that
counterparty's confirmations paired automatically and the wrong automatic matches. Once with a careful
clerk and once with a clerk who is wrong on 5% of cases.
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
warnings.filterwarnings("ignore")

import pandas as pd  # noqa: E402

from run_stage3 import write_outputs  # noqa: E402
from src.domains.stage3 import Stage3Domain  # noqa: E402
from src.matcher.learn import learn_round, read_feedback  # noqa: E402
from src.matcher.pipeline import STATED_LIMIT  # noqa: E402
from src.matcher.stage3 import PROFILES, data_run, matcher, predict  # noqa: E402
from src.scorecard import clerk  # noqa: E402

CLERK_DAYS = "clerk_days"         # the new counterparty's records on the fit days: what the clerk reviews
ROUNDS = (100, 300, 1000)
ERROR_RATES = (0.0, 0.05)


class NewCounterparty(Stage3Domain):
    """The run with one counterparty treated as new: gone from the calibrate and select days, and its fit-day
    records moved to CLERK_DAYS, where only the clerk sees them. The validate days are unchanged."""

    def __init__(self, run: str, new: str, root=None):
        super().__init__(run, root)
        self.new = new

    def data(self):
        if self._data is None:
            for d in super().data()[:2]:
                x = d[self.spec.segment_field] == self.new
                d.loc[x & (d["part"] == "fit"), "part"] = CLERK_DAYS
                d.loc[x & d["part"].isin(["calibrate", "select"]), "part"] = "dropped"
        return self._data


def measure(M, domain, new: str, alpha: float) -> dict:
    """On the validate days: the new counterparty's share paired automatically, and wrong automatic matches."""
    pr = M.predict("valid", alpha)
    m, st = pr["methods"][STATED_LIMIT][0], pr["stage"]
    wrong = domain.label_pairs(m, "valid", purpose="train").to_numpy() == 0
    x = (m["theirs_id"].map(st.segment_of) == new).to_numpy()
    n_new = int((st.t[domain.spec.segment_field] == new).sum())
    return {"threshold": M.thresholds[("lgbm", alpha)], "new_counterparty_seen": new in M.seen_segments,
            "new_confirmations": n_new, "new_auto_matched": int(x.sum()),
            "new_share_auto_matched": round(float(x.sum()) / max(1, n_new), 4),
            "new_wrong_auto_matches": int((wrong & x).sum()),
            "all_auto_matches": int(len(m)), "all_wrong_auto_matches": int(wrong.sum())}


def curve(folder: str, new: str, error_rate: float, alpha: float, root=None) -> list[dict]:
    dom = NewCounterparty(folder, new, root)
    cases = dom.stage(CLERK_DAYS).cand[["ours_id", "theirs_id"]].sample(frac=1, random_state=0)
    deployed = matcher(dom).fit()
    rows = [{"round": 0, "verdicts": 0, "promoted": None, "reason": "no verdicts yet", "verdicts_held": 0,
             **measure(deployed, dom, new, alpha)}]
    feedback, through, done = pd.DataFrame(columns=clerk.FEEDBACK_COLUMNS), None, 0
    for i, n in enumerate(ROUNDS, start=1):
        batch = cases.iloc[done:n]
        done = min(n, len(cases))
        if len(batch):
            v = clerk.verdict(batch, folder, "train", error_rate=error_rate, seed=7, time=f"2026-12-14T00:00:{i:02d}")
            feedback = pd.concat([feedback, v], ignore_index=True)
        r = learn_round(dom, matcher, feedback, through=through, verdict_split=CLERK_DAYS, alpha=alpha)
        if r["promoted"]:
            through, deployed = feedback["time"].max(), r["model"]
        rows.append({"round": i, "verdicts": int(len(feedback)), "promoted": r["promoted"], "reason": r["reason"],
                     "verdicts_held": int(len(r["held"])), **measure(deployed, dom, new, alpha)})
        print(f"    round {i}: {len(feedback)} verdicts, promoted={r['promoted']}, "
              f"auto share {rows[-1]['new_share_auto_matched']:.1%}, wrong {rows[-1]['new_wrong_auto_matches']}")
    return rows


def experiment(run: str, profiles, new: str | None, alpha: float, root=None) -> dict:
    out = {"note": "SIMULATED data; train and cal splits only (validate days); the test split is not used. "
                   "Verdicts come from the simulated clerk (clerk='simulated').",
           "alpha": alpha, "rounds": list(ROUNDS), "profiles": {}}
    for profile in profiles:
        folder = data_run(run, profile)
        plain = Stage3Domain(folder, root)
        seg = plain.spec.segment_field
        pick = new or plain.stage("valid").t[seg].value_counts().index[0]   # most confirmations on validate days
        print(f"{profile}: {pick} treated as new")
        res = {"new_counterparty": pick,
               "clerk_cases_available": int(len(NewCounterparty(folder, pick, root).stage(CLERK_DAYS).cand)),
               "reference_never_new": measure(matcher(plain).fit(), plain, pick, alpha)}
        for e in ERROR_RATES:
            print(f"  clerk wrong on {e:.0%} of cases")
            res[f"clerk_wrong_{e:.2f}"] = curve(folder, pick, e, alpha, root)
        out["profiles"][profile] = res
    path = REPO / "results" / ("learning.json" if run == "trial" else f"learning_{run}.json")   # trial keeps its name
    path.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(f"-> {path.relative_to(REPO)}")
    return out


def main(run: str, profile: str, db: str, alpha: float, root=None) -> dict:
    out_dir = REPO / "data" / "out" / run / profile
    card = out_dir / "model.json"
    through = json.loads(card.read_text(encoding="utf-8")).get("verdicts_through") if card.exists() else None
    feedback = read_feedback(db)
    print(f"{len(feedback)} verdicts in the feedback table; the current model used those up to {through}")

    folder = data_run(run, profile)
    r = learn_round(Stage3Domain(folder, root), matcher, feedback, through=through, alpha=alpha)
    print(("PROMOTED: " if r["promoted"] else "NOT PROMOTED: ") + r["reason"])
    if r["promoted"]:
        write_outputs(predict(folder, "valid", alpha, matcher=r["model"]), run, profile)
    out_dir.mkdir(parents=True, exist_ok=True)
    r["held"].to_csv(out_dir / "held_for_second_person.csv", index=False)
    entry = {"time": datetime.now().isoformat(timespec="seconds"), "run": run, "profile": profile,
             **{k: r[k] for k in ("alpha", "promoted", "reason", "old", "new")}}
    with open(out_dir / "learning_log.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, default=str) + "\n")
    print(json.dumps({"old": r["old"], "new": r["new"]}, indent=2, default=str))
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="trial")
    ap.add_argument("--profile", default=None, choices=PROFILES, help="default: easy (one round), all (experiment)")
    ap.add_argument("--db", help="the SQLite file holding the dashboard's feedback table (K3)")
    ap.add_argument("--experiment", action="store_true", help="the learning curve with the simulated clerk")
    ap.add_argument("--new", help="experiment: the counterparty treated as new (default: the busiest)")
    ap.add_argument("--alpha", type=float, default=0.001, help="the stated limit on wrong automatic matches")
    a = ap.parse_args()
    if a.experiment:
        experiment(a.run, [a.profile] if a.profile else PROFILES, a.new, a.alpha)
    elif not a.db:
        ap.error("--db is required for a learning round")
    else:
        main(a.run, a.profile or "easy", a.db, a.alpha)
