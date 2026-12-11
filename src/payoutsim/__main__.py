"""python -m src.payoutsim --run trial            (5 days, all checks)
python -m src.payoutsim --run eval             (60 days, for the engine; needs hold-outs set)
python -m src.payoutsim --run full --confirm-full  (only after the trial is approved and hold-outs are set)"""
from __future__ import annotations

import argparse
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from .breaks import plant
from .checks import run_checks, save
from .config import REPO, load
from .settle import settle
from .transfers import generate, window
from .world import Calendars
from .write import write_run


def build(cfg, run: str, out_root: Path) -> tuple[Path, dict]:
    cal = Calendars(cfg)
    size = cfg.runs[run]
    win = window(cfg, cal, size.days)
    rng = np.random.default_rng(cfg.seed)
    truth = generate(cfg, cal, win, size.transfers_per_day, rng)
    ledger, payouts = plant(cfg, cal, truth, rng)
    entries, statements = settle(cfg, cal, win, payouts, np.random.default_rng(cfg.seed + 3))
    out = Path(out_root) / run
    meta = dict(run=run, seed=cfg.seed, days=size.days, transfers=len(ledger),
                window=[str(win.days[0]), str(win.days[-1])])
    manifest = write_run(out, cfg, ledger, payouts, entries, statements, meta)
    # the hold-out values go only under key/, which the readers and the matcher never open
    (out / "key" / "held_out.json").write_bytes(cfg.held_out.model_dump_json(indent=2).encode("utf-8"))
    return out, dict(meta=meta, manifest=manifest, rows=dict(ledger=len(ledger), payouts=len(payouts),
                                                             bank_entries=len(entries), statements=len(statements)))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", choices=["trial", "eval", "full"], required=True)
    ap.add_argument("--confirm-full", action="store_true")
    ap.add_argument("--out", default=str(REPO / "data" / "payoutsim"))
    ap.add_argument("--no-repro", action="store_true", help="skip the same-seed rebuild check")
    a = ap.parse_args(argv)
    cfg = load()
    if a.run == "full" and not a.confirm_full:
        sys.exit("full run needs --confirm-full (run the trial first and approve it)")
    if a.run in ("eval", "full"):
        if not cfg.held_out.is_set():
            sys.exit(f"{a.run} run refused: set held_out (break_type, layouts) in config/payoutsim.local.yaml; "
                     "run python -m src.payoutsim.pick_holdouts")
    t0 = time.time()
    out, info = build(cfg, a.run, Path(a.out))
    rep = run_checks(out, cfg, info["meta"]["days"], cfg.runs[a.run].transfers_per_day)
    if not a.no_repro:
        with tempfile.TemporaryDirectory() as tmp:
            _, again = build(cfg, a.run, Path(tmp))
        rep.add("leakage", "same seed rebuilds byte-identical files (SHA-256 of every file)",
                again["manifest"]["files"] == info["manifest"]["files"], f"{len(info['manifest']['files'])} files")
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    n = info["meta"]["transfers"]
    full_n = cfg.runs["full"].days * cfg.runs["full"].transfers_per_day
    rows = info["rows"]
    rep.add("volume", "projected size of the full run", True,
            f"{rows['ledger']} transfers, {rows['payouts']} partner payout lines, {rows['bank_entries']} bank entries "
            f"in {rows['statements']} statements; full run ({full_n:,} transfers): about {size * full_n / n / 1e6:,.0f} MB")
    save(rep, out, dict(meta=info["meta"], seconds=round(time.time() - t0, 1), total_bytes=size))
    print(f"\n=== {a.run}: {out} ({time.time() - t0:.0f}s) ===")
    print(rep.text())
    print("\nALL CHECKS PASSED" if rep.ok else "\nSOME CHECKS FAILED")
    return 0 if rep.ok else 1


if __name__ == "__main__":
    sys.exit(main())
