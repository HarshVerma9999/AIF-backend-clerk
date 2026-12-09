"""Every check run on a generated set. Reads the files back from disk, so it tests what was written."""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pdfplumber

from .config import BREAK_TYPES, Config
from .layouts import LAYOUTS, number_pattern, parse_num, price_value
from .trades import half_up_div, tax_minor
from .world import Calendars, lei_valid
from src.simulator.world import isin_check_digit

KEY_ONLY = {"break_type", "break_field", "harmless_diff_types", "same_trade", "pair_record_id", "split"}
COMPARE = ["order_id", "fill_seq", "venue_trade_id", "account_ref", "isin", "venue_mic", "trade_date",
           "execution_time_utc", "side", "quantity", "gross_consideration_signed", "commission_amount",
           "intended_settlement_date", "place_of_settlement", "deliverer_participant_id",
           "receiver_participant_id", "settlement_instruction_ref", "trading_capacity", "order_type"]
BREAK_FIELD_COL = {"price": "price", "price_x100": "price"}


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
    first = internal[~internal.internal_record_id.str.endswith("D")]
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
    mix_ok = all(abs(mix.get(b, 0) - len(trade_break) * w / wsum) <= 4 * math.sqrt(len(trade_break) * w / wsum) + 2
                 for b, w in cfg.breaks.weights.items() if b != cfg.held_out.break_type)
    r.add("key", "break-type mix within tolerance of config weights", mix_ok,
          ", ".join(f"{b} {mix.get(b, 0)}" for b in BREAK_TYPES))

    ic = internal.set_index("internal_record_id")
    cc = cfills.set_index("cpty_record_id")
    pairs = key[(key.source == "counterparty") & (key.pair_record_id != "")]
    clean_bad, break_bad, acct_bad = [], [], []
    for rid, pid, bt, bf, hm in zip(pairs.record_id, pairs.pair_record_id, pairs.break_type, pairs.break_field,
                                    pairs.harmless_diff_types):
        a, b = cc.loc[rid], ic.loc[pid]
        diffs = [f for f in COMPARE if str(a[f]) != str(b[f]) and not (f == "order_type" and a[f] == "" and "optional_omitted" in hm)]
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
            want = {"price_x100": "price", "missing_on_counterparty": None}.get(bf, bf)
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
