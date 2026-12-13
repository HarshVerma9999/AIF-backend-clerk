"""The dashboard's back end (K3). Owner: Krishna Mathur. Start it with:

    python3 -m uvicorn src.api.main:app --reload

It reads the matcher's output files (data/out/<run>/<profile>/), the results files and the records, and keeps
the clerk's verdicts in SQLite (src/approval/store.py). Settings come from CLERK_RUN, CLERK_PROFILE (easy, medium or hard) and
CLERK_DB. Plain code only: nothing here calls a model or sends anything anywhere.
"""
from __future__ import annotations

import json
import os
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from src.api.cases import (STATUSES, RecordBook, case_detail, list_cases, load_run, out_dir, parse_case_id,
                           stage3_records)
from src.approval import store

REPO = Path(__file__).resolve().parents[2]


@dataclass
class Settings:
    run: str = "trial"
    profile: str = "easy"
    out_dir: Path | None = None
    results_path: Path | None = None
    db_path: Path = store.DEFAULT_DB
    records: Callable[[str, str], RecordBook] = stage3_records

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(run=os.environ.get("CLERK_RUN", "trial"), profile=os.environ.get("CLERK_PROFILE", "easy"),
                   db_path=Path(os.environ.get("CLERK_DB", str(store.DEFAULT_DB))))

    def folder(self) -> Path:
        return self.out_dir or out_dir(self.run, self.profile)

    def results(self) -> Path:
        return self.results_path or REPO / "results" / f"stage3_{self.profile}.json"


class FeedbackIn(BaseModel):
    case_id: str
    ours_id: str = ""
    theirs_id: str = ""
    verdict: str
    break_type: str = ""
    note: str = ""
    clerk: str


def earlier_notes(con, records: RecordBook, case_id: str, broker: str, limit: int = 3) -> list[dict]:
    """The newest notes clerks left on other cases from the same broker."""
    out = []
    for f in reversed(store.list_feedback(con)):
        if not f["note"] or f["case_id"] == case_id:
            continue
        try:
            _, _, src, rid = parse_case_id(f["case_id"])
        except ValueError:
            continue
        r = records.get(src, rid)
        if broker and r and r.get("broker_code") == broker:
            out.append({k: f[k] for k in ("note", "clerk", "time", "verdict", "case_id")})
        if len(out) >= limit:
            break
    return out


def create_app(settings: Settings | None = None) -> FastAPI:
    s = settings or Settings.from_env()
    app = FastAPI(title="Counterfoil clerk API", version="0.1")
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                       allow_methods=["*"], allow_headers=["*"])
    cache: dict = {}

    def run_files():
        try:
            return load_run(s.folder())
        except FileNotFoundError as e:
            raise HTTPException(503, str(e))

    def records() -> RecordBook:
        if "records" not in cache:
            try:
                cache["records"] = s.records(s.run, s.profile)
            except FileNotFoundError as e:
                raise HTTPException(503, f"{e}. Build the data with: python3 -m src.notegen --run {s.run} --profile {s.profile}")
        return cache["records"]

    def has_case(rf, cid: str) -> bool:
        try:
            _, _, src, rid = parse_case_id(cid)
        except ValueError:
            return False
        return not rf.status[(rf.status["source"] == src) & (rf.status["record_id"] == rid)].empty

    @app.get("/api/health")
    def health():
        try:
            model = load_run(s.folder()).model.get("model_version", "")
        except FileNotFoundError:
            model = ""
        return {"ok": True, "mode": "live", "run": s.run, "profile": s.profile, "model_version": model, "data": "simulated"}

    @app.get("/api/overview")
    def overview():
        rf = run_files()
        counts = {src: {st: int(n) for st, n in g.groupby("status").size().items()} for src, g in rf.status.groupby("source")}
        path = s.results()
        res = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        return {"run": s.run, "profile": s.profile, "counts": counts, "validate": res.get("validate"),
                "limit": res.get("limit"), "model": rf.model, "source_file": path.name}

    @app.get("/api/cases")
    def cases(status: str = Query("not_sure")):
        if status not in STATUSES:
            raise HTTPException(422, f"status must be one of {', '.join(STATUSES)}")
        return list_cases(run_files(), records(), s.run, s.profile, status)

    @app.get("/api/cases/{case_id:path}")
    def case(case_id: str):
        rf, rec = run_files(), records()
        if not has_case(rf, case_id):
            raise HTTPException(404, f"There is no case {case_id} in this run.")
        _, _, src, rid = parse_case_id(case_id)
        broker = (rec.get(src, rid) or {}).get("broker_code", "")
        with closing(store.connect(s.db_path)) as con:
            notes = earlier_notes(con, rec, case_id, broker)
            history = store.list_feedback(con, case_id)
        return case_detail(rf, rec, case_id, notes) | {"history": history}

    @app.post("/api/feedback", status_code=201)
    def feedback(body: FeedbackIn):
        rf = run_files()
        if not has_case(rf, body.case_id):
            raise HTTPException(404, f"There is no case {body.case_id} in this run.")
        with closing(store.connect(s.db_path)) as con:
            try:
                return store.save_feedback(con, model_version=rf.model.get("model_version", ""), **body.model_dump())
            except store.StoreError as e:
                raise HTTPException(422, str(e))

    @app.get("/api/feedback")
    def feedback_list(case_id: str | None = None):
        with closing(store.connect(s.db_path)) as con:
            return store.list_feedback(con, case_id)

    return app


app = create_app()
