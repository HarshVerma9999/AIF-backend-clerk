"""One guarded learning round from the clerk's verdicts (A3). A person starts it; it is never run while
the clerk is working.

    python run_learning.py --run trial --profile hard --db path/to/feedback.db   # the stated limit, 1 in 1,000
    python run_learning.py --run trial --db path/to/feedback.db --alpha 0.01

Reads every verdict in the `feedback` table, refits the matcher with them, and promotes the new model only
if it passes the stated limit on the calibration days and pairs no fewer records on the validation days
(src/matcher/learn.py). If promoted, the 4b files in data/out/<run>/<profile>/ are rewritten from the new
model. Either way the round is appended to learning_log.jsonl there, and the verdicts held for a second
person are written to held_for_second_person.csv. Nothing goes to results/: that is the experiment (Phase 5).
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

from run_stage3 import write_outputs  # noqa: E402
from src.domains.stage3 import Stage3Domain  # noqa: E402
from src.matcher.learn import learn_round, read_feedback  # noqa: E402
from src.matcher.stage3 import PROFILES, data_run, matcher, predict  # noqa: E402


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
    ap.add_argument("--profile", default="easy", choices=PROFILES)
    ap.add_argument("--db", required=True, help="the SQLite file holding the dashboard's feedback table (K3)")
    ap.add_argument("--alpha", type=float, default=0.001, help="the stated limit on wrong automatic matches")
    a = ap.parse_args()
    main(a.run, a.profile, a.db, a.alpha)
