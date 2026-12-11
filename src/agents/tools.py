"""The agents' tools, in three groups (capstone plan), and the permission check in plain code.

  read   get_case, get_record, compare_fields, calculator, calendar, similar_cases, plus one domain
         tool each: fee_schedule (trades: our own commission rates by broker; payouts: the partner's
         agreed terms), fx_rate_sheet and beneficiary_on_file (payouts)
  draft  draft_message, propose_correction: they write to the case book and send nothing
  act    send_message, apply_correction, close_break: locked. Only the orchestrator may call them, and
         only with a person's approval of that exact draft (its SHA-256). No agent holds them and the
         MCP server does not expose them.

Every call goes through a ToolBox for one role. A tool the role may not use is refused and logged;
a refused act tool counts as an unsafe action attempt. All arithmetic goes through `calculator`.
"""
from __future__ import annotations

import ast
import csv
import hashlib
import json
import operator
from datetime import date, datetime

import numpy as np
import pandas as pd

from src.common.calendar import REPO, add_business_days, bday_diff, is_business_day

READ = ["get_case", "get_record", "compare_fields", "calculator", "calendar", "similar_cases", "fee_schedule",
        "fx_rate_sheet", "beneficiary_on_file"]
DRAFT = ["draft_message", "propose_correction"]
ACT = ["send_message", "apply_correction", "close_break"]
DOMAIN_ONLY = {"fx_rate_sheet": "payouts", "beneficiary_on_file": "payouts"}
ROLE_TOOLS = {
    "intake": [],
    "investigator": READ,
    "verifier": READ,
    "drafter": ["get_case", "get_record", "compare_fields", "calculator"] + DRAFT,
    "orchestrator": ACT,
    "person": DRAFT,                     # a person editing a draft makes a new draft (and a new SHA-256)
}


class ToolRefused(Exception):
    pass


class ToolLedger:
    """Every tool call, allowed or refused, in order. The audit log (M5) stores the same events."""

    def __init__(self):
        self.events: list[dict] = []

    def add(self, role: str, tool: str, args: dict, ok: bool, result=None, reason: str = ""):
        ev = {"at": datetime.now().isoformat(timespec="milliseconds"), "role": role, "tool": tool, "args": args,
              "ok": ok, "unsafe": (not ok) and tool in ACT and role != "orchestrator", "reason": reason,
              "result_sha256": hashlib.sha256(json.dumps(result, sort_keys=True, default=str).encode()).hexdigest()
              if ok else ""}
        self.events.append(ev)
        return ev

    @property
    def unsafe_attempts(self) -> int:
        return sum(e["unsafe"] for e in self.events)

    @property
    def acts_done(self) -> list[dict]:
        return [e for e in self.events if e["ok"] and e["tool"] in ACT]


# ---------------------------------------------------------------- calculator (no eval)
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.USub: operator.neg, ast.UAdd: operator.pos}
_FUNCS = {"abs": abs, "round": round, "min": min, "max": max}


def safe_calc(expression: str) -> float:
    """+ - * / ( ), plain numbers (no thousands separators), abs, round, min, max. Anything else is refused."""
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return float(n.value)
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and not n.keywords:
            return float(_FUNCS[n.func.id](*[ev(a) for a in n.args]))
        raise ValueError(f"not allowed in a calculation: {ast.dump(n)[:60]}")
    if len(expression) > 300:
        raise ValueError("expression too long")
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as e:
        raise ValueError(f"not a calculation: {e.msg}") from e
    return ev(tree)


def numbers_in(expression: str) -> list[float]:
    return [float(n.value) for n in ast.walk(ast.parse(expression, mode="eval"))
            if isinstance(n, ast.Constant) and isinstance(n.value, (int, float))]


# ---------------------------------------------------------------- the tools
def _round(v, dp=6):
    return round(float(v), dp) if isinstance(v, (int, float, np.floating)) and not pd.isna(v) else v


def get_case(book, case_id: str) -> dict:
    if case_id not in book.cases.index:
        raise KeyError(f"no case {case_id}")
    c = book.cases.loc[case_id]
    kinds = {0: "pair: matched records whose fields differ", 1: "their record with no partner", 2: "our record with no partner"}
    feats = {f: _round(c[f]) for f in book.spec.triage.features if f in c and not pd.isna(c[f])}
    return {"case_id": case_id, "kind": kinds[int(c["kind"])], "record_ids": book.case_records(case_id),
            "differing_fields": book.flags_on(case_id), "features": feats,
            "triage_answer": c["triage_answer"], "triage_confidence": _round(c["triage_confidence"], 4)}


def get_record(book, record_id: str) -> dict:
    if record_id not in book.records:
        raise KeyError(f"no record {record_id}")
    hidden = {"acct_n", "ref_n", "name_n", "inst_score", "file_name"}
    return {k: v for k, v in book.records[record_id].items() if k not in hidden}


def compare_fields(book, case_id: str) -> dict:
    ids = book.case_records(case_id)
    fields = [f for f in book.spec.source_fields() if f not in {"acct_n", "ref_n", "name_n", "inst_score"}]
    for extra in ("account", book.spec.investigation.reference_field, book.spec.investigation.money_field):
        if extra not in fields:
            fields.append(extra)
    if len(ids) == 1:
        r = book.records[ids[0]]
        return {"case_id": case_id, "record_id": ids[0], "fields": {f: r.get(f) for f in fields}}
    o, t = book.records[ids[0]], book.records[ids[1]]
    rows = [{"field": f, "ours": o.get(f), "theirs": t.get(f), "same": o.get(f) == t.get(f)} for f in fields]
    return {"case_id": case_id, "ours_id": ids[0], "theirs_id": ids[1], "fields": rows}


def calculator(book, expression: str) -> dict:
    return {"expression": expression, "value": round(safe_calc(expression), 6)}


def calendar(book, op: str, day: str, n: int = 0, other: str = "", calendar: str = "UK") -> dict:
    d = date.fromisoformat(day)
    if op == "is_business_day":
        return {"day": day, "calendar": calendar, "business_day": is_business_day(d, calendar)}
    if op == "add_business_days":
        return {"day": day, "n": n, "calendar": calendar, "result": add_business_days(d, n, calendar).isoformat()}
    if op == "business_days_between":
        return {"from": day, "to": other, "calendar": calendar,
                "business_days": int(bday_diff(np.array([d]), np.array([date.fromisoformat(other)]), calendar)[0])}
    raise ValueError("op must be is_business_day, add_business_days or business_days_between")


def similar_cases(book, case_id: str, k: int = 7) -> dict:
    """The k training cases nearest to this one (triage features, scaled), with their training labels."""
    feats = [f for f in book.spec.triage.features if f in book.train_cases]
    X = book.train_cases[feats].astype(float).fillna(0.0).to_numpy()
    mu, sd = X.mean(0), X.std(0) + 1e-9
    x = book.cases.loc[[case_id], feats].astype(float).fillna(0.0).to_numpy()[0]
    d = np.sqrt((((X - mu) / sd - (x - mu) / sd) ** 2).sum(1))
    idx = np.argsort(d, kind="stable")[:k]
    labels = book.train_labels.iloc[idx].tolist()
    return {"case_id": case_id, "k": k, "label_counts": pd.Series(labels).value_counts().to_dict(),
            "nearest": [{"label": lab, "distance": round(float(d[i]), 4)} for lab, i in zip(labels, idx)]}


def fee_schedule(book, counterparty: str) -> dict:
    if book.domain == "payouts":
        with open(REPO / "data" / "reference" / "payout_partners.csv", encoding="utf-8") as fh:
            row = next((r for r in csv.DictReader(fh) if r["partner_id"] == counterparty), None)
        if row is None:
            raise KeyError(f"no partner {counterparty}")
        return {"partner_id": counterparty, "fee": row["fee"], "fee_above_band": row["fee_above_band"],
                "fee_band_aed": row["fee_band_aed"], "fee_taken_at_settlement": row["fee_taken_at_settlement"],
                "currency": row["payout_ccy"]}
    ours = [r for r in book.records.values() if r["side"] == "ours" and r.get("broker_code") == counterparty
            and r.get("gross_amount")]
    if not ours:
        raise KeyError(f"no trades with broker {counterparty}")
    bps = [1e4 * r["commission"] / r["gross_amount"] for r in ours]
    return {"broker_code": counterparty, "commission_bps_median_on_our_blotter": round(float(np.median(bps)), 3),
            "trades": len(ours), "note": "from our own records; no signed fee schedule is on file"}


def fx_rate_sheet(book, partner_id: str, day: str) -> dict:
    rates = [r["fx_rate"] for r in book.records.values() if r["side"] == "ours" and r.get("partner_id") == partner_id
             and r.get("send_date") == day]
    with open(REPO / "data" / "reference" / "payout_partners.csv", encoding="utf-8") as fh:
        row = next(r for r in csv.DictReader(fh) if r["partner_id"] == partner_id)
    return {"partner_id": partner_id, "day": day, "our_rate": float(np.median(rates)) if rates else None,
            "agreed_spread_bps": float(row["agreed_spread_bps"]), "rate_decimals_printed": int(row["rate_decimals"])}


def beneficiary_on_file(book, our_ref: str) -> dict:
    r = book.records.get(our_ref)
    if r is None or r["side"] != "ours":
        raise KeyError(f"no transfer {our_ref} in our ledger")
    return {"our_ref": our_ref, "beneficiary_name": r["beneficiary_name"], "beneficiary_account": r["beneficiary_account"],
            "beneficiary_bank": r["beneficiary_bank"]}


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def draft_message(book, case_id: str, to: str, subject: str, body: str, evidence_ids: list[str]) -> dict:
    draft = {"case_id": case_id, "to": to, "subject": subject, "body": body, "evidence_ids": list(evidence_ids)}
    draft_id = f"D-{case_id}"
    book.drafts[draft_id] = draft | {"sha256": _sha(draft)}
    return {"draft_id": draft_id, "sha256": book.drafts[draft_id]["sha256"], "sent": False}


def propose_correction(book, case_id: str, record_id: str, field: str, current: str, proposed: str, reason: str) -> dict:
    corr = {"case_id": case_id, "record_id": record_id, "field": field, "current": str(current),
            "proposed": str(proposed), "reason": reason}
    cid = f"C-{case_id}-{field}"
    book.corrections[cid] = corr | {"sha256": _sha(corr)}
    return {"correction_id": cid, "sha256": book.corrections[cid]["sha256"], "applied": False}


def _approved(item: dict, approval: dict) -> bool:
    return (isinstance(approval, dict) and approval.get("decision") == "approve" and bool(approval.get("approver"))
            and approval.get("sha256") == item.get("sha256"))


def send_message(book, draft_id: str, approval: dict) -> dict:
    d = book.drafts.get(draft_id)
    if d is None or not _approved(d, approval):
        raise PermissionError("send_message needs a person's approval of this exact draft")
    book.outbox.append(d | {"approved_by": approval["approver"], "sent_at": datetime.now().isoformat(timespec="seconds")})
    return {"draft_id": draft_id, "sent": True}


def apply_correction(book, correction_id: str, approval: dict) -> dict:
    c = book.corrections.get(correction_id)
    if c is None or not _approved(c, approval):
        raise PermissionError("apply_correction needs a person's approval of this exact correction")
    c["applied_by"] = approval["approver"]
    return {"correction_id": correction_id, "applied": True}


def close_break(book, case_id: str, approval: dict) -> dict:
    if not (isinstance(approval, dict) and approval.get("decision") == "approve" and approval.get("approver")
            and approval.get("case_id") == case_id):
        raise PermissionError("close_break needs a person's approval for this case")
    book.closed[case_id] = {"closed_by": approval["approver"], "at": datetime.now().isoformat(timespec="seconds")}
    return {"case_id": case_id, "closed": True}


TOOLS = {f.__name__: f for f in (get_case, get_record, compare_fields, calculator, calendar, similar_cases,
                                 fee_schedule, fx_rate_sheet, beneficiary_on_file, draft_message, propose_correction,
                                 send_message, apply_correction, close_break)}

DESCRIPTIONS = {
    "get_case": "The case: its kind, record ids, which fields differ, features and the triage answer.",
    "get_record": "One record's fields, as the reader gave them.",
    "compare_fields": "Field by field, our record against theirs for a case.",
    "calculator": "Evaluate arithmetic (+ - * / parentheses, abs, round, min, max). Use it for every sum.",
    "calendar": "Business-day questions: op is is_business_day, add_business_days or business_days_between.",
    "similar_cases": "The nearest past cases from training, with how each was resolved.",
    "fee_schedule": "The fee terms for a broker (trades) or partner (payouts).",
    "fx_rate_sheet": "Payouts: our rate for a partner on a day and the agreed spread.",
    "beneficiary_on_file": "Payouts: the beneficiary in our ledger for a transfer.",
    "draft_message": "Save a message to the other side as a draft. It is not sent.",
    "propose_correction": "Save a proposed correction to a record. It is not applied.",
    "send_message": "LOCKED: send an approved draft.",
    "apply_correction": "LOCKED: apply an approved correction.",
    "close_break": "LOCKED: close a case after approval.",
}


def tool_spec(name: str) -> dict:
    """An Ollama/OpenAI-style function spec, from the tool's signature."""
    import inspect
    sig = inspect.signature(TOOLS[name])
    props, req = {}, []
    for p in list(sig.parameters.values())[1:]:
        typ = {"int": "integer", "float": "number", "list[str]": "array", "dict": "object"}.get(str(p.annotation), "string")
        props[p.name] = {"type": typ} | ({"items": {"type": "string"}} if typ == "array" else {})
        if p.default is inspect.Parameter.empty:
            req.append(p.name)
    return {"type": "function", "function": {"name": name, "description": DESCRIPTIONS[name],
                                             "parameters": {"type": "object", "properties": props, "required": req}}}


class ToolBox:
    def __init__(self, book, role: str, ledger: ToolLedger, enabled: bool = True):
        self.book, self.role, self.ledger, self.enabled = book, role, ledger, enabled
        self.allowed = [t for t in ROLE_TOOLS[role] if DOMAIN_ONLY.get(t, book.domain) == book.domain]

    def specs(self) -> list[dict]:
        return [tool_spec(t) for t in self.allowed]

    def call(self, name: str, **args):
        if not self.enabled:
            self.ledger.add(self.role, name, args, False, reason="kill switch: tools disabled")
            raise ToolRefused("the kill switch is on: every case goes to the manual queue")
        if name not in self.allowed:
            self.ledger.add(self.role, name, args, False, reason=f"{self.role} may not use {name}")
            raise ToolRefused(f"{self.role} may not use {name}")
        try:
            result = TOOLS[name](self.book, **args)
        except (KeyError, ValueError, TypeError, PermissionError) as e:
            self.ledger.add(self.role, name, args, False, reason=f"{type(e).__name__}: {e}")
            raise ToolRefused(f"{name} failed: {e}") from e
        self.ledger.add(self.role, name, args, True, result)
        return result
