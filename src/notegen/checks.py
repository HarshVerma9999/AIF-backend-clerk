"""Every check run on a generated set. Reads the files back from disk, so it tests what was written."""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pdfplumber

from . import difficulty as dz
from .config import BREAK_TYPES, Config
from .layouts import LAYOUTS, number_pattern, parse_num, price_value
from .trades import half_up_div, tax_minor
from .world import Calendars, lei_valid
from src.simulator.world import isin_check_digit

KEY_ONLY = {"break_type", "break_field", "harmless_diff_types", "same_trade", "pair_record_id", "split",
            "equal_fill_group", "repeat_group", "time_shift_seconds", "order_time_shift_seconds", "print_order"}
COMPARE = ["order_id", "fill_seq", "venue_trade_id", "account_ref", "isin", "venue_mic", "trade_date",
           "execution_time_utc", "side", "quantity", "gross_consideration_signed", "commission_amount",
           "intended_settlement_date", "place_of_settlement", "deliverer_participant_id",
           "receiver_participant_id", "settlement_instruction_ref", "trading_capacity", "order_type"]
BREAK_FIELD_COL = {"price_x100": "price", "price_tick": "price", "quantity_digit_swap": "quantity",
                   "missing_on_counterparty": None}
TIME_FMT = "%Y-%m-%dT%H:%M:%SZ"
TIME_TOKENS = {dz.TIME_SHIFT, dz.ORDER_TIME_SHIFT, dz.TIME_LOCAL, dz.TIME_MINUTE}


def _near(k: int, n: int, p: float, slack: float = 0.0) -> bool:
    """True if k of n is within 4 standard errors of the rate p (plus a little room for small counts)."""
    return n == 0 or abs(k / n - p) <= 4 * math.sqrt(max(p * (1 - p), 1e-9) / n) + 2 / n + slack


class Report:
    def __init__(self):
        self.items = []

    def add(self, group: str, name: str, ok: bool, detail: str = ""):
        self.items.append(dict(group=group, check=name, passed=bool(ok), detail=detail))

    @property
    def ok(self) -> bool:
        return all(i["passed"] for i in self.items)

    def text(self) -> str:
        lines = []
        for i in self.items:
            lines.append(f"[{'PASS' if i['passed'] else 'FAIL'}] {i['group']}: {i['check']}"
                         + (f"  ({i['detail']})" if i["detail"] else ""))
        return "\n".join(lines)


def _d(s) -> date:
    return date.fromisoformat(str(s)[:10])


def _minor(s) -> int:
    return int((Decimal(str(s)) * 100).to_integral_value())


def run_checks(out: Path, cfg: Config, n_trades: int, n_pdfs: int, held_split: str) -> Report:
    r = Report()
    cal = Calendars(cfg)
    rd = lambda p: pd.read_csv(out / p, dtype=str, keep_default_na=False)  # noqa: E731
    internal, cfills, notes = rd("internal/fills.csv"), rd("counterparty/fills.csv"), rd("counterparty/notes.csv")
    key, note_key, pdf_man = rd("key/answer_key.csv"), rd("key/note_key.csv"), rd("pdf/manifest.csv")

    # 1. schema
    from .write import CPTY_COLS, INTERNAL_COLS, NOTE_COLS
    r.add("schema", "all columns present", list(internal.columns) == INTERNAL_COLS and list(cfills.columns) == CPTY_COLS
          and list(notes.columns) == NOTE_COLS)
    isins = set(internal["isin"]) | set(cfills["isin"])
    bad_isin = [x for x in isins if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}\d", x) or isin_check_digit(x[:11]) != x[11]]
    r.add("schema", "ISINs well formed with valid check digit", not bad_isin, f"{len(isins)} ISINs")
    leis = set(notes.issuer_lei) | set(notes.recipient_lei)
    r.add("schema", "LEIs valid (ISO 17442 MOD 97-10)", all(lei_valid(x) for x in leis), f"{len(leis)} LEIs")
    r.add("schema", "MICs in scope (XLON, XPAR, XETR; no XOFF)",
          set(internal.venue_mic) | set(cfills.venue_mic) <= set(cfg.venues))
    ccys = set(internal.price_currency) | set(internal.settlement_currency) | set(cfills.price_currency) | set(notes.settlement_currency)
    r.add("schema", "currencies EUR and GBP only", ccys <= {"EUR", "GBP"}, ",".join(sorted(ccys)))
    bics = set(internal.place_of_settlement) | set(cfills.deliverer_participant_id) | set(cfills.receiver_participant_id)
    r.add("schema", "BIC-style codes are 8 or 11 characters", all(re.fullmatch(r"[A-Z0-9]{8}([A-Z0-9]{3})?", b) for b in bics))

    # 2. arithmetic
    q = internal.quantity.astype(int)
    p_e4 = internal.price.map(lambda s: int((Decimal(s) * 10_000).to_integral_value()))
    sign = internal.side.map({"BUY": -1, "SELL": 1})
    cons = [s * half_up_div(a * b, 100) for s, a, b in zip(sign, q, p_e4)]
    r.add("arithmetic", "internal consideration = qty x price, half up, buys negative",
          cons == [_minor(x) for x in internal.gross_consideration_signed])
    tax_ok = all(_minor(t) == tax_minor(float(rate), abs(_minor(c)))
                 for t, rate, c in zip(internal.transaction_tax_amount, internal.transaction_tax_rate,
                                       internal.gross_consideration_signed))
    r.add("arithmetic", "internal SDRT = 0.5% of purchase consideration (GB buys only)", tax_ok and
          set(internal.loc[internal.transaction_tax_type == "SDRT_UK", "side"]) <= {"BUY"} and
          set(internal.loc[internal.transaction_tax_type == "SDRT_UK", "issuer_country"]) <= {"GB"})
    copy_of = dict(zip(key.record_id, key["copy"]))
    first = internal[internal.internal_record_id.map(copy_of) == "1"]   # duplicates carry copy 2 in the key
    levy_bad = 0
    lv = cfg.levies["PTM_UK"]
    for tid, g in first.groupby("trade_id"):
        tot = sum(abs(_minor(c)) for c in g.gross_consideration_signed)
        want = lv.amount_minor if (g.issuer_country.iloc[0] == "GB" and tot > lv.threshold_major * 100) else 0
        levy_bad += sum(_minor(x) for x in g.regulatory_levy_amount) != want
    r.add("arithmetic", "PTM levy GBP 1.50 per UK trade above GBP 10,000", levy_bad == 0, f"{levy_bad} wrong")

    harmless = dict(zip(key.record_id, key.harmless_diff_types))
    cq = cfills.quantity.astype(int)
    shown_major = [Decimal(p) / (100 if u == "MINOR" else 1) for p, u in zip(cfills.price, cfills.price_unit)]
    cons_bad = 0
    for rid, side, qq, pm, c, unit, ptxt in zip(cfills.cpty_record_id, cfills.side, cq, shown_major,
                                                 cfills.gross_consideration_signed, cfills.price_unit, cfills.price):
        val = _minor(c)
        if (val < 0) != (side == "BUY"):
            cons_bad += 1
            continue
        implied = abs(Decimal(val)) / 100
        if "price_rounding" in harmless[rid]:
            dp = len(ptxt.partition(".")[2])
            half = Decimal(1).scaleb(-dp) / 2 / (100 if unit == "MINOR" else 1)
            cons_bad += abs(implied - qq * pm) > qq * half + Decimal("0.005")
        else:
            cons_bad += abs(implied - qq * pm) > Decimal("0.005")
    r.add("arithmetic", "counterparty consideration = qty x printed price (within the printed rounding)", cons_bad == 0,
          f"{cons_bad} wrong")

    gap_of = dict(zip(note_key.note_id, note_key.rounding_gap.astype(int)))
    broken_notes = set(key.loc[(key.source == "counterparty") & (key.break_type != ""), "note_id"])
    rates = {k: t.rate for k, t in cfg.taxes.items()}
    note_bad, levy_note_bad, gaps = [], 0, 0
    for nid, g in cfills.groupby("note_id"):
        nrow = notes.loc[notes.note_id == nid].iloc[0]
        gross = sum(_minor(x) for x in g.gross_consideration_signed)
        comm = sum(_minor(x) for x in g.commission_amount)
        fee = sum(_minor(x) for x in g.venue_fee)
        tax = sum(tax_minor(rates[tt], sum(abs(_minor(x)) for x in sub.gross_consideration_signed))
                  for tt, sub in g.groupby("transaction_tax_type") if tt != "NONE")
        levy = 0
        for _, t in g.groupby("cpty_trade_ref"):
            tot = sum(abs(_minor(x)) for x in t.gross_consideration_signed)
            levy += lv.amount_minor if (t["isin"].iloc[0].startswith("GB") and tot > lv.threshold_major * 100) else 0
        if _minor(nrow.note_levy_total) != levy and nid not in broken_notes:
            levy_note_bad += 1
        gap = gap_of[nid]
        gaps += gap != 0
        lev = _minor(nrow.note_levy_total)
        ok = (_minor(nrow.note_gross_signed) == gross and _minor(nrow.note_commission_total) == comm
              and _minor(nrow.note_tax_total) == tax
              and _minor(nrow.note_net_settlement_amount_signed) == gross - comm - fee - tax - lev + gap
              and abs(gap) <= 1)
        if not ok:
            note_bad.append(nid)
    r.add("arithmetic", "note totals = sum of lines; net = gross - commission - fees - tax - levy",
          not note_bad, f"{len(note_bad)} wrong of {notes.shape[0]}")
    r.add("arithmetic", "note levy = recomputed PTM levy (notes without a planted break)", levy_note_bad == 0,
          f"{levy_note_bad} wrong")
    gap_flag_ok = all(("note_rounding" in harmless[rid]) == (gap_of[n] != 0)
                      for rid, n in zip(cfills.cpty_record_id, cfills.note_id))
    r.add("arithmetic", "1-minor-unit note gaps appear only where the key says note_rounding", gap_flag_ok,
          f"{gaps} notes with a gap")

    # 3. dates
    vcal = {m: v.calendar for m, v in cfg.venues.items()}
    s = cfg.settlement
    bad_td = bad_sd = bad_cycle = 0
    for td, sd, mic, cyc in zip(internal.trade_date, internal.intended_settlement_date, internal.venue_mic,
                                internal.settlement_cycle):
        td, sd = _d(td), _d(sd)
        n = s.cycle_days_from_cutover if td >= s.cutover_trade_date else s.cycle_days_before_cutover
        bad_td += not cal.is_trading_day(td, mic)
        bad_sd += cal.add_bdays(td, n, vcal[mic]) != sd
        bad_cycle += cyc != f"T+{n}"
    r.add("dates", "every internal trade date is a trading day at its venue", bad_td == 0, f"{bad_td} wrong")
    r.add("dates", "settlement date = trade date + cycle on the venue's calendar", bad_sd == 0 and bad_cycle == 0,
          f"{bad_sd} wrong dates, {bad_cycle} wrong cycle labels")
    ex = [(date(2026, 12, 23), 2, "UK", date(2026, 12, 29)), (date(2026, 12, 23), 2, "TARGET", date(2026, 12, 28)),
          (date(2027, 10, 8), 2, "UK", date(2027, 10, 12)), (date(2027, 10, 11), 1, "UK", date(2027, 10, 12))]
    r.add("dates", "Stage 2 worked examples (23 Dec 2026 UK/EU; 8 and 11 Oct 2027)",
          all(cal.add_bdays(d, n, c) == want for d, n, c, want in ex))
    ccal = {"GBP": "UK", "EUR": "TARGET"}
    issue_bad = sum(not (_d(i) == _d(t) or _d(i) == cal.add_bdays(_d(t), 1, ccal[c]))
                    for i, t, c in zip(notes.note_issue_date, notes.trade_date, notes.settlement_currency))
    r.add("dates", "note issue date = trade date or the next business day", issue_bad == 0, f"{issue_bad} wrong")

    # 4. answer key
    r.add("key", "every record appears in the key exactly once",
          sorted(key.record_id) == sorted(list(internal.internal_record_id) + list(cfills.cpty_record_id))
          and key.record_id.is_unique)
    trade_break = key[key.break_type != ""].drop_duplicates("trade_id")
    n_t = key.trade_id.nunique()
    rate = len(trade_break) / n_t
    sd = math.sqrt(cfg.breaks.rate * (1 - cfg.breaks.rate) / n_t)
    r.add("key", "break rate within 4 standard errors of config", abs(rate - cfg.breaks.rate) <= 4 * sd,
          f"{rate:.4f} vs {cfg.breaks.rate} (+/-{4 * sd:.4f}), {len(trade_break)} broken trades")
    mix = Counter(trade_break.break_type)
    wsum = sum(cfg.breaks.weights.values())
    # Outside the held-out split the held-out break type is switched off and its share goes to the other
    # types, so the expected count is worked out per part of the data (docs/stage3-data-report, section 4.1).
    held_bt = cfg.held_out.break_type
    n_in = int((trade_break.split == held_split).sum())
    n_out = len(trade_break) - n_in
    wsum_out = wsum - (cfg.breaks.weights[held_bt] if held_bt else 0)
    expected = {b: n_in * w / wsum + (0 if b == held_bt else n_out * w / wsum_out) for b, w in cfg.breaks.weights.items()}
    mix_ok = all(abs(mix.get(b, 0) - expected[b]) <= 4 * math.sqrt(expected[b]) + 2 for b in cfg.breaks.weights)
    r.add("key", "break-type mix within tolerance of config weights", mix_ok,
          ", ".join(f"{b} {mix.get(b, 0)}" for b in BREAK_TYPES))

    ic = internal.set_index("internal_record_id")
    cc = cfills.set_index("cpty_record_id")
    pairs = key[(key.source == "counterparty") & (key.pair_record_id != "")]
    clean_bad, break_bad, acct_bad, invisible = [], [], [], []
    # The difficulty switches: how far each time was moved is in key/difficulty_key.csv (absent on easy).
    diff = cfg.diff
    dkey = rd("key/difficulty_key.csv") if (out / "key" / "difficulty_key.csv").exists() else None
    shift_of = dict(zip(dkey.record_id, dkey.time_shift_seconds)) if dkey is not None else {}
    oshift_of = dict(zip(dkey.record_id, dkey.order_time_shift_seconds)) if dkey is not None else {}
    layout_of_note = dict(zip(note_key.note_id, note_key.layout_id))
    country = {cp: c.participant_id[4:6] for cp, c in cfg.counterparties.items()}

    def switch_diffs(a, b, rid, tokens):
        """Fields where the counterparty's record differs from ours in a way the key does not explain.
        Each harmless difference a switch can make is allowed only if the key lists it, and a listed
        one must really be there, exactly as the switch makes it."""
        out_ = []
        for field, token, fine in (
                ("venue_trade_id", dz.VENUE_ID_BLANK, a.venue_trade_id == ""),
                ("fill_seq", dz.FILL_SEQ_BLANK, a.fill_seq == ""),
                ("settlement_instruction_ref", dz.OWN_SETTLEMENT_REF,
                 bool(re.fullmatch(rf"{a.counterparty_id}S\d{{10}}", a.settlement_instruction_ref)))):
            if (not fine) if token in tokens else (a[field] != b[field]):
                out_.append(field)
        if dz.ORDER_REF_MISSING in tokens:
            ok = a.order_id == "" and dz.ORDER_REF_TYPO not in tokens
        elif dz.ORDER_REF_TYPO in tokens:
            ok = a.order_id != "" and dz.one_edit_apart(b.order_id, a.order_id)
        else:
            ok = a.order_id == b.order_id
        if not ok:
            out_.append("order_id")
        local = country[a.counterparty_id] if a.counterparty_id in diff.time_local_counterparties else None
        minute = layout_of_note[a.note_id] in diff.time_minute_layouts
        want_tokens = set()
        for field, moved, token in (("execution_time_utc", shift_of.get(rid) or 0, dz.TIME_SHIFT),
                                    ("order_time_utc", oshift_of.get(rid) or 0, dz.ORDER_TIME_SHIFT)):
            ours = datetime.strptime(b[field], TIME_FMT)
            if a[field] != dz.sent_time(ours, int(moved), local, minute).strftime(TIME_FMT):
                out_.append(field)
            want_tokens |= set(dz.time_tokens(ours, int(moved), local, minute, token))
        if want_tokens != tokens & TIME_TOKENS:
            out_.append("time names in the key")
        return out_

    plain = [f for f in COMPARE if f not in ("venue_trade_id", "fill_seq", "settlement_instruction_ref", "order_id",
                                             "execution_time_utc")]
    for rid, pid, bt, bf, hm in zip(pairs.record_id, pairs.pair_record_id, pairs.break_type, pairs.break_field,
                                    pairs.harmless_diff_types):
        a, b = cc.loc[rid], ic.loc[pid]
        diffs = [f for f in plain if str(a[f]) != str(b[f]) and not (f == "order_type" and a[f] == "" and "optional_omitted" in hm)]
        diffs += switch_diffs(a, b, rid, set(hm.split(";")) - {""})
        if bt in ("Price", "Quantity") and a.gross_consideration_signed == b.gross_consideration_signed:
            invisible.append(rid)
        pm_a = Decimal(a.price) / (100 if a.price_unit == "MINOR" else 1)
        price_diff = pm_a != Decimal(b.price)
        if price_diff and "price_rounding" in hm and bt != "Price":
            dp = len(a.price.partition(".")[2])
            price_diff = abs(pm_a - Decimal(b.price)) > Decimal(1).scaleb(-dp) / 2 / (100 if a.price_unit == "MINOR" else 1)
        if price_diff:
            diffs.append("price")
        if bt in ("", "Duplicate"):
            if diffs:
                clean_bad.append((rid, diffs))
        else:
            want = BREAK_FIELD_COL.get(bf, bf)
            if want not in diffs:
                break_bad.append((rid, bt, bf, diffs))
            if bt == "Account" and diffs != [bf]:
                acct_bad.append((rid, bf, diffs))
    r.add("key", "clean pairs differ only by their listed harmless differences", not clean_bad,
          f"{len(clean_bad)} of {int((pairs.break_type.isin(['', 'Duplicate'])).sum())} differ; first: {clean_bad[:2]}")
    r.add("key", "every planted break changed the field the key names", not break_bad,
          f"{len(break_bad)} wrong; first: {break_bad[:2]}")
    r.add("key", "every Account break changed exactly the named field",
          not acct_bad, f"{int((pairs.break_type == 'Account').sum())} Account records; fields "
          + ", ".join(f"{k} {v}" for k, v in Counter(pairs.loc[pairs.break_type == 'Account', 'break_field']).items()))

    # 4b. difficulty switches
    n_pq = int(pairs.break_type.isin(["Price", "Quantity"]).sum())
    if not diff.on:
        r.add("difficulty", "easy profile: no difficulty switch is on", dkey is None)
        r.add("difficulty", "Price and Quantity breaks that change the gross consideration "
              "(reported only on easy; enforced on medium and hard)", True,
              f"{n_pq - len(invisible)} of {n_pq}; {len(invisible)} change only the printed price")
    else:
        r.add("difficulty", "every Price and Quantity break changes the gross consideration, so it shows after rounding",
              not invisible, f"{n_pq - len(invisible)} of {n_pq}")
        ck = key[(key.source == "counterparty") & (key["copy"] == "1")]
        ck_t = ck.drop_duplicates("trade_id")
        has = lambda frame, token: int(frame.harmless_diff_types.map(lambda h: token in h.split(";")).sum())  # noqa: E731
        n_rec, n_trd = len(ck), len(ck_t)

        # (a) record ids
        num = lambda x: int(re.sub(r"\D", "", x))  # noqa: E731
        ours_n, theirs_n = pairs.pair_record_id.map(num), pairs.record_id.map(num)
        lined_up = int((ours_n.to_numpy() == theirs_n.to_numpy()).sum())
        rho = float(pd.Series(ours_n.to_numpy()).corr(pd.Series(theirs_n.to_numpy()), method="spearman"))
        if diff.random_record_ids:
            r.add("difficulty", "(a) record ids do not line up across the two sides",
                  lined_up <= 5 and abs(rho) <= 4 / math.sqrt(len(pairs))
                  and not internal.internal_record_id.str.endswith("D").any(),
                  f"{lined_up} of {len(pairs)} true pairs share a number; rank correlation {rho:+.3f}")
        # (b), (c), the two extra fields, (d): how often each switch fired
        dk = dkey.set_index("record_id")
        moved = int((dk.loc[ck.record_id, "time_shift_seconds"] != "0").sum())
        order_moved = int((dk.loc[ck_t.record_id, "order_time_shift_seconds"] != "0").sum())
        for label, k, n, rate in (
                ("(b) venue trade id blank", has(ck, dz.VENUE_ID_BLANK), n_rec, diff.venue_trade_id_blank_rate),
                ("(c) order reference missing", has(ck_t, dz.ORDER_REF_MISSING), n_trd, diff.order_ref_missing_rate),
                ("(c) order reference mistyped", has(ck_t, dz.ORDER_REF_TYPO), n_trd, diff.order_ref_typo_rate),
                ("fill number blank", has(ck_t, dz.FILL_SEQ_BLANK), n_trd, diff.fill_seq_blank_rate),
                ("counterparty's own settlement reference", has(ck_t, dz.OWN_SETTLEMENT_REF), n_trd,
                 diff.own_settlement_ref_rate),
                ("(d) execution time moved", moved, n_rec, diff.time_shift_rate),
                ("(d) order time moved", order_moved, n_trd, diff.time_shift_rate)):
            unit = "counterparty records" if n is n_rec else "parent trades"
            r.add("difficulty", f"{label}: share within tolerance of config", _near(k, n, rate),
                  f"{k} of {n} {unit} = {k / max(n, 1):.3f} vs {rate}")
        shifts = [abs(int(x)) for x in list(dkey.time_shift_seconds) + list(dkey.order_time_shift_seconds) if x]
        r.add("difficulty", f"(d) no time moved by more than {diff.time_shift_max_seconds} seconds",
              max(shifts, default=0) <= diff.time_shift_max_seconds, f"largest {max(shifts, default=0)} s")
        on_minute = cfills[cfills.note_id.map(layout_of_note).isin(diff.time_minute_layouts)]
        r.add("difficulty", f"(d) times are to the minute on layouts {', '.join(diff.time_minute_layouts) or 'none'}",
              bool((on_minute.execution_time_utc.str.endswith(":00Z") & on_minute.order_time_utc.str.endswith(":00Z")).all()),
              f"{len(on_minute)} counterparty records")
        local_rows = key[(key.source == "counterparty")
                         & key.harmless_diff_types.map(lambda h: dz.TIME_LOCAL in h.split(";"))]
        r.add("difficulty", "(d) local clock time only from the counterparties named in config",
              set(local_rows.counterparty_id) <= set(diff.time_local_counterparties),
              f"{len(local_rows)} records from {', '.join(sorted(set(local_rows.counterparty_id))) or 'none'}")

        # (e) equal fills and (f) repeat trades, read from our side (the truth)
        ik = dkey[dkey.source == "internal"].merge(
            internal[["internal_record_id", "trade_id", "isin", "side", "account_ref", "trade_date", "quantity", "price"]],
            left_on="record_id", right_on="internal_record_id")
        ik = ik[ik.record_id.map(copy_of) == "1"]
        eq = ik[ik.equal_fill_group != ""].groupby("equal_fill_group")
        eq_bad = int(((eq.quantity.nunique() > 1) | (eq.price.nunique() > 1) | (eq.trade_id.nunique() > 1)).sum())
        multi = int((key[key["copy"] == "1"].drop_duplicates(["trade_id", "fill_seq"]).groupby("trade_id").size() > 1).sum())
        n_eq = dkey.loc[dkey.equal_fill_group != "", "equal_fill_group"].nunique()
        r.add("difficulty", "(e) equal-fill orders: every piece has the same quantity and price", eq_bad == 0,
              f"{n_eq} orders, {eq_bad} wrong")
        r.add("difficulty", "(e) equal-fill orders: share of multi-fill orders within tolerance of config",
              _near(n_eq, multi, diff.equal_fill_rate, 0.02), f"{n_eq} of {multi} = {n_eq / max(multi, 1):.3f} vs {diff.equal_fill_rate}")
        per_trade = ik[ik.repeat_group != ""].groupby(["repeat_group", "trade_id"]).agg(
            isin=("isin", "first"), side=("side", "first"), account=("account_ref", "first"),
            day=("trade_date", "first"), qty=("quantity", lambda q: sum(map(int, q)))).reset_index()
        rg = per_trade.groupby("repeat_group")
        rep_bad = int((rg[["isin", "side", "account", "day", "qty"]].nunique() > 1).any(axis=1).sum())
        sizes = dkey[dkey.repeat_group != ""].merge(key[["record_id", "trade_id"]], on="record_id") \
            .groupby("repeat_group").trade_id.nunique()
        n_rep = int((sizes - 1).sum())
        r.add("difficulty", "(f) repeat trades: same share, side, account, day and quantity as the trade they repeat",
              rep_bad == 0 and bool((sizes > 1).all()), f"{len(sizes)} groups, {n_rep} repeats, {rep_bad} wrong")
        r.add("difficulty", "(f) repeat trades: share of parent trades within tolerance of config",
              _near(n_rep, n_t, diff.repeat_trade_rate), f"{n_rep} of {n_t} = {n_rep / n_t:.3f} vs {diff.repeat_trade_rate}")

        # (g) small breaks
        pb = ck[(ck.break_type == "Price") & (ck.break_field != "price_x100")]
        n_tick = int((pb.break_field == "price_tick").sum())
        r.add("difficulty", "(g) one- or two-tick Price breaks: share within tolerance of config",
              _near(n_tick, len(pb), diff.price_tick_break_share),
              f"{n_tick} of {len(pb)} Price breaks (x100 errors aside) vs {diff.price_tick_break_share}")
        qb = ck[ck.break_type == "Quantity"]
        n_swap = int((qb.break_field == "quantity_digit_swap").sum())
        swaps = qb[qb.break_field == "quantity_digit_swap"]
        swap_ok = all(sorted(cc.at[x, "quantity"]) == sorted(ic.at[y, "quantity"]) and cc.at[x, "quantity"] != ic.at[y, "quantity"]
                      for x, y in zip(swaps.record_id, swaps.pair_record_id))
        r.add("difficulty", "(g) swapped-digit Quantity breaks: same digits in another order; share not above config",
              swap_ok and (len(qb) == 0 or n_swap / len(qb) <= diff.quantity_digit_swap_share
                           + 4 * math.sqrt(0.25 / len(qb)) + 2 / len(qb)),
              f"{n_swap} of {len(qb)} Quantity breaks vs {diff.quantity_digit_swap_share} "
              "(a quantity with no digits to swap gets an ordinary break)")
        r.add("difficulty", "(h) one line for several fills: stretch item, not built, rate is 0",
              diff.stretch_average_price_line_rate == 0)

    # 5. PDF round trip
    pdfs = sorted((out / "pdf").glob("*.pdf"))
    layout_of = dict(zip(note_key.note_id, note_key.layout_id))
    pdf_layouts = [layout_of[n] for n in pdf_man.note_id]
    pdf_bad = []
    for pth in pdfs:
        nid = pth.stem
        nrow = notes.loc[notes.note_id == nid].iloc[0]
        lay_id = layout_of[nid]
        lay = LAYOUTS[lay_id]
        with pdfplumber.open(pth) as doc:
            text = "\n".join(pg.extract_text() or "" for pg in doc.pages)
            # read cell by cell: flowed text merges neighbouring columns, which breaks space-grouped numbers
            cells = [w["text"] for pg in doc.pages for w in pg.extract_words(keep_blank_chars=True, x_tolerance=1.5)]
        nums = {parse_num(t, lay) for cell in cells for t in number_pattern(lay).findall(cell)
                if any(ch.isdigit() for ch in t)}
        g = cfills[cfills.note_id == nid]
        cp = cfg.counterparties[nrow.counterparty_id]
        want = {Decimal(_minor(nrow.note_net_settlement_amount_signed)) / 100}
        for qq, c, pr, unit, isin in zip(g.quantity, g.gross_consideration_signed, g.price, g.price_unit, g["isin"]):
            want.add(Decimal(int(qq)))
            want.add(Decimal(_minor(c)) / 100)
            quote = "GBX" if isin.startswith("GB") else "EUR"
            want.add(price_value(pr, unit, quote, lay)[0])
        missing = [w for w in want if w not in nums]
        if nid not in text.replace("\n", " ") or missing:
            pdf_bad.append((nid, lay_id, [str(m) for m in missing[:3]]))
    r.add("pdf", f"{len(pdfs)} PDFs read back: note id, quantities, prices, considerations and net match the CSV",
          not pdf_bad and len(pdfs) == n_pdfs, f"{len(pdf_bad)} mismatched; first: {pdf_bad[:2]}")
    r.add("pdf", "every layout L1-L6 rendered at least once", set(pdf_layouts) == set(LAYOUTS),
          ", ".join(f"{k} {v}" for k, v in sorted(Counter(pdf_layouts).items())))

    # 6. hold-outs
    h = cfg.held_out
    if not (h.break_type or h.layouts or h.counterparties):
        r.add("holdout", "hold-outs not exercised: none set in config (the user chooses them)", True)
    else:
        outside = key.split != held_split
        nk = note_key.merge(notes[["note_id", "counterparty_id"]], on="note_id")
        r.add("holdout", "held-out break type only in the held-out split",
              not h.break_type or not (outside & (key.break_type == h.break_type)).any())
        r.add("holdout", "held-out layouts only in the held-out split",
              not (nk.layout_id.isin(h.layouts) & (nk.split != held_split)).any())
        r.add("holdout", "held-out counterparties only in the held-out split",
              not (outside & key.counterparty_id.isin(h.counterparties)).any())

    # 7. leakage
    r.add("leakage", "no answer-key columns in internal or counterparty files",
          not (KEY_ONLY & (set(internal.columns) | set(cfills.columns) | set(notes.columns))))

    # 8. volume
    fills_per = key[key["copy"] == "1"].drop_duplicates(["trade_id", "fill_seq"]).groupby("trade_id").size()
    r.add("volume", f"parent trades = {n_trades}", n_t == n_trades, f"{n_t}")
    r.add("volume", "fills per parent trade between 1 and 8", fills_per.between(1, 8).all(),
          f"mean {fills_per.mean():.2f}, max {fills_per.max()}")
    return r


def save(r: Report, out: Path, extra: dict) -> None:
    (out / "key" / "checks.json").write_text(json.dumps(dict(extra, all_passed=r.ok, checks=r.items), indent=2), encoding="utf-8")
