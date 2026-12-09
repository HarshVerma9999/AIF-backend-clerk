"""Static world: calendars, instruments, identifiers, accounts. Everything here is invented
except the calendars (GOV.UK file and ECB TARGET days, from config)."""
from __future__ import annotations

import json
from datetime import date, timedelta

import numpy as np
import pandas as pd

from src.simulator.world import isin_check_digit
from .config import REPO, Config


# ---------- calendars ----------
class Calendars:
    def __init__(self, cfg: Config):
        self.hol: dict[str, frozenset[date]] = {}
        for name, c in cfg.calendars.items():
            if c.file:
                data = json.loads((REPO / c.file).read_text(encoding="utf-8"))
                days = [date.fromisoformat(e["date"]) for e in data["england-and-wales"]["events"]]
            else:
                days = list(c.dates)
            self.hol[name] = frozenset(days)
        self.closures = {v: frozenset(c.dates) for v, c in cfg.venue_closures.items() if c.enabled}
        self.venue_cal = {m: v.calendar for m, v in cfg.venues.items()}

    def is_bday(self, d: date, cal: str) -> bool:
        return d.weekday() < 5 and d not in self.hol[cal]

    def is_trading_day(self, d: date, venue: str) -> bool:
        return self.is_bday(d, self.venue_cal[venue]) and d not in self.closures.get(venue, ())

    def add_bdays(self, d: date, n: int, cal: str) -> date:
        while n:
            d += timedelta(days=1)
            if self.is_bday(d, cal):
                n -= 1
        return d

    def last_bdays(self, end: date, n: int, cal: str) -> list[date]:
        out, d = [], end
        while len(out) < n:
            if self.is_bday(d, cal):
                out.append(d)
            d -= timedelta(days=1)
        return out[::-1]

    def bdays_between(self, start: date, end: date, cal: str) -> list[date]:
        out, d = [], start
        while d <= end:
            if self.is_bday(d, cal):
                out.append(d)
            d += timedelta(days=1)
        return out


# ---------- identifiers ----------
def _lei_check(base18: str) -> str:
    """ISO 17442 / ISO 7064 MOD 97-10 check digits."""
    n = int("".join(str(int(ch, 36)) for ch in base18 + "00"))
    return f"{98 - n % 97:02d}"


def make_lei(entity12: str) -> str:
    base = "SIMU00" + entity12.upper()[:12].ljust(12, "0")
    return base + _lei_check(base)


def lei_valid(lei: str) -> bool:
    return len(lei) == 20 and lei.isalnum() and int("".join(str(int(c, 36)) for c in lei)) % 97 == 1


def make_isin(country: str, k: int) -> str:
    body = f"{country}00SM{k:05d}"
    return body + isin_check_digit(body)


_SYL = ["al", "ber", "cor", "dan", "el", "fen", "gar", "hol", "is", "jor", "kel", "lan", "mor",
        "nor", "or", "pen", "quil", "ros", "sel", "tor", "ul", "ver", "wen", "yar", "zel"]
_SUFFIX = {"GB": "plc", "FR": "SA", "DE": "AG"}


def tick_major(price_major: float, ccy: str) -> float:
    """Simplified tick table in major units (real venue tables have more bands)."""
    if ccy == "GBP":
        return 0.005 if price_major >= 1 else 0.001     # 0.5p or 0.1p
    return 0.01 if price_major >= 10 else 0.002


def instruments(cfg: Config) -> pd.DataFrame:
    rng = np.random.default_rng(cfg.seed + 1)
    rows, k = [], 0
    for mic, v in cfg.venues.items():
        lo, hi = cfg.instruments.start_price_major[v.currency]
        for _ in range(cfg.instruments.per_venue):
            k += 1
            name = "".join(rng.choice(_SYL, 3)).capitalize()
            p0 = float(np.exp(rng.uniform(np.log(lo), np.log(hi))))
            rows.append(dict(isin=make_isin(v.country, k), instrument_name=f"{name} {_SUFFIX[v.country]} (SIM)",
                             instrument_type="EQUITY", issuer_country=v.country, venue_mic=mic,
                             currency=v.currency, quote_unit=v.quote_unit, start_price=p0,
                             popularity=float(min(rng.zipf(1.6), 20))))
    return pd.DataFrame(rows)


def price_paths(cfg: Config, inst: pd.DataFrame, days: list[date], rng: np.random.Generator) -> np.ndarray:
    """Mid price per instrument per day (major units): geometric random walk from start_price."""
    steps = rng.normal(0, cfg.instruments.daily_vol, size=(len(inst), len(days)))
    steps[:, 0] = 0
    return inst["start_price"].to_numpy()[:, None] * np.exp(np.cumsum(steps, axis=1))


def account_ref(cfg: Config, cp: str, client_idx: int) -> str:
    """Each client has one sub-account at each counterparty; numbers are scrambled per counterparty."""
    n = (client_idx * 7919 + int(cp[2:]) * 104729) % 99991 + 1
    return cfg.counterparties[cp].account_format.format(n=n)
