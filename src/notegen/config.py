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
PROFILES = ("easy", "medium", "hard")
# Standard-time offset from UTC, in hours, by the country in a counterparty's participant id.
ZONE_HOURS = {"GB": 0, "FR": 1, "DE": 1}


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


class Difficulty(M):
    """One difficulty profile. With every value at its default the data is today's easy data.

    Each switch makes a clean pair harder to find without making it a break; the answer key names
    every change on the record it touched (harmless_diff_types and key/difficulty_key.csv)."""
    random_record_ids: bool = False              # (a) ids are shuffled on both sides and never line up
    venue_trade_id_blank_rate: float = 0.0       # (b) per counterparty record
    order_ref_missing_rate: float = 0.0          # (c) per parent trade: the counterparty left our order reference out
    order_ref_typo_rate: float = 0.0             # (c) per parent trade: the reference is mistyped by one edit
    fill_seq_blank_rate: float = 0.0             # per parent trade: the counterparty does not number its fills
    own_settlement_ref_rate: float = 0.0         # per parent trade: the counterparty uses its own settlement reference
    time_shift_rate: float = 0.0                 # (d) per record (execution time) and per parent trade (order time)
    time_shift_max_seconds: int = 0              # (d) largest shift, either way
    time_minute_layouts: list[str] = []          # (d) notes in these layouts give times to the minute
    time_local_counterparties: list[str] = []    # (d) these counterparties give local clock time, not UTC
    equal_fill_rate: float = 0.0                 # (e) share of multi-fill orders filled in equal pieces at one price
    repeat_trade_rate: float = 0.0               # (f) share of parent trades that repeat an earlier one on its day
    price_tick_break_share: float = 0.0          # (g) share of Price breaks that are one or two ticks
    quantity_digit_swap_share: float = 0.0       # (g) share of Quantity breaks that swap two neighbouring digits
    stretch_average_price_line_rate: float = 0.0  # (h) STRETCH, not built: must stay 0

    @property
    def on(self) -> bool:
        return self != Difficulty()

    def problems(self, name: str, counterparties: dict) -> list[str]:
        out = []
        rates = ("venue_trade_id_blank_rate", "order_ref_missing_rate", "order_ref_typo_rate", "fill_seq_blank_rate",
                 "own_settlement_ref_rate", "time_shift_rate", "equal_fill_rate", "repeat_trade_rate",
                 "price_tick_break_share", "quantity_digit_swap_share")
        out += [f"difficulty.{name}.{r} must be between 0 and 1" for r in rates if not 0 <= getattr(self, r) <= 1]
        if self.order_ref_missing_rate + self.order_ref_typo_rate > 1:
            out.append(f"difficulty.{name}: order_ref_missing_rate + order_ref_typo_rate is above 1")
        if (self.time_shift_rate > 0) != (self.time_shift_max_seconds > 0):
            out.append(f"difficulty.{name}: set time_shift_rate and time_shift_max_seconds together")
        if self.time_shift_max_seconds < 0:
            out.append(f"difficulty.{name}.time_shift_max_seconds is negative")
        out += [f"difficulty.{name}: layout {x} unknown" for x in self.time_minute_layouts if x not in LAYOUTS]
        for cp in self.time_local_counterparties:
            if cp not in counterparties:
                out.append(f"difficulty.{name}: counterparty {cp} unknown")
            elif counterparties[cp].participant_id[4:6] not in ZONE_HOURS:
                out.append(f"difficulty.{name}: no time zone known for {cp}")
        if self.stretch_average_price_line_rate != 0:
            out.append(f"difficulty.{name}.stretch_average_price_line_rate: switch (h) is a stretch item and is not built; keep it 0")
        return out


class Config(M):
    profile: str = "easy"
    difficulty: dict[str, Difficulty]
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
        if set(self.difficulty) != set(PROFILES):
            problems.append("difficulty must list exactly the profiles easy, medium and hard")
        else:
            for name, d in self.difficulty.items():
                problems += d.problems(name, self.counterparties)
            if self.difficulty["easy"].on:
                problems.append("difficulty.easy must leave every switch off (it is today's data)")
        if self.profile not in PROFILES:
            problems.append(f"profile {self.profile} unknown; choose one of {', '.join(PROFILES)}")
        if problems:
            raise ValueError("config/notegen.yaml: " + "; ".join(problems))
        return self

    @property
    def diff(self) -> Difficulty:
        """The switches of the profile this run was asked for."""
        return self.difficulty[self.profile]


def run_dir_name(run: str, profile: str, t1: bool = False) -> str:
    """Folder of one run under data/notegen/: `trial` for easy (as before), `trial_hard` for hard,
    and the same with `_t1` for the T+1 slice. The label door finds them by this name."""
    return run + ("" if profile == "easy" else f"_{profile}") + ("_t1" if t1 else "")


def load(path: Path = CONFIG, local: Path = LOCAL, profile: str = "easy") -> Config:
    """The tracked config, with hold-outs taken only from the git-ignored local file.

    The planter's author keeps the hold-outs in config/notegen.local.yaml so they never reach git
    and the matcher's author never sees them (CLAUDE.md rule 8)."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if "profile" in data:
        raise ValueError(f"{path.name}: do not set profile here; pass --profile on the command line")
    data["profile"] = profile
    h = data.get("held_out", {})
    if h.get("break_type") or h.get("layouts") or h.get("counterparties"):
        raise ValueError(f"{path.name}: leave held_out empty here; put the hold-outs in {local.name} (git-ignored)")
    if local.exists():
        extra = yaml.safe_load(local.read_text(encoding="utf-8")) or {}
        if set(extra) - {"held_out"}:
            raise ValueError(f"{local.name} may only contain held_out")
        data["held_out"] = {**h, **extra.get("held_out", {})}
    return Config.model_validate(data)
