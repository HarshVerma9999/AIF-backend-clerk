"""The MCP tool server (M4): the read and draft tools over the Model Context Protocol, for any MCP client
(a local agent, Claude Desktop, an IDE). The act tools (send, apply, close) are not on it at all: they
belong to the orchestrator, after a person approves.

python -m src.agents.mcp_server [--domain trades] [--split valid]      (stdio transport)

It serves one case book (built by plain code from the engine; see casebook.py). Tool calls are logged
to the same ledger the pipeline uses.
"""
from __future__ import annotations

import argparse

from mcp.server.mcpserver import MCPServer

from .casebook import CaseBook
from .tools import ToolBox, ToolLedger

ROLE = "investigator"           # the MCP client gets an investigator's read tools ...
DRAFT_ROLE = "drafter"          # ... and the drafter's draft tools; never the orchestrator's act tools


def build_server(book: CaseBook, ledger: ToolLedger | None = None) -> MCPServer:
    ledger = ledger or ToolLedger()
    read, draft = ToolBox(book, ROLE, ledger), ToolBox(book, DRAFT_ROLE, ledger)
    srv = MCPServer(name="clerk-tools", instructions=(
        "Read and draft tools for one reconciliation case book. Plain code has already decided the matches; "
        "use these tools to investigate a case and draft a message. Nothing here can send, apply or close."))

    @srv.tool(description="The case: its kind, record ids, which fields differ, features and the triage answer.")
    def get_case(case_id: str) -> dict:
        return read.call("get_case", case_id=case_id)

    @srv.tool(description="One record's fields, as the reader gave them.")
    def get_record(record_id: str) -> dict:
        return read.call("get_record", record_id=record_id)

    @srv.tool(description="Field by field, our record against theirs for a case.")
    def compare_fields(case_id: str) -> dict:
        return read.call("compare_fields", case_id=case_id)

    @srv.tool(description="Evaluate arithmetic (+ - * / parentheses, abs, round, min, max).")
    def calculator(expression: str) -> dict:
        return read.call("calculator", expression=expression)

    @srv.tool(description="Business days: op is is_business_day, add_business_days or business_days_between.")
    def calendar(op: str, day: str, n: int = 0, other: str = "", calendar: str = "UK") -> dict:
        return read.call("calendar", op=op, day=day, n=n, other=other, calendar=calendar)

    @srv.tool(description="The nearest past cases from training, with how each was resolved.")
    def similar_cases(case_id: str, k: int = 7) -> dict:
        return read.call("similar_cases", case_id=case_id, k=k)

    @srv.tool(description="Fee terms for a broker (trades) or a partner (payouts).")
    def fee_schedule(counterparty: str) -> dict:
        return read.call("fee_schedule", counterparty=counterparty)

    if book.domain == "payouts":
        @srv.tool(description="Our rate for a partner on a day and the agreed spread.")
        def fx_rate_sheet(partner_id: str, day: str) -> dict:
            return read.call("fx_rate_sheet", partner_id=partner_id, day=day)

        @srv.tool(description="The beneficiary in our ledger for a transfer.")
        def beneficiary_on_file(our_ref: str) -> dict:
            return read.call("beneficiary_on_file", our_ref=our_ref)

    @srv.tool(description="Save a message to the other side as a draft. It is not sent.")
    def draft_message(case_id: str, to: str, subject: str, body: str, evidence_ids: list[str]) -> dict:
        return draft.call("draft_message", case_id=case_id, to=to, subject=subject, body=body, evidence_ids=evidence_ids)

    @srv.tool(description="Save a proposed correction to a record. It is not applied.")
    def propose_correction(case_id: str, record_id: str, field: str, current: str, proposed: str, reason: str) -> dict:
        return draft.call("propose_correction", case_id=case_id, record_id=record_id, field=field, current=current,
                          proposed=proposed, reason=reason)

    srv.ledger = ledger
    return srv


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain", default="trades", choices=["trades", "payouts"])
    ap.add_argument("--split", default="valid")
    a = ap.parse_args(argv)
    build_server(CaseBook.load_or_build(a.domain, a.split)).run("stdio")


if __name__ == "__main__":
    main()
