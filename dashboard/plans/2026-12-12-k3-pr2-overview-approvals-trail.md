# K3 pull request 2: Overview, Approvals and Audit trail. Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Three more dashboard pages work in live mode:
- An Overview built only from the results file and the store.
- An Approvals page where proposed actions wait until a named person approves or rejects them.
- An Audit trail page that shows the hash-chained events and verifies the chain.

**Architecture:** This builds on pull request 1 (#42).
- **New API endpoints** over store functions that already exist: `list_actions`, `approve_action`, `reject_action`, `list_events` and `verify_chain`.
- **A small `src/api/actions.py`** turns a saved verdict into a proposed action using plain text templates; there is no model. A real break proposes a query to the broker, and a match proposes closing the case.
- **Three React pages** use the FinCopilot primitives from pull request 1, plus a ring `Gauge`.

**Tech stack:** As pull request 1. Nothing new is installed.

**Spec:** `dashboard/SPEC.md`, sections 3.3, 3.6 and 3.8. **Branch:** `krishna/k3-pr2-pages`, cut from `krishna/k3-pr1-review`. After #42 merges, rebase it onto `main` with `git rebase --onto origin/main krishna/k3-pr1-review`. **Pull request:** `[K3] Overview, Approvals and Audit trail`, first line `Part of #22`, with "Merge after #42" until #42 is in.

> **Changed during execution (13 December).** After this plan was written, the team decided (#39, `DECISIONS.md`) that K3 reuses `src/audit/log.py` and the approval logic in `src/agents/orchestrator.py` from #14. So, unlike Tasks 1 and 4 below:
> - The audit trail is #14's `AuditLog`, in the same SQLite file. This change is in #42.
> - Approvals are not template actions of our own. `src/api/desk.py` runs a day of #14's cases through the orchestrator (rule-based stand-ins, labelled "rule-based stand-in, no model") and serves its approval gate. `POST /api/approvals/{case_id}/approve|reject` call `Orchestrator.decide`, and rejecting needs a reason.
> - `src/api/actions.py` was not built. The tests cover the gate instead: nothing is sent without a named person, an edited draft is what gets sent, and clerk verdicts and agent steps share one verified trail.

## Global constraints

- Everything in pull request 1's Global constraints still holds: free tools, no model, no matcher import, the exact feedback columns and verdict codes, Krishna's lane only, the "Simulated data" badge, plain English, light theme.
- **No hand-typed numbers.**
  - Every Overview number comes from `results/stage3_<profile>.json` (served as `/api/overview`) or from the store.
  - The page shows the source file name and the model version.
- **The approval gate:**
  - No action runs before a named person approves it.
  - An approved action runs a stub that only writes `action_run` to the audit trail ("logged only; nothing left the laptop").
  - Rejecting needs a reason.
- **Drafts are plain templates filled from the case's fields.** No language model writes them.
- The main method's name in the results file is exactly `Exact + LightGBM, stated limit`. The limit key for 1 in 1,000 is `"0.001"`.

## File structure

| File | Change |
|---|---|
| `src/api/actions.py` | New. `propose_for_verdict(con, verdict_row, detail) -> dict \| None` |
| `src/api/main.py` | Modify. Overview adds `fit` and `status_row`; feedback proposes an action; approvals and audit-trail endpoints |
| `tests/test_api.py` | Append 7 tests |
| `dashboard/src/lib/api.ts` | Append types and calls |
| `dashboard/src/components/ui/gauge.tsx` | New. The ring gauge |
| `dashboard/src/pages/Overview.tsx`, `Approvals.tsx`, `AuditTrail.tsx` | New pages |
| `dashboard/src/App.tsx` | Modify. Routes for the three pages; `/app` opens Overview |
| `dashboard/src/pages/Placeholder.tsx` | Modify. The text names only the pages still to come |
| `dashboard/README.md`, `docs/explain/k3.md` | Modify. A short part-2 section |

---

### Task 1: API for proposed actions, approvals, the audit trail and the Overview status row

**Files:**
- Create: `src/api/actions.py`
- Modify: `src/api/main.py`
- Test: `tests/test_api.py` (append)

**Interfaces:**
- Consumes: from `src.approval.store`, `propose_action`, `list_actions`, `approve_action`, `reject_action`, `list_events`, `verify_chain`, `list_feedback` and `StoreError`. From `src.api.cases`, `case_detail`.
- Produces:
  - `propose_for_verdict(con, row: dict, detail: dict) -> dict | None`.
  - `GET /api/overview` now also returns `fit` (the results file's `fit` block) and `status_row`: `{pending_actions: int, verdicts_real: int, verdicts_simulated: int, chain_ok: bool, events: int}`.
  - `POST /api/feedback` now returns `{...saved row, "proposed_action": Action | null}`.
  - `GET /api/approvals?status=pending|approved|rejected` returns a list of `Action`.
  - `POST /api/approvals/{id}/approve` with body `{clerk}`, and `POST /api/approvals/{id}/reject` with body `{clerk, reason}`, return `Action`. A refusal gives 422 and an unknown id gives 404.
  - `GET /api/audit-trail?limit=200` returns events, newest first.
  - `GET /api/audit-trail/verify` returns `{ok, first_bad, checked}`.

- [ ] **Step 1: Branch**

```bash
cd ~/Desktop/AIF-clone && git checkout krishna/k3-pr1-review && git pull --ff-only && git checkout -b krishna/k3-pr2-pages
```

- [ ] **Step 2: Write the failing tests**

Append to `tests/test_api.py`:

```python
def pending(client):
    return client.get("/api/approvals", params={"status": "pending"}).json()


def test_overview_has_fit_and_status_row(client):
    o = client.get("/api/overview").json()
    assert o["status_row"] == {"pending_actions": 0, "verdicts_real": 0, "verdicts_simulated": 0, "chain_ok": True, "events": 0}
    assert "fit" in o


def test_real_break_proposes_a_broker_query(client):
    r = client.post("/api/feedback", json=verdict(verdict="real_break", break_type="Quantity")).json()
    assert r["proposed_action"]["kind"] == "broker_query"
    p = pending(client)
    assert len(p) == 1 and p[0]["case_id"] == CID
    assert "BRK-F" in p[0]["draft"] and "Exec time" in p[0]["draft"] and "2026-12-11 10:42:00" in p[0]["draft"]


def test_same_trade_proposes_closing_the_case(client):
    client.post("/api/feedback", json=verdict())
    p = pending(client)
    assert p[0]["kind"] == "close_case" and p[0]["draft"].startswith("Close case theirs/T1 as matched")


def test_approval_needs_a_named_person_and_then_runs_the_stub(client):
    client.post("/api/feedback", json=verdict())
    aid = pending(client)[0]["id"]
    assert client.post(f"/api/approvals/{aid}/approve", json={"clerk": " "}).status_code == 422
    r = client.post(f"/api/approvals/{aid}/approve", json={"clerk": "Demo clerk"})
    assert r.status_code == 200 and r.json()["status"] == "approved"
    kinds = [e["kind"] for e in client.get("/api/audit-trail").json()]
    assert kinds[:2] == ["action_run", "action_approved"]
    assert client.post(f"/api/approvals/{aid}/approve", json={"clerk": "Demo clerk"}).status_code == 422


def test_rejection_needs_a_reason(client):
    client.post("/api/feedback", json=verdict())
    aid = pending(client)[0]["id"]
    assert client.post(f"/api/approvals/{aid}/reject", json={"clerk": "Demo clerk", "reason": ""}).status_code == 422
    r = client.post(f"/api/approvals/{aid}/reject", json={"clerk": "Demo clerk", "reason": "Wrong partner"})
    assert r.json()["status"] == "rejected"
    assert client.get("/api/approvals", params={"status": "rejected"}).json()[0]["reason"] == "Wrong partner"


def test_unknown_action_is_404(client):
    assert client.post("/api/approvals/999/approve", json={"clerk": "Demo clerk"}).status_code == 404


def test_audit_trail_and_verify(client):
    client.post("/api/feedback", json=verdict())
    events = client.get("/api/audit-trail").json()
    assert {e["kind"] for e in events} == {"verdict_saved", "action_proposed"}
    v = client.get("/api/audit-trail/verify").json()
    assert v == {"ok": True, "first_bad": None, "checked": 2}
    assert client.get("/api/overview").json()["status_row"]["pending_actions"] == 1
```

- [ ] **Step 3: Run them and see them fail**

Run: `.venv/bin/python -m pytest -q tests/test_api.py`
Expected: the 7 new tests fail. The routes give 404 or 405, and there are `KeyError`s on `status_row` and `proposed_action`.

- [ ] **Step 4: Write `src/api/actions.py`**

```python
"""Actions proposed from a clerk's verdict (K3). Owner: Krishna Mathur.

Plain text templates filled from the case's fields: no language model writes a draft. A proposed action only
waits in the approval gate; nothing runs until a named person approves it, and then only a stub that writes to
the audit trail.
"""
from __future__ import annotations

from src.approval import store

MATCHED = ("same_trade", "false_alarm", "partner_is_other_record")
NOT_MATCHED = ("not_same_trade", "system_wrong")


def _short(case_id: str) -> str:
    return "/".join(case_id.split("/")[2:])


def draft_for(row: dict, detail: dict) -> tuple[str, str] | None:
    """(kind, draft) for one saved verdict, or None."""
    v, cid = row["verdict"], _short(row["case_id"])
    ours, theirs = row["ours_id"] or "none", row["theirs_id"] or "none"
    if v == "real_break":
        diffs = [f for f in detail.get("fields", []) if f["differs"]]
        lines = "; ".join(f"{f['label']}: ours {f['ours'] or 'blank'}, yours {f['theirs'] or 'blank'}" for f in diffs) or "see the attached records"
        return "broker_query", (f"To {detail.get('broker') or 'the broker'}: our booking {ours} and your confirmation {theirs} "
                                f"differ ({row['break_type']} break). {lines}. Please confirm the correct values.")
    if v in MATCHED:
        return "close_case", f"Close case {cid} as matched: booking {ours} with confirmation {theirs}."
    if v in NOT_MATCHED:
        return "break_queue", f"Send case {cid} to the break queue: the proposed partner is not the same trade."
    return None


def propose_for_verdict(con, row: dict, detail: dict) -> dict | None:
    """Propose the follow-up action for a saved verdict. It waits as pending in the approval gate."""
    d = draft_for(row, detail)
    if d is None:
        return None
    kind, draft = d
    return store.propose_action(con, kind, draft, "template", row["case_id"])
```

- [ ] **Step 5: Change `src/api/main.py`**

In the imports, add the `actions` module and replace the `fastapi` import line:

```python
from fastapi import Body, FastAPI, HTTPException, Query
```

```python
from src.api.actions import propose_for_verdict
```

After `class FeedbackIn`, add:

```python
class DecisionIn(BaseModel):
    clerk: str
    reason: str = ""
```

Replace the whole `overview` endpoint with:

```python
    @app.get("/api/overview")
    def overview():
        rf = run_files()
        counts = {src: {st: int(n) for st, n in g.groupby("status").size().items()} for src, g in rf.status.groupby("source")}
        path = s.results()
        res = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        with closing(store.connect(s.db_path)) as con:
            fb = store.list_feedback(con)
            ok, _, n = store.verify_chain(con)
            status_row = {"pending_actions": len(store.list_actions(con, "pending")),
                          "verdicts_real": sum(f["clerk"] != "simulated" for f in fb),
                          "verdicts_simulated": sum(f["clerk"] == "simulated" for f in fb),
                          "chain_ok": ok, "events": n}
        return {"run": s.run, "profile": s.profile, "counts": counts, "validate": res.get("validate"),
                "limit": res.get("limit"), "fit": res.get("fit"), "model": rf.model, "source_file": path.name,
                "status_row": status_row}
```

Replace the whole `feedback` endpoint with:

```python
    @app.post("/api/feedback", status_code=201)
    def feedback(body: FeedbackIn):
        rf = run_files()
        if not has_case(rf, body.case_id):
            raise HTTPException(404, f"There is no case {body.case_id} in this run.")
        rec = records()
        with closing(store.connect(s.db_path)) as con:
            try:
                row = store.save_feedback(con, model_version=rf.model.get("model_version", ""), **body.model_dump())
            except store.StoreError as e:
                raise HTTPException(422, str(e))
            action = propose_for_verdict(con, row, case_detail(rf, rec, body.case_id))
        return row | {"proposed_action": action}
```

Before `return app`, add:

```python
    def decide(fn, action_id: int, *args):
        with closing(store.connect(s.db_path)) as con:
            try:
                return fn(con, action_id, *args)
            except store.StoreError as e:
                raise HTTPException(404 if str(e).startswith("There is no action") else 422, str(e))

    @app.get("/api/approvals")
    def approvals(status: str | None = Query(None)):
        if status not in (None, "pending", "approved", "rejected"):
            raise HTTPException(422, "status must be pending, approved or rejected")
        with closing(store.connect(s.db_path)) as con:
            return store.list_actions(con, status)

    @app.post("/api/approvals/{action_id}/approve")
    def approve(action_id: int, body: DecisionIn = Body(...)):
        return decide(store.approve_action, action_id, body.clerk)

    @app.post("/api/approvals/{action_id}/reject")
    def reject(action_id: int, body: DecisionIn = Body(...)):
        return decide(store.reject_action, action_id, body.clerk, body.reason)

    @app.get("/api/audit-trail")
    def audit_trail(limit: int = Query(200, ge=1, le=2000)):
        with closing(store.connect(s.db_path)) as con:
            return store.list_events(con, limit)

    @app.get("/api/audit-trail/verify")
    def audit_verify():
        with closing(store.connect(s.db_path)) as con:
            ok, bad, n = store.verify_chain(con)
        return {"ok": ok, "first_bad": bad, "checked": n}
```

- [ ] **Step 6: Run the tests and see them pass**

Run: `.venv/bin/python -m pytest -q tests/test_api.py tests/test_dashboard_store.py`
Expected: `46 passed`: 28 in `test_api.py` and 18 in `test_dashboard_store.py`.

- [ ] **Step 7: Commit**

```bash
git add src/api/actions.py src/api/main.py tests/test_api.py
git commit -m "[K3] API: proposed actions, approval gate endpoints, audit trail and Overview status row"
```

---

### Task 2: Front-end API calls and the ring gauge

**Files:**
- Modify: `dashboard/src/lib/api.ts` (append)
- Create: `dashboard/src/components/ui/gauge.tsx`

**Interfaces:**
- Produces: types `MethodResult`, `LimitEntry`, `Overview`, `Action`, `AuditEvent` and `VerifyResult`; calls `api.overview()`, `api.actions(status?)`, `api.approve(id, clerk)`, `api.reject(id, clerk, reason)`, `api.auditTrail(limit?)` and `api.verify()`; `MAIN_METHOD`; `pct(x, dp?)`; and `Gauge({ value, label, sub, color })`, where `value` runs from 0 to 1 or is null.

- [ ] **Step 1: Append to `dashboard/src/lib/api.ts`**

```ts
export const MAIN_METHOD = "Exact + LightGBM, stated limit";

export interface MethodResult {
  auto_matches: number; wrong_auto_matches: number; wrong_share_upper95: number; confirmations: number;
  share_of_confirmations_auto_matched: number; share_sent_to_person: number; share_unpaired_to_break_queue: number;
}
export interface LimitEntry {
  threshold: number | null; grid_floor: number; certified: boolean; binds: boolean; zero_wrong_matches_needed_to_certify: number;
  loosest_tested: { threshold: number; auto_matches: number; wrong: number; upper95: number; exact_matches: number; model_matches: number };
}
export interface Overview {
  run: string; profile: string; counts: Record<string, Record<string, number>>;
  validate: Record<string, MethodResult> | null; limit: Record<string, LimitEntry> | null;
  model: { model_version?: string; alpha?: number }; source_file: string;
  status_row: { pending_actions: number; verdicts_real: number; verdicts_simulated: number; chain_ok: boolean; events: number };
}
export interface Action {
  id: number; kind: string; case_id: string; draft: string; proposed_by: string; status: "pending" | "approved" | "rejected";
  decided_by: string; reason: string; time: string; decided_at: string;
}
export interface AuditEvent { seq: number; at: string; actor: string; kind: string; case_id: string; payload: Record<string, unknown>; prev_hash: string; hash: string }
export interface VerifyResult { ok: boolean; first_bad: number | null; checked: number }

export const pct = (x: number, dp = 1) => `${(100 * x).toFixed(dp)}%`;

export const api2 = {
  overview: () => call<Overview>("/api/overview"),
  actions: (status?: Action["status"]) => call<Action[]>(`/api/approvals${status ? `?status=${status}` : ""}`),
  approve: (id: number, clerk: string) => call<Action>(`/api/approvals/${id}/approve`, { method: "POST", body: JSON.stringify({ clerk }) }),
  reject: (id: number, clerk: string, reason: string) => call<Action>(`/api/approvals/${id}/reject`, { method: "POST", body: JSON.stringify({ clerk, reason }) }),
  auditTrail: (limit = 200) => call<AuditEvent[]>(`/api/audit-trail?limit=${limit}`),
  verify: () => call<VerifyResult>("/api/audit-trail/verify"),
};
```

- [ ] **Step 2: Write `dashboard/src/components/ui/gauge.tsx`** (FinCopilot's gauge, with a CSS transition instead of framer-motion)

```tsx
import { useEffect, useState } from "react";

export function Gauge({ value, label, sub, color = "hsl(var(--accent))", size = 112 }: { value: number | null; label: string; sub?: string; color?: string; size?: number }) {
  const stroke = 9, r = (size - stroke) / 2, c = 2 * Math.PI * r;
  const pctv = value == null ? 0 : Math.max(0, Math.min(1, value));
  const [shown, setShown] = useState(0);
  useEffect(() => { const t = setTimeout(() => setShown(pctv), 60); return () => clearTimeout(t); }, [pctv]);
  return (
    <div className="flex flex-col items-center">
      <div className="relative" style={{ width: size, height: size }}>
        <svg width={size} height={size} className="-rotate-90" role="img" aria-label={`${label}: ${value == null ? "pending" : (pctv * 100).toFixed(1) + "%"}`}>
          <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="hsl(var(--muted))" strokeWidth={stroke} />
          <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={stroke} strokeLinecap="round"
            strokeDasharray={c} strokeDashoffset={c - c * shown} style={{ transition: "stroke-dashoffset 1s ease-out" }} />
        </svg>
        <div className="absolute inset-0 flex items-center justify-center">
          <span className="font-mono text-xl font-semibold tabular">{value == null ? "—" : `${(pctv * 100).toFixed(1)}%`}</span>
        </div>
      </div>
      <span className="mt-2 text-xs font-medium text-muted-foreground">{label}</span>
      {sub && <span className="font-mono text-[11px] text-muted-foreground/80">{sub}</span>}
    </div>
  );
}
```

- [ ] **Step 3: Build**

Run: `cd dashboard && npm run build`
Expected: `✓ built`.

- [ ] **Step 4: Commit**

```bash
cd .. && git add dashboard/src/lib/api.ts dashboard/src/components/ui/gauge.tsx
git commit -m "[K3] Front-end calls for Overview, approvals and audit trail; ring gauge"
```

---

### Task 3: The Overview page

**Files:**
- Create: `dashboard/src/pages/Overview.tsx`
- Modify: `dashboard/src/App.tsx`

**Interfaces:**
- Consumes: `api2.overview`, `api.cases`, `MAIN_METHOD`, `pct`, `Gauge`, `Card`, `Badge`, `Button`, `PageHeader`.

- [ ] **Step 1: Write `dashboard/src/pages/Overview.tsx`**

```tsx
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ArrowRight, CheckCheck, CircleCheck, GraduationCap, Link2, ShieldCheck, Target } from "lucide-react";
import { api, api2, ApiError, MAIN_METHOD, pct, type CaseRow, type Overview as OverviewData } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Gauge } from "@/components/ui/gauge";
import { PageHeader } from "@/components/ui/page-header";

const METHODS = [["Exact rules only", "Exact rules"], ["Exact + tolerance rules", "Exact + tolerance"], [MAIN_METHOD, "Exact + model, stated limit"]] as const;
const n = (x: number) => x.toLocaleString("en-GB");

export default function Overview() {
  const [o, setO] = useState<OverviewData | null>(null);
  const [top, setTop] = useState<CaseRow[]>([]);
  const [err, setErr] = useState("");
  useEffect(() => {
    api2.overview().then(setO).catch((e) => setErr(e instanceof ApiError ? e.message : String(e)));
    api.cases("not_sure").then((r) => setTop(r.slice(0, 5))).catch(() => setTop([]));
  }, []);

  if (err) return <div className="space-y-5"><PageHeader title="Overview" /><Card className="border-danger/30 bg-danger/5 p-4 text-sm text-danger">{err}</Card></div>;
  if (!o) return <div className="space-y-5"><PageHeader title="Overview" /><p className="text-sm text-muted-foreground">Loading…</p></div>;

  const m = o.validate?.[MAIN_METHOD];
  const lim = o.limit?.["0.001"];
  const certified = Object.entries(o.limit ?? {}).filter(([, v]) => v.certified).map(([a]) => a);
  const total = m?.confirmations ?? 0;
  const toPerson = m ? Math.round(m.share_sent_to_person * total) : 0;
  const unpaired = m ? Math.round(m.share_unpaired_to_break_queue * total) : 0;
  const matched = m?.auto_matches ?? 0;
  const have = lim?.loosest_tested.auto_matches ?? 0;
  const need = lim?.zero_wrong_matches_needed_to_certify ?? 0;

  return (
    <div className="space-y-5">
      <PageHeader title="Overview" description="How the matcher did on the validation days, and what's waiting for a person.">
        <Link to="/app/review"><Button>Open review queue<ArrowRight /></Button></Link>
      </PageHeader>

      {m ? (
        <Card className="relative overflow-hidden p-6">
          <div className="grid-bg pointer-events-none absolute inset-0" />
          <div className="relative">
            <Badge variant="accent">Stated limit · 1 in 1,000</Badge>
            <p className="mt-3 text-2xl font-semibold tracking-tight"><span className="font-mono">{n(matched)}</span> of <span className="font-mono">{n(total)}</span> confirmations matched by themselves. <span className="text-warning"><span className="font-mono">{n(toPerson)}</span> need a person.</span></p>
            <p className="mt-1 text-sm text-muted-foreground">{m.wrong_auto_matches === 0 ? "No automatic match was wrong on these days." : `${m.wrong_auto_matches} automatic matches were wrong on these days.`} Anything the system wasn't sure about waits for a person.</p>
            <div className="mt-4 flex h-3 overflow-hidden rounded-full bg-muted" role="img" aria-label={`${matched} matched, ${toPerson} not sure, ${unpaired} not matched`}>
              <div className="bg-positive" style={{ width: `${(100 * matched) / total}%` }} />
              <div className="bg-warning" style={{ width: `${(100 * toPerson) / total}%` }} />
              <div className="bg-danger" style={{ width: `${(100 * unpaired) / total}%` }} />
            </div>
            <div className="mt-2 flex flex-wrap gap-4 text-xs text-muted-foreground">
              <span><span className="mr-1 inline-block h-2 w-2 rounded-full bg-positive" />Matched {n(matched)}</span>
              <span><span className="mr-1 inline-block h-2 w-2 rounded-full bg-warning" />Not sure {n(toPerson)}</span>
              <span><span className="mr-1 inline-block h-2 w-2 rounded-full bg-danger" />Not matched {n(unpaired)}</span>
            </div>
          </div>
        </Card>
      ) : <Card className="p-4 text-sm text-muted-foreground">The results file has no figures for the main method yet. Run: python3 run_stage3.py --run {o.run}</Card>}

      {m && (
        <Card className="grid grid-cols-1 gap-4 p-5 sm:grid-cols-4">
          <Gauge value={m.share_of_confirmations_auto_matched} label="Matched by itself" sub={`${n(matched)} of ${n(total)}`} />
          <Gauge value={m.share_sent_to_person} label="Sent to a person" sub={`${n(toPerson)} not sure`} color="hsl(var(--warning))" />
          <Gauge value={m.share_unpaired_to_break_queue} label="Not matched" sub={`${n(unpaired)} to break queue`} color="hsl(var(--danger))" />
          <div className="flex flex-col items-center justify-center text-center">
            <span className="font-mono text-3xl font-semibold text-positive">{m.wrong_auto_matches}</span>
            <span className="mt-1 text-xs font-medium text-muted-foreground">Wrong automatic matches</span>
            <span className="font-mono text-[11px] text-muted-foreground/80">95% bound {pct(m.wrong_share_upper95, 2)}</span>
          </div>
        </Card>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {lim && (
          <Card className="p-5">
            <div className="mb-2 flex items-center gap-2"><Target className="h-4 w-4 text-accent" /><h3 className="text-sm font-semibold">Stated limit</h3>
              <Badge variant={lim.certified ? "positive" : "warning"} className="ml-auto">{lim.certified ? "Certified" : "Not yet certified"}</Badge></div>
            <p className="font-mono text-sm">1 in 1,000 wrong, 95% confidence</p>
            <p className="mt-1 text-sm text-muted-foreground">
              {lim.certified ? `Holds at threshold ${lim.threshold}.` : `At the loosest threshold tested there were ${n(have)} automatic matches on the calibration days, ${lim.loosest_tested.wrong} wrong; the 95% bound is ${pct(lim.loosest_tested.upper95, 2)}. Showing 1 in 1,000 needs ${n(need)} clean matches.`}
            </p>
            {!lim.certified && need > 0 && (<>
              <div className="mt-3 h-2 overflow-hidden rounded-full bg-muted"><div className="h-full rounded-full bg-accent" style={{ width: `${Math.min(100, (100 * have) / need)}%` }} /></div>
              <div className="mt-1 flex justify-between font-mono text-[11px] text-muted-foreground"><span>{n(have)}</span><span>{n(need)}</span></div>
            </>)}
            {certified.length > 0 && <p className="mt-3 text-xs text-muted-foreground"><CircleCheck className="mr-1 inline h-3.5 w-3.5 text-positive" />Certified: {certified.map((a) => `1 in ${n(Math.round(1 / Number(a)))}`).join(", ")}</p>}
          </Card>
        )}
        {o.validate && (
          <Card className="p-5">
            <h3 className="text-sm font-semibold">Three methods, same days</h3>
            <p className="mb-3 text-xs text-muted-foreground">Share of confirmations matched by itself, and wrong automatic matches.</p>
            <div className="space-y-3">
              {METHODS.map(([key, label]) => { const r = o.validate?.[key]; if (!r) return null; return (
                <div key={key}>
                  <div className="mb-1 flex justify-between text-xs"><span>{label}</span><span className="font-mono">{pct(r.share_of_confirmations_auto_matched)} · {r.wrong_auto_matches} wrong</span></div>
                  <div className="h-2 rounded-full bg-muted"><div className={key === MAIN_METHOD ? "h-full rounded-full bg-accent" : "h-full rounded-full bg-muted-foreground/40"} style={{ width: `${100 * r.share_of_confirmations_auto_matched}%` }} /></div>
                </div>); })}
            </div>
          </Card>
        )}
      </div>

      <Card className="p-5">
        <div className="mb-2 flex items-center gap-2"><h3 className="text-sm font-semibold">Waiting for you</h3><Badge variant="warning" className="ml-auto">{o.counts.theirs?.not_sure ?? 0} not sure</Badge></div>
        {top.length ? (
          <table className="w-full table-fixed text-left text-sm">
            <thead className="text-xs text-muted-foreground"><tr><th className="w-[20%] pb-2 font-medium">Case</th><th className="pb-2 font-medium">Why not sure</th><th className="w-[14%] pb-2 font-medium">Broker</th><th className="w-[22%] pb-2 font-medium">What differs</th></tr></thead>
            <tbody>{top.map((c) => (
              <tr key={c.case_id} className="border-t border-border/60"><td className="py-2 font-mono text-xs">{c.record_id}</td><td className="py-2 text-muted-foreground">{c.reason}</td><td className="py-2">{c.broker}</td>
                <td className="py-2 text-warning">{c.first_difference && <><AlertTriangle className="mr-1 inline h-3.5 w-3.5" />{c.first_difference}</>}</td></tr>))}</tbody>
          </table>
        ) : <p className="text-sm text-muted-foreground">Nothing waiting.</p>}
      </Card>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Card className="p-4"><p className="text-xs uppercase tracking-wide text-muted-foreground"><ShieldCheck className="mr-1 inline h-3.5 w-3.5" />Audit sample</p><p className="mt-2 text-sm text-muted-foreground">Waiting for the safety-net output (H3)</p></Card>
        <Link to="/app/approvals"><Card className="p-4 hover:bg-muted/40"><p className="text-xs uppercase tracking-wide text-muted-foreground"><CheckCheck className="mr-1 inline h-3.5 w-3.5" />Approvals</p><p className="mt-1 font-mono text-xl font-semibold">{o.status_row.pending_actions}</p><p className="text-xs text-muted-foreground">pending</p></Card></Link>
        <Card className="p-4"><p className="text-xs uppercase tracking-wide text-muted-foreground"><GraduationCap className="mr-1 inline h-3.5 w-3.5" />Verdicts stored</p><p className="mt-1 font-mono text-xl font-semibold">{o.status_row.verdicts_real}</p><p className="text-xs text-muted-foreground">by people · {o.status_row.verdicts_simulated} simulated</p></Card>
        <Link to="/app/audit-trail"><Card className="p-4 hover:bg-muted/40"><p className="text-xs uppercase tracking-wide text-muted-foreground"><Link2 className="mr-1 inline h-3.5 w-3.5" />Audit trail</p><p className={`mt-2 text-sm ${o.status_row.chain_ok ? "text-positive" : "text-danger"}`}>{o.status_row.chain_ok ? `Chain intact · ${o.status_row.events} events` : "Chain broken"}</p></Card></Link>
      </div>

      <p className="font-mono text-[11px] text-muted-foreground">Numbers from results/{o.source_file} · model {o.model.model_version ?? "?"} · simulated data</p>
    </div>
  );
}
```

- [ ] **Step 2: Route it in `dashboard/src/App.tsx`**

Replace the file with:

```tsx
import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/app-shell";
import { ClerkGate } from "@/components/clerk";
import Review from "@/pages/Review";
import Overview from "@/pages/Overview";
import Approvals from "@/pages/Approvals";
import AuditTrail from "@/pages/AuditTrail";
import Placeholder from "@/pages/Placeholder";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/app" replace />} />
      <Route path="/app" element={<ClerkGate><AppShell /></ClerkGate>}>
        <Route index element={<Navigate to="overview" replace />} />
        <Route path="overview" element={<Overview />} />
        <Route path="review" element={<Review />} />
        <Route path="approvals" element={<Approvals />} />
        <Route path="audit-trail" element={<AuditTrail />} />
        <Route path="audit-sample" element={<Placeholder title="Audit sample" />} />
        <Route path="learning" element={<Placeholder title="Learning" />} />
      </Route>
    </Routes>
  );
}
```

`Approvals` and `AuditTrail` come in Tasks 4 and 5. Build after Task 5.

- [ ] **Step 3: Commit**

```bash
git add dashboard/src/pages/Overview.tsx dashboard/src/App.tsx
git commit -m "[K3] Overview page from the results file and the store"
```

---

### Task 4: The Approvals page

**Files:**
- Create: `dashboard/src/pages/Approvals.tsx`

- [ ] **Step 1: Write the page**

```tsx
import { useCallback, useEffect, useState } from "react";
import { CheckCheck, Inbox } from "lucide-react";
import { api2, ApiError, type Action } from "@/lib/api";
import { useClerk } from "@/components/clerk";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState, PageHeader } from "@/components/ui/page-header";
import { cn } from "@/lib/utils";

const KIND: Record<string, string> = { broker_query: "Query to broker", close_case: "Close case as matched", break_queue: "Send to break queue" };
const TABS: Action["status"][] = ["pending", "approved", "rejected"];
const label = { pending: "Pending", approved: "Approved", rejected: "Rejected" } as const;

function ActionCard({ a, onDone }: { a: Action; onDone: () => void }) {
  const [clerk] = useClerk();
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  async function run(fn: () => Promise<Action>) {
    setBusy(true); setMsg("");
    try { await fn(); onDone(); } catch (e) { setMsg(e instanceof ApiError ? e.message : "Couldn't save. Try again."); } finally { setBusy(false); }
  }
  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant={a.kind === "broker_query" ? "warning" : a.kind === "close_case" ? "positive" : "danger"}>{KIND[a.kind] ?? a.kind}</Badge>
        <span className="font-mono text-xs text-muted-foreground">{a.case_id.split("/").slice(2).join("/")}</span>
        <span className="ml-auto font-mono text-xs text-muted-foreground">#{a.id} · {a.time.replace("T", " ")} UTC</span>
      </div>
      <p className="mt-3 rounded-lg bg-muted/60 p-3 font-mono text-[13px] leading-relaxed">{a.draft}</p>
      <p className="mt-2 text-xs text-muted-foreground">Proposed by {a.proposed_by === "template" ? "a plain-text template (no model)" : a.proposed_by}.</p>
      {a.status === "pending" ? (
        <div className="mt-3 space-y-2">
          {rejecting && (
            <label className="block text-sm"><span className="text-muted-foreground">Why reject it?</span>
              <input value={reason} onChange={(e) => { setReason(e.target.value); setMsg(""); }} placeholder="Wrong partner; quantity was a typo on our side"
                className="mt-1 flex h-10 w-full rounded-lg border border-input bg-background px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" /></label>
          )}
          <div className="flex flex-wrap items-center gap-2">
            {!rejecting ? (<>
              <Button disabled={busy} onClick={() => run(() => api2.approve(a.id, clerk))}>Approve as {clerk}</Button>
              <Button variant="secondary" disabled={busy} onClick={() => setRejecting(true)}>Reject</Button>
            </>) : (<>
              <Button variant="danger" disabled={busy} onClick={() => { if (!reason.trim()) { setMsg("Give a reason for rejecting the action."); return; } run(() => api2.reject(a.id, clerk, reason)); }}>Reject action</Button>
              <Button variant="ghost" onClick={() => { setRejecting(false); setReason(""); setMsg(""); }}>Cancel</Button>
            </>)}
            <p role="status" className="text-sm text-danger">{msg}</p>
          </div>
        </div>
      ) : (
        <p className={cn("mt-3 text-sm", a.status === "approved" ? "text-positive" : "text-danger")}>
          {a.status === "approved" ? `Approved by ${a.decided_by}. The stub ran: logged only, nothing left the laptop.` : `Rejected by ${a.decided_by}: ${a.reason}`}
        </p>
      )}
    </Card>
  );
}

export default function Approvals() {
  const [tab, setTab] = useState<Action["status"]>("pending");
  const [rows, setRows] = useState<Action[]>([]);
  const [err, setErr] = useState("");
  const load = useCallback(() => { setErr(""); api2.actions(tab).then(setRows).catch((e) => setErr(e instanceof ApiError ? e.message : String(e))); }, [tab]);
  useEffect(() => { load(); }, [load]);
  return (
    <div className="space-y-5">
      <PageHeader title="Approvals" description="The approval gate. Proposed actions wait here and run only after a named person approves them. The actions are stubs that write to the audit trail; nothing leaves the laptop." />
      <div className="flex gap-5 border-b border-border">
        {TABS.map((t) => (
          <button key={t} onClick={() => setTab(t)} className={cn("-mb-px border-b-2 px-1 pb-2 text-sm", tab === t ? "border-foreground font-medium text-foreground" : "border-transparent text-muted-foreground hover:text-foreground")}>{label[t]}</button>
        ))}
      </div>
      {err && <Card className="border-danger/30 bg-danger/5 p-4 text-sm text-danger">{err}</Card>}
      {rows.length ? <div className="grid gap-4 xl:grid-cols-2">{rows.map((a) => <ActionCard key={a.id} a={a} onDone={load} />)}</div>
        : <EmptyState icon={tab === "pending" ? Inbox : CheckCheck} title={tab === "pending" ? "Nothing waiting for approval" : `No ${label[tab].toLowerCase()} actions yet`} description="A verdict in the Review queue proposes the follow-up action, and it waits here." />}
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add dashboard/src/pages/Approvals.tsx
git commit -m "[K3] Approvals page: the approval gate"
```

---

### Task 5: The Audit trail page, build and live check

**Files:**
- Create: `dashboard/src/pages/AuditTrail.tsx`
- Modify: `dashboard/src/pages/Placeholder.tsx`

- [ ] **Step 1: Write the page**

```tsx
import { useCallback, useEffect, useState } from "react";
import { Link2, ShieldAlert, ShieldCheck } from "lucide-react";
import { api2, ApiError, type AuditEvent, type VerifyResult } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { EmptyState, PageHeader } from "@/components/ui/page-header";

const KIND: Record<string, string> = {
  verdict_saved: "Verdict saved", action_proposed: "Action proposed", action_approved: "Action approved",
  action_rejected: "Action rejected", action_run: "Stub ran (logged only)", audit_check: "Audit check",
};
const summary = (e: AuditEvent) => {
  const p = e.payload as Record<string, string | number | boolean>;
  if (e.kind === "verdict_saved") return `${p.verdict}${p.break_type ? ` · ${p.break_type}` : ""}${p.has_note ? " · with note" : ""}`;
  if (e.kind.startsWith("action")) return `action #${p.action_id}${p.kind ? ` · ${p.kind}` : ""}${p.reason ? ` · ${p.reason}` : ""}`;
  return Object.entries(p).slice(0, 3).map(([k, v]) => `${k} ${v}`).join(" · ");
};

export default function AuditTrail() {
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [v, setV] = useState<VerifyResult | null>(null);
  const [err, setErr] = useState("");
  const load = useCallback(() => {
    setErr("");
    api2.auditTrail().then(setEvents).catch((e) => setErr(e instanceof ApiError ? e.message : String(e)));
    api2.verify().then(setV).catch(() => setV(null));
  }, []);
  useEffect(() => { load(); }, [load]);
  return (
    <div className="space-y-5">
      <PageHeader title="Audit trail" description="Every verdict, proposed action and approval, in order. Each row carries the hash of the row before it, so a changed row breaks the chain from there on.">
        <Button variant="secondary" onClick={load}>Verify chain</Button>
      </PageHeader>
      {v && (
        <Card className={v.ok ? "flex items-center gap-3 border-positive/30 bg-positive/5 p-4" : "flex items-center gap-3 border-danger/30 bg-danger/5 p-4"}>
          {v.ok ? <ShieldCheck className="h-5 w-5 text-positive" /> : <ShieldAlert className="h-5 w-5 text-danger" />}
          <p className="text-sm">{v.ok ? `Chain intact: ${v.checked} events checked.` : `Chain broken at event #${v.first_bad}: that row or the one before it was changed.`}
            <span className="ml-2 font-mono text-xs text-muted-foreground">same check as python3 -m src.approval verify</span></p>
        </Card>
      )}
      {err && <Card className="border-danger/30 bg-danger/5 p-4 text-sm text-danger">{err}</Card>}
      {events.length ? (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs text-muted-foreground"><tr><th className="p-3 font-medium">#</th><th className="p-3 font-medium">Time (UTC)</th><th className="p-3 font-medium">Who</th><th className="p-3 font-medium">What</th><th className="p-3 font-medium">Case</th><th className="p-3 font-medium">Detail</th><th className="p-3 font-medium">Hash</th><th className="p-3 font-medium">Previous</th></tr></thead>
            <tbody>{events.map((e) => (
              <tr key={e.seq} className="border-t border-border/60 align-top">
                <td className="p-3 font-mono text-xs">{e.seq}</td><td className="p-3 font-mono text-xs">{e.at.replace("T", " ")}</td><td className="p-3">{e.actor}</td>
                <td className="p-3">{KIND[e.kind] ?? e.kind}</td><td className="p-3 font-mono text-xs">{e.case_id.split("/").slice(2).join("/")}</td>
                <td className="p-3 text-muted-foreground">{summary(e)}</td>
                <td className="p-3 font-mono text-xs">{e.hash.slice(0, 10)}</td><td className="p-3 font-mono text-xs text-muted-foreground">{e.prev_hash.slice(0, 10)}</td>
              </tr>))}</tbody>
          </table>
        </Card>
      ) : <EmptyState icon={Link2} title="The trail is empty" description="Saving a verdict in the Review queue writes the first event." />}
    </div>
  );
}
```

- [ ] **Step 2: Update the placeholder text in `dashboard/src/pages/Placeholder.tsx`**

Replace the `EmptyState` line with:

```tsx
      <EmptyState icon={Hammer} title="This page arrives in the next pull request" description="Overview, Review queue, Approvals and Audit trail work now. Audit sample and Learning come next." />
```

- [ ] **Step 3: Build**

Run: `cd dashboard && npm run build`
Expected: no TypeScript errors, `✓ built`.

- [ ] **Step 4: Live check on trial data**

The API and dashboard are started as in pull request 1, using a scratch database. Then check in the browser:
- **Overview:** 439 of 470, the split bar, the gauges (93.4%, 5.7%, 0.9%), 0 wrong (bound 0.68%), the stated limit "Not yet certified" (438 of 2,995) with "Certified: 1 in 100", three method bars, five waiting cases, and the source line.
- **Review queue, then Approvals:** save a real break. A "Query to broker" with the differing fields appears under Pending.
- **Approvals:** Reject with an empty reason is refused. Approve moves the action to Approved with "The stub ran".
- **Audit trail:** the rows appear, and "Verify chain" says intact.

- [ ] **Step 5: Commit**

```bash
cd .. && git add dashboard/src/pages/AuditTrail.tsx dashboard/src/pages/Placeholder.tsx
git commit -m "[K3] Audit trail page with chain verification"
```

---

### Task 6: Docs and the pull request

**Files:**
- Modify: `dashboard/README.md`, `docs/explain/k3.md`

- [ ] **Step 1: Append to `dashboard/README.md`**

```markdown
## Pages that work in live mode

Overview, Review queue, Approvals and Audit trail. A verdict proposes the follow-up action from a plain-text
template (a query to the broker for a real break, closing the case for a match); it waits in Approvals until a
named person approves it, and then only a stub runs that writes to the audit trail.
```

- [ ] **Step 2: Append to `docs/explain/k3.md`**

```markdown
## Part 2: Overview, Approvals and Audit trail

- **Overview** reads only `results/stage3_<profile>.json` and the store. It says plainly when the 1 in 1,000 limit is not yet certified, and how many clean matches that would need.
- **Approvals** is the approval gate. A verdict proposes an action from a fixed template; no model writes it. Nothing runs until a named person approves; the action is a stub that only writes `action_run` to the trail. Rejecting needs a reason.
- **Audit trail** lists every event with its hash and the previous row's hash, and runs the same chain check as `python3 -m src.approval verify`.
- Checked by 7 more API tests (approval needs a name, rejection needs a reason, an approved action runs the stub once, the trail verifies) and live in the browser.
```

- [ ] **Step 3: Full check, push and open the pull request**

```bash
.venv/bin/python -m pytest -q -m "not slow" && (cd dashboard && npm run build)
git add dashboard/README.md docs/explain/k3.md && git commit -m "[K3] Docs for part 2"
git push -u origin krishna/k3-pr2-pages
gh pr create -R HarshVerma9999/AIF-backend-clerk --base main --title "[K3] Overview, Approvals and Audit trail" --body-file /tmp/k3-pr2-body.md
```

Write `/tmp/k3-pr2-body.md` first. It starts with `Part of #22` and "Merge after #42". It lists the three pages and the new endpoints, pastes the test and build output, and notes that drafts come from templates, not a model. It leaves "In my words" for Krishna and ends with the attribution line. After #42 merges, rebase onto `main` with `git rebase --onto origin/main krishna/k3-pr1-review`, then push with `--force-with-lease`.
