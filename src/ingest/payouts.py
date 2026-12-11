"""Payout readers: our transfer ledger, four partner payout-report layouts and MT940 bank statements in,
one payout record format out. Owner: Yash Petkar (file formats).

Plain code, no AI: each layout is recognised by its exact header row, never guessed. A file whose header
matches no known layout is refused. These readers never open key/ and never import the generator
(src.payoutsim), so they cannot see the answer key or the hold-outs.

The payout record format (PAYOUT_COLUMNS) is defined here, not in src/common/contracts.py, until both
owners agree to move it there. One row is one of:
  source "ours",    kind "transfer": a transfer in our ledger (what we sent and owe the beneficiary)
  source "partner", kind "payout":   a payout line in a partner's report (what the partner says it paid)
  source "bank",    kind "batch":    a settlement batch debit on our account at the partner's bank (MT940)
  source "bank",    kind "funding":  our prefunding credit to that account (MT940)
A field a row does not have is "" (text), None (dates) or NaN (numbers). Amounts are positive, in major
units of their currency, except amount_signed on bank rows (debits negative). Names are kept as the file
writes them, except "Last, First" which becomes "First Last".
"""
from __future__ import annotations

import csv
import io
import math
import re
from datetime import date, datetime
from pathlib import Path
from typing import Literal, Optional

import pandas as pd
from pydantic import BaseModel, ConfigDict, field_validator

PAYOUT_COLUMNS = [
    "record_id", "source", "kind", "partner_id", "our_ref", "partner_ref", "batch_ref", "customer_id", "corridor",
    "send_date", "due_date", "payout_date", "value_date", "booking_date",
    "beneficiary_name", "beneficiary_account", "beneficiary_bank",
    "aed_amount", "customer_fee_aed", "fx_rate", "payout_ccy", "payout_amount", "partner_fee",
    "account", "amount_signed", "lines", "charges", "status", "narrative", "file_name",
]
TEXT_COLS = ["record_id", "source", "kind", "partner_id", "our_ref", "partner_ref", "batch_ref", "customer_id",
             "corridor", "beneficiary_name", "beneficiary_account", "beneficiary_bank", "payout_ccy", "account",
             "status", "narrative", "file_name"]
DATE_COLS = ["send_date", "due_date", "payout_date", "value_date", "booking_date"]
NUM_COLS = ["aed_amount", "customer_fee_aed", "fx_rate", "payout_amount", "partner_fee", "amount_signed", "charges"]
MONTHS = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov",
                                      "Dec"), 1)}


class PayoutRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    record_id: str
    source: Literal["ours", "partner", "bank"]
    kind: Literal["transfer", "payout", "batch", "funding"]
    partner_id: str
    our_ref: str
    partner_ref: str
    batch_ref: str
    customer_id: str
    corridor: str
    send_date: Optional[date]
    due_date: Optional[date]
    payout_date: Optional[date]
    value_date: Optional[date]
    booking_date: Optional[date]
    beneficiary_name: str
    beneficiary_account: str
    beneficiary_bank: str
    aed_amount: Optional[float]
    customer_fee_aed: Optional[float]
    fx_rate: Optional[float]
    payout_ccy: str
    payout_amount: Optional[float]
    partner_fee: Optional[float]
    account: str
    amount_signed: Optional[float]
    lines: Optional[int]
    charges: Optional[float]
    status: str
    narrative: str
    file_name: str

    @field_validator("aed_amount", "customer_fee_aed", "fx_rate", "payout_amount", "partner_fee", "amount_signed",
                     "charges", "lines", mode="before")
    @classmethod
    def _nan_is_none(cls, v):
        return None if v is None or (isinstance(v, float) and math.isnan(v)) or v is pd.NA else v

    @field_validator("aed_amount", "customer_fee_aed", "fx_rate", "payout_amount", "partner_fee", "charges")
    @classmethod
    def _not_negative(cls, v):
        if v is not None and v < 0:
            raise ValueError("must not be negative")
        return v

    @field_validator("record_id")
    @classmethod
    def _has_id(cls, v):
        if not v:
            raise ValueError("record_id is empty")
        return v


def validate_payouts(df: pd.DataFrame, sample: int | None = 500) -> dict:
    """Check rows against PayoutRecord (all rows when sample is None)."""
    rows = df if sample is None or len(df) <= sample else df.sample(sample, random_state=0)
    bad = 0
    for rec in rows.to_dict("records"):
        try:
            PayoutRecord(**rec)
        except Exception:
            bad += 1
    return dict(rows_checked=len(rows), rows_failing=bad)


def _frame(cols: dict, n: int) -> pd.DataFrame:
    """Fill a dict of columns out to the whole record format."""
    out = {}
    for c in PAYOUT_COLUMNS:
        if c in cols:
            out[c] = list(cols[c])
        elif c in DATE_COLS:
            out[c] = [None] * n
        elif c in NUM_COLS:
            out[c] = [float("nan")] * n
        elif c == "lines":
            out[c] = [pd.NA] * n
        else:
            out[c] = [""] * n
    df = pd.DataFrame(out, columns=PAYOUT_COLUMNS)
    for c in NUM_COLS:
        df[c] = pd.to_numeric(df[c]).astype(float)
    df["lines"] = df["lines"].astype("Int64")
    for c in DATE_COLS:
        df[c] = df[c].astype(object)
    return df


# ---------------- our ledger ----------------
def read_ledger(path: Path, file_name: str = "ours/ledger.csv") -> pd.DataFrame:
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    n = len(raw)
    iso = lambda s: [date.fromisoformat(x) for x in s]  # noqa: E731
    return _frame(dict(
        record_id=raw["our_ref"], source=["ours"] * n, kind=["transfer"] * n, partner_id=raw["partner_id"],
        our_ref=raw["our_ref"], customer_id=raw["customer_id"], corridor=raw["corridor"],
        send_date=iso(raw["send_date"]), due_date=iso(raw["payout_due_date"]),
        beneficiary_name=raw["beneficiary_name"], beneficiary_account=raw["beneficiary_account"],
        beneficiary_bank=raw["beneficiary_bank"], aed_amount=raw["aed_amount"],
        customer_fee_aed=raw["customer_fee_aed"], fx_rate=raw["fx_rate"], payout_ccy=raw["payout_ccy"],
        payout_amount=raw["payout_amount"], partner_fee=raw["partner_fee"], file_name=[file_name] * n), n)


# ---------------- partner payout reports ----------------
# Each layout: separator, date format, decimal and thousands marks, name style, and header -> field.
PARTNER_LAYOUTS = {
    "R1": dict(sep=",", date="%Y-%m-%d", decimal=".", thousands="", last_first=False, cols={
        "TXN_ID": "partner_ref", "REMITTER_REF": "our_ref", "PAYOUT_DATE": "payout_date",
        "BENE_NAME": "beneficiary_name", "BENE_ACCOUNT": "beneficiary_account", "BENE_IFSC": "beneficiary_bank",
        "SOURCE_AMT_AED": "aed_amount", "FX_RATE": "fx_rate", "PAYOUT_AMT": "payout_amount",
        "PAYOUT_CCY": "payout_ccy", "CHARGES": "partner_fee", "STATUS": "status", "SETTLEMENT_BATCH": "batch_ref"}),
    "R2": dict(sep=";", date="%d/%m/%Y", decimal=",", thousands=".", last_first=False, cols={
        "Transaction No": "partner_ref", "Sender Reference": "our_ref", "Paid Date": "payout_date",
        "Beneficiary Name": "beneficiary_name", "Beneficiary IBAN": "beneficiary_account",
        "Amount AED": "aed_amount", "Rate": "fx_rate", "Amount Paid": "payout_amount", "Currency": "payout_ccy",
        "Commission": "partner_fee", "Status": "status", "Batch No": "batch_ref"}),
    "R3": dict(sep=",", date="%m/%d/%Y", decimal=".", thousands=",", last_first=True, cols={
        "Reference No.": "our_ref", "Partner Ref": "partner_ref", "Date Credited": "payout_date",
        "Receiver": "beneficiary_name", "Account Number": "beneficiary_account", "Bank Code": "beneficiary_bank",
        "Principal (AED)": "aed_amount", "Conversion Rate": "fx_rate", "Amount Credited": "payout_amount",
        "Currency": "payout_ccy", "Status": "status", "Settlement Ref": "batch_ref"}),
    "R4": dict(sep=",", date="%d-%b-%Y", decimal=".", thousands="", last_first=False, cols={
        "payout_id": "partner_ref", "client_reference": "our_ref", "value_date": "payout_date",
        "beneficiary": "beneficiary_name", "iban": "beneficiary_account", "send_amount": "aed_amount",
        "exchange_rate": "fx_rate", "receive_amount": "payout_amount", "receive_currency": "payout_ccy",
        "fee": "partner_fee", "status": "status", "batch": "batch_ref"}),
}


def sniff_layout(text: str) -> str:
    """The layout whose header row matches the file's first line exactly."""
    first = text.split("\n", 1)[0].rstrip("\r")
    for lay_id, spec in PARTNER_LAYOUTS.items():
        if next(csv.reader([first], delimiter=spec["sep"])) == list(spec["cols"]):
            return lay_id
    raise ValueError("header matches no known partner layout")


def _number(s: str, spec: dict) -> float:
    if s == "":
        return float("nan")
    if spec["thousands"]:
        s = s.replace(spec["thousands"], "")
    return float(s.replace(spec["decimal"], "."))


def _date(s: str, fmt: str) -> date:
    if "%b" in fmt:                      # month names are English whatever the computer's locale
        d, mon, y = s.split("-")
        return date(int(y), MONTHS[mon], int(d))
    return datetime.strptime(s, fmt).date()


def _name(s: str, last_first: bool) -> str:
    if last_first and "," in s:
        last, rest = s.split(",", 1)
        return f"{rest.strip()} {last.strip()}"
    return s


def read_partner_report(path: Path, partner_id: str, file_name: str) -> tuple[pd.DataFrame, str]:
    text = path.read_bytes().decode("utf-8-sig")
    lay_id = sniff_layout(text)
    spec = PARTNER_LAYOUTS[lay_id]
    raw = pd.read_csv(io.StringIO(text), sep=spec["sep"], dtype=str, keep_default_na=False)
    raw = raw.rename(columns=spec["cols"])
    n = len(raw)
    cols = {c: raw[c] for c in raw.columns}
    for c in ("aed_amount", "fx_rate", "payout_amount", "partner_fee"):
        if c in cols:
            cols[c] = [_number(x, spec) for x in raw[c]]
    cols["payout_date"] = [_date(x, spec["date"]) for x in raw["payout_date"]]
    cols["beneficiary_name"] = [_name(x, spec["last_first"]) for x in raw["beneficiary_name"]]
    cols.update(record_id=raw["partner_ref"], source=["partner"] * n, kind=["payout"] * n,
                partner_id=[partner_id] * n, file_name=[file_name] * n)
    return _frame(cols, n), lay_id


# ---------------- MT940 bank statements ----------------
RE_61 = re.compile(r"(\d{6})(\d{4})?(C|D|RC|RD)([A-Z])?(\d{1,12},\d{0,2})(N[A-Z0-9]{3})([^/]{1,16})(?://(.{1,16}))?")
RE_BAL = re.compile(r"(C|D)(\d{6})([A-Z]{3})(\d{1,12},\d{0,2})")
STATEMENT_COLS = ["file_name", "statement_ref", "account", "number", "currency", "opening", "opening_date",
                  "closing", "closing_date", "available", "entries"]


def _ymd(s: str) -> date:
    return date(2000 + int(s[:2]), int(s[2:4]), int(s[4:6]))


def _mt_amount(s: str) -> float:
    whole, _, frac = s.partition(",")
    return float(f"{whole}.{frac or '0'}")


def _balance(s: str) -> tuple[float, date, str]:
    m = RE_BAL.fullmatch(s)
    if not m:
        raise ValueError(f"bad balance field {s!r}")
    sign = 1 if m[1] == "C" else -1
    return sign * _mt_amount(m[4]), _ymd(m[2]), m[3]


def _booking(value: date, mmdd: str | None) -> date:
    if not mmdd:
        return value
    month, day = int(mmdd[:2]), int(mmdd[2:])
    year = value.year + (1 if month < value.month - 6 else -1 if month > value.month + 6 else 0)
    return date(year, month, day)


def read_mt940(path: Path, file_name: str) -> tuple[pd.DataFrame, list[dict]]:
    """Every statement and entry in one MT940 file. Refuses a line it does not understand."""
    text = path.read_bytes().decode("ascii")
    entries, statements, st, last = [], [], None, None
    for line in text.replace("\r\n", "\n").split("\n"):
        if not line:
            continue
        if line == "-":
            if st is None or "closing" not in st:
                raise ValueError(f"{file_name}: statement ended before its closing balance")
            statements.append(st)
            st, last = None, None
            continue
        m = re.match(r":(\d{2}[A-Z]?):(.*)", line)
        if not m:
            if last is not None:             # continuation of a :86: narrative
                last["narrative"] += line
                continue
            raise ValueError(f"{file_name}: unexpected line {line!r}")
        tag, val = m[1], m[2]
        if tag == "20":
            st, last = dict(file_name=file_name, statement_ref=val, entries=0), None
        elif st is None:
            raise ValueError(f"{file_name}: field :{tag}: before :20:")
        elif tag == "25":
            st["account"] = val
        elif tag == "28C":
            st["number"] = int(val.split("/")[0])
        elif tag == "60F":
            st["opening"], st["opening_date"], st["currency"] = _balance(val)
        elif tag == "61":
            e = RE_61.fullmatch(val)
            if not e:
                raise ValueError(f"{file_name}: bad :61: {val!r}")
            value = _ymd(e[1])
            sign = 1 if e[3] in ("C", "RD") else -1
            last = dict(record_id=e[7], value_date=value, booking_date=_booking(value, e[2]),
                        amount_signed=sign * _mt_amount(e[5]), account=st["account"],
                        payout_ccy=st.get("currency", ""), narrative="", bank_ref=e[8] or "")
            entries.append(last)
            st["entries"] += 1
        elif tag == "86":
            if last is None:
                raise ValueError(f"{file_name}: :86: without an entry")
            last["narrative"] = val
        elif tag == "62F":
            st["closing"], st["closing_date"], _ = _balance(val)
            last = None
        elif tag == "64":
            st["available"] = _balance(val)[0]
        else:
            raise ValueError(f"{file_name}: unknown field :{tag}:")
    if st is not None:
        raise ValueError(f"{file_name}: last statement has no end marker '-'")
    n = len(entries)
    nar = [e["narrative"] for e in entries]
    kind = ["batch" if x.startswith("/BATCH/") else "funding" if x.startswith("/FUND/") else "" for x in nar]
    if "" in kind:
        raise ValueError(f"{file_name}: an entry is neither a batch nor a funding credit")

    def part(x: str, name: str) -> str:
        bits = x.split("/")
        return bits[bits.index(name) + 1] if name in bits else ""

    df = _frame(dict(
        record_id=[e["record_id"] for e in entries], source=["bank"] * n, kind=kind,
        batch_ref=[part(x, "BATCH") for x in nar], value_date=[e["value_date"] for e in entries],
        booking_date=[e["booking_date"] for e in entries], payout_ccy=[e["payout_ccy"] for e in entries],
        account=[e["account"] for e in entries], amount_signed=[e["amount_signed"] for e in entries],
        lines=[int(part(x, "LINES")) if part(x, "LINES") else pd.NA for x in nar],
        charges=[_mt_amount(part(x, "CHGS")) if part(x, "CHGS") else float("nan") for x in nar],
        narrative=nar, status=[f"bank_ref {e['bank_ref']}" for e in entries], file_name=[file_name] * n), n)
    return df, statements


# ---------------- a whole run ----------------
def read_run(run_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, list[dict]]:
    """(ours, partner payouts, bank entries, statements, report). Never opens key/.

    Partner reports are read from partners/<partner id>/*.csv: the folder says which partner sent them,
    the header row says which layout they use."""
    run_dir = Path(run_dir)
    ours = read_ledger(run_dir / "ours" / "ledger.csv")
    report = [dict(file="ours/ledger.csv", layout="ledger CSV", rows=len(ours), rejected=0)]
    parts = []
    for folder in sorted(p for p in (run_dir / "partners").iterdir() if p.is_dir()):
        for path in sorted(folder.glob("*.csv")):
            rel = f"partners/{folder.name}/{path.name}"
            df, lay = read_partner_report(path, folder.name, rel)
            parts.append(df)
            report.append(dict(file=rel, layout=lay, rows=len(df), rejected=0))
    partners = pd.concat(parts, ignore_index=True) if parts else _frame({}, 0)
    banks, stmts = [], []
    for path in sorted((run_dir / "bank").glob("*.mt940")):
        rel = f"bank/{path.name}"
        df, st = read_mt940(path, rel)
        banks.append(df)
        stmts += st
        report.append(dict(file=rel, layout="MT940", rows=len(df), rejected=0))
    bank = pd.concat(banks, ignore_index=True) if banks else _frame({}, 0)
    for df in (partners, bank):
        for c in DATE_COLS:
            df[c] = df[c].astype(object)
    return ours, partners, bank, pd.DataFrame(stmts, columns=STATEMENT_COLS), report
