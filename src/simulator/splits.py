"""The data splits, the hold-outs and the locked test set. Owner: Yash Petkar.

  train       15 days  Sep 2026   brokers B01-B09, no "Account" breaks
  cal_fit     10 days  Sep-Oct    for score calibration (isotonic)
  cal_select  10 days  Oct        for choosing the stated-limit threshold
  valid       10 days  Oct-Nov    adds held-out brokers B10-B12 and the held-out break type
  test        10 days  Dec        LOCKED: generated once, checksummed, scored once at the end
  valid_s1..  5 days each         fresh seeds, to check results do not hang on one seed

Validation spans the 25 October clock change; the locked test spans Christmas holidays.
Different days and seeds per split, so no trade appears in two splits.
"""
from __future__ import annotations

import json
from pathlib import Path

from src.common.calendar import REPO
from src.simulator.generate import SimConfig, generate_split
from src.simulator.world import broker_table, make_instruments

SIM_ROOT = REPO / "data" / "sim"
LOCK_FILE = REPO / "data" / "locked_test_lock.json"
REF_DIR = REPO / "data" / "reference"

SPLITS = {
    "train": SimConfig("train", "2026-09-01", 15, seed=101),
    "cal_fit": SimConfig("cal_fit", "2026-09-22", 10, seed=202),
    "cal_select": SimConfig("cal_select", "2026-10-06", 10, seed=203),
    "valid": SimConfig("valid", "2026-10-20", 10, seed=303, include_held_out_brokers=True,
                       include_held_out_break_type=True),
    "test": SimConfig("test", "2026-12-14", 10, seed=404, include_held_out_brokers=True,
                      include_held_out_break_type=True),
}
ROBUSTNESS_SEEDS = [911, 922, 933, 944, 955]
for _i, _s in enumerate(ROBUSTNESS_SEEDS, start=1):
    SPLITS[f"valid_s{_i}"] = SimConfig(f"valid_s{_i}", "2026-11-03", 5, seed=_s,
                                       include_held_out_brokers=True,
                                       include_held_out_break_type=True)


def write_reference() -> None:
    """Public reference data the matcher may read: the instrument master and broker names."""
    REF_DIR.mkdir(parents=True, exist_ok=True)
    inst = make_instruments()
    inst[["isin", "ticker", "name", "venue", "quote_ccy"]].to_csv(REF_DIR / "instruments.csv", index=False)
    broker_table().to_csv(REF_DIR / "brokers.csv", index=False)


def generate(names: list[str] | None = None, force: bool = False) -> dict:
    write_reference()
    inst = make_instruments()
    out = {}
    for name in names or list(SPLITS):
        man = SIM_ROOT / name / "manifest.json"
        if man.exists() and not force:
            out[name] = json.loads(man.read_text(encoding="utf-8"))
            continue
        out[name] = generate_split(SPLITS[name], SIM_ROOT, inst)
        if name == "test":
            lock_test(out[name])
    return out


def lock_test(manifest: dict) -> None:
    LOCK_FILE.write_text(json.dumps({
        "note": "Locked test set. Generated once; scored once, for the final report.",
        "config": manifest["config"], "files": manifest["files"]}, indent=2, default=str),
        encoding="utf-8")


def check_lock() -> bool:
    """True if the test files on disk are exactly the ones that were locked."""
    if not LOCK_FILE.exists():
        return False
    lock = json.loads(LOCK_FILE.read_text(encoding="utf-8"))
    man = json.loads((SIM_ROOT / "test" / "manifest.json").read_text(encoding="utf-8"))
    return {k: v["sha256"] for k, v in lock["files"].items()} == \
           {k: v["sha256"] for k, v in man["files"].items()}
