"""The truth: one row per customer transfer, as our exchange house booked it, with exact integer money."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np

from .config import Config
from .world import Calendars, beneficiary_pool, convert, customer_rates, draw_amount, fee_minor


@dataclass
class Window:
    days: list[date]
    split_of: dict[date, str]
    after: str            # split for payout days after the window

    def split(self, d: date) -> str:
        return self.split_of.get(d, self.after)


def window(cfg: Config, cal: Calendars, n_days: int) -> Window:
    days = cal.last_bdays(cfg.window.end_date, n_days, cfg.window.calendar)
    split_of, i = {}, 0
    for s in cfg.splits:
        n = round(s.fraction * len(days))
        for d in days[i:i + n]:
            split_of[d] = s.name
        i += n
    for d in days[i:]:
        split_of[d] = cfg.splits[-1].name
    return Window(days, split_of, cfg.splits[-1].name)


def pick(rng: np.random.Generator, weights: dict[str, float]) -> str:
    keys = list(weights)
    p = np.array([weights[k] for k in keys], float)
    return keys[rng.choice(len(keys), p=p / p.sum())]


def generate(cfg: Config, cal: Calendars, win: Window, per_day: int, rng: np.random.Generator) -> list[dict]:
    pool = beneficiary_pool(cfg, np.random.default_rng(cfg.seed + 1))
    rates = customer_rates(cfg, len(win.days), np.random.default_rng(cfg.seed + 2))
    held = cfg.held_out
    w_all = {pid: p.weight for pid, p in cfg.partners.items()}
    w_train = {pid: w for pid, w in w_all.items() if cfg.partners[pid].layout not in held.layouts}
    rows, seq = [], 0
    for di, d in enumerate(win.days):
        split = win.split_of[d]
        weights = w_all if split == held.split else w_train
        for _ in range(per_day):
            seq += 1
            pid = pick(rng, weights)
            p = cfg.partners[pid]
            cor = cfg.corridors[p.corridor]
            people = pool[p.corridor]
            b = people[rng.integers(len(people))]
            aed = draw_amount(cfg, rng)
            rate = rates[p.corridor][di]
            first = cal.same_or_next(d, cor.calendar)
            due = cal.add_bdays(first, p.sla_bdays, cor.calendar)
            paid = cal.add_bdays(first, int(rng.integers(0, p.sla_bdays + 1)), cor.calendar)
            rows.append(dict(
                our_ref=f"{cfg.our_firm.ref_prefix}{d:%y%m%d}{seq:06d}", send_date=d, split=split,
                customer_id=b["customer_id"], corridor=p.corridor, partner_id=pid, aed_minor=aed,
                customer_fee_minor=fee_minor(cfg.our_firm.customer_fee, aed), rate_e6=rate,
                payout_ccy=cor.payout_ccy, payout_minor=convert(aed, rate), partner_fee_minor=fee_minor(p.fee, aed),
                due_date=due, paid_date=paid, name=b["name"], account=b["account"], bank=b["bank"]))
    return rows
