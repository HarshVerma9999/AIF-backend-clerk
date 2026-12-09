"""Load config/notegen.yaml into checked models. Fails loudly on anything inconsistent."""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Literal, Optional

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

REPO = Path(__file__).resolve().parents[2]
CONFIG = REPO / "config" / "notegen.yaml"
LOCAL = REPO / "config" / "notegen.local.yaml"
BREAK_TYPES = ("Price", "Quantity", "Fee", "Date", "Account", "Missing", "Duplicate")
LAYOUTS = ("L1", "L2", "L3", "L4", "L5", "L6")
ACCOUNT_FIELDS = ("account_ref", "place_of_settlement", "deliverer_participant_id", "receiver_participant_id")


class M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RunSize(M):
    parent_trades: int
    pdfs: int


class Window(M):
    end_date: date
    trading_days: int
    calendar: str


class Split(M):
    name: str
    fraction: float


class HeldOut(M):
    split: str
    break_type: Optional[str] = None
    layouts: list[str] = []
    counterparties: list[str] = []

    def is_set(self) -> bool:
        return bool(self.break_type) and bool(self.layouts) and bool(self.counterparties)


class Settlement(M):
    cycle_days_before_cutover: int
    cycle_days_from_cutover: int
    cutover_trade_date: date


class T1Slice(M):
    enabled: bool
    start: date
    end: date
    parent_trades: dict[str, int]
    pdfs: dict[str, int]


class Calendar(M):
    source: str
    verified: bool
    file: Optional[str] = None
    dates: list[date] = []


class Closure(M):
    enabled: bool
    verified: bool
    dates: list[date]


class Venue(M):
    country: str
    currency: Literal["GBP", "EUR"]
    quote_unit: Literal["GBX", "EUR"]
    calendar: str
    share: float
    place_of_settlement: str


class Instruments(M):
    per_venue: int
    daily_vol: float
    start_price_major: dict[str, tuple[float, float]]


class Tax(M):
    enabled: bool
    verified: bool
    issuer_country: str
    side: Literal["BUY", "SELL", "BOTH"]
    rate: float
    note: str


class Levy(M):
    enabled: bool
    verified: bool
    issuer_country: str
    amount_minor: int
    threshold_major: float
    note: str


class ParentTrade(M):
    quantity_lognormal: dict[str, float]
    max_fills: int
    fill_count_weights: list[float]
    order_type_weights: dict[str, float]
    capacity_weights: dict[str, float]
    own_group_rate: float
    buy_share: float


class Counterparty(M):
    name: str
    layouts: list[str]
    account_format: str
    commission_bps: float
    min_fee_minor: int
    price_dp: int
    price_unit: Literal["MAJOR", "MINOR"]
    omit_optional: bool
    participant_id: str
    weight: float


class Breaks(M):
    rate: float
    weights: dict[str, float]
    price_x100_share: float
    date_field_weights: dict[str, float]
    account_field_weights: dict[str, float]
    missing_side_weights: dict[str, float]
    duplicate_side_weights: dict[str, float]


class Config(M):
    seed: int
    runs: dict[str, RunSize]
    window: Window
    splits: list[Split]
    held_out: HeldOut
    settlement: Settlement
    t1_slice: T1Slice
    calendars: dict[str, Calendar]
    venue_closures: dict[str, Closure]
    venues: dict[str, Venue]
    instruments: Instruments
    taxes: dict[str, Tax]
    levies: dict[str, Levy]
    parent_trade: ParentTrade
    clients: dict[str, int]
    our_firm: dict[str, str]
    counterparties: dict[str, Counterparty]
    breaks: Breaks
    lookalikes: dict[str, float]

    @model_validator(mode="after")
    def _consistent(self):
        problems = []
        for name, t in {**self.taxes, **self.levies}.items():
            if t.enabled and not t.verified:
                problems.append(f"{name} is enabled but not verified")
        for name, c in self.venue_closures.items():
            if c.enabled and not c.verified:
                problems.append(f"venue closure {name} is enabled but not verified")
        if abs(sum(s.fraction for s in self.splits) - 1) > 1e-9:
            problems.append("split fractions must sum to 1")
        if self.held_out.split not in {s.name for s in self.splits}:
            problems.append(f"held_out.split {self.held_out.split} is not a split")
        h = self.held_out
        if h.break_type is not None and h.break_type not in BREAK_TYPES:
            problems.append(f"held_out.break_type {h.break_type} unknown")
        problems += [f"held-out layout {x} unknown" for x in h.layouts if x not in LAYOUTS]
        problems += [f"held-out counterparty {x} unknown" for x in h.counterparties if x not in self.counterparties]
        if len(h.counterparties) >= len(self.counterparties):
            problems.append("at least one counterparty must stay in training")
        for cid, cp in self.counterparties.items():
            problems += [f"{cid} layout {x} unknown" for x in cp.layouts if x not in LAYOUTS]
            if not [x for x in cp.layouts if x not in h.layouts]:
                problems.append(f"{cid} has no layout left once hold-outs are removed")
        if set(self.breaks.weights) != set(BREAK_TYPES):
            problems.append("breaks.weights must list exactly the seven break types")
        if set(self.breaks.account_field_weights) - set(ACCOUNT_FIELDS):
            problems.append("unknown account break field")
        for v in self.venues.values():
            if v.calendar not in self.calendars:
                problems.append(f"calendar {v.calendar} not defined")
        if problems:
            raise ValueError("config/notegen.yaml: " + "; ".join(problems))
        return self


def load(path: Path = CONFIG, local: Path = LOCAL) -> Config:
    """The tracked config, with hold-outs taken only from the git-ignored local file.

    The planter's author keeps the hold-outs in config/notegen.local.yaml so they never reach git
    and the matcher's author never sees them (CLAUDE.md rule 8)."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    h = data.get("held_out", {})
    if h.get("break_type") or h.get("layouts") or h.get("counterparties"):
        raise ValueError(f"{path.name}: leave held_out empty here; put the hold-outs in {local.name} (git-ignored)")
    if local.exists():
        extra = yaml.safe_load(local.read_text(encoding="utf-8")) or {}
        if set(extra) - {"held_out"}:
            raise ValueError(f"{local.name} may only contain held_out")
        data["held_out"] = {**h, **extra.get("held_out", {})}
    return Config.model_validate(data)
