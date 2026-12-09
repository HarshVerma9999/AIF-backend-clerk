"""Turn the truth into our internal records, the counterparty's records and notes, and the answer key.

Breaks are planted per parent trade. Price, Quantity and Fee change one fill; Date and Account change
every fill of the trade; Missing drops one side; Duplicate adds a second copy of one side.
Harmless differences: pence rendering, price rounding to the counterparty's decimals, omitted optional
Art 59 items, and a 1-minor-unit gap on the note total.
"""
from __future__ import annotations

from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import pandas as pd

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


def plant(cfg: Config, cal: Calendars, truth: pd.DataFrame, rng: np.random.Generator, prefix: str):
    truth = truth.reset_index(drop=True).copy()
    truth["copy"] = 1
    truth["internal_record_id"] = [f"I{prefix}{i:08d}" for i in range(1, len(truth) + 1)]
    truth["break_type"] = ""
    truth["break_field"] = ""
    internal = truth.copy()
    cpty = truth.copy()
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
            else:
                tick = max(1, int(round(p * 0.001)))
                newp, field = p + int(rng.choice([-1, 1])) * tick * int(rng.integers(1, 6)), "price"
                newp = newp if newp > 0 else p + tick
            cpty.at[r, "price_e4"] = newp
            _recompute(cpty, r)
            affected, bfield = one, field
        elif bt == "Quantity":
            r = one[0]
            q = int(cpty.at[r, "quantity"])
            delta = max(1, int(round(q * rng.uniform(0.01, 0.1))))
            cpty.at[r, "quantity"] = q + delta if (q - delta <= 0 or rng.random() < 0.5) else q - delta
            _recompute(cpty, r)
            affected, bfield = one, "quantity"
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
    cpty["harmless_diff_types"] = [";".join(h) for h in harmless]
    key = _key(cpty, internal)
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
            "break_type", "break_field", "harmless_diff_types", "split", "counterparty_id"]
    key = pd.concat([c[cols], i[cols]], ignore_index=True)
    key["same_trade"] = key.pair_record_id != ""
    assert set(key.break_type) <= set(BREAK_TYPES) | {""}
    return key
