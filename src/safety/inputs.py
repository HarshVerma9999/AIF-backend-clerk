"""What the safety net reads: the matcher's output files and the records they point to."""
from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path

import pandas as pd

from src.ingest.readers import read_stage3

REPO = Path(__file__).resolve().parents[2]
PROFILES = ("easy", "medium", "hard")


def data_folder(run: str, profile: str) -> str:
    """The data folder of a run (H2): easy is <run> itself, medium and hard are <run>_<profile>."""
    if profile not in PROFILES:
        raise ValueError(f"profile must be one of {PROFILES}, not {profile!r}")
    return run if profile == "easy" else f"{run}_{profile}"


def out_folder(run: str, profile: str, repo: Path = REPO) -> Path:
    return Path(repo) / "data" / "out" / run / profile


@dataclass
class Inputs:
    """One part's decisions and records. `ours` and `theirs` are indexed by record_id."""
    matches: pd.DataFrame      # ours_id, theirs_id, stage, score, differences
    status: pd.DataFrame       # record_id, source, status, reason
    ours: pd.DataFrame
    theirs: pd.DataFrame
    model: dict

    def copy(self, **changes) -> "Inputs":
        return replace(self, **changes)

    def day_of(self, ours_ids) -> list:
        """The trade day of a match is the trade date on our record."""
        return list(self.ours["trade_date"].reindex(list(ours_ids)))

    def leftover(self, source: str) -> list[str]:
        """Records the matcher did not match by itself (not sure or unpaired)."""
        s = self.status
        return list(s.loc[(s["source"] == source) & (s["status"] != "matched"), "record_id"])


def make_inputs(matches: pd.DataFrame, status: pd.DataFrame, ours: pd.DataFrame, theirs: pd.DataFrame,
                model: dict | None = None) -> Inputs:
    """Keep only the records the matcher decided, and check that every match points to a record."""
    matches = matches.reset_index(drop=True).copy()
    matches["differences"] = matches["differences"].fillna("")
    ids = set(status["record_id"])
    ours = ours[ours["record_id"].isin(ids)].set_index("record_id")
    theirs = theirs[theirs["record_id"].isin(ids)].set_index("record_id")
    lost = set(matches["ours_id"]) - set(ours.index) | set(matches["theirs_id"]) - set(theirs.index)
    if lost:
        raise ValueError(f"{len(lost)} matched records are not in the data, for example {sorted(lost)[:3]}")
    return Inputs(matches, status.reset_index(drop=True), ours, theirs, model or {})


def load(run: str, profile: str, repo: Path = REPO) -> Inputs:
    out, data = out_folder(run, profile, repo), Path(repo) / "data" / "notegen" / data_folder(run, profile)
    if not (out / "matches.csv").exists():
        raise FileNotFoundError(f"{out}/matches.csv is missing. Run first: python3 run_stage3.py --run {run} "
                                f"--profile {profile}")
    matches = pd.read_csv(out / "matches.csv", dtype={"ours_id": str, "theirs_id": str, "stage": str})
    status = pd.read_csv(out / "status.csv", dtype=str, keep_default_na=False)
    model = json.loads((out / "model.json").read_text(encoding="utf-8")) if (out / "model.json").exists() else {}
    ours, theirs, _notes, _report = read_stage3(data)
    return make_inputs(matches, status, ours, theirs, model)
