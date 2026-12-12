"""Turn the truth into our internal records, the counterparty's records and notes, and the answer key.

Breaks are planted per parent trade. Price, Quantity and Fee change one fill; Date and Account change
every fill of the trade; Missing drops one side; Duplicate adds a second copy of one side.
Harmless differences: pence rendering, price rounding to the counterparty's decimals, omitted optional
Art 59 items, and a 1-minor-unit gap on the note total.

The difficulty switches (config: `difficulty`, chosen with --profile) add more harmless differences to
what the counterparty sends: blank venue trade ids, missing or mistyped order references, blank fill
numbers, the counterparty's own settlement reference, and times that are moved, local or cut to the
minute. They also shuffle the record ids and make some Price and Quantity breaks very small. Each
change is named in the key. On the easy profile none of this runs and no extra random number is drawn.
"""
from __future__ import annotations

from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import pandas as pd

from . import difficulty as dz
from .config import BREAK_TYPES, Config
from .trades import _pick, consideration_minor
from .world import Calendars, account_ref

CCY_CAL = {"GBP": "UK", "EUR": "TARGET"}


def display_price(price_e4: int, quote_unit: str, price_unit: str, dp: int) -> tuple[str, str, bool]:
    """Price as the counterparty prints it: (text, unit, rounded?). MINOR means pence for GBX instruments."""
    minor = quote_unit == "GBX" and price_unit == "MINOR"
    exact = Decimal(price_e4) / (Decimal(100) if minor else Decimal(10_000))
    shown = exact.quantize(Decimal(1).scaleb(-dp), rounding=ROUND_HALF_UP)
    return str(shown), ("MINOR" if minor else "MAJOR"), shown != exact


def _prev_or_next_bday(cal: Calendars, d, cal_name: str, rng) -> object:
    step = 1 if rng.random() < 0.5 else -1
    d = d + timedelta(days=step)
    while not cal.is_bday(d, cal_name):
        d += timedelta(days=step)
    return d


def _visible(q: int, p: int, newp: int, shown=str) -> int:
    """Widen a price break, by whole steps, until it can be seen: the price as the counterparty prints
    it differs from the unbroken price printed the same way, and the gross consideration changes by at
    least one minor unit. `shown` gives the printed price. Without this, a counterparty that prints two
    decimals can swallow a small break (docs/stage3-data-report, section 4.2)."""
    step = newp - p
    while newp <= 0 or shown(newp) == shown(p) or consideration_minor(q, newp) == consideration_minor(q, p):
        step = abs(step) if newp <= 0 else step
        newp += step
    return newp


def _draw_noise(cfg: Config, truth: pd.DataFrame, cpty: pd.DataFrame, drng: np.random.Generator) -> None:
    """Decide, per record or per parent trade, which harmless changes the counterparty's copy gets.
    Drawn before duplicates are made, so a duplicate is an exact second copy of what was sent."""
    d, n = cfg.diff, len(truth)
    cpty["_vt_blank"] = drng.random(n) < d.venue_trade_id_blank_rate
    mx = d.time_shift_max_seconds

    def shifts(size):
        s = drng.integers(1, mx + 1, size) * drng.choice([-1, 1], size) if mx else np.zeros(size, int)
        return np.where(drng.random(size) < d.time_shift_rate, s, 0)

    cpty["_shift"] = shifts(n)
    cpty["_own_ref"] = drng.integers(10**9, 10**10, n)
    trades = truth.drop_duplicates("trade_id")[["trade_id", "order_id"]]
    m = len(trades)
    u = drng.random(m)
    per = pd.DataFrame(dict(
        _ref_missing=u < d.order_ref_missing_rate,
        _ref_typo=[dz.typo(o, drng) if d.order_ref_missing_rate <= x < d.order_ref_missing_rate + d.order_ref_typo_rate
                   else "" for o, x in zip(trades.order_id, u)],
        _seq_blank=drng.random(m) < d.fill_seq_blank_rate,
        _own_sir=drng.random(m) < d.own_settlement_ref_rate,
        _order_shift=shifts(m)), index=trades.trade_id.to_numpy())
    for col in per.columns:
        cpty[col] = per[col].reindex(truth.trade_id).to_numpy()


def _as_sent(cfg: Config, cpty: pd.DataFrame, notes: pd.DataFrame, harmless: list[list[str]]) -> dict:
    """What the counterparty sends once the switches are applied, and the names of the harmless
    differences for the key. Returns the new column values; the caller writes them after the key
    is built, because the key needs the true trade and fill numbers."""
    d = cfg.diff
    layout_of = dict(zip(notes.note_id, notes.layout_id))
    country = {cp: c.participant_id[4:6] for cp, c in cfg.counterparties.items()}
    order_id, fill_seq, vtid, sir, t_exec, t_order = [], [], [], [], [], []
    rows = zip(cpty.order_id, cpty.fill_seq, cpty.venue_trade_id, cpty.settlement_instruction_ref,
               cpty.execution_time_utc, cpty.order_time_utc, cpty.counterparty_id, cpty.note_id, cpty._vt_blank,
               cpty._ref_missing, cpty._ref_typo, cpty._seq_blank, cpty._own_sir, cpty._own_ref, cpty._shift,
               cpty._order_shift)
    for i, (oid, seq, vt, ref, te, to, cp, note, vt_blank, ref_missing, ref_typo, seq_blank, own_sir, own_ref,
            shift, order_shift) in enumerate(rows):
        h = harmless[i]
        if vt_blank:
            vt = ""
            h.append(dz.VENUE_ID_BLANK)
        if ref_missing:
            oid = ""
            h.append(dz.ORDER_REF_MISSING)
        elif ref_typo:
            oid = ref_typo
            h.append(dz.ORDER_REF_TYPO)
        if seq_blank:
            seq = ""
            h.append(dz.FILL_SEQ_BLANK)
        if own_sir:
            ref = f"{cp}S{own_ref}"
            h.append(dz.OWN_SETTLEMENT_REF)
        local = country[cp] if cp in d.time_local_counterparties else None
        minute = layout_of[note] in d.time_minute_layouts
        te, to = te.to_pydatetime(), to.to_pydatetime()
        tokens = dz.time_tokens(te, shift, local, minute, dz.TIME_SHIFT)
        tokens += [x for x in dz.time_tokens(to, order_shift, local, minute, dz.ORDER_TIME_SHIFT) if x not in tokens]
        h.extend(tokens)
        order_id.append(oid)
        fill_seq.append(seq)
        vtid.append(vt)
        sir.append(ref)
        t_exec.append(dz.sent_time(te, shift, local, minute))
        t_order.append(dz.sent_time(to, order_shift, local, minute))
    return dict(order_id=order_id, fill_seq=fill_seq, venue_trade_id=vtid, settlement_instruction_ref=sir,
                execution_time_utc=pd.to_datetime(t_exec), order_time_utc=pd.to_datetime(t_order))


def plant(cfg: Config, cal: Calendars, truth: pd.DataFrame, rng: np.random.Generator, prefix: str,
          drng: np.random.Generator | None = None):
    diff = cfg.diff
    truth = truth.reset_index(drop=True).copy()
    truth["copy"] = 1
    truth["internal_record_id"] = [f"I{prefix}{i:08d}" for i in range(1, len(truth) + 1)]
    truth["break_type"] = ""
    truth["break_field"] = ""
    internal = truth.copy()
    cpty = truth.copy()
    if diff.on:
        _draw_noise(cfg, truth, cpty, drng)
    held = cfg.held_out
    bw = cfg.breaks
    drop_cpty, drop_int, dup_cpty, dup_int = [], [], [], []

    first = truth.drop_duplicates("trade_id")[["trade_id", "split", "quote_unit", "counterparty_id"]]
    rows_of = truth.groupby("trade_id").indices
    for tid, split, quote_unit, cp in first.itertuples(index=False):
        if rng.random() >= bw.rate:
            continue
        weights = dict(bw.weights)
        if held.break_type and split not in (held.split, "t1_slice"):
            weights.pop(held.break_type)
        bt = _pick(rng, weights)
        rows = rows_of[tid]
        one = [rows[rng.integers(len(rows))]]
        if bt == "Price":
            r = one[0]
            p = int(cpty.at[r, "price_e4"])
            if quote_unit == "GBX" and rng.random() < bw.price_x100_share:
                newp, field = p * 100, "price_x100"
            elif diff.on and drng.random() < diff.price_tick_break_share:
                # (g) one or two ticks away
                step = dz.tick_e4(p, cpty.at[r, "price_currency"]) * int(drng.integers(1, 3))
                newp, field = p + int(drng.choice([-1, 1])) * step, "price_tick"
            else:
                tick = max(1, int(round(p * 0.001)))
                newp, field = p + int(rng.choice([-1, 1])) * tick * int(rng.integers(1, 6)), "price"
                newp = newp if newp > 0 else p + tick
            if diff.on:
                cpc = cfg.counterparties[cp]
                newp = _visible(int(cpty.at[r, "quantity"]), p, newp,
                                lambda x: display_price(x, quote_unit, cpc.price_unit, cpc.price_dp)[0])
            cpty.at[r, "price_e4"] = newp
            _recompute(cpty, r)
            affected, bfield = one, field
        elif bt == "Quantity":
            r = one[0]
            q = int(cpty.at[r, "quantity"])
            swapped = dz.swap_digits(q, drng) if diff.on and drng.random() < diff.quantity_digit_swap_share else None
            if swapped is not None:
                # (g) two neighbouring digits swapped
                cpty.at[r, "quantity"], bfield = swapped, "quantity_digit_swap"
            else:
                delta = max(1, int(round(q * rng.uniform(0.01, 0.1))))
                cpty.at[r, "quantity"] = q + delta if (q - delta <= 0 or rng.random() < 0.5) else q - delta
                bfield = "quantity"
            _recompute(cpty, r)
            affected = one
        elif bt == "Fee":
            r = one[0]
            c = int(cpty.at[r, "commission_minor"])
            cpty.at[r, "commission_minor"] = c * int(rng.choice([2, 3])) if c else 500
            affected, bfield = one, "commission_amount"
        elif bt == "Date":
            bfield = _pick(rng, bw.date_field_weights)
            calname = cfg.venues[cpty.at[rows[0], "venue_mic"]].calendar
            new = _prev_or_next_bday(cal, cpty.at[rows[0], bfield], calname, rng)
            cpty.loc[rows, bfield] = new
            affected = list(rows)
        elif bt == "Account":
            bfield = _pick(rng, bw.account_field_weights)
            old = cpty.at[rows[0], bfield]
            if bfield == "account_ref":
                choices = [account_ref(cfg, cp, int(rng.integers(cfg.clients["count"]))) for _ in range(3)]
            elif bfield == "place_of_settlement":
                choices = [v.place_of_settlement for v in cfg.venues.values()]
            else:
                choices = [c.participant_id for c in cfg.counterparties.values()] + [cfg.our_firm["participant_id"]]
                choices.append(old[:8] + "XXX" if len(old) == 8 else old[:8])   # branch-code variant
            choices = [c for c in choices if c != old]
            cpty.loc[rows, bfield] = choices[rng.integers(len(choices))]
            affected = list(rows)
        elif bt == "Missing":
            side = _pick(rng, bw.missing_side_weights)
            (drop_cpty if side == "counterparty" else drop_int).extend(rows)
            # the surviving side carries the label
            affected, bfield = list(rows), f"missing_on_{side}"
            target = internal if side == "counterparty" else cpty
            target.loc[affected, ["break_type", "break_field"]] = [bt, bfield]
            continue
        else:  # Duplicate
            side = _pick(rng, bw.duplicate_side_weights)
            (dup_cpty if side == "counterparty" else dup_int).extend(rows)
            continue
        for df in (cpty, internal):
            df.loc[affected, ["break_type", "break_field"]] = [bt, bfield]

    def dup(df, idx, id_col=None):
        extra = df.loc[idx].copy()
        extra["copy"] = 2
        extra["break_type"], extra["break_field"] = "Duplicate", "copy"
        if id_col:
            extra[id_col] = [f"{v}D" for v in extra[id_col]]
        return pd.concat([df, extra], ignore_index=True)

    cpty = dup(cpty.drop(index=drop_cpty), dup_cpty)
    internal = dup(internal.drop(index=drop_int), dup_int, "internal_record_id")
    cpty = cpty.reset_index(drop=True)
    cpty["cpty_record_id"] = [f"C{prefix}{i:08d}" for i in range(1, len(cpty) + 1)]
    if diff.random_record_ids:
        # (a) shuffle the ids on each side on its own, and drop the "D" that marked our duplicate copies
        cpty["cpty_record_id"] = [f"C{prefix}{i:08d}" for i in drng.permutation(len(cpty)) + 1]
        internal["internal_record_id"] = [f"I{prefix}{i:08d}" for i in drng.permutation(len(internal)) + 1]

    # how the counterparty prints each record
    shown = [display_price(int(p), qu, cfg.counterparties[cp].price_unit, cfg.counterparties[cp].price_dp)
             for p, qu, cp in zip(cpty.price_e4, cpty.quote_unit, cpty.counterparty_id)]
    cpty["price_text"] = [s[0] for s in shown]
    cpty["price_unit"] = [s[1] for s in shown]
    harmless = [[] for _ in range(len(cpty))]
    omit = cpty.counterparty_id.map(lambda c: cfg.counterparties[c].omit_optional).to_numpy()
    for i, (unit, rounded) in enumerate((s[1], s[2]) for s in shown):
        if unit == "MINOR":
            harmless[i].append("pence_rendering")
        if rounded:
            harmless[i].append("price_rounding")
        if omit[i]:
            harmless[i].append("optional_omitted")
    cpty.loc[omit, "order_type"] = ""

    notes, note_of = _notes(cfg, cal, cpty, rng, prefix)
    cpty["note_id"] = note_of
    gap_notes = set(notes.loc[notes.rounding_gap != 0, "note_id"])
    for i, n in enumerate(note_of):
        if n in gap_notes:
            harmless[i].append("note_rounding")
    sent = _as_sent(cfg, cpty, notes, harmless) if diff.on else {}
    cpty["harmless_diff_types"] = [";".join(h) for h in harmless]
    key = _key(cpty, internal)
    if diff.on:
        # PDFs list a note's lines in the order the counterparty would: by its own reference and time
        order = cpty.assign(_t=sent["execution_time_utc"]).sort_values(["cpty_trade_ref", "_t", "cpty_record_id"]).index
        cpty["print_order"] = pd.Series(range(len(cpty)), index=order)
        for col, values in sent.items():
            cpty[col] = values
    return internal, cpty, notes, key


def _recompute(df: pd.DataFrame, r: int) -> None:
    sign = -1 if df.at[r, "side"] == "BUY" else 1
    df.at[r, "cons_signed"] = sign * consideration_minor(int(df.at[r, "quantity"]), int(df.at[r, "price_e4"]))


def _notes(cfg: Config, cal: Calendars, cpty: pd.DataFrame, rng, prefix: str):
    held = cfg.held_out
    group_cols = ["counterparty_id", "account_ref", "trade_date", "settlement_currency", "copy"]
    note_of = [""] * len(cpty)
    out, seq = [], 0
    from .trades import tax_minor
    for (cp, acct, d, ccy, copy), idx in cpty.groupby(group_cols, sort=True).indices.items():
        seq += 1
        g = cpty.iloc[idx]
        note_id = f"{cp}{prefix}{pd.Timestamp(d):%y%m%d}{seq:06d}"
        for i in idx:
            note_of[i] = note_id
        cpc = cfg.counterparties[cp]
        split = g.split.iloc[0]
        layouts = [x for x in cpc.layouts if split in (held.split, "t1_slice") or x not in held.layouts]
        primary, others = cpc.layouts[0], [x for x in layouts if x != cpc.layouts[0]]
        if primary in layouts and (not others or rng.random() < 0.8):
            layout = primary
        else:
            layout = others[rng.integers(len(others))]
        tax = sum(tax_minor(rate, int(abs(sub.cons_signed).sum()))
                  for (tt, rate), sub in g.groupby(["transaction_tax_type", "transaction_tax_rate"]) if tt != "NONE")
        comm = int(g.commission_minor.sum())
        fee = int(g.venue_fee_minor.sum())
        levy = int(g.levy_minor.sum())
        gross = int(g.cons_signed.sum())
        gap = int(rng.choice([-1, 1])) if rng.random() < cfg.lookalikes["note_rounding_gap_rate"] else 0
        issue = d if rng.random() < 0.5 else cal.add_bdays(d, 1, CCY_CAL[ccy])
        out.append(dict(note_id=note_id, counterparty_id=cp, issuer_name=cpc.name,
                        issuer_lei=_lei(cp), issuer_regulatory_id=f"SIMREG{int(cp[2:]):06d}",
                        recipient_name=cfg.our_firm["name"], recipient_lei=_lei(cfg.our_firm["lei_entity"]),
                        account_ref=acct, trade_date=d, note_issue_date=issue, settlement_currency=ccy,
                        note_gross_signed=gross, note_commission_total=comm, note_venue_fee_total=fee,
                        note_tax_total=tax, note_levy_total=levy,
                        note_net_settlement_amount_signed=gross - comm - fee - tax - levy + gap,
                        rounding_gap=gap, vat_treatment="EXEMPT", layout_id=layout, split=split))
    return pd.DataFrame(out), note_of


def _lei(entity: str) -> str:
    from .world import make_lei
    return make_lei(entity if len(entity) > 4 else f"CPTY{entity}")


def _key(cpty: pd.DataFrame, internal: pd.DataFrame) -> pd.DataFrame:
    k = ["trade_id", "fill_seq"]
    first_int = internal[internal["copy"] == 1].set_index(k)["internal_record_id"]
    first_cp = cpty[cpty["copy"] == 1].set_index(k)["cpty_record_id"]
    c = cpty.assign(source="counterparty", record_id=cpty.cpty_record_id,
                    pair_record_id=[first_int.get(t, "") for t in zip(cpty.trade_id, cpty.fill_seq)])
    i = internal.assign(source="internal", record_id=internal.internal_record_id, note_id="", harmless_diff_types="",
                        pair_record_id=[first_cp.get(t, "") for t in zip(internal.trade_id, internal.fill_seq)])
    cols = ["record_id", "source", "trade_id", "fill_seq", "copy", "pair_record_id", "note_id",
            "break_type", "break_field", "harmless_diff_types", "split", "counterparty_id",
            "equal_fill_group", "repeat_group"]
    key = pd.concat([c[cols], i[cols]], ignore_index=True)
    # how far each counterparty time was moved (difficulty switch d); blank on our side and on easy
    blank = pd.Series("", index=i.index)
    for name, col in (("time_shift_seconds", "_shift"), ("order_time_shift_seconds", "_order_shift")):
        key[name] = pd.concat([c[col].astype(int).astype(str) if col in c else pd.Series("", index=c.index), blank],
                              ignore_index=True)
    key["same_trade"] = key.pair_record_id != ""
    assert set(key.break_type) <= set(BREAK_TYPES) | {""}
    return key
