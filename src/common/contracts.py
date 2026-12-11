"""The one record format every module speaks.

Owners: shared. The simulator and readers (Yash) write it; the matcher (Atharva) reads it.
Change it only when both owners agree, because it is the seam that lets the two halves
be built apart and merged without conflicts.

A record is one trade as one side sees it:
  source = "ours"   -> our own trade blotter (what we think we did)
  source = "theirs" -> a broker's confirmation (what the broker says we did)

Prices are always in major units (GBP, EUR). Pence (GBX) are converted by the readers.
`exec_time` is the time as the file reports it. FIX times are UTC by the FIX standard;
CSV layouts give local time with no zone, so two files can disagree by whole hours.

Stage 3 data (the confirmation-note generator, read by `src.ingest.readers.read_stage3`):
  - `broker_code` holds the counterparty code, CP01 to CP08 (M1 brokers are B01 to B12).
  - Prices printed in minor units (price_unit MINOR, i.e. GBX) are converted to major units;
    the printed unit is kept in `price_unit`.
  - The files give consideration signed (buys negative). `gross_amount` is its absolute
    value, as in M1; the signed value is kept in `consideration_signed`.
  - The extra Stage 3 fields are in STAGE3_COLUMNS, appended after RECORD_COLUMNS. A field a
    side does not have is an empty string (for example `note_id` on our side).

Payout data (second domain, UAE exchange-house payouts; agreed 11 Dec 2026, moved here in M2):
  PAYOUT_COLUMNS / PayoutRecord is the one format every payout file is read into
  (src.ingest.payouts.read_run). One row is a transfer in our ledger (source "ours"), a payout line
  in a partner's report ("partner"), or a batch debit or funding credit on our settlement account
  at the partner's bank ("bank"). Which fields the matcher compares, and how, is the domain's
  config (config/domains/payouts.yaml), not this file.
"""
from __future__ import annotations

import math
from datetime import date, datetime
from typing import Literal, Optional

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, field_validator

RECORD_COLUMNS = [
    "record_id", "source", "broker_code", "account", "isin", "ticker", "instrument_desc",
    "side", "quantity", "price", "currency", "gross_amount", "commission",
    "trade_date", "settle_date", "exec_time", "client_ref", "file_name",
]

STAGE3_COLUMNS = [
    "trade_id", "fill_seq", "venue_mic", "venue_trade_id", "price_unit", "consideration_signed",
    "settlement_currency", "venue_fee", "transaction_tax_amount", "regulatory_levy_amount",
    "settlement_instruction_ref", "place_of_settlement", "deliverer_participant_id",
    "receiver_participant_id", "note_id", "cpty_trade_ref",
]


class TradeRecord(BaseModel):
    """Pydantic form of one record. Rows that do not fit are rejected, never guessed."""

    record_id: str = Field(min_length=1)
    source: Literal["ours", "theirs"]
    broker_code: str = Field(pattern=r"^(B|CP)\d{2}$")   # M1 brokers B01-B12; Stage 3 CP01-CP08
    account: str = Field(min_length=1)
    isin: str = ""            # empty when a file gives only a security description
    ticker: str = ""
    instrument_desc: str = ""
    side: Literal["B", "S"]
    quantity: float = Field(gt=0)
    price: float = Field(gt=0)
    currency: Literal["GBP", "EUR"]
    gross_amount: float = Field(gt=0)
    commission: float = Field(ge=0)
    trade_date: date
    settle_date: date
    exec_time: datetime
    client_ref: str = ""
    file_name: str

    @field_validator("isin")
    @classmethod
    def isin_format(cls, v: str) -> str:
        if v and not (len(v) == 12 and v[:2].isalpha() and v[-1].isdigit()):
            raise ValueError(f"not an ISIN: {v!r}")
        return v

    @field_validator("settle_date")
    @classmethod
    def settles_after_trade(cls, v: date, info) -> date:
        td = info.data.get("trade_date")
        if td and v < td:
            raise ValueError("settlement date before trade date")
        return v


def validate_records(df: pd.DataFrame, sample: int | None = 3000, seed: int = 0) -> dict:
    """Check every row cheaply, and a random sample of rows fully with Pydantic.

    Returns a small report. Raises if a column is missing or a sampled row is invalid.
    """
    missing = [c for c in RECORD_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"missing columns: {missing}")
    bad = (
        (df["quantity"] <= 0) | (df["price"] <= 0) | (df["commission"] < 0)
        | df["record_id"].isna() | ~df["side"].isin(["B", "S"])
        | ((df["isin"] == "") & (df["instrument_desc"] == ""))
    )
    rows = df if sample is None or len(df) <= sample else df.sample(sample, random_state=seed)
    for row in rows.to_dict("records"):
        row = {k: ("" if (isinstance(v, float) and pd.isna(v)) else v) for k, v in row.items()}
        TradeRecord(**row)
    return {"rows": int(len(df)), "rows_failing_cheap_checks": int(bad.sum()),
            "rows_checked_with_pydantic": int(len(rows))}


# ---------------- payouts (second domain) ----------------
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
