"""The truth: parent trades split into fills, with exact money in integer units.

Money is held as integers: prices in 1e-4 major units (price_e4), amounts in minor units (pence or cents).
Rounding is half up, done once, so every total can be recomputed exactly by the checks.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

from .config import Config
from .world import Calendars, instruments, price_paths, tick_major, account_ref


def half_up_div(num: int, den: int) -> int:
    """round(num / den) with halves away from zero, exact for integers."""
    q, r = divmod(abs(num), den)
    q += 2 * r >= den
    return q if num >= 0 else -q


def consideration_minor(qty: int, price_e4: int) -> int:
    return half_up_div(qty * price_e4, 100)


def cycle_days(cfg: Config, trade_date: date) -> int:
    s = cfg.settlement
    return s.cycle_days_from_cutover if trade_date >= s.cutover_trade_date else s.cycle_days_before_cutover


def tax_regime(cfg: Config, country: str, side: str) -> tuple[str, float]:
    for name, t in cfg.taxes.items():
        if t.enabled and t.issuer_country == country and t.side in (side, "BOTH"):
            return (name, t.rate) if t.rate > 0 else ("NONE", 0.0)
    return "NONE", 0.0


def tax_minor(rate: float, base_minor: int) -> int:
    """Tax on a base in minor units, half up to the minor unit. The rate is turned into an exact
    fraction of 1e6 so 0.5% is 5000/1e6 with no float rounding."""
    return half_up_div(round(rate * 1_000_000) * base_minor, 1_000_000)


def ptm_levy(cfg: Config, country: str, trade_abs_minor: int) -> int:
    for lv in cfg.levies.values():
        if lv.enabled and lv.issuer_country == country and trade_abs_minor > lv.threshold_major * 100:
            return lv.amount_minor
    return 0


@dataclass
class Window:
    days: list[date]
    split_of: dict[date, str]


def main_window(cfg: Config, cal: Calendars) -> Window:
    days = cal.last_bdays(cfg.window.end_date, cfg.window.trading_days, cfg.window.calendar)
    split_of, i = {}, 0
    for s in cfg.splits:
        n = round(s.fraction * len(days))
        for d in days[i:i + n]:
            split_of[d] = s.name
        i += n
    for d in days[i:]:
        split_of[d] = cfg.splits[-1].name
    return Window(days, split_of)


def t1_window(cfg: Config, cal: Calendars) -> Window:
    days = cal.bdays_between(cfg.t1_slice.start, cfg.t1_slice.end, cfg.window.calendar)
    return Window(days, {d: "t1_slice" for d in days})


def _pick(rng, weights: dict[str, float]) -> str:
    keys = list(weights)
    p = np.array([weights[k] for k in keys], float)
    return keys[rng.choice(len(keys), p=p / p.sum())]


def generate(cfg: Config, cal: Calendars, win: Window, n_trades: int, rng: np.random.Generator,
             trade_prefix: str = "T", drng: np.random.Generator | None = None) -> pd.DataFrame:
    """One row per fill. Columns are the internal truth plus static fields the planter needs.

    `drng` is a second random stream used only by the difficulty switches, so the main stream `rng`
    draws the same numbers on every profile and the easy profile is unchanged byte for byte.
    Switch (e) turns a multi-fill order into equal pieces at one price; switch (f) makes a trade
    repeat an earlier trade of the same day (same share, side, quantity and account)."""
    diff = cfg.diff
    history, root_of, members = [], {}, {}
    inst = instruments(cfg)
    mids = price_paths(cfg, inst, win.days, rng)
    day_index = {d: i for i, d in enumerate(win.days)}
    venue_share = {m: v.share for m, v in cfg.venues.items()}
    by_venue = {m: inst.index[inst.venue_mic == m].to_numpy() for m in cfg.venues}
    pop = inst["popularity"].to_numpy()
    held = cfg.held_out
    cps_all = {k: c.weight for k, c in cfg.counterparties.items()}
    cps_train = {k: w for k, w in cps_all.items() if k not in held.counterparties}
    pt = cfg.parent_trade
    our_pid = cfg.our_firm["participant_id"]
    n_clients = cfg.clients["count"]

    rows, venue_seq = [], {}
    for t in range(1, n_trades + 1):
        d = win.days[rng.integers(len(win.days))]
        split = win.split_of[d]
        cp = _pick(rng, cps_all if split in (held.split, "t1_slice") else cps_train)
        open_venues = {m: s for m, s in venue_share.items() if cal.is_trading_day(d, m)}
        if not open_venues:
            continue
        mic = _pick(rng, open_venues)
        idx = by_venue[mic]
        k = idx[rng.choice(len(idx), p=pop[idx] / pop[idx].sum())]
        side = "BUY" if rng.random() < pt.buy_share else "SELL"
        qty_parent = max(1, int(round(rng.lognormal(pt.quantity_lognormal["mean"], pt.quantity_lognormal["sigma"]))))
        w = np.array(pt.fill_count_weights)
        n_fills = min(int(rng.choice(np.arange(1, pt.max_fills + 1), p=w / w.sum())), qty_parent)
        cuts = np.sort(rng.choice(np.arange(1, qty_parent), size=n_fills - 1, replace=False)) if n_fills > 1 else np.array([], int)
        qtys = np.diff(np.concatenate([[0], cuts, [qty_parent]])).astype(int)
        client = int(rng.integers(n_clients))
        equal, root = False, t
        if diff.on:
            if history and drng.random() < diff.repeat_trade_rate:
                src = history[int(drng.integers(len(history)))]
                d, split, cp, mic, k, side, qtys, client, equal, root = src
            elif n_fills > 1 and drng.random() < diff.equal_fill_rate:
                qtys, equal = np.full(n_fills, qty_parent // n_fills), True
            history.append((d, split, cp, mic, k, side, qtys, client, equal, root))
            root_of[t] = root
            members[root] = members.get(root, 0) + 1
        ins = inst.loc[k]
        mid = mids[k, day_index[d]]
        tick = tick_major(mid, ins.currency)
        cpc = cfg.counterparties[cp]
        cycle = cycle_days(cfg, d)
        sdate = cal.add_bdays(d, cycle, cfg.venues[mic].calendar)
        tax_type, rate = tax_regime(cfg, ins.issuer_country, side)
        start = datetime(d.year, d.month, d.day, 8, 0) + timedelta(seconds=int(rng.integers(0, 7 * 3600)))
        order_time = start - timedelta(seconds=int(rng.integers(1, 120)))
        order_type = _pick(rng, pt.order_type_weights)
        capacity = _pick(rng, pt.capacity_weights)
        own_group = bool(rng.random() < pt.own_group_rate)
        cpty_ref = f"{cp[2:]}{int(rng.integers(10**8, 10**9))}"
        fills, t_exec = [], start
        for j, q in enumerate(qtys, 1):
            px = max(tick, round(mid * (1 + rng.normal(0, 0.002)) / tick) * tick)
            p_e4 = fills[0]["price_e4"] if equal and fills else int(round(px * 10_000))
            cons = consideration_minor(int(q), p_e4)
            venue_seq[(mic, d)] = venue_seq.get((mic, d), 0) + 1
            t_exec = t_exec + timedelta(seconds=int(rng.integers(0, 90)))
            fills.append(dict(quantity=int(q), price_e4=p_e4, cons=cons, exec=t_exec, fill_seq=j,
                              venue_trade_id=f"{mic[:2]}{d:%y%m%d}{venue_seq[(mic, d)]:07d}"))
        comm = [half_up_div(round(cpc.commission_bps * 100) * f["cons"], 1_000_000) for f in fills]
        if sum(comm) < cpc.min_fee_minor:
            comm[0] += cpc.min_fee_minor - sum(comm)
        total_abs = sum(f["cons"] for f in fills)
        levy = ptm_levy(cfg, ins.issuer_country, total_abs)
        sign = -1 if side == "BUY" else 1
        deliverer, receiver = (cpc.participant_id, our_pid) if side == "BUY" else (our_pid, cpc.participant_id)
        for f, c in zip(fills, comm):
            j = f["fill_seq"]
            rows.append(dict(
                trade_id=f"{trade_prefix}{t:07d}", order_id=f"O{trade_prefix}{t:07d}", fill_seq=j,
                venue_trade_id=f["venue_trade_id"], client_id=f"CL{client + 1:04d}", counterparty_id=cp,
                account_ref=account_ref(cfg, cp, client), isin=ins["isin"], instrument_name=ins["instrument_name"],
                instrument_type="EQUITY", issuer_country=ins.issuer_country, venue_mic=mic, quote_unit=ins.quote_unit,
                trade_date=d, order_time_utc=order_time, execution_time_utc=f["exec"], order_type=order_type,
                side=side, quantity=f["quantity"], price_e4=f["price_e4"], price_currency=ins.currency,
                settlement_currency=ins.currency, cons_signed=sign * f["cons"], commission_minor=c,
                venue_fee_minor=0, transaction_tax_type=tax_type, transaction_tax_rate=rate,
                transaction_tax_minor=tax_minor(rate, f["cons"]), levy_minor=levy if j == 1 else 0,
                trading_capacity=capacity, own_group_counterparty=own_group, fx_rate="",
                intended_settlement_date=sdate, settlement_cycle=f"T+{cycle}",
                settlement_instruction_ref=f"SIR{trade_prefix}{t:07d}{j}",
                place_of_settlement=cfg.venues[mic].place_of_settlement,
                deliverer_participant_id=deliverer, receiver_participant_id=receiver,
                cpty_trade_ref=cpty_ref, split=split, trade_no=t,
                equal_fill_group=f"E{trade_prefix}{t:07d}" if equal else ""))
    out = pd.DataFrame(rows)
    # a repeat group holds the first trade and every later trade that repeats it
    out["repeat_group"] = [f"R{trade_prefix}{root_of[t]:07d}" if members.get(root_of.get(t), 0) > 1 else ""
                           for t in out.pop("trade_no")]
    return out
