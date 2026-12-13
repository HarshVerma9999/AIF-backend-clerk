"""python -m src.notegen.pack --run full --profile hard

Builds the matcher pack: one zip the matcher's author can be given. It holds our records, the
counterparty's records and notes, a manifest, and the answer-key rows of the train and cal splits only.

Left out on purpose: every answer-key row of the test split, the hold-out values (key/held_out.json),
each note's layout (key/note_key.csv), the check report (key/checks.json, whose counts would reveal the
held-out break type), the PDFs and the T+1 slice.

The zip unpacks to one folder named like the run (for example full_hard/). Put it in data/notegen/ and
the reader and the label door find it. Records that have no row in the pack's key are test-period records.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import pandas as pd

from .config import PROFILES, REPO, run_dir_name

DATA = ["internal/fills.csv", "counterparty/fills.csv", "counterparty/notes.csv"]
KEYS = ["key/answer_key.csv", "key/difficulty_key.csv"]     # the second exists on medium and hard only
SPLITS = ("train", "cal")
ZIP_TIME = (2026, 1, 1, 0, 0, 0)    # a fixed time stamp, so the same data always gives the same zip


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def pack_contents(run_dir: Path) -> dict[str, bytes]:
    """The files of the pack as name -> bytes. Refuses a run whose checks failed or whose files changed."""
    run_dir = Path(run_dir)
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    checks = run_dir / "key" / "checks.json"
    if not checks.exists() or not json.loads(checks.read_text(encoding="utf-8"))["all_passed"]:
        raise SystemExit(f"pack refused: {run_dir} has no passing check report; build the run again first")
    files: dict[str, bytes] = {}
    for name in DATA + [k for k in KEYS if (run_dir / k).exists()]:
        raw = (run_dir / name).read_bytes()
        if _sha(raw) != manifest["files"][name]:
            raise SystemExit(f"pack refused: {name} changed since the run was written")
        if name in KEYS:
            rows = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False)
            raw = rows[rows["split"].isin(SPLITS)].to_csv(index=False, lineterminator="\n").encode("utf-8")
        files[name] = raw
    meta = {k: v for k, v in manifest.items() if k not in ("files", "pdfs")}
    files["manifest.json"] = json.dumps(dict(
        meta, pack=dict(key_splits=list(SPLITS), source_manifest_sha256=_sha((run_dir / "manifest.json").read_bytes())),
        files={name: _sha(b) for name, b in sorted(files.items())}), indent=2).encode("utf-8")
    return files


def write_pack(run_dir: Path, zip_path: Path) -> Path:
    run_dir, zip_path = Path(run_dir), Path(zip_path)
    files = pack_contents(run_dir)
    with zipfile.ZipFile(zip_path, "w") as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(f"{run_dir.name}/{name}", date_time=ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, files[name], compresslevel=6)
    return zip_path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Write the matcher pack for one run.")
    ap.add_argument("--run", choices=["trial", "full"], required=True)
    ap.add_argument("--profile", choices=PROFILES, default="easy")
    ap.add_argument("--root", default=str(REPO / "data" / "notegen"), help="folder that holds the runs")
    a = ap.parse_args(argv)
    name = run_dir_name(a.run, a.profile)
    run_dir = Path(a.root) / name
    if not (run_dir / "manifest.json").exists():
        sys.exit(f"{run_dir} not found; build it first:  python -m src.notegen --run {a.run} --profile {a.profile}")
    zip_path = write_pack(run_dir, Path(a.root) / f"{name}_matcher_pack.zip")
    data = zip_path.read_bytes()
    with zipfile.ZipFile(zip_path) as z:
        for n in z.namelist():
            print(f"  {n}")
    print(f"{zip_path}  ({len(data) / 1e6:.1f} MB)")
    print(f"SHA-256 {_sha(data)}")
    print(f"Unzip it inside data/notegen/ ; it makes the folder {name}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
