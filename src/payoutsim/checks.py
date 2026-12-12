"""Every check run on a generated set. Reads the files back from disk through the readers
(src/ingest/payouts.py), so it tests what was written and that the readers understand it.

The printed report never names or counts the hold-outs, a partner or a break type: that detail goes
only into key/checks.json (the "private" field), which only the planter's author opens (CLAUDE.md rule 8).
"""
from __future__ import annotations

import json
import math
import re
import shutil
import tempfile
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

import pandas as pd

from src.ingest.payouts import PAYOUT_COLUMNS, read_run, validate_payouts

from .config import BREAK_TYPES, COUNTRIES, TRANSFER_BREAKS, Config
from .transfers import window
from .world import IFSC_RE, Calendars, canonical_name, convert, fee_minor, iban_valid, rounding_bound
from .write import LEDGER_COLS

KEY_ONLY = {"break_type", "break_field", "harmless_diff_types", "pair_record_id", "split", "copy", "layout_id",
            "same_transfer", "harmless"}
_AMT = r"\d{1,12},\d{0,2}"
MT_LINE = re.compile(rf":20:.{{1,16}}|:25:.{{1,35}}|:28C:\d{{1,5}}(/\d{{1,5}})?|:60F:[CD]\d{{6}}[A-Z]{{3}}{_AMT}"
                     rf"|:61:\d{{6}}(\d{{4}})?(C|D|RC|RD)[A-Z]?{_AMT}N[A-Z0-9]{{3}}[^/]{{1,16}}(//.{{1,16}})?"
                     rf"|:86:.{{1,65}}|:62F:[CD]\d{{6}}[A-Z]{{3}}{_AMT}|:64:[CD]\d{{6}}[A-Z]{{3}}{_AMT}|-")
MT_ORDER = re.compile(r":20: :25: :28C: :60F:( :61: :86:)* :62F: :64: -")


class Report:
    def __init__(self):
        self.items = []

    def add(self, group: str, name: str, ok: bool, detail: str = "", private=None):
        self.items.append(dict(group=group, check=name, passed=bool(ok), detail=detail, private=private))

    @property
    def ok(self) -> bool:
        return all(i["passed"] for i in self.items)

    def text(self) -> str:
        return "\n".join(f"[{'PASS' if i['passed'] else 'FAIL'}] {i['group']}: {i['check']}"
                         + (f"  ({i['detail']})" if i["detail"] else "") for i in self.items)


def _mi(x, dp: int = 2) -> int:
    """A number read from a file, as an exact integer in 10^-dp units."""
    return int((Decimal(repr(float(x))) * 10 ** dp).to_integral_value())


def _disp(name: str) -> str:
    return " ".join(name.lower().split())


def _acct_ok(country: str, account: str, bank: str) -> bool:
    kind = COUNTRIES[country][1]
    if kind == "iban":
        return iban_valid(account) and account[:2] == country and bank == ""
    if kind == "ifsc":
        return bool(re.fullmatch(r"\d{12}", account)) and bool(IFSC_RE.fullmatch(bank))
    return bool(re.fullmatch(r"\d{12}", account)) and bool(re.fullmatch(r"[A-Z0-9]{8}", bank))


def run_checks(out: Path, cfg: Config, days: int, per_day: int) -> Report:
    r = Report()
    cal = Calendars(cfg)
    held = cfg.held_out
    win = window(cfg, cal, days)
    rd = lambda p: pd.read_csv(out / p, dtype=str, keep_default_na=False)  # noqa: E731
    key, fkey, raw_ledger = rd("key/answer_key.csv"), rd("key/file_key.csv"), rd("ours/ledger.csv")
    partner_files = list(fkey.file[fkey.kind == "partner_report"])
    bank_files = list(fkey.file[fkey.kind == "bank_statement"])

    # 1. readers
    try:
        ours, pay, bank, stmts, report = read_run(out)
    except Exception as e:                                         # noqa: BLE001
        r.add("readers", "every file reads into the payout record format", False, type(e).__name__, private=str(e))
        return r
    lay_of = dict(zip(fkey.file, fkey.layout_id))
    parts = [x for x in report if x["file"].startswith("partners/")]
    wrong = [x["file"] for x in parts if lay_of.get(x["file"]) != x["layout"]]
    r.add("readers", "every partner report's header row names the layout it was written in", not wrong and parts,
          f"{len(parts)} partner files, {len(wrong)} wrong", private=dict(wrong=wrong[:3],
                                                                         layouts=dict(Counter(x["layout"] for x in parts))))
    raw_pay = sum(len([ln for ln in (out / f).read_bytes().decode("utf-8-sig").splitlines() if ln]) - 1
                  for f in partner_files)
    raw_61 = sum(1 for f in bank_files for ln in (out / f).read_bytes().decode("ascii").splitlines()
                 if ln.startswith(":61:"))
    r.add("readers", "rows read = rows written (ledger, partner lines, bank entries)",
          (len(ours), len(pay), len(bank)) == (len(raw_ledger), raw_pay, raw_61) and len(stmts) == len(bank_files),
          f"{len(ours)} + {len(pay)} + {len(bank)} rows, {len(stmts)} statements")
    fails = sum(validate_payouts(df, sample=None)["rows_failing"] for df in (ours, pay, bank))
    r.add("readers", "every record valid against the payout record format (all rows)",
          fails == 0 and all(list(df.columns) == PAYOUT_COLUMNS for df in (ours, pay, bank)), f"{fails} failing")
    with tempfile.TemporaryDirectory() as tmp:
        for part in ("ours", "partners", "bank"):
            shutil.copytree(out / part, Path(tmp) / part)
        again = read_run(Path(tmp))
    r.add("readers", "the readers give identical records with key/ removed",
          all(a.equals(b) for a, b in zip((ours, pay, bank, stmts), again[:4])))

    # the key and the links to our ledger must be whole before anything can be compared record by record
    ids = list(ours.record_id) + list(pay.record_id) + list(bank.record_id)
    whole = key.record_id.is_unique and sorted(key.record_id) == sorted(ids) and len(set(ids)) == len(ids)
    r.add("key", "every ledger row, partner line and bank entry appears in the key exactly once", whole,
          f"{len(key)} records")
    orphans = set(pay.our_ref) - set(ours.record_id)
    r.add("key", "every partner line names a transfer in our ledger", not orphans, f"{len(orphans)} unknown")
    if not whole or orphans:
        return r

    led = ours.set_index("record_id")
    k = key.set_index("record_id")
    pk = pay.merge(key[["record_id", "copy", "break_type", "break_field", "harmless_diff_types", "split"]],
                   on="record_id", how="left")
    acct_of = {p.settlement_account: pid for pid, p in cfg.partners.items()}

    # 2. schema
    r.add("schema", "ledger columns as specified", list(raw_ledger.columns) == LEDGER_COLS)
    ccy_bad = (sum(cfg.corridors[c].payout_ccy != x for c, x in zip(ours.corridor, ours.payout_ccy))
               + sum(cfg.corridors[cfg.partners[p].corridor].payout_ccy != x for p, x in zip(pay.partner_id, pay.payout_ccy))
               + sum(a not in acct_of or cfg.corridors[cfg.partners[acct_of[a]].corridor].payout_ccy != c
                     for a, c in zip(stmts.account, stmts.currency)))
    r.add("schema", "each corridor's currency on the ledger, the partner lines and the bank statements", ccy_bad == 0,
          f"{ccy_bad} wrong")
    acct_bad = (sum(not _acct_ok(cfg.corridors[c].country, a, b) for c, a, b in
                    zip(ours.corridor, ours.beneficiary_account, ours.beneficiary_bank))
                + sum(not _acct_ok(cfg.corridors[cfg.partners[p].corridor].country, a, b) for p, a, b in
                      zip(pay.partner_id, pay.beneficiary_account, pay.beneficiary_bank)))
    r.add("schema", "beneficiary accounts well formed (IBAN check digits for PK and EG, IFSC for IN, 12 digits for PH)",
          acct_bad == 0, f"{acct_bad} bad")
    mt_bad = []
    for f in bank_files:
        text = (out / f).read_bytes().decode("ascii")
        lines = text.split("\r\n")
        bad = [ln for ln in lines[:-1] if not MT_LINE.fullmatch(ln)]
        tags = " ".join(ln[:ln.index(":", 1) + 1] if ln.startswith(":") else ln for ln in lines[:-1])
        if lines[-1] != "" or "\n" in text.replace("\r\n", "") or bad or not MT_ORDER.fullmatch(tags):
            mt_bad.append((f, bad[:1]))
    r.add("schema", "every MT940 line matches its field format, fields in statement order, CRLF line ends",
          not mt_bad, f"{len(bank_files)} statements, {len(mt_bad)} bad", private=mt_bad[:2])

    # 3. arithmetic
    led_bad = sum(convert(_mi(a), _mi(x, 6)) != _mi(p) for a, x, p in zip(ours.aed_amount, ours.fx_rate, ours.payout_amount))
    r.add("arithmetic", "ledger payout = AED x rate, rounded half up once", led_bad == 0, f"{led_bad} wrong of {len(ours)}")
    fee_bad = sum(_mi(f) != fee_minor(cfg.partners[p].fee, _mi(a)) or _mi(c) != fee_minor(cfg.our_firm.customer_fee, _mi(a))
                  for p, a, f, c in zip(ours.partner_id, ours.aed_amount, ours.partner_fee, ours.customer_fee_aed))
    r.add("arithmetic", "ledger partner fee and customer fee follow their schedules", fee_bad == 0, f"{fee_bad} wrong")

    line_bad, rate_bad, spread_bad, fee_line_bad = [], [], [], []
    diffs_of = {}
    for row in pk.itertuples(index=False):
        p = cfg.partners[row.partner_id]
        lo = led.loc[row.our_ref]
        harm = row.harmless_diff_types.split(";") if row.harmless_diff_types else []
        bt, bf = row.break_type, row.break_field
        a, shown, payout = _mi(row.aed_amount), _mi(row.fx_rate, 6), _mi(row.payout_amount)
        o_rate, o_pay = _mi(lo.fx_rate, 6), _mi(lo.payout_amount)
        amount_break = bt == "Amount" and bf == "payout_amount"
        want = convert(a, shown) if (bt == "FxRate" or p.payout_from_printed_rate) else o_pay
        if (payout == want) == amount_break:
            line_bad.append(row.record_id)
        gap, half = abs(shown - o_rate), 10 ** (6 - p.rate_dp) // 2
        if bt == "FxRate":
            if gap * 10_000 <= p.spread_bps * o_rate:
                spread_bad.append(row.record_id)
        else:
            if gap * 10_000 > p.spread_bps * o_rate:
                spread_bad.append(row.record_id)
            if gap > half or (gap != 0) != ("fx_rounding" in harm):
                rate_bad.append(row.record_id)
        no_fee = isinstance(row.partner_fee, float) and math.isnan(row.partner_fee)
        if p.fee_at_settlement:
            if not (no_fee and "fee_at_settlement" in harm):
                fee_line_bad.append(row.record_id)
        elif no_fee or ((_mi(row.partner_fee) != _mi(lo.partner_fee)) != (bt == "Amount" and bf == "partner_fee")):
            fee_line_bad.append(row.record_id)

        # every difference from our ledger that is not explained by a listed harmless difference
        d = set()
        if a != _mi(lo.aed_amount):
            d.add("aed_amount")
        if gap > half or (gap and "fx_rounding" not in harm):
            d.add("fx_rate")
        pgap = abs(payout - o_pay)
        if pgap and not ("fx_rounding" in harm and pgap <= rounding_bound(a, p.rate_dp)):
            d.add("payout_amount")
        if not p.fee_at_settlement and not no_fee and _mi(row.partner_fee) != _mi(lo.partner_fee):
            d.add("partner_fee")
        if canonical_name(row.beneficiary_name) != canonical_name(lo.beneficiary_name):
            d.add("beneficiary_name")
        elif (_disp(row.beneficiary_name) != _disp(lo.beneficiary_name)) != ("name_variant" in harm):
            d.add("name_variant_label")
        if row.beneficiary_account != lo.beneficiary_account:
            d.add("beneficiary_account")
        if row.beneficiary_bank != lo.beneficiary_bank:
            d.add("beneficiary_bank")
        if row.payout_ccy != lo.payout_ccy:
            d.add("payout_ccy")
        if str(row.copy) == "1" and row.payout_date > lo.due_date:
            d.add("payout_date")
        diffs_of[row.record_id] = (bt, bf, d)

    r.add("arithmetic", "every partner line's payout = AED x the rate it printed, as that partner computes it; "
          "only amount breaks differ", not line_bad, f"{len(line_bad)} wrong of {len(pk)}", private=line_bad[:3])
    r.add("arithmetic", "printed rates within their rounding of ours; the key lists fx_rounding exactly where they differ",
          not rate_bad, f"{len(rate_bad)} wrong", private=rate_bad[:3])
    r.add("arithmetic", "rate breaks are outside the agreed spread, every other line inside it", not spread_bad,
          f"{len(spread_bad)} wrong", private=spread_bad[:3])
    r.add("arithmetic", "line fees match the schedule except fee breaks; fees at settlement are absent and listed",
          not fee_line_bad, f"{len(fee_line_bad)} wrong", private=fee_line_bad[:3])

    # batches: one bank debit per partner per payout day
    batches = bank[bank.kind == "batch"]
    groups = {b: g for b, g in pay.groupby("batch_ref")}
    batch_bad, adds_bad, value_bad = [], [], []
    for b in batches.itertuples(index=False):
        g = groups.get(b.batch_ref)
        kb = k.loc[b.record_id]
        if g is None or g.partner_id.nunique() != 1 or acct_of.get(b.account) != g.partner_id.iloc[0]:
            batch_bad.append(b.record_id)
            continue
        p = cfg.partners[g.partner_id.iloc[0]]
        want_chg = sum(fee_minor(p.fee, _mi(x)) for x in g.aed_amount) if p.fee_at_settlement else 0
        total = sum(_mi(x) for x in g.payout_amount) + sum(_mi(x) for x in g.partner_fee if not math.isnan(x)) + want_chg
        if (int(b.lines) != len(g) or _mi(b.charges) != want_chg or set(g.payout_date) != {b.booking_date}):
            batch_bad.append(b.record_id)
        if (-_mi(b.amount_signed) == total) == (kb.break_type == "BatchTotal"):
            adds_bad.append(b.record_id)
        harm = kb.harmless_diff_types.split(";")
        cname = cfg.corridors[p.corridor].calendar
        moved = b.value_date != b.booking_date
        if moved != ("value_date_vs_booking" in harm) or (moved and b.value_date not in (
                cal.add_bdays(b.booking_date, -1, cname), cal.add_bdays(b.booking_date, 1, cname))):
            value_bad.append(b.record_id)
    r.add("batches", "every payout line is in exactly one bank batch line of its partner's account; counts, "
          "charges and booking date agree", not batch_bad and set(pay.batch_ref) == set(batches.batch_ref)
          and batches.batch_ref.is_unique, f"{len(batches)} batches, {len(batch_bad)} wrong", private=batch_bad[:3])
    r.add("batches", "batch debit = payouts + line fees + charges, except where a batch-total break is planted",
          not adds_bad, f"{len(adds_bad)} wrong", private=adds_bad[:3])
    r.add("batches", "value date = booking date, or one business day off where the key lists value_date_vs_booking",
          not value_bad, f"{len(value_bad)} wrong", private=value_bad[:3])

    # MT940 balances
    bal_bad = []
    ent = bank.groupby("file_name")
    sums = {f: sum(_mi(x) for x in g.amount_signed) for f, g in ent}
    booked = {f: set(g.booking_date) for f, g in ent}
    for s in stmts.itertuples(index=False):
        if (_mi(s.opening) + sums.get(s.file_name, 0) != _mi(s.closing) or _mi(s.available) != _mi(s.closing)
                or not booked.get(s.file_name, {s.closing_date}) <= {s.closing_date}):
            bal_bad.append(s.file_name)
    chain_bad = []
    for acct, g in stmts.sort_values("number").groupby("account"):
        cname = cfg.corridors[cfg.partners[acct_of[acct]].corridor].calendar
        g = g.reset_index(drop=True)
        if list(g.number) != list(range(1, len(g) + 1)):
            chain_bad.append(acct)
        for i in range(len(g)):
            d = g.closing_date[i]
            if not cal.is_bday(d, cname) or g.opening_date[i] != cal.add_bdays(d, -1, cname):
                chain_bad.append(acct)
            if i and (_mi(g.opening[i]) != _mi(g.closing[i - 1]) or g.opening_date[i] != g.closing_date[i - 1]):
                chain_bad.append(acct)
    funding = bank[bank.kind == "funding"]
    r.add("mt940", "opening + entries = closing = available, entries booked on the statement date", not bal_bad,
          f"{len(stmts)} statements, {len(bal_bad)} wrong")
    r.add("mt940", "each account's statements run on consecutive business days, each opening = the previous closing",
          not chain_bad, f"{stmts.account.nunique()} accounts, {len(set(chain_bad))} broken")
    r.add("mt940", "prefunding entries are credits valued on their booking date",
          bool((funding.amount_signed > 0).all()) and all(funding.value_date == funding.booking_date),
          f"{len(funding)} credits")

    # 4. dates
    send_bad = sum(d not in win.split_of or k.loc[ref, "split"] != win.split_of[d] for ref, d in zip(ours.record_id, ours.send_date))
    r.add("dates", "every send date is a UAE business day in the window, and its split is in the key", send_bad == 0,
          f"{send_bad} wrong; window {win.days[0]} to {win.days[-1]}")
    due_bad = 0
    for pid, s, due in zip(ours.partner_id, ours.send_date, ours.due_date):
        p = cfg.partners[pid]
        cname = cfg.corridors[p.corridor].calendar
        due_bad += due != cal.add_bdays(cal.same_or_next(s, cname), p.sla_bdays, cname)
    r.add("dates", "due date = first payout-country business day on or after sending + the partner's SLA",
          due_bad == 0, f"{due_bad} wrong")
    pd_bad = 0
    for pid, ref, d in zip(pay.partner_id, pay.our_ref, pay.payout_date):
        cname = cfg.corridors[cfg.partners[pid].corridor].calendar
        pd_bad += not cal.is_bday(d, cname) or d < cal.same_or_next(led.loc[ref, "send_date"], cname)
    r.add("dates", "every payout falls on a payout-country business day, never before the transfer could be paid",
          pd_bad == 0, f"{pd_bad} wrong")
    ex = [("AE", date(2026, 12, 4), True), ("AE", date(2026, 12, 5), False), ("EG", date(2026, 12, 4), False),
          ("EG", date(2026, 12, 6), True), ("IN", date(2026, 12, 5), True), ("IN", date(2026, 12, 12), False),
          ("PK", date(2026, 12, 6), False), ("PH", date(2026, 12, 7), True)]
    r.add("dates", "weekend worked examples (UAE Fri open, Egypt Fri closed, India 1st Sat open and 2nd Sat closed)",
          all(cal.is_bday(d, c) == want for c, d, want in ex))

    # 5. answer key
    srcs_ok = (set(key.loc[key.break_type == "BatchTotal", "source"]) <= {"bank"}
               and set(key.loc[key.break_type.isin(TRANSFER_BREAKS), "source"]) <= {"ours", "partner"}
               and set(key.break_type) <= set(BREAK_TYPES) | {""})
    r.add("key", "transfer breaks sit on transfers and payouts, batch-total breaks on bank lines", srcs_ok)

    tk = key[key.source == "ours"]
    n_t = len(tk)
    broken = tk[tk.break_type != ""]
    rate = len(broken) / n_t
    sd = math.sqrt(cfg.breaks.rate * (1 - cfg.breaks.rate) / n_t)
    r.add("key", "transfer break rate within 4 standard errors of config", abs(rate - cfg.breaks.rate) <= 4 * sd,
          f"{rate:.4f} vs {cfg.breaks.rate} (+/-{4 * sd:.4f}), {len(broken)} broken transfers")
    w = cfg.breaks.weights
    w_out = {t: v for t, v in w.items() if t != held.break_type}
    n_in = int((broken.split == held.split).sum())
    n_out = len(broken) - n_in
    expect = {t: n_in * v / sum(w.values()) + (n_out * w_out[t] / sum(w_out.values()) if t in w_out else 0)
              for t, v in w.items()}
    mix = Counter(broken.break_type)
    mix_ok = all(abs(mix.get(t, 0) - e) <= 4 * math.sqrt(e) + 2 for t, e in expect.items())
    r.add("key", "transfer break-type mix within tolerance of config weights (held-out split aware)", mix_ok,
          "", private={t: [mix.get(t, 0), round(e, 1)] for t, e in expect.items()})
    bk = key[(key.source == "bank") & (key.kind == "batch")]
    elig = bk[bk.split == held.split] if held.break_type == "BatchTotal" else bk
    nb = len(elig)
    hits = int((bk.break_type == "BatchTotal").sum())
    bsd = math.sqrt(cfg.breaks.batch_rate * (1 - cfg.breaks.batch_rate) / max(nb, 1))
    r.add("key", "batch-total break rate within 4 standard errors of config",
          nb == 0 and hits == 0 or abs(hits / max(nb, 1) - cfg.breaks.batch_rate) <= 4 * bsd + 1 / max(nb, 1),
          f"{len(bk)} batches", private=dict(hits=hits, eligible=nb))

    counts = pay.groupby("our_ref").size()
    count_bad = 0
    for ref, bt in zip(tk.record_id, tk.break_type):
        want = 0 if bt == "Missing" else 2 if bt == "Duplicate" else 1
        count_bad += int(counts.get(ref, 0)) != want
    dup_bad = 0
    for ref, g in pk[pk.break_type == "Duplicate"].groupby("our_ref"):
        g = g.sort_values("copy")
        a, b = g.iloc[0], g.iloc[1]
        cname = cfg.corridors[cfg.partners[a.partner_id].corridor].calendar
        same = all(a[c] == b[c] for c in ("beneficiary_name", "beneficiary_account", "aed_amount", "fx_rate",
                                           "payout_amount", "payout_ccy"))
        dup_bad += not same or b.payout_date not in (a.payout_date, cal.add_bdays(a.payout_date, 1, cname))
    r.add("key", "one payout per transfer; none for missing, two identical ones (same or next day) for duplicates",
          count_bad == 0 and dup_bad == 0, f"{count_bad} wrong counts, {dup_bad} wrong duplicates")
    clean_bad, break_bad = [], []
    for rid, (bt, bf, d) in diffs_of.items():
        if bt in ("", "Duplicate"):
            if d:
                clean_bad.append((rid, sorted(d)))
        elif bt != "Missing":
            allowed = {bf} | ({"payout_amount"} if bt == "FxRate" else set())
            if bf not in d or not d <= allowed:
                break_bad.append((rid, bt, bf, sorted(d)))
    n_clean = sum(bt in ("", "Duplicate") for bt, _, _ in diffs_of.values())
    r.add("key", "clean pairs differ from our ledger only by their listed harmless differences", not clean_bad,
          f"{len(clean_bad)} of {n_clean} differ", private=clean_bad[:3])
    r.add("key", "every planted break changed the field the key names, and nothing else", not break_bad,
          f"{len(break_bad)} wrong", private=break_bad[:3])
    variants = pk[pk.harmless_diff_types.str.contains("name_variant")]
    r.add("key", "every listed name variant is the same name spelt another way (same canonical form)",
          all(canonical_name(n) == canonical_name(led.loc[o, "beneficiary_name"])
              and _disp(n) != _disp(led.loc[o, "beneficiary_name"]) for n, o in zip(variants.beneficiary_name, variants.our_ref)),
          f"{len(variants)} variants")

    # 6. hold-outs (named nowhere in this printed report)
    if not (held.break_type or held.layouts):
        r.add("holdout", "hold-outs not exercised: none set (run python -m src.payoutsim.pick_holdouts)", True)
    else:
        r.add("holdout", "the held-out break type appears only in the held-out split",
              not held.break_type or not ((key.break_type == held.break_type) & (key.split != held.split)).any())
        hfiles = fkey[fkey.layout_id.isin(held.layouts)]
        r.add("holdout", "files in the held-out layout carry only held-out-split payouts",
              all(s == held.split for s in hfiles.splits))
        hp = {cfg.partner_of_layout(x) for x in held.layouts}
        r.add("holdout", "the held-out layout's partner has no transfer outside the held-out split",
              not (key.partner_id.isin(hp) & (key.source != "bank") & (key.split != held.split)).any())

    # 7. leakage
    heads = list(raw_ledger.columns)
    for f in partner_files:
        heads += re.split(r"[;,]", (out / f).read_bytes().decode("utf-8-sig").split("\n", 1)[0].strip())
    leak = {re.sub(r"[^a-z0-9]+", "_", h.lower()).strip("_") for h in heads} & KEY_ONLY
    words = re.compile(r"break|harmless|split|held", re.I)
    r.add("leakage", "no answer-key column in any ledger or partner file, no key words in any bank narrative",
          not leak and not bank.narrative.str.contains(words).any())
    key_files = {"answer_key.csv", "file_key.csv", "held_out.json", "checks.json"}
    r.add("leakage", "answer key, file key and hold-outs only under key/",
          not [p for p in out.rglob("*") if p.is_file() and p.name in key_files and p.parent.name != "key"])

    # 8. volume
    r.add("volume", f"transfers = {days} days x {per_day} a day", n_t == days * per_day, f"{n_t}")
    return r


def save(r: Report, out: Path, extra: dict) -> None:
    body = json.dumps(dict(extra, all_passed=r.ok, checks=r.items), indent=2, default=str)
    (out / "key" / "checks.json").write_bytes(body.encode("utf-8"))
