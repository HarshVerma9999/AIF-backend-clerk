"""Turn the truth into our ledger and each partner's view of its payouts, and plant the transfer-level breaks.

Breaks are planted per transfer (BatchTotal is planted per settlement batch, in settle.py):
  Amount       the partner's payout amount or its fee differs
  FxRate       the partner applied a rate outside the agreed spread (its payout follows that rate)
  Missing      the partner never paid
  Duplicate    the partner paid twice
  Late         the partner paid after the due date
  Beneficiary  the partner paid another name or another account
Harmless differences on the partner's lines: the rate printed with fewer decimals (and, for partners
that recompute from it, a payout within that rounding), the fee taken at settlement instead of on the
line, and the beneficiary's name spelt another way.
"""
from __future__ import annotations

import numpy as np

from .config import Config
from .transfers import pick
from .world import (Calendars, convert, different_account, different_name, name_variant, round_rate,
                    rounding_bound)


def plant(cfg: Config, cal: Calendars, truth: list[dict], rng: np.random.Generator):
    held, bw = cfg.held_out, cfg.breaks
    ledger, payouts = [], []
    seq_of = {pid: 0 for pid in cfg.partners}
    for t in truth:
        pid = t["partner_id"]
        p = cfg.partners[pid]
        cor = cfg.corridors[p.corridor]
        bt = bf = ""
        if rng.random() < bw.rate:
            weights = dict(bw.weights)
            if held.break_type in weights and t["split"] != held.split:
                weights.pop(held.break_type)
            bt = pick(rng, weights)

        # the partner's view of this payout
        shown = round_rate(t["rate_e6"], p.rate_dp)
        payout = convert(t["aed_minor"], shown) if p.payout_from_printed_rate else t["payout_minor"]
        fee = None if p.fee_at_settlement else t["partner_fee_minor"]
        name, account, paid, copies = t["name"], t["account"], t["paid_date"], 1

        if bt == "Amount":
            bf = pick(rng, bw.amount_field_weights) if fee is not None else "payout_amount"
            if bf == "payout_amount":
                delta = max(rounding_bound(t["aed_minor"], p.rate_dp) + 100, int(round(payout * rng.uniform(0.005, 0.05))))
                payout = payout - delta if (payout - delta > 0 and rng.random() < 0.5) else payout + delta
            else:
                fee = fee * int(rng.choice([2, 3])) if fee else 500
        elif bt == "FxRate":
            lo, hi = bw.fx_spread_multiple
            sign = 1 if rng.random() < 0.5 else -1
            factor = 1 + sign * p.spread_bps / 10_000 * rng.uniform(lo, hi)
            shown = round_rate(int(round(t["rate_e6"] * factor)), p.rate_dp)
            payout = convert(t["aed_minor"], shown)
            bf = "fx_rate"
        elif bt == "Missing":
            copies, bf = 0, "payout"
        elif bt == "Duplicate":
            copies, bf = 2, "copy"
        elif bt == "Late":
            lo, hi = bw.late_extra_bdays
            paid = cal.add_bdays(t["due_date"], int(rng.integers(lo, hi + 1)), cor.calendar)
            bf = "payout_date"
        elif bt == "Beneficiary":
            bf = pick(rng, bw.beneficiary_field_weights)
            if bf == "beneficiary_name":
                name = different_name(name, cor.country, rng)
            else:
                account = different_account(cor.country, account, t["bank"], rng)

        harmless = []
        if bt != "FxRate" and shown != t["rate_e6"]:
            harmless.append("fx_rounding")
        if fee is None:
            harmless.append("fee_at_settlement")
        if bf != "beneficiary_name" and rng.random() < cfg.lookalikes.name_variant_rate:
            name = name_variant(name, rng)
            harmless.append("name_variant")

        refs = []
        for c in range(1, copies + 1):
            seq_of[pid] += 1
            ref = f"{p.ref_prefix}{seq_of[pid]:09d}"
            day = paid
            if c == 2 and rng.random() < bw.duplicate_next_day_share:
                day = cal.add_bdays(paid, 1, cor.calendar)
            payouts.append(dict(
                partner_ref=ref, our_ref=t["our_ref"], partner_id=pid, payout_date=day, name=name, account=account,
                bank=t["bank"], aed_minor=t["aed_minor"], rate_shown_e6=shown, rate_dp=p.rate_dp,
                payout_minor=payout, fee_minor=fee, payout_ccy=t["payout_ccy"], copy=c, split=t["split"],
                break_type=bt, break_field=bf, harmless=";".join(harmless)))
            refs.append(ref)
        ledger.append(dict(t, break_type=bt, break_field=bf, pair_record_id=refs[0] if refs else ""))
    return ledger, payouts
