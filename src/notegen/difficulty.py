"""Small, pure helpers for the difficulty switches (config: `difficulty`). No file access here.

The planter (breaks.py) uses them to change what the counterparty sends, and the checks (checks.py)
use them to prove each clean pair differs only by the harmless differences the key lists. Because
both sides share these functions, tests/test_notegen.py checks each one against worked examples.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from .config import ZONE_HOURS
from .world import tick_major

# Names written to the key's harmless_diff_types by the difficulty switches.
VENUE_ID_BLANK = "venue_id_blank"
ORDER_REF_MISSING = "order_ref_missing"
ORDER_REF_TYPO = "order_ref_typo"
FILL_SEQ_BLANK = "fill_seq_blank"
OWN_SETTLEMENT_REF = "own_settlement_ref"
TIME_SHIFT = "time_shift"            # execution time moved by time_shift_seconds
ORDER_TIME_SHIFT = "order_time_shift"  # order time moved by order_time_shift_seconds
TIME_LOCAL = "time_local"            # times are the counterparty's local clock time
TIME_MINUTE = "time_minute"          # times are cut to the minute
SWITCH_TOKENS = (VENUE_ID_BLANK, ORDER_REF_MISSING, ORDER_REF_TYPO, FILL_SEQ_BLANK, OWN_SETTLEMENT_REF,
                 TIME_SHIFT, ORDER_TIME_SHIFT, TIME_LOCAL, TIME_MINUTE)


def _last_sunday(year: int, month: int) -> datetime:
    d = datetime(year, month, 31)
    return d - timedelta(days=(d.weekday() + 1) % 7)


def eu_summer_time(t_utc: datetime) -> bool:
    """True while UK and EU clocks are one hour ahead: from 01:00 UTC on the last Sunday of March
    to 01:00 UTC on the last Sunday of October. Written out here so no time-zone database is needed
    and every machine builds the same bytes."""
    start = _last_sunday(t_utc.year, 3) + timedelta(hours=1)
    end = _last_sunday(t_utc.year, 10) + timedelta(hours=1)
    return start <= t_utc < end


def local_offset_hours(country: str, t_utc: datetime) -> int:
    """Hours to add to UTC for the local clock time in GB, FR or DE."""
    return ZONE_HOURS[country] + (1 if eu_summer_time(t_utc) else 0)


def sent_time(t_utc: datetime, shift_seconds: int, local_country: str | None, to_minute: bool) -> datetime:
    """The time as the counterparty sends it: moved, then turned into local time, then cut to the minute."""
    t = t_utc + timedelta(seconds=int(shift_seconds))
    if local_country:
        t = t + timedelta(hours=local_offset_hours(local_country, t))
    if to_minute:
        t = t.replace(second=0, microsecond=0)
    return t


def time_tokens(t_utc: datetime, shift_seconds: int, local_country: str | None, to_minute: bool,
                shift_token: str) -> list[str]:
    """The harmless-difference names for one sent time. A name is listed only if that step changed the value."""
    out = []
    t = t_utc + timedelta(seconds=int(shift_seconds))
    if shift_seconds:
        out.append(shift_token)
    if local_country and local_offset_hours(local_country, t):
        out.append(TIME_LOCAL)
    if to_minute and t.second:
        out.append(TIME_MINUTE)
    return out


def typo(ref: str, rng) -> str:
    """One keying mistake in a reference: two neighbouring characters swapped, one digit replaced,
    or one character dropped. Always differs from the original by exactly one edit."""
    kind = int(rng.integers(3))
    digits = [i for i, ch in enumerate(ref) if ch.isdigit()]
    swaps = [i for i in range(len(ref) - 1) if ref[i] != ref[i + 1]]
    if kind == 0 and swaps:
        i = swaps[int(rng.integers(len(swaps)))]
        return ref[:i] + ref[i + 1] + ref[i] + ref[i + 2:]
    if kind == 1 and len(ref) > 1:
        i = int(rng.integers(len(ref)))
        return ref[:i] + ref[i + 1:]
    if digits:
        i = digits[int(rng.integers(len(digits)))]
        new = (int(ref[i]) + int(rng.integers(1, 10))) % 10
        return ref[:i] + str(new) + ref[i + 1:]
    return ref + "0"


def one_edit_apart(a: str, b: str) -> bool:
    """True if b is a with one character replaced, dropped or added, or two neighbours swapped."""
    if a == b:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        if len(diff) == 1:
            return True
        return len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]]
    if abs(len(a) - len(b)) != 1:
        return False
    long_, short = (a, b) if len(a) > len(b) else (b, a)
    return any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


def swap_digits(q: int, rng) -> int | None:
    """A quantity with two neighbouring digits swapped (1,250 becomes 1,520). None if no swap changes
    the number without making a leading zero."""
    s = str(q)
    spots = [i for i in range(len(s) - 1) if s[i] != s[i + 1] and not (i == 0 and s[1] == "0")]
    if not spots:
        return None
    i = spots[int(rng.integers(len(spots)))]
    return int(s[:i] + s[i + 1] + s[i] + s[i + 2:])


def tick_e4(price_e4: int, ccy: str) -> int:
    """One tick of the simplified tick table, in 1e-4 major units."""
    return int(round(tick_major(price_e4 / 10_000, ccy) * 10_000))
