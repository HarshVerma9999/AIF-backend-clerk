"""Business-day calendars. Plain code: deadlines and dates are never left to a model.

Real backbone:
  * UK bank holidays come from the official GOV.UK file (data/reference/uk_bank_holidays.json,
    downloaded from https://www.gov.uk/bank-holidays.json).
  * Euro venues use the TARGET2 closing days (New Year, Good Friday, Easter Monday,
    1 May, 25 and 26 December), as published by the ECB.
Settlement is T+2 today in the EU and UK; both move to T+1 on 11 October 2027.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
UK_FILE = REPO / "data" / "reference" / "uk_bank_holidays.json"

# Used only if the GOV.UK file is missing. Same dates as the official file for 2026-2027.
_UK_FALLBACK = ["2026-01-01", "2026-04-03", "2026-04-06", "2026-05-04", "2026-05-25",
                "2026-08-31", "2026-12-25", "2026-12-28", "2027-01-01", "2027-03-26",
                "2027-03-29", "2027-05-03", "2027-05-31", "2027-08-30", "2027-12-27",
                "2027-12-28"]
_TARGET2 = ["2026-01-01", "2026-04-03", "2026-04-06", "2026-05-01", "2026-12-25",
            "2026-12-26", "2027-01-01", "2027-03-26", "2027-03-29", "2027-05-01",
            "2027-12-25", "2027-12-26"]


@lru_cache(maxsize=None)
def holidays(calendar: str) -> tuple[str, ...]:
    if calendar == "UK":
        if UK_FILE.exists():
            data = json.loads(UK_FILE.read_text(encoding="utf-8"))
            return tuple(e["date"] for e in data["england-and-wales"]["events"])
        return tuple(_UK_FALLBACK)
    if calendar == "TARGET2":
        return tuple(_TARGET2)
    raise ValueError(calendar)


def calendar_for_venue(venue: str) -> str:
    return "UK" if venue == "XLON" else "TARGET2"


def is_business_day(d: date, calendar: str) -> bool:
    return d.weekday() < 5 and d.isoformat() not in holidays(calendar)


def add_business_days(d: date, n: int, calendar: str) -> date:
    step = 1 if n >= 0 else -1
    left = abs(n)
    while left:
        d = d + timedelta(days=step)
        if is_business_day(d, calendar):
            left -= 1
    return d


def business_days_between(start: date, n: int, calendar: str = "UK") -> list[date]:
    """The first n business days on or after start."""
    out, d = [], start
    while len(out) < n:
        if is_business_day(d, calendar):
            out.append(d)
        d += timedelta(days=1)
    return out


def bday_diff(a, b, calendar: str = "UK") -> np.ndarray:
    """Signed business-day gap b - a, vectorised over arrays of dates."""
    hol = np.array(holidays(calendar), dtype="datetime64[D]")
    a = np.asarray(a, dtype="datetime64[D]")
    b = np.asarray(b, dtype="datetime64[D]")
    return np.busday_count(a, b, holidays=hol)
