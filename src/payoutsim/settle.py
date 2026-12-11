"""Daily settlement: one netted batch per partner per payout day, booked on our prefunded settlement
account at the partner's bank, and the statements that bank sends as MT940.

A batch debit = the day's payouts + fees on the lines + fees taken at settlement. When a statement day
opens below the floor, we top the account up (a credit) before the batch. BatchTotal breaks are planted
here: the bank debit does not equal what the partner's lines add up to. A batch line may be valued one
business day before or after its booking date (harmless).
"""
from __future__ import annotations

import numpy as np

from .config import Config
from .mt940 import amount as _mt
from .transfers import Window, pick
from .world import Calendars, fee_minor


def _ceil_to(x: float, unit: int) -> int:
    return -(-int(np.ceil(x)) // unit) * unit


def settle(cfg: Config, cal: Calendars, win: Window, payouts: list[dict], rng: np.random.Generator):
    """Adds batch_ref to every payout. Returns (bank entries, statements)."""
    held, bw = cfg.held_out, cfg.breaks
    by_batch: dict[tuple, list[dict]] = {}
    for r in payouts:
        r["batch_ref"] = f"B{r['partner_id']}{r['payout_date']:%y%m%d}"
        by_batch.setdefault((r["partner_id"], r["payout_date"]), []).append(r)
    last_day = max([r["payout_date"] for r in payouts] + [win.days[-1]])

    entries, statements, bank_seq = [], [], 0
    for pid, p in cfg.partners.items():
        cor = cfg.corridors[p.corridor]
        days = cal.bdays_between(win.days[0], last_day, cor.calendar)
        if not days:
            continue
        batches = {}
        for d in days:
            rows = by_batch.get((pid, d))
            if not rows:
                continue
            charges = sum(fee_minor(p.fee, r["aed_minor"]) for r in rows) if p.fee_at_settlement else 0
            total = sum(r["payout_minor"] + (r["fee_minor"] or 0) for r in rows) + charges
            split = win.split(d)
            bt = bf = ""
            debit = total
            if rng.random() < bw.batch_rate and (held.break_type != "BatchTotal" or split == held.split):
                mode = pick(rng, bw.batch_mode_weights)
                one = rows[rng.integers(len(rows))]["payout_minor"]
                if mode == "line_dropped" and len(rows) > 1:
                    diff = -one
                elif mode == "line_doubled":
                    diff = one
                else:
                    diff = (1 if rng.random() < 0.5 else -1) * int(rng.integers(100, 100_000))
                debit, bt, bf = total + diff, "BatchTotal", "batch_amount"
            harmless = ["batched"] + (["fee_at_settlement"] if p.fee_at_settlement else [])
            value = d
            if rng.random() < cfg.lookalikes.value_date_gap_rate:
                value = cal.add_bdays(d, -1 if rng.random() < 0.5 else 1, cor.calendar)
                harmless.append("value_date_vs_booking")
            ref = f"B{pid}{d:%y%m%d}"
            batches[d] = dict(record_id=ref, kind="batch", partner_id=pid, batch_ref=ref, amount=-debit,
                              value_date=value, booking_date=d, lines=len(rows), charges=charges,
                              narrative=f"/BATCH/{ref}/LINES/{len(rows)}/CHGS/{_mt(charges)}",
                              break_type=bt, break_field=bf, harmless=";".join(harmless), split=split)

        mean = sum(-b["amount"] for b in batches.values()) / len(days)
        target = _ceil_to(mean * cfg.prefunding.target_days, 100_000)
        floor = mean * cfg.prefunding.floor_days
        balance, prev = target, cal.add_bdays(days[0], -1, cor.calendar)
        for n, d in enumerate(days, 1):
            opening, lines = balance, []
            if opening < floor:
                ref = f"F{pid}{d:%y%m%d}"
                lines.append(dict(record_id=ref, kind="funding", partner_id=pid, batch_ref="",
                                  amount=_ceil_to(target - opening, 100_000), value_date=d, booking_date=d,
                                  lines=0, charges=0, narrative=f"/FUND/{ref}/ORDP/{cfg.our_firm.name}",
                                  break_type="", break_field="", harmless="", split=win.split(d)))
            if d in batches:
                lines.append(batches[d])
            for e in lines:
                bank_seq += 1
                e["bank_ref"] = f"SB{bank_seq:010d}"
                entries.append(e)
            closing = opening + sum(e["amount"] for e in lines)
            statements.append(dict(partner_id=pid, account=p.settlement_account, ccy=cor.payout_ccy, number=n,
                                   date=d, prev_date=prev, opening=opening, closing=closing, lines=lines))
            balance, prev = closing, d
    return entries, statements

