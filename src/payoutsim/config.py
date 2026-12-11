"""Load config/payoutsim.yaml into checked models. Fails loudly on anything inconsistent."""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

from .layouts import LAYOUTS

REPO = Path(__file__).resolve().parents[2]
CONFIG = REPO / "config" / "payoutsim.yaml"
LOCAL = REPO / "config" / "payoutsim.local.yaml"
TRANSFER_BREAKS = ("Amount", "FxRate", "Missing", "Duplicate", "Late", "Beneficiary")
BREAK_TYPES = TRANSFER_BREAKS + ("BatchTotal",)
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
# payout country -> (currency, how a beneficiary account is identified)
COUNTRIES = {"IN": ("INR", "ifsc"), "PK": ("PKR", "iban"), "PH": ("PHP", "bank_code"), "EG": ("EGP", "iban")}
AMOUNT_FIELDS = ("payout_amount", "partner_fee")
BENEFICIARY_FIELDS = ("beneficiary_name", "beneficiary_account")
BATCH_MODES = ("line_dropped", "line_doubled", "mis_keyed")


class M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RunSize(M):
    days: int
    transfers_per_day: int


class Window(M):
    end_date: date
    calendar: str


class Split(M):
    name: str
    fraction: float


class HeldOut(M):
    split: str
    break_type: Optional[str] = None
    layouts: list[str] = []

    def is_set(self) -> bool:
        return bool(self.break_type) and bool(self.layouts)


class Calendar(M):
    weekend: list[str]
    closed_saturdays: list[int] = []
    holidays: list[date] = []
    holidays_verified: bool = False
    note: str


class Corridor(M):
    country: str
    payout_ccy: str
    calendar: str
    rate_start: float
    daily_vol: float
    margin_bps: float


class Fee(M):
    flat_minor: int
    high_minor: int
    band_aed_minor: int


class Partner(M):
    name: str
    corridor: str
    layout: str
    weight: float
    ref_prefix: str
    rate_dp: int
    payout_from_printed_rate: bool
    spread_bps: float
    sla_bdays: int
    fee: Fee
    fee_at_settlement: bool
    settlement_account: str


class OurFirm(M):
    name: str
    ref_prefix: str
    customer_fee: Fee


class Amounts(M):
    lognormal_mean: float
    lognormal_sigma: float
    min_minor: int
    max_minor: int
    whole_dirham_share: float


class Breaks(M):
    rate: float
    weights: dict[str, float]
    batch_rate: float
    amount_field_weights: dict[str, float]
    beneficiary_field_weights: dict[str, float]
    fx_spread_multiple: tuple[float, float]
    late_extra_bdays: tuple[int, int]
    duplicate_next_day_share: float
    batch_mode_weights: dict[str, float]


class Lookalikes(M):
    name_variant_rate: float
    value_date_gap_rate: float


class Prefunding(M):
    target_days: float
    floor_days: float


class Config(M):
    seed: int
    runs: dict[str, RunSize]
    window: Window
    splits: list[Split]
    held_out: HeldOut
    calendars: dict[str, Calendar]
    corridors: dict[str, Corridor]
    our_firm: OurFirm
    partners: dict[str, Partner]
    beneficiaries_per_corridor: int
    amounts: Amounts
    breaks: Breaks
    lookalikes: Lookalikes
    prefunding: Prefunding

    def partner_of_layout(self, layout: str) -> str:
        return next(pid for pid, p in self.partners.items() if p.layout == layout)

    @model_validator(mode="after")
    def _consistent(self):
        problems = []
        for name, c in self.calendars.items():
            if c.holidays and not c.holidays_verified:
                problems.append(f"calendar {name} lists holidays but holidays_verified is false")
            problems += [f"calendar {name}: unknown weekday {d}" for d in c.weekend if d not in WEEKDAYS]
            problems += [f"calendar {name}: closed Saturday {n} not in 1-5" for n in c.closed_saturdays if not 1 <= n <= 5]
        if self.window.calendar not in self.calendars:
            problems.append(f"window calendar {self.window.calendar} not defined")
        if abs(sum(s.fraction for s in self.splits) - 1) > 1e-9:
            problems.append("split fractions must sum to 1")
        h = self.held_out
        if h.split not in {s.name for s in self.splits}:
            problems.append(f"held_out.split {h.split} is not a split")
        if h.break_type is not None and h.break_type not in BREAK_TYPES:
            problems.append("held_out.break_type is not a known break type")
        if any(x not in LAYOUTS for x in h.layouts):
            problems.append("a held-out layout is not a known layout")
        used = [p.layout for p in self.partners.values()]
        if len(set(used)) != len(used):
            problems.append("each partner must have its own layout")
        if not [x for x in used if x not in h.layouts]:
            problems.append("at least one partner layout must stay in training")
        for cid, c in self.corridors.items():
            if c.country not in COUNTRIES or COUNTRIES[c.country][0] != c.payout_ccy:
                problems.append(f"corridor {cid}: country/currency not one of {sorted(COUNTRIES)}")
            if c.calendar not in self.calendars:
                problems.append(f"corridor {cid}: calendar {c.calendar} not defined")
        for pid, p in self.partners.items():
            if p.corridor not in self.corridors:
                problems.append(f"{pid}: corridor {p.corridor} not defined")
                continue
            if p.layout not in LAYOUTS:
                problems.append(f"{pid}: layout {p.layout} unknown")
                continue
            lay = LAYOUTS[p.layout]
            if lay.has("partner_fee") == p.fee_at_settlement:
                problems.append(f"{pid}: fee_at_settlement must match whether its layout has a fee column")
            kind = COUNTRIES.get(self.corridors[p.corridor].country, ("", ""))[1]
            if kind in ("ifsc", "bank_code") and not lay.has("beneficiary_bank"):
                problems.append(f"{pid}: its corridor needs a bank-code column in the layout")
            if not 0 <= p.rate_dp <= 6:
                problems.append(f"{pid}: rate_dp must be 0-6")
            if len(p.settlement_account) > 35 or not re.fullmatch(r"[A-Z0-9]{11}/\d{6,24}", p.settlement_account):
                problems.append(f"{pid}: settlement_account must be BIC11/digits and at most 35 characters")
            if not re.fullmatch(r"[A-Z]{2}", p.ref_prefix):
                problems.append(f"{pid}: ref_prefix must be two capital letters")
        if set(self.breaks.weights) != set(TRANSFER_BREAKS):
            problems.append(f"breaks.weights must list exactly {', '.join(TRANSFER_BREAKS)}")
        if set(self.breaks.amount_field_weights) - set(AMOUNT_FIELDS):
            problems.append("unknown Amount break field")
        if set(self.breaks.beneficiary_field_weights) - set(BENEFICIARY_FIELDS):
            problems.append("unknown Beneficiary break field")
        if set(self.breaks.batch_mode_weights) - set(BATCH_MODES):
            problems.append("unknown BatchTotal mode")
        if len(self.our_firm.name) > 40:
            problems.append("our_firm.name must fit an MT940 :86: line (40 characters)")
        if problems:
            raise ValueError("config/payoutsim.yaml: " + "; ".join(problems))
        return self


def load(path: Optional[Path] = None, local: Optional[Path] = None) -> Config:
    """The tracked config, with hold-outs taken only from the git-ignored local file.

    The planter's author keeps the hold-outs in config/payoutsim.local.yaml so they never reach git
    and the matcher's author never sees them (CLAUDE.md rule 8)."""
    path = CONFIG if path is None else path
    local = LOCAL if local is None else local
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    h = data.get("held_out", {})
    if h.get("break_type") or h.get("layouts"):
        raise ValueError(f"{path.name}: leave held_out empty here; put the hold-outs in {local.name} (git-ignored)")
    if local.exists():
        extra = yaml.safe_load(local.read_text(encoding="utf-8")) or {}
        if set(extra) - {"held_out"}:
            raise ValueError(f"{local.name} may only contain held_out")
        data["held_out"] = {**h, **(extra.get("held_out") or {})}
    return Config.model_validate(data)
