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

import pandas as pd
from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from src.api.cases import (STATUSES, RecordBook, case_detail, list_cases, load_run, out_dir, parse_case_id,
                           stage3_records)
from src.api.desk import Desk, default_book
from src.approval import store
from src.common.stats import cp_upper

REPO = Path(__file__).resolve().parents[2]


@dataclass
class Settings:
    run: str = "trial"
    profile: str = "easy"
    out_dir: Path | None = None
    results_path: Path | None = None
    db_path: Path = store.DEFAULT_DB
    records: Callable[[str, str], RecordBook] = stage3_records
    agent_domain: str = "trades"
    desk: Desk | None = None
    safety_path: Path | None = None
    learning_path: Path | None = None

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(run=os.environ.get("CLERK_RUN", "trial"), profile=os.environ.get("CLERK_PROFILE", "easy"),
                   db_path=Path(os.environ.get("CLERK_DB", str(store.DEFAULT_DB))),
                   agent_domain=os.environ.get("CLERK_AGENT_DOMAIN", "trades"))

    def folder(self) -> Path:
        return self.out_dir or out_dir(self.run, self.profile)

    def results(self) -> Path:
        return self.results_path or REPO / "results" / f"stage3_{self.profile}.json"

    def safety(self) -> Path:
        return self.safety_path or REPO / "results" / f"safety_{self.profile}.json"

    def learning(self) -> Path:
        return self.learning_path or REPO / "results" / "learning.json"


class FeedbackIn(BaseModel):
    case_id: str
    ours_id: str = ""
    theirs_id: str = ""
    verdict: str
    break_type: str = ""
    note: str = ""
    clerk: str


class AuditCheckIn(BaseModel):
    ours_id: str
    theirs_id: str
    result: str
    clerk: str


SAMPLE_COLUMNS = ["ours_id", "theirs_id", "score", "picked_because"]


def _json(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


class DecisionIn(BaseModel):
    clerk: str
    note: str = ""
    edited_body: str | None = None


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
    desk = s.desk or Desk(s.db_path, lambda: default_book(s.agent_domain))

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
        with closing(store.connect(s.db_path)) as con:
            fb = store.list_feedback(con)
            ok, _, n = store.verify_chain(con)
        status_row = {"pending_approvals": desk.summary()["pending"] if desk.loaded else None,
                      "verdicts_real": sum(f["clerk"] != "simulated" for f in fb),
                      "verdicts_simulated": sum(f["clerk"] == "simulated" for f in fb), "chain_ok": ok, "events": n}
        return {"run": s.run, "profile": s.profile, "counts": counts, "validate": res.get("validate"),
                "limit": res.get("limit"), "fit": res.get("fit"), "model": rf.model, "source_file": path.name,
                "status_row": status_row}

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

    # ---------------------------------------------------------------- approvals: the orchestrator's gate (#14)
    def open_desk() -> Desk:
        try:
            desk.ensure()
        except FileNotFoundError as e:
            raise HTTPException(503, f"{e}. Build #14's simulated trade data first (see dashboard/README.md).")
        return desk

    @app.get("/api/approvals")
    def approvals():
        d = open_desk()
        return {"summary": d.summary(), "pending": d.pending(), "decided": d.decided()}

    def decide(case_id: str, body: DecisionIn, decision: str):
        d = open_desk()
        try:
            return d.decide(case_id, body.clerk, decision, edited_body=body.edited_body, note=body.note)
        except KeyError:
            raise HTTPException(404, f"Case {case_id} has no draft waiting for approval.")
        except PermissionError as e:
            raise HTTPException(423, str(e))
        except ValueError as e:
            raise HTTPException(422, str(e))

    @app.post("/api/approvals/{case_id:path}/approve")
    def approve(case_id: str, body: DecisionIn = Body(...)):
        return decide(case_id, body, "approve")

    @app.post("/api/approvals/{case_id:path}/reject")
    def reject(case_id: str, body: DecisionIn = Body(...)):
        return decide(case_id, body, "reject")

    # ---------------------------------------------------------------- the audit trail (src/audit/log.py)
    @app.get("/api/audit-trail")
    def audit_trail(limit: int = Query(200, ge=1, le=5000)):
        with closing(store.connect(s.db_path)) as con:
            return store.list_events(con, limit)

    @app.get("/api/audit-trail/verify")
    def audit_verify():
        with closing(store.connect(s.db_path)) as con:
            ok, bad, n = store.verify_chain(con)
        return {"ok": ok, "first_bad": bad, "checked": n}

    # ---------------------------------------------------------------- audit sample: H3's Net 1, read only
    def sample_rows() -> list[dict] | None:
        f = s.folder() / "audit_sample.csv"
        if not f.exists():
            return None
        df = pd.read_csv(f, dtype=str).fillna("")
        missing = [c for c in SAMPLE_COLUMNS if c not in df.columns]
        if missing:
            raise HTTPException(503, f"{f.name} has no column {', '.join(missing)}. The layout is agreed on #18.")
        return df[SAMPLE_COLUMNS].to_dict("records")

    def audit_view(rows) -> dict:
        with closing(store.connect(s.db_path)) as con:
            counts = store.audit_check_counts(con)
            done = {(c["ours_id"], c["theirs_id"]): c for c in store.list_audit_checks(con)}
        model = _json(s.folder() / "model.json") or {}
        safety = _json(s.safety())
        k, m = counts["wrong"], counts["checked"]
        for r in rows or []:
            c = done.get((r["ours_id"], r["theirs_id"]))
            r["result"], r["clerk"] = (c["result"], c["clerk"]) if c else ("", "")
        return {"available": rows is not None, "rows": rows or [], "checked": m, "wrong": k,
                "upper95": cp_upper(k, m) if m else None, "limit": model.get("alpha"),
                "alarm": bool(safety.get("alarm")) if isinstance(safety, dict) else False,
                "safety_file": s.safety().name if safety is not None else None,
                "command": f"python3 run_safety.py --run {s.run} --profile {s.profile}"}

    @app.get("/api/audit-sample")
    def audit_sample():
        return audit_view(sample_rows())

    @app.post("/api/audit-sample/check", status_code=201)
    def audit_check(body: AuditCheckIn):
        rows = sample_rows() or []
        row = next((r for r in rows if r["ours_id"] == body.ours_id and r["theirs_id"] == body.theirs_id), None)
        if row is None:
            raise HTTPException(404, "That pair is not in today's audit sample.")
        picked = row["picked_because"] if row["picked_because"] in ("random", "lowest_score") else "random"
        with closing(store.connect(s.db_path)) as con:
            try:
                store.record_audit_check(con, body.ours_id, body.theirs_id, picked, body.result, body.clerk)
            except store.StoreError as e:
                raise HTTPException(422, str(e))
        return audit_view(sample_rows())

    # ---------------------------------------------------------------- learning: A3's files, read only
    @app.get("/api/learning")
    def learning():
        folder = s.folder()
        with closing(store.connect(s.db_path)) as con:
            fb = store.list_feedback(con)
        log = folder / "learning_log.jsonl"
        rounds = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x.strip()] if log.exists() else []
        held_f = folder / "held_for_second_person.csv"
        held = pd.read_csv(held_f, dtype=str).fillna("").to_dict("records") if held_f.exists() else None
        model = _json(folder / "model.json") or {}
        db = s.db_path.relative_to(REPO) if s.db_path.is_relative_to(REPO) else s.db_path.name
        return {"verdicts_real": sum(f["clerk"] != "simulated" for f in fb),
                "verdicts_simulated": sum(f["clerk"] == "simulated" for f in fb),
                "model_version": model.get("model_version", ""), "verdicts_through": model.get("verdicts_through"),
                "rounds": rounds, "held": (held or [])[:50], "held_count": None if held is None else len(held),
                "curve": _json(s.learning()), "curve_file": s.learning().name,
                "command": f"python3 run_learning.py --run {s.run} --profile {s.profile} --db {db}"}

    return app


app = create_app()
