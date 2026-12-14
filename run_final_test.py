"""The one locked-test run (task Y3), on SIMULATED data.

    python3 run_final_test.py --rehearse      # trial_hard run, calibration days only; never touches a test split
    python3 run_final_test.py --hard full_hard --medium full_medium --easy full --confirm-once

The folders are the ones `python3 -m src.notegen --run full --profile <profile>` writes under data/notegen/.

It runs only if the tag matcher-frozen exists and the matcher's files are the tagged ones. It writes
results/final_test.json once; with that file present the hard test is never scored again (a later call
only finishes missing results/stress_<profile>.json files). No matcher logic lives here.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import warnings
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
warnings.filterwarnings("ignore")

from src.domains.stage3 import Stage3Domain  # noqa: E402
from src.matcher.stage3 import MAIN, fit, predict  # noqa: E402
from src.scorecard import labels  # noqa: E402
from src.scorecard.holdouts import holdout_rows  # noqa: E402
from src.scorecard.stage3 import score_stage3  # noqa: E402

TAG, ALPHA = "matcher-frozen", 0.001
FROZEN = ["src/matcher", "src/domains", "config/domains", "src/common", "src/ingest"]
SHORT = {"Exact rules only": "exact", "Exact + tolerance rules": "tolerance", MAIN: "model"}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()


def frozen_commit() -> str:
    """The tagged commit, after checking the matcher on disk is exactly the tagged one."""
    try:
        commit = git("rev-list", "-n", "1", f"refs/tags/{TAG}")
    except subprocess.CalledProcessError:
        sys.exit(f"refused: there is no tag {TAG!r} yet (ask Harsh to tag it, then: git fetch --tags)")
    if git("diff", "--name-only", commit, "--", *FROZEN) or git("status", "--porcelain", "--", *FROZEN):
        sys.exit(f"refused: the matcher files differ from {TAG}: run  git checkout {TAG} -- {' '.join(FROZEN)}")
    return commit


def check_run(run: str, profile: str) -> list[str]:
    """Fail before anything is scored if a run folder is missing, changed or built with another profile.

    Returns the data checks (key/checks.json) that failed, so a stress result can say so. The hard
    folders, where the locked test is scored, must have passed every check."""
    failed = []
    for folder in [run] + ([f"{run}_t1"] if profile == "hard" else []):
        path = labels.STAGE3_ROOT / folder
        if not (path / "manifest.json").exists():
            sys.exit(f"refused: no data in {path}")
        built = json.loads((path / "manifest.json").read_text(encoding="utf-8")).get("profile")
        if built != profile:
            sys.exit(f"refused: {path} says profile {built!r}, expected {profile!r}")
        if not labels.check_stage3_files(path):
            sys.exit(f"refused: files in {path} changed since they were written")
        checks = json.loads((path / "key" / "checks.json").read_text(encoding="utf-8"))["checks"]
        bad = [f"{folder}: {c['group']}: {c['check']}" for c in checks if c["passed"] is not True]
        if bad and profile == "hard":
            sys.exit(f"refused: the hard data failed a data check ({bad[0]})")
        failed += bad
    return failed


def score(M, data: str, split: str, run: str, key_split: str, final: bool) -> dict:
    """Decide the `split` records of folder `data` with the fitted matcher M, then mark them."""
    M.domain = Stage3Domain(data)
    out = predict(data, split, ALPHA, matcher=M)
    records = None
    if split == "valid":                   # rehearsal: only part of the cal split was decided
        records = set(out["stage"].o["record_id"]) | set(out["stage"].t["record_id"])
    methods = {SHORT[n]: score_stage3(m, s, run, key_split, records=records, final=final, alpha=ALPHA)
               for n, (m, s) in out["methods"].items()}
    main = methods["model"]
    passed = main["auto_matches"] > 0 and main["wrong_share"] <= ALPHA and main["wrong_share_upper95"] <= ALPHA
    return {"methods": methods, "passed": bool(passed),
            "verdict": f"{main['wrong_auto_matches']} wrong in {main['auto_matches']} automatic matches (of which "
                       f"{main['wrong_of_which_interchangeable_swaps']} interchangeable swaps, still counted); upper bound "
                       f"{main['wrong_share_upper95']:.5f}; limit {ALPHA}: {'within' if passed else 'NOT within'}",
            "held_out": holdout_rows(out["matches"], out["status"], run, key_split, final)}


def save(path: Path, result: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(f"wrote {path}\n  {result.get('verdict', '')}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="The one locked-test run.")
    ap.add_argument("--hard", default="full_hard", help="folder under data/notegen/ built with --profile hard")
    ap.add_argument("--medium", help="folder built with --profile medium")
    ap.add_argument("--easy", help="folder built with --profile easy")
    ap.add_argument("--confirm-once", action="store_true", help="yes, score the locked test now")
    ap.add_argument("--rehearse", action="store_true", help="trial run on calibration days; no test split, no tag")
    ap.add_argument("--rehearse-run", default="trial_hard", help="the trial folder the rehearsal uses")
    a = ap.parse_args(argv)

    if a.rehearse:
        r = a.rehearse_run
        M = fit(r)
        result = {"rehearsal": True, "run": r, "hard": score(M, r, "valid", r, "cal", False),
                  "t1": score(M, f"{r}_t1", "test", r, "t1_slice", False)}
        save(REPO / "data" / "out" / "rehearsal_final_test.json", result)
        for part in ("hard", "t1"):            # the rehearsal has no top-level verdict: print both parts
            print(f"  rehearsal {part}: {result[part]['verdict']}")
        return 0

    commit = frozen_commit()
    results = REPO / "results"
    final_file = results / "final_test.json"
    done = json.loads(final_file.read_text(encoding="utf-8")) if final_file.exists() else None
    if done and done["commit"] != commit:
        sys.exit("refused: the test was already scored at another commit; it is not run twice")
    if not done and not a.confirm_once:
        sys.exit("refused: add --confirm-once. The locked test is scored once and cannot be redone.")
    runs = {p: r for p, r in (("hard", a.hard), ("medium", a.medium), ("easy", a.easy)) if r}
    failed = {profile: check_run(run, profile) or [] for profile, run in runs.items()}

    M = fit(a.hard)                        # trained on the hard run's train and cal days only
    head = {"note": "SIMULATED data.", "tag": TAG, "commit": commit, "alpha": ALPHA, "delta": 0.05,
            "threshold": M.thresholds[("lgbm", ALPHA)]}
    if done:
        print("results/final_test.json exists: the hard test is not scored again")
    else:
        done = {**head, "run": a.hard, **score(M, a.hard, "test", a.hard, "test", True)}
        save(final_file, done)

    todo = [("hard", None, None, None)] + [(p, runs[p], runs[p], "test") for p in ("medium", "easy") if p in runs]
    todo.append(("t1", f"{a.hard}_t1", a.hard, "t1_slice"))
    for profile, data, run, key_split in todo:
        path = results / f"stress_{profile}.json"
        if path.exists():
            print(f"{path.name} exists: skipped")
        elif profile == "hard":
            save(path, {**done, "scenario": "hard"})
        else:
            save(path, {**head, "scenario": profile, "data_checks_failed": failed.get(profile, []),
                        **score(M, data, "test", run, key_split, key_split == "test")})
    missing = [p for p in ("medium", "easy") if not (results / f"stress_{p}.json").exists()]
    if missing:
        print("not run yet:", ", ".join(missing))
    return 0


if __name__ == "__main__":
    sys.exit(main())
