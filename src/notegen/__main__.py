"""python -m src.notegen --run trial            (2,000 trades, 50 PDFs, all checks)
python -m src.notegen --run trial --profile hard   (the same, with the hard difficulty switches on)
python -m src.notegen --run full --confirm-full  (only after the trial is approved and hold-outs are set)

--profile easy (the default) writes data/notegen/<run>/ exactly as before. medium and hard write
data/notegen/<run>_medium/ and data/notegen/<run>_hard/. The T+1 slice adds _t1 to the folder name."""
from __future__ import annotations

import argparse
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from .breaks import plant
from .checks import run_checks, save
from .config import PROFILES, REPO, load, run_dir_name
from .trades import generate, main_window, t1_window
from .world import Calendars
from .write import write_run


def build(cfg, run: str, out_root: Path, slice_: str) -> tuple[Path, dict]:
    cal = Calendars(cfg)
    if slice_ == "main":
        rng = np.random.default_rng(cfg.seed)
        win, n, n_pdf, prefix, out = (main_window(cfg, cal), cfg.runs[run].parent_trades, cfg.runs[run].pdfs,
                                      "", out_root / run_dir_name(run, cfg.profile))
    else:
        rng = np.random.default_rng(cfg.seed + 1000)
        win, n, n_pdf, prefix, out = (t1_window(cfg, cal), cfg.t1_slice.parent_trades[run], cfg.t1_slice.pdfs[run],
                                      "X", out_root / run_dir_name(run, cfg.profile, t1=True))
    # The difficulty switches draw from their own stream, so the main stream is the same on every profile.
    drng = np.random.default_rng([cfg.seed, 3, slice_ != "main"]) if cfg.diff.on else None
    truth = generate(cfg, cal, win, n, rng, trade_prefix="T" + prefix, drng=drng)
    internal, cpty, notes, key = plant(cfg, cal, truth, rng, prefix, drng=drng)
    meta = dict(run=run, slice=slice_, profile=cfg.profile, seed=cfg.seed, parent_trades=n, pdfs=n_pdf,
                window=[str(win.days[0]), str(win.days[-1])])
    manifest = write_run(out, cfg, internal, cpty, notes, key, n_pdf, rng, meta)
    # the hold-out values go only under key/, which the matcher never reads
    (out / "key" / "held_out.json").write_text(cfg.held_out.model_dump_json(indent=2), encoding="utf-8")
    return out, dict(meta=meta, manifest=manifest, rows=dict(internal=len(internal), counterparty=len(cpty),
                                                             notes=len(notes)))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", choices=["trial", "full"], required=True)
    ap.add_argument("--profile", choices=PROFILES, default="easy",
                    help="difficulty profile from config/notegen.yaml (default: easy, today's data)")
    ap.add_argument("--confirm-full", action="store_true")
    ap.add_argument("--out", default=str(REPO / "data" / "notegen"))
    ap.add_argument("--no-repro", action="store_true", help="skip the same-seed rebuild check")
    a = ap.parse_args(argv)
    cfg = load(profile=a.profile)
    if a.run == "full":
        if not a.confirm_full:
            sys.exit("full run needs --confirm-full (run the trial first and approve it)")
        if not cfg.held_out.is_set():
            sys.exit("full run refused: set held_out (break_type, layouts, counterparties) in config/notegen.local.yaml; "
                     "copy config/notegen.local.example.yaml")
    slices = ["main"] + (["t1"] if cfg.t1_slice.enabled else [])
    ok = True
    for sl in slices:
        t0 = time.time()
        out, info = build(cfg, a.run, Path(a.out), sl)
        held_split = cfg.held_out.split if sl == "main" else "t1_slice"
        rep = run_checks(out, cfg, info["meta"]["parent_trades"], info["meta"]["pdfs"], held_split)
        if not a.no_repro:
            with tempfile.TemporaryDirectory() as tmp:
                _, again = build(cfg, a.run, Path(tmp), sl)
            same = again["manifest"]["files"] == info["manifest"]["files"]
            rep.add("leakage", "same seed rebuilds byte-identical files (SHA-256 of every file)", same,
                    f"{len(info['manifest']['files'])} files")
        size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
        csv_size = sum(p.stat().st_size for p in out.rglob("*.csv"))
        n = info["meta"]["parent_trades"]
        full_n = cfg.runs["full"].parent_trades if sl == "main" else cfg.t1_slice.parent_trades["full"]
        proj = (f"{info['rows']['internal']} internal rows, {info['rows']['counterparty']} counterparty rows, "
                f"{info['rows']['notes']} notes; projected full run ({full_n:,} trades): about "
                f"{info['rows']['internal'] * full_n // n:,} internal rows, {csv_size * full_n / n / 1e6:,.0f} MB of CSV")
        rep.add("volume", "projected size of the full run", True, proj)
        save(rep, out, dict(meta=info["meta"], seconds=round(time.time() - t0, 1), total_bytes=size))
        print(f"\n=== {a.run} / {sl} / profile {a.profile}: {out} ({time.time() - t0:.0f}s) ===")
        print(rep.text())
        ok &= rep.ok
    print("\nALL CHECKS PASSED" if ok else "\nSOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
