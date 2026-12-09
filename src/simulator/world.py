"""The simulated world: instruments, brokers and client accounts.

Owner: Yash Petkar (Data). The matcher must not import this module: it holds the brokers'
hidden habits (which time zone they use, how they write pence) that a real firm would
only learn by watching their files.

Real parts: ISIN format with a valid check digit, venues (XLON, XETR, XPAR), the GBX
(pence) convention on the London Stock Exchange, file layouts (FIX 4.4 and two CSV styles).
Made-up parts: every company and broker name (none is a real firm), quantities, accounts.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

VENUES = {"XLON": ("GB", "GBX", "plc"), "XETR": ("DE", "EUR", "AG"), "XPAR": ("FR", "EUR", "SA")}
_SYL = ["hal", "den", "bri", "mor", "cas", "tel", "ver", "lan", "ox", "ford", "wick", "stan",
        "bel", "ard", "mon", "tor", "quin", "ash", "ley", "dra", "ven", "sol", "kar", "rin",
        "oak", "mere", "thorn", "dal", "ton", "brook", "fen", "gar", "lis", "nor", "pel", "rue"]
_SECTOR = ["Group", "Holdings", "Industries", "Energy", "Pharma", "Logistics", "Retail",
           "Insurance", "Mining", "Foods", "Technologies", "Properties", "Telecom", "Capital",
           "Engineering", "Media", "Chemicals", "Systems", "Resources", "Utilities"]
_ABBREV = {"Group": "GRP", "Holdings": "HLDGS", "Industries": "INDS", "Technologies": "TECH",
           "Properties": "PROPS", "Engineering": "ENG", "Resources": "RES", "Insurance": "INS",
           "Logistics": "LOGS", "Telecom": "TEL", "Chemicals": "CHEM", "Utilities": "UTIL"}


def isin_check_digit(body11: str) -> str:
    """ISIN check digit: letters to numbers (A=10 ... Z=35), then the Luhn rule."""
    digits = "".join(str(int(c, 36)) for c in body11)
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 0:
            n *= 2
            n = n - 9 if n > 9 else n
        total += n
    return str((10 - total % 10) % 10)


def tick_size(price: float, quote_ccy: str) -> float:
    """A simplified tick table (real tables have more bands)."""
    if quote_ccy == "GBX":
        return 0.02 if price < 100 else (0.05 if price < 1000 else 0.5)
    return 0.001 if price < 10 else (0.01 if price < 100 else 0.05)


def make_instruments(n: int = 250, seed: int = 2026) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows, seen_names, seen_tickers = [], set(), set()
    venue_list = rng.choice(list(VENUES), size=n, p=[0.70, 0.15, 0.15])
    for i, venue in enumerate(venue_list):
        cc, ccy, suffix = VENUES[venue]
        while True:
            base = (rng.choice(_SYL) + rng.choice(_SYL)).capitalize()
            sector = rng.choice(_SECTOR)
            name = f"{base} {sector} {suffix}"
            if name not in seen_names:
                seen_names.add(name)
                break
        tick = base[:3].upper()
        k = 0
        while tick in seen_tickers:
            k += 1
            tick = base[:2].upper() + str(k)
        seen_tickers.add(tick)
        body = f"{cc}00SIM{i:04d}"
        isin = body + isin_check_digit(body)
        if ccy == "GBX":
            px = float(np.clip(rng.lognormal(np.log(400), 0.9), 20, 9000))
        else:
            px = float(np.clip(rng.lognormal(np.log(40), 0.8), 2, 900))
        rows.append({"isin": isin, "ticker": tick, "name": name, "base": base, "sector": sector,
                     "venue": venue, "quote_ccy": ccy, "start_price": round(px, 4),
                     "daily_vol": float(rng.uniform(0.01, 0.03))})
    df = pd.DataFrame(rows)
    pop = 1.0 / np.arange(1, n + 1) ** 1.05          # a few names trade far more than the rest
    df["popularity"] = rng.permutation(pop / pop.sum())
    return df


def describe(inst: pd.Series, rng: np.random.Generator) -> str:
    """A broker's own way of writing a security name, as on a real contract note."""
    style = rng.integers(0, 4)
    base, sector, suffix = inst["base"], inst["sector"], inst["name"].split()[-1]
    if style == 0:
        return f"{base.upper()} {_ABBREV.get(sector, sector.upper())} {suffix.upper()} ORD"
    if style == 1:
        return f"{base} {sector}"
    if style == 2:
        return f"{base.upper()} {sector.upper()} ORD SHS"
    return f"{base} {_ABBREV.get(sector, sector)} {suffix}"


@dataclass(frozen=True)
class Broker:
    code: str
    legal_name: str      # how the broker names itself
    our_name: str        # how our blotter names it
    layout: str          # FIX, CSV_A or CSV_B
    time_conv: str       # UTC, LONDON or CET (local time with no zone written)
    gbx_mode: str        # "pence": GBX prices in pence; "pounds": converted to GBP
    price_dp: int        # decimals the broker prints
    echo_ref: float      # share of confirmations that repeat our order reference
    latency_s: int       # how late its time stamps can run
    comm_bps: float      # agreed commission, basis points of gross
    min_fee: float       # agreed minimum commission
    acct_fmt: str        # how it writes our account number
    mislabel: float      # share of pence prices it wrongly labels as GBP
    held_out: bool       # never seen in training or calibration


BROKERS = [
    Broker("B01", "Halbury Securities Ltd", "Halbury Sec", "FIX", "UTC", "pence", 2, .95, 2, 5, 8, "ACC{n:04d}", 0, False),
    Broker("B02", "Norcastle Capital Markets LLP", "Norcastle CM", "FIX", "UTC", "pence", 2, .90, 3, 6, 10, "ACC{n:04d}", 0, False),
    Broker("B03", "Brevik Execution Services Ltd", "Brevik Exec", "CSV_A", "LONDON", "pounds", 2, .60, 30, 8, 12, "{n:04d}", 0, False),
    Broker("B04", "Aldmoor Trading Europe SA", "Aldmoor TE", "CSV_B", "CET", "pounds", 4, .50, 45, 7, 10, "ACC-{n:04d}", 0, False),
    Broker("B05", "Pellworth and Co Brokerage", "Pellworth", "CSV_A", "LONDON", "pence", 2, .70, 20, 9, 15, "ACC{n:04d}", .04, False),
    Broker("B06", "Quillan Markets Ltd", "Quillan Mkts", "FIX", "UTC", "pence", 2, .85, 2, 4, 6, "ACC{n:04d}", 0, False),
    Broker("B07", "Tamsworth Partners LLP", "Tamsworth", "CSV_A", "LONDON", "pounds", 4, .40, 60, 10, 15, "A{n}", 0, False),
    Broker("B08", "Oberlin Handelshaus GmbH", "Oberlin", "CSV_B", "CET", "pounds", 4, .55, 50, 6, 9, "ACC-{n:04d}", 0, False),
    Broker("B09", "Vauclair Bourse SA", "Vauclair", "CSV_B", "CET", "pounds", 2, .50, 40, 7, 9, "{n:04d}", 0, False),
    # Held out: they appear only in the validation and locked test splits.
    Broker("B10", "Rydal Street Capital Ltd", "Rydal St", "CSV_A", "LONDON", "pounds", 2, .30, 90, 9, 12, "{n:04d}", 0, True),
    Broker("B11", "Marlowe Grant Securities LLP", "Marlowe G", "FIX", "UTC", "pence", 2, .80, 5, 5, 8, "ACC{n:04d}", 0, True),
    Broker("B12", "Ostrava Fintrade AS", "Ostrava FT", "CSV_B", "CET", "pounds", 2, .20, 75, 8, 10, "A{n}", 0, True),
]
BROKER_WEIGHTS = {"B01": .16, "B02": .13, "B03": .11, "B04": .09, "B05": .10, "B06": .12,
                  "B07": .08, "B08": .07, "B09": .06, "B10": .07, "B11": .06, "B12": .05}


def broker_table() -> pd.DataFrame:
    """The public part of the broker list: code and names only (no habits)."""
    return pd.DataFrame([{"broker_code": b.code, "legal_name": b.legal_name,
                          "our_name": b.our_name, "layout": b.layout} for b in BROKERS])
