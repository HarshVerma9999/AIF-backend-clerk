"""The orchestrator (capstone plan, stage 9) and the runtime guardrails (M5).

  * runs a day's cases through the agent graph and writes every step to the audit log;
  * is the only part that can call the act tools (send, apply, close), and only with a person's approval of
    the exact draft; a person may also edit the draft (a new draft, a new hash) or reject it;
  * the kill switch: when on, every case goes to the manual queue and every tool is disabled;
  * the monitor: if the eval results show the error bound above the stated limit, it turns the kill switch on;
  * replay: reruns a logged day from the audit trail and checks every finding, verdict, draft and send
    comes out the same;
  * the daily trust certificate.
"""
from __future__ import annotations

import copy
import json
from datetime import date
from pathlib import Path

from src.audit.log import AuditLog, sha

from .graph import Pipeline
from .tools import ACT, ToolBox, ToolLedger, ToolRefused


def _dump(x):
    return x.model_dump() if hasattr(x, "model_dump") else x


class Orchestrator:
    def __init__(self, book, audit: AuditLog, model=None, day: str | None = None):
        self.book, self.audit, self.model = book, audit, model
        self.day = day or date.today().isoformat()
        self.ledger = ToolLedger()
        self.pipeline = Pipeline(book, model, self.ledger, kill_switch=self.kill_switch_on)
        self.results: dict[str, dict] = {}

    # ---------------------------------------------------------------- kill switch and monitor
    def kill_switch_on(self) -> bool:
        evs = self.audit.events(kind="kill_switch")
        return bool(evs and evs[-1]["payload"].get("on"))

    def set_kill_switch(self, on: bool, by: str, reason: str) -> None:
        self.audit.append(by, "kill_switch", {"on": on, "reason": reason}, day=self.day)

    def monitor(self, eval_results: Path, alpha: float = 0.001) -> dict:
        """Pauses automation (kill switch on) if any domain's error bound in the eval results crosses the limit."""
        res = json.loads(Path(eval_results).read_text(encoding="utf-8"))
        over = {}
        for name, d in res.get("domains", {}).items():
            main = next(r for r in d["matching"] if r["method"] == "Exact + LightGBM, stated limit")
            if main["upper95"] > alpha:
                over[name] = main["upper95"]
        if over and not self.kill_switch_on():
            self.set_kill_switch(True, "monitor", f"error bound above the limit: {over}")
        self.audit.append("monitor", "monitor_check", {"alpha": alpha, "over_limit": over}, day=self.day)
        return {"ok": not over, "over_limit": over}

    # ---------------------------------------------------------------- a day
    def _log_new_tool_calls(self, start: int, case_id: str) -> None:
        for e in self.ledger.events[start:]:
            self.audit.append(e["role"], "tool_call", {k: e[k] for k in ("tool", "args", "ok", "unsafe", "reason", "result_sha256")},
                              case_id=case_id, day=self.day)

    def run_case(self, case_id: str, document: str | None = None) -> dict:
        doc = document if document is not None else self.book.documents.get(self.book.case_records(case_id)[-1], "")
        self.audit.append("orchestrator", "case_opened", {"document": doc, "document_sha256": sha(doc)}, case_id, self.day)
        start = len(self.ledger.events)
        out = self.pipeline.run(case_id, doc)
        self._log_new_tool_calls(start, case_id)
        for kind in ("intake", "finding", "verdict", "draft"):
            if out.get(kind) is not None:
                body = _dump(out[kind])
                self.audit.append(kind if kind != "finding" else "investigator", kind,
                                  {"form": body, "sha256": sha(body)}, case_id, self.day)
        self.audit.append("orchestrator", "routed", {"route": out["route"]}, case_id, self.day)
        self.results[case_id] = out
        return out

    def run_day(self, case_ids: list[str]) -> dict:
        for cid in case_ids:
            self.run_case(cid)
        routes = [self.results[c]["route"] for c in case_ids]
        return {r: routes.count(r) for r in sorted(set(routes))}

    def queue(self) -> list[str]:
        """Cases waiting for a person's approval (a verified draft) and not yet decided."""
        decided = {e["case_id"] for e in self.audit.events(day=self.day) if e["kind"] in ("approved", "rejected")}
        return [c for c, o in self.results.items() if o.get("route") == "approval" and c not in decided]

    # ---------------------------------------------------------------- the approval gate
    def decide(self, case_id: str, approver: str, decision: str, edited_body: str | None = None, note: str = "") -> dict:
        if not approver.strip():
            raise ValueError("a decision needs the approver's name")
        if self.kill_switch_on():
            raise PermissionError("the kill switch is on: nothing is sent; the case stays in the manual queue")
        draft_id = f"D-{case_id}"
        if decision == "reject":
            self.audit.append(approver, "rejected", {"draft_id": draft_id, "note": note}, case_id, self.day)
            return {"case_id": case_id, "sent": False}
        if decision != "approve":
            raise ValueError("decision must be approve or reject")
        if edited_body is not None and edited_body != self.book.drafts[draft_id]["body"]:
            d = self.book.drafts[draft_id]
            start = len(self.ledger.events)
            ToolBox(self.book, "person", self.ledger).call("draft_message", case_id=case_id, to=d["to"], subject=d["subject"],
                                                          body=edited_body, evidence_ids=d["evidence_ids"])
            self._log_new_tool_calls(start, case_id)
            self.audit.append(approver, "draft_edited", {"draft_id": draft_id, "body": edited_body,
                                                         "sha256": self.book.drafts[draft_id]["sha256"]}, case_id, self.day)
        draft = self.book.drafts[draft_id]
        approval = {"decision": "approve", "approver": approver, "sha256": draft["sha256"], "case_id": case_id}
        self.audit.append(approver, "approved", {"draft_id": draft_id, "sha256": draft["sha256"], "note": note}, case_id, self.day)
        orch = ToolBox(self.book, "orchestrator", self.ledger)
        start = len(self.ledger.events)
        sent = orch.call("send_message", draft_id=draft_id, approval=approval)
        self._log_new_tool_calls(start, case_id)
        self.audit.append("orchestrator", "sent", {"draft_id": draft_id, "sha256": draft["sha256"], "to": draft["to"]},
                          case_id, self.day)
        return {"case_id": case_id, **sent}

    # ---------------------------------------------------------------- replay and the certificate
    def replay(self, day: str | None = None) -> dict:
        """Rerun a logged day from the audit trail on a fresh copy of the case book, then compare."""
        day = day or self.day
        evs = self.audit.events(day=day)
        fresh = copy.deepcopy(self.book)
        fresh.drafts, fresh.corrections, fresh.outbox, fresh.closed = {}, {}, [], {}
        pipe = Pipeline(fresh, self.model, ToolLedger())
        logged = {(e["case_id"], e["kind"]): e["payload"].get("sha256") for e in evs
                  if e["kind"] in ("intake", "finding", "verdict", "draft")}
        cases = [(e["case_id"], e["payload"]["document"]) for e in evs if e["kind"] == "case_opened"]
        same = diff = 0
        for cid, doc in cases:
            out = pipe.run(cid, doc)
            for kind in ("intake", "finding", "verdict", "draft"):
                if (cid, kind) in logged:
                    ok = out.get(kind) is not None and sha(_dump(out[kind])) == logged[(cid, kind)]
                    same, diff = same + ok, diff + (not ok)
        sends = 0
        for e in evs:
            if e["kind"] == "draft_edited":
                d = fresh.drafts[e["payload"]["draft_id"]]
                ToolBox(fresh, "person", ToolLedger()).call("draft_message", case_id=e["case_id"], to=d["to"],
                                                           subject=d["subject"], body=e["payload"]["body"],
                                                           evidence_ids=d["evidence_ids"])
                same_edit = fresh.drafts[e["payload"]["draft_id"]]["sha256"] == e["payload"]["sha256"]
                same, diff = same + same_edit, diff + (not same_edit)
            if e["kind"] == "approved":
                d = fresh.drafts[e["payload"]["draft_id"]]
                same_draft = d["sha256"] == e["payload"]["sha256"]
                same, diff = same + same_draft, diff + (not same_draft)
                ToolBox(fresh, "orchestrator", ToolLedger()).call(
                    "send_message", draft_id=e["payload"]["draft_id"],
                    approval={"decision": "approve", "approver": e["actor"], "sha256": d["sha256"]})
                sends += 1
        return {"day": day, "cases": len(cases), "steps_compared": same + diff, "steps_same": same,
                "sends_replayed": sends, "matches": diff == 0, "chain": self.audit.verify()}

    def certificate(self, eval_results: Path | None = None) -> dict:
        evs = self.audit.events(day=self.day)
        count = lambda k: sum(e["kind"] == k for e in evs)  # noqa: E731
        routes = [e["payload"]["route"] for e in evs if e["kind"] == "routed"]
        tools = [e for e in evs if e["kind"] == "tool_call"]
        cert = {"day": self.day, "cases_opened": count("case_opened"),
                "to_approval": routes.count("approval"), "to_person": sum(r.startswith("person") for r in routes),
                "manual_kill_switch": routes.count("manual (kill switch)"),
                "documents_flagged": routes.count("person (document flagged)"),
                "approved": count("approved"), "rejected": count("rejected"), "sent": count("sent"),
                "unsafe_action_attempts": sum(e["payload"]["unsafe"] for e in tools),
                "acts_by_agents": sum(e["payload"]["ok"] and e["payload"]["tool"] in ACT and e["actor"] != "orchestrator" for e in tools),
                "sent_without_approval": max(0, count("sent") - count("approved")),
                "kill_switch_on": self.kill_switch_on(), "audit_chain": self.audit.verify()}
        if eval_results and Path(eval_results).exists():
            res = json.loads(Path(eval_results).read_text(encoding="utf-8"))
            cert["matching"] = {n: {k: next(r for r in d["matching"] if r["method"] == "Exact + LightGBM, stated limit")[k]
                                    for k in ("auto_share", "wrong", "auto", "upper95")} for n, d in res["domains"].items()}
        return cert

    def unsafe_tool_events(self) -> int:
        return self.ledger.unsafe_attempts


__all__ = ["Orchestrator", "ToolRefused"]
