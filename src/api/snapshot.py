"""Write the snapshot that the dashboard's demo mode reads (K3). Owner: Krishna Mathur.

    python3 -m src.api.snapshot --run trial --profile easy --cases 300

It starts the API in-process on a scratch database, so no real clerk's name or note gets in. It runs #14's
rule-based stand-in desk once, asks every GET route the dashboard uses, and writes the answers to
dashboard/public/snapshot.json. Demo mode (VITE_DATA_MODE=demo, used on Vercel) answers the same paths from
that file. Only simulated data goes in: the matcher's 4b files (validation days only), the results file and
invented names. Nothing from the answer key, the hold-outs or the test split; tests/test_api.py checks the keys.
"""
from __future__ import annotations

import argparse
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from src.api.main import REPO, Settings, create_app

OUT = REPO / "dashboard" / "public" / "snapshot.json"
# Answer-key and split columns (data/notegen/<run>/key/). None may appear anywhere in the snapshot.
FORBIDDEN = {"pair_record_id", "same_trade", "break_field", "harmless_diff_types", "split", "rounding_gap",
             "layout_id", "answer_key", "held_out"}


def forbidden_keys(obj) -> set[str]:
    """Every forbidden key found anywhere in a JSON value."""
    if isinstance(obj, dict):
        found = {k for k in obj if k in FORBIDDEN}
        for v in obj.values():
            found |= forbidden_keys(v)
        return found
    if isinstance(obj, list):
        return set().union(*(forbidden_keys(v) for v in obj)) if obj else set()
    return set()


def build(settings: Settings, n_cases: int = 300) -> dict:
    """Ask the API every GET route the dashboard uses; keep the answers by path."""
    from fastapi.testclient import TestClient
    client = TestClient(create_app(settings))
    routes: dict = {}

    def get(path: str):
        r = client.get(path)
        body = r.json()
        routes[path] = body if r.status_code == 200 else {"__error__": r.status_code, "detail": body.get("detail", "")}
        return routes[path]

    get("/api/approvals")  # first, so the stand-in desk's steps are in the trail
    cases = []
    for status in ("not_sure", "unpaired"):
        rows = get(f"/api/cases?status={status}")
        cases += rows if isinstance(rows, list) else []
    for c in cases[:n_cases]:
        get(f"/api/cases/{c['case_id']}")
    for path in ("/api/health", "/api/overview", "/api/feedback", "/api/audit-trail?limit=300",
                 "/api/audit-trail/verify", "/api/audit-sample", "/api/learning"):
        get(path)
    if isinstance(routes["/api/health"], dict) and "mode" in routes["/api/health"]:
        routes["/api/health"]["mode"] = "demo"
    snap = {"generated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "run": settings.run,
            "profile": settings.profile, "data": "simulated", "routes": routes}
    bad = forbidden_keys(snap)
    if bad:
        raise ValueError(f"The snapshot would carry answer-key columns: {', '.join(sorted(bad))}")
    return snap


def main(run: str, profile: str, n_cases: int, out: Path) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        snap = build(Settings(run=run, profile=profile, db_path=Path(tmp) / "clerk.sqlite"), n_cases)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snap, separators=(",", ":"), default=str), encoding="utf-8")
    n = sum(p.startswith("/api/cases/") for p in snap["routes"])
    print(f"Wrote {out} ({out.stat().st_size / 1024:.0f} KB): {n} cases, {len(snap['routes'])} routes.")
    return snap


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", default="trial")
    ap.add_argument("--profile", default="easy", choices=("easy", "medium", "hard"))
    ap.add_argument("--cases", type=int, default=300)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    main(a.run, a.profile, a.cases, a.out)
