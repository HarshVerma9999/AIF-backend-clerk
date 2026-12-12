"""Static world: calendars, money rules, invented people and accounts, synthetic FX rates.

Everything here is invented except the weekend rules, which come from config (and are NOT VERIFIED).
Money is held as integers: amounts in minor units (fils, paise, ...), rates in 1e-6 units (rate_e6).
"""
from __future__ import annotations

import re
from datetime import date, timedelta

import numpy as np

from .config import COUNTRIES, WEEKDAYS, Config, Fee


# ---------- money ----------
def half_up_div(num: int, den: int) -> int:
    """round(num / den) with halves away from zero, exact for integers."""
    q, r = divmod(abs(num), den)
    q += 2 * r >= den
    return q if num >= 0 else -q


def convert(aed_minor: int, rate_e6: int) -> int:
    """Payout in minor units = AED minor units x rate, rounded half up once."""
    return half_up_div(aed_minor * rate_e6, 1_000_000)


def fee_minor(fee: Fee, aed_minor: int) -> int:
    return fee.high_minor if aed_minor > fee.band_aed_minor else fee.flat_minor


def round_rate(rate_e6: int, dp: int) -> int:
    """A rate rounded half up to dp decimals, still in 1e-6 units."""
    step = 10 ** (6 - dp)
    return half_up_div(rate_e6, step) * step


def rounding_bound(aed_minor: int, dp: int) -> int:
    """Largest payout gap (minor units) that printing the rate with dp decimals can cause."""
    step = 10 ** (6 - dp)
    return -(-aed_minor * step // 2_000_000) + 1


# ---------- calendars ----------
class Calendars:
    def __init__(self, cfg: Config):
        self.weekend = {n: frozenset(WEEKDAYS.index(d) for d in c.weekend) for n, c in cfg.calendars.items()}
        self.closed_sat = {n: frozenset(c.closed_saturdays) for n, c in cfg.calendars.items()}
        self.hol = {n: frozenset(c.holidays) for n, c in cfg.calendars.items()}

    def is_bday(self, d: date, cal: str) -> bool:
        if d.weekday() in self.weekend[cal] or d in self.hol[cal]:
            return False
        return not (d.weekday() == 5 and (d.day - 1) // 7 + 1 in self.closed_sat[cal])

    def add_bdays(self, d: date, n: int, cal: str) -> date:
        step = 1 if n >= 0 else -1
        n = abs(n)
        while n:
            d += timedelta(days=step)
            if self.is_bday(d, cal):
                n -= 1
        return d

    def same_or_next(self, d: date, cal: str) -> date:
        while not self.is_bday(d, cal):
            d += timedelta(days=1)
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
IBAN_LENGTH = {"PK": 24, "EG": 29}
IFSC_RE = re.compile(r"[A-Z]{4}0[A-Z0-9]{6}")
IN_BANKS = ("SIMA", "SIMB", "SIMC", "SIMD")          # invented IFSC bank codes
PK_BANKS = ("SIMA", "SIMB", "SIMC", "SIMD")          # invented IBAN bank codes
PH_BANKS = ("SIMAPHM1", "SIMBPHM1", "SIMCPHM1")      # invented bank codes
EG_BANKS = ("0901", "0902", "0903")                  # invented IBAN bank codes


def _iban_number(text: str) -> int:
    return int("".join(str(int(ch, 36)) for ch in text))


def make_iban(country: str, bban: str) -> str:
    check = 98 - _iban_number(bban + country + "00") % 97
    return f"{country}{check:02d}{bban}"


def iban_valid(iban: str) -> bool:
    """ISO 13616 MOD 97-10, plus the length for the countries we know."""
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{8,30}", iban):
        return False
    if iban[:2] in IBAN_LENGTH and len(iban) != IBAN_LENGTH[iban[:2]]:
        return False
    return _iban_number(iban[4:] + iban[:4]) % 97 == 1


def make_account(country: str, rng: np.random.Generator, bank: str | None = None) -> tuple[str, str]:
    """(account, bank code). IBAN countries carry the bank inside the IBAN and leave the bank code empty."""
    kind = COUNTRIES[country][1]
    if kind == "ifsc":
        bank = bank or f"{IN_BANKS[rng.integers(len(IN_BANKS))]}0{int(rng.integers(0, 10**6)):06d}"
        return f"{int(rng.integers(10**11, 10**12))}", bank
    if kind == "bank_code":
        bank = bank or PH_BANKS[rng.integers(len(PH_BANKS))]
        return f"{int(rng.integers(10**11, 10**12))}", bank
    if country == "PK":
        code = PK_BANKS[rng.integers(len(PK_BANKS))]
        return make_iban("PK", f"{code}{int(rng.integers(0, 10**16)):016d}"), ""
    code = EG_BANKS[rng.integers(len(EG_BANKS))]
    return make_iban("EG", f"{code}{int(rng.integers(0, 10**4)):04d}{int(rng.integers(0, 10**17)):017d}"), ""


def different_account(country: str, account: str, bank: str, rng: np.random.Generator) -> str:
    """Another valid account at the same bank (the partner holds the wrong account)."""
    while True:
        if COUNTRIES[country][1] == "iban":
            new, _ = make_account(country, rng)
            new = make_iban(country, account[4:8] + new[8:])     # same bank code, other number
        else:
            new, _ = make_account(country, rng, bank)
        if new != account:
            return new


# ---------- names ----------
FIRST = {
    "IN": ["Rajesh", "Anil", "Suresh", "Sunil", "Priya", "Lakshmi", "Deepa", "Arun", "Vinod", "Joseph", "Thomas",
           "Mohammed", "Abdul Rahman", "Fatima", "Shabeer", "Ramesh", "Anitha", "Sreeja", "Biju", "Shaji"],
    "PK": ["Muhammad", "Ahmed", "Ali", "Imran", "Bilal", "Usman", "Ayesha", "Sana", "Abdul Rahman", "Abdullah",
           "Hamza", "Zainab", "Tariq", "Naveed", "Fatima"],
    "PH": ["Maria", "Jose", "Juan", "Mark", "Rosalie", "Jennifer", "Michael", "Christine", "Ramon", "Liza", "Joel",
           "Marites", "Ronaldo", "Grace"],
    "EG": ["Mohamed", "Ahmed", "Mahmoud", "Mostafa", "Fatma", "Abdel Rahman", "Youssef", "Ibrahim", "Omar", "Nour",
           "Hany", "Karim", "Mona", "Tarek"],
}
LAST = {
    "IN": ["Kumar", "Nair", "Pillai", "Menon", "Reddy", "Sharma", "Varghese", "Shaikh", "Khan", "Joseph", "Thomas",
           "Kurian", "Rao", "Das", "Hussain"],
    "PK": ["Khan", "Hussain", "Iqbal", "Malik", "Butt", "Qureshi", "Raza", "Shah", "Chaudhry", "Akhtar", "Sheikh",
           "Javed"],
    "PH": ["Santos", "Reyes", "Cruz", "Bautista", "Garcia", "Dela Cruz", "Mendoza", "Villanueva", "De Leon", "Ramos",
           "Aquino", "Castillo", "Flores", "Del Rosario"],
    "EG": ["Hassan", "Ibrahim", "El Sayed", "Mahmoud", "Abdel Aziz", "Fathy", "Mansour", "Saleh", "Ali", "Hussein",
           "El Masry", "Farouk"],
}
# The same name in other common romanisations. The first spelling is the canonical one.
SPELLINGS = [
    ["Muhammad", "Mohammed", "Mohamed", "Mohammad", "Mohamad"], ["Ahmed", "Ahmad"], ["Mostafa", "Mustafa"],
    ["Hussain", "Hussein", "Husain"], ["Shaikh", "Sheikh", "Shaik"], ["Varghese", "Verghese"],
    ["Fatima", "Fatma", "Fathima"], ["Mahmoud", "Mahmood", "Mehmood"], ["Youssef", "Yousef", "Yusuf"],
    ["Ibrahim", "Ebrahim"], ["Chaudhry", "Chaudhary", "Choudhry"], ["Qureshi", "Kureshi"], ["Usman", "Osman"],
]
_CANON = {s.lower(): g[0].lower() for g in SPELLINGS for s in g}
_GROUP = {s.lower(): g for g in SPELLINGS for s in g}
PARTICLES = {"abdul", "abdel", "el", "al", "de", "del", "dela", "la"}


def display_name(name: tuple) -> str:
    return " ".join(x for x in name if x)


def name_tokens(text: str) -> list[str]:
    return re.sub(r"[-,.']", " ", text.lower()).split()


def canonical_name(text: str) -> str:
    """One form for every spelling of the same name: lower case, particles joined to the next word
    (Abdul Rahman = Abdulrahman = Abdul-Rahman), known romanisations mapped to one spelling, word order ignored."""
    toks, out, i = name_tokens(text), [], 0
    while i < len(toks):
        t = toks[i]
        while t in PARTICLES and i + 1 < len(toks):
            i += 1
            t += toks[i]
        if t.startswith("abdel"):
            t = "abdul" + t[5:]
        out.append(_CANON.get(t, t))
        i += 1
    return " ".join(sorted(out))


def name_variant(name: tuple, rng: np.random.Generator) -> tuple:
    """The same person's name spelt another way: a romanisation, a joined or hyphenated particle, or word order."""
    options = []
    for idx, part in enumerate(name):
        for tok in part.split():
            if tok.lower() in _GROUP:
                options.append(("spell", idx, tok))
        words = part.split()
        if len(words) == 2 and words[0].lower() in PARTICLES:
            options.append(("join", idx, part))
    if name[0] and name[2] and name[0] != name[2]:
        options.append(("order", 0, ""))
    if not options:
        raise ValueError("this name has no other spelling (first and last name are the same)")
    kind, idx, tok = options[rng.integers(len(options))]
    parts = list(name)
    if kind == "spell":
        others = [s for s in _GROUP[tok.lower()] if s.lower() != tok.lower()]
        new = others[rng.integers(len(others))]
        parts[idx] = " ".join(new if w == tok else w for w in parts[idx].split())
    elif kind == "join":
        a, b = tok.split()
        parts[idx] = f"{a}{b.lower()}" if rng.random() < 0.5 else f"{a}-{b}"
    else:
        parts[0], parts[2] = parts[2], parts[0]
    return tuple(parts)


def different_name(name: tuple, country: str, rng: np.random.Generator) -> tuple:
    """A different person: the surname (or, half the time, the first name) replaced by another one."""
    first, middle, last = name
    old = canonical_name(display_name(name))
    while True:
        if rng.random() < 0.5:
            new = (first, middle, LAST[country][rng.integers(len(LAST[country]))])
        else:
            new = (FIRST[country][rng.integers(len(FIRST[country]))], middle, last)
        if canonical_name(display_name(new)) != old and new[0] != new[2]:
            return new


def beneficiary_pool(cfg: Config, rng: np.random.Generator) -> dict[str, list[dict]]:
    """Per corridor, the beneficiaries our customers send to. Each has one sender (customer)."""
    pool, n = {}, 0
    for cid, cor in cfg.corridors.items():
        c = cor.country
        people = []
        for _ in range(cfg.beneficiaries_per_corridor):
            n += 1
            first = FIRST[c][rng.integers(len(FIRST[c]))]
            last = first
            while last == first:                 # "Joseph Joseph" would have no other spelling
                last = LAST[c][rng.integers(len(LAST[c]))]
            middle = ""
            if rng.random() < 0.25:
                src = LAST[c] if c == "PH" else FIRST[c]
                middle = src[rng.integers(len(src))]
                if middle in (first, last):
                    middle = ""
            account, bank = make_account(c, rng)
            people.append(dict(name=(first, middle, last), account=account, bank=bank, customer_id=f"CUS{n:06d}"))
        pool[cid] = people
    return pool


# ---------- FX ----------
def customer_rates(cfg: Config, n_days: int, rng: np.random.Generator) -> dict[str, list[int]]:
    """Our customer rate per corridor per window day (rate_e6): a random walk around a plausible level,
    less our margin. Synthetic: no market data."""
    out = {}
    for cid, cor in cfg.corridors.items():
        steps = rng.normal(0, cor.daily_vol, size=n_days)
        steps[0] = 0
        ref = cor.rate_start * np.exp(np.cumsum(steps))
        out[cid] = [int(round(x * (1 - cor.margin_bps / 10_000) * 1_000_000)) for x in ref]
    return out


def draw_amount(cfg: Config, rng: np.random.Generator) -> int:
    a = cfg.amounts
    x = float(np.exp(rng.normal(a.lognormal_mean, a.lognormal_sigma)))
    minor = int(round(x)) * 100 if rng.random() < a.whole_dirham_share else int(round(x * 100))
    return min(max(minor, a.min_minor), a.max_minor)
