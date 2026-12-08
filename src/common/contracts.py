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
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

import pandas as pd
from pydantic import BaseModel, Field, field_validator

RECORD_COLUMNS = [
    "record_id", "source", "broker_code", "account", "isin", "ticker", "instrument_desc",
    "side", "quantity", "price", "currency", "gross_amount", "commission",
    "trade_date", "settle_date", "exec_time", "client_ref", "file_name",
]


class TradeRecord(BaseModel):
    """Pydantic form of one record. Rows that do not fit are rejected, never guessed."""

    record_id: str = Field(min_length=1)
    source: Literal["ours", "theirs"]
    broker_code: str = Field(pattern=r"^B\d{2}$")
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
