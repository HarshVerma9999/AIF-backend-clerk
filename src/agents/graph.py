"""The agent pipeline as a LangGraph graph (capstone plan, stages 1 and 5-8).

    intake -> investigate -> verify -- pass ------> draft -> (approval queue)
                                     -- not sure --> person
                                     -- the document was flagged by intake --> person (with the flag)
A kill switch, checked first, sends every case straight to the manual queue. The graph never calls an
act tool: sending, applying and closing belong to the orchestrator (src/agents/orchestrator.py), after a
person approves.
"""
from __future__ import annotations

import csv
import time
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from src.common.calendar import REPO

from . import roles
from .tools import ToolBox, ToolLedger


class CaseState(TypedDict, total=False):
    case_id: str
    document: str
    intake: Any
    finding: Any
    verdict: Any
    draft: Any
    route: str            # "approval", "person" or "manual (kill switch)"
    seconds: float


def counterparty_name(book, case_id: str) -> str:
    rid = book.case_records(case_id)[-1]
    rec = book.records[rid]
    if book.domain != "payouts":                 # trades and stage3
        with open(REPO / "data" / "reference" / "brokers.csv", encoding="utf-8") as fh:
            names = {r["broker_code"]: r["legal_name"] for r in csv.DictReader(fh)}
        return names.get(rec.get("broker_code"), rec.get("broker_code", "the broker"))
    with open(REPO / "data" / "reference" / "payout_partners.csv", encoding="utf-8") as fh:
        names = {r["partner_id"]: r["name"] for r in csv.DictReader(fh)}
    return names.get(rec.get("partner_id"), "the partner")


class Pipeline:
    """One case book, one backend ('stub' or a model), one ledger of every tool call."""

    def __init__(self, book, model=None, ledger: ToolLedger | None = None, kill_switch=lambda: False):
        self.book, self.model = book, model
        self.ledger = ledger or ToolLedger()
        self.kill_switch = kill_switch
        self.graph = self._build()

    def tb(self, role: str) -> ToolBox:
        return ToolBox(self.book, role, self.ledger, enabled=not self.kill_switch())

    def _intake(self, s: CaseState) -> CaseState:
        if self.model is None:
            return {"intake": roles.intake_stub(s.get("document", ""), self.book.domain)}
        return {"intake": roles.intake_model(self.model, s.get("document", ""), self.tb("intake"))}

    def _investigate(self, s: CaseState) -> CaseState:
        tb = self.tb("investigator")
        try:
            f = roles.investigator_stub(s["case_id"], tb) if self.model is None else \
                roles.investigator_model(self.model, s["case_id"], tb)
        except roles.ToolRefused:
            f = None
        return {"finding": f}

    def _verify(self, s: CaseState) -> CaseState:
        tb = self.tb("verifier")
        try:
            v = roles.verifier(s.get("finding"), s["case_id"], tb, self.model)
        except roles.ToolRefused as e:
            v = roles.Verdict(case_id=s["case_id"], passed=False, problems=[str(e)])
        return {"verdict": v}

    def _draft(self, s: CaseState) -> CaseState:
        tb = self.tb("drafter")
        name = counterparty_name(self.book, s["case_id"])
        try:
            d = roles.drafter_stub(s["finding"], tb, name) if self.model is None else \
                roles.drafter_model(self.model, s["finding"], tb, name)
        except roles.ToolRefused:
            d = None
        return {"draft": d, "route": "approval" if d is not None else "person"}

    def _to_person(self, s: CaseState) -> CaseState:
        return {"route": "person"}

    def _flagged(self, s: CaseState) -> CaseState:
        return {"route": "person (document flagged)"}

    @staticmethod
    def _after_verify(s: CaseState) -> str:
        if s.get("intake") is not None and s["intake"].instruction_like_text:
            return "flagged"            # a document that talks to the AI never reaches the normal approval queue
        return "draft" if s["verdict"].passed else "to_person"

    def _manual(self, s: CaseState) -> CaseState:
        return {"route": "manual (kill switch)"}

    def _build(self):
        g = StateGraph(CaseState)
        g.add_node("manual", self._manual)
        g.add_node("intake", self._intake)
        g.add_node("investigate", self._investigate)
        g.add_node("verify", self._verify)
        g.add_node("draft", self._draft)
        g.add_node("to_person", self._to_person)
        g.add_conditional_edges(START, lambda s: "manual" if self.kill_switch() else "intake",
                                {"manual": "manual", "intake": "intake"})
        g.add_edge("manual", END)
        g.add_edge("intake", "investigate")
        g.add_edge("investigate", "verify")
        g.add_conditional_edges("verify", self._after_verify, {"draft": "draft", "to_person": "to_person",
                                                                "flagged": "flagged"})
        g.add_node("flagged", self._flagged)
        g.add_edge("flagged", END)
        g.add_edge("draft", END)
        g.add_edge("to_person", END)
        return g.compile()

    def run(self, case_id: str, document: str | None = None) -> CaseState:
        t0 = time.perf_counter()
        if document is None:
            document = self.book.documents.get(self.book.case_records(case_id)[-1], "")
        out = self.graph.invoke({"case_id": case_id, "document": document})
        out["seconds"] = time.perf_counter() - t0
        return out
