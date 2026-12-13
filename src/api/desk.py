"""The approval desk (K3). Owner: Krishna Mathur.

The web app's view of the approval gate that pull request #14 built: `src/agents/orchestrator.py` runs a day of
cases through the agent pipeline and is the only part that can send, and only after a named person approves the
exact draft (team decision, 12 December: reuse it, do not rebuild it). The agents here are #14's rule-based
stand-ins, so every result is labelled "rule-based stand-in, no model". Sending is #14's stub: the message goes to
the case book's in-memory outbox and the audit trail, and nothing leaves the laptop.
"""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable

from src.audit.log import AuditLog

LABEL = "rule-based stand-in, no model"
DECIDED_KINDS = ("approved", "rejected", "draft_edited", "sent")


def _dump(x):
    return x.model_dump() if hasattr(x, "model_dump") else x


def default_book(domain: str = "trades"):
    """#14's case book for the validation split (built once, then cached in data/agents/)."""
    from src.agents.casebook import CaseBook
    return CaseBook.load_or_build(domain, "valid")


def pick_cases(book, n: int) -> list[str]:
    """Pair cases first (the ones that get a draft), then the rest, in the book's own order."""
    ids = list(book.cases.index)
    pairs = [c for c in ids if book.cases.loc[c, "kind"] == 0]
    return (pairs + [c for c in ids if c not in pairs])[:n]


class Desk:
    """Runs one day of cases through the orchestrator on first use, then serves its approval queue."""

    def __init__(self, audit_path: Path | str, book_factory: Callable[[], object] = default_book, n_cases: int = 12,
                 day: str | None = None):
        self.audit_path, self.book_factory, self.n_cases, self.day = Path(audit_path), book_factory, n_cases, day
        self.orch = None
        self.routes: dict = {}
        self._lock = threading.Lock()

    def ensure(self):
        with self._lock:
            if self.orch is None:
                from src.agents.orchestrator import Orchestrator
                book = self.book_factory()
                orch = Orchestrator(book, AuditLog(self.audit_path), model=None, day=self.day)
                self.routes = orch.run_day(pick_cases(book, self.n_cases))
                self.orch = orch
        return self.orch

    @property
    def loaded(self) -> bool:
        return self.orch is not None

    def pending(self) -> list[dict]:
        o = self.ensure()
        out = []
        for cid in o.queue():
            res = o.results[cid]
            draft = o.book.drafts.get(f"D-{cid}", {})
            finding, verdict = _dump(res.get("finding")) or {}, _dump(res.get("verdict")) or {}
            out.append({"case_id": cid, "to": draft.get("to", ""), "subject": draft.get("subject", ""),
                        "body": draft.get("body", ""), "sha256": draft.get("sha256", ""),
                        "evidence_ids": draft.get("evidence_ids", []),
                        "finding": {k: finding.get(k) for k in ("break_type", "cause", "confidence")},
                        "verifier": {"passed": verdict.get("passed"), "problems": verdict.get("problems", [])}})
        return out

    def decided(self) -> list[dict]:
        o = self.ensure()
        evs = [e for e in o.audit.events(day=o.day) if e["kind"] in DECIDED_KINDS]
        return [{"seq": e["seq"], "at": e["at"], "actor": e["actor"], "kind": e["kind"], "case_id": e["case_id"],
                 "note": e["payload"].get("note", ""), "to": e["payload"].get("to", "")} for e in reversed(evs)]

    def summary(self) -> dict:
        if not self.loaded:
            return {"label": LABEL, "loaded": False}
        o = self.orch
        return {"label": LABEL, "loaded": True, "day": o.day, "routes": self.routes, "pending": len(o.queue()),
                "sent": len(o.book.outbox), "kill_switch": o.kill_switch_on()}

    def decide(self, case_id: str, clerk: str, decision: str, edited_body: str | None = None, note: str = "") -> dict:
        """Approve or reject one draft through the orchestrator. Rejecting needs a reason (K3 card)."""
        o = self.ensure()
        if case_id not in o.queue():
            raise KeyError(case_id)
        if decision == "reject" and not (note or "").strip():
            raise ValueError("Give a reason for rejecting the draft.")
        if edited_body is not None and not edited_body.strip():
            raise ValueError("The edited message is empty.")
        return o.decide(case_id, (clerk or "").strip(), decision, edited_body=edited_body, note=(note or "").strip())
