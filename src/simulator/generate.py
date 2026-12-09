"""Trade World Simulator and break planter.

Owner: Yash Petkar (Data and evaluation design).

For each business day it makes real-looking trades, keeps the true record of every one,
writes our blotter and each broker's confirmation file in that broker's own layout, and
then plants breaks on purpose. Every planted break, and every lookalike that is NOT a
break, is written to answer_key.csv. The matcher never reads that file.

Every kind of mess is a switch in SimConfig, so a stress scenario is just a config.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from src.common.calendar import (add_business_days, business_days_between, calendar_for_venue,
                                 is_business_day)
from src.simulator import formats
from src.simulator.world import BROKERS, BROKER_WEIGHTS, describe, make_instruments, tick_size

BREAK_TYPES = ["Price", "Quantity", "Fee", "Date", "Account", "Missing", "Duplicate"]
DEFAULT_BREAK_WEIGHTS = {"Price": .18, "Quantity": .16, "Fee": .16, "Date": .14,
                         "Account": .12, "Missing": .14, "Duplicate": .10}
# ISO 15022 MT548 matching-status reason codes, where one fits the break.
REASON_CODE = {"Quantity": "DQUA", "Date": "DDAT", "Missing": "CMIS"}


@dataclass
class SimConfig:
    split: str
    start: str
    n_days: int
    seed: int
    trades_per_day: int = 4000
    include_held_out_brokers: bool = False      # B10-B12 only in validation and test
    held_out_break_type: str = "Account"        # never in training or calibration
    include_held_out_break_type: bool = False
    break_rate: float = 0.05                    # share of fills that get a planted break
    break_weights: dict = field(default_factory=lambda: dict(DEFAULT_BREAK_WEIGHTS))
    # Mess that is NOT a break. Each can be switched off.
    price_rounding: bool = True                 # brokers print fewer decimals
    timezone_conventions: bool = True           # local clocks with no zone written
    missing_client_ref: bool = True             # brokers often drop our order reference
    account_formats: bool = True                # ACC0042 / 0042 / ACC-0042 / A42
    pence_mislabel: bool = True                 # a pence price labelled as pounds
    fee_booked_next_day: float = 0.02           # commission arrives on a later statement
    settlement_cycle: int = 2                   # T+2 today; 1 for the T+1 scenario
    n_accounts: int = 400


def uk_utc_offset(d: date) -> int:
    """Hours the UK clock is ahead of UTC (BST from the last Sunday of March to October)."""
    def last_sunday(y: int, m: int) -> date:
        end = (date(y, m + 1, 1) - timedelta(days=1))
        return end - timedelta(days=(end.weekday() + 1) % 7)
    return 1 if last_sunday(d.year, 3) <= d < last_sunday(d.year, 10) else 0


class _Ids:
    """Random, unique record ids, so an id never hints at which trade it belongs to."""

    def __init__(self, rng: np.random.Generator):
        self.rng, self.used = rng, set()

    def new(self, prefix: str, digits: int = 8) -> str:
        while True:
            n = int(self.rng.integers(10 ** (digits - 1), 10 ** digits))
            if (prefix, n) not in self.used:
                self.used.add((prefix, n))
                return f"{prefix}{n}"


def _round_tick(p: float, ccy: str) -> float:
    t = tick_size(p, ccy)
    return round(max(t, round(p / t) * t), 4)


def _fee(gross: float, bps: float, min_fee: float) -> float:
    return round(max(min_fee, gross * bps / 1e4), 2)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _bad_quantity(q: int, rng: np.random.Generator) -> tuple[int, str]:
    options = [("x10", q * 10)]
    if q % 10 == 0 and q >= 20:
        options.append(("/10", q // 10))
    s = str(q)
    for i in range(len(s) - 1):
        if s[i] != s[i + 1] and not (i == 0 and s[1] == "0"):
            options.append(("digits swapped", int(s[:i] + s[i + 1] + s[i] + s[i + 2:])))
            break
    step = max(1, round(q * 0.1))
    options.append(("off by a lot", q + step if rng.random() < .5 or q - step <= 0 else q - step))
    name, val = options[int(rng.integers(len(options)))]
    return int(val), name


def generate_split(cfg: SimConfig, out_root: Path, instruments: pd.DataFrame | None = None) -> dict:
    rng = np.random.default_rng(cfg.seed)
    ids = _Ids(rng)
    inst = instruments if instruments is not None else make_instruments()
    n_inst = len(inst)
    brokers = [b for b in BROKERS if cfg.include_held_out_brokers or not b.held_out]
    bw = np.array([BROKER_WEIGHTS[b.code] for b in brokers])
    bw = bw / bw.sum()
    wts = {k: v for k, v in cfg.break_weights.items()
           if cfg.include_held_out_break_type or k != cfg.held_out_break_type}
    btypes, bprob = list(wts), np.array(list(wts.values())) / sum(wts.values())
    acct_w = 1.0 / np.arange(1, cfg.n_accounts + 1) ** 0.8
    acct_w = rng.permutation(acct_w / acct_w.sum())
    pop = inst["popularity"].to_numpy()
    price = inst["start_price"].to_numpy().astype(float).copy()
    vol = inst["daily_vol"].to_numpy()
    days = business_days_between(date.fromisoformat(cfg.start), cfg.n_days, "UK")

    ours_rows, theirs_rows, key_rows = [], [], []
    tid = 0
    used_refs: set[str] = set()

    for day in days:
        price *= np.exp(rng.normal(0, vol) - 0.5 * vol ** 2)
        off = uk_utc_offset(day)
        target = int(rng.poisson(cfg.trades_per_day))
        made = 0
        while made < target:
            batch = 400
            ii = rng.choice(n_inst, size=batch, p=pop)
            aa = rng.choice(cfg.n_accounts, size=batch, p=acct_w) + 1
            ss = rng.choice(["B", "S"], size=batch)
            bb = rng.choice(len(brokers), size=batch, p=bw)
            kk = np.minimum(rng.geometric(0.5, size=batch), 8)
            for i, acct, side, bi, k in zip(ii, aa, ss, bb, kk):
                if made >= target:
                    break
                row = inst.iloc[i]
                qccy, venue = row["quote_ccy"], row["venue"]
                cal = calendar_for_venue(venue)
                if not is_business_day(day, cal):
                    continue
                b = brokers[bi]
                med = 2000 if qccy == "GBX" else 400
                qty = int(max(k, rng.lognormal(np.log(med), 1.0)))
                qty = int(round(qty, -1)) if qty > 200 else qty
                if k == 1:
                    parts = [qty]
                else:
                    w = rng.dirichlet(np.ones(k))
                    parts = np.maximum(1, np.floor(w * qty)).astype(int)
                    parts[-1] = max(1, qty - parts[:-1].sum())
                    parts = [int(p) for p in parts]
                while True:
                    ref = f"CL{int(rng.integers(10**6, 10**7))}"
                    if ref not in used_refs:
                        used_refs.add(ref)
                        break
                order_ref = f"ORD{int(rng.integers(10**6, 10**7))}"
                base_px = price[i] * np.exp(rng.normal(0, 0.004))
                t_local = datetime.combine(day, datetime.min.time()) + timedelta(
                    seconds=float(rng.uniform(8 * 3600, 16 * 3600 + 20 * 60)))
                t_utc = t_local - timedelta(hours=off)
                settle = add_business_days(day, cfg.settlement_cycle, cal)
                for q in parts:
                    tid += 1
                    made += 1
                    t_utc = t_utc + timedelta(seconds=float(rng.exponential(90)) + 1)
                    qpx = _round_tick(base_px * np.exp(rng.normal(0, 0.0006)), qccy)
                    major = qpx / 100 if qccy == "GBX" else qpx
                    gross = round(q * major, 2)
                    true = dict(tid=tid, isin=row["isin"], ticker=row["ticker"], venue=venue,
                                qccy=qccy, account=int(acct), side=side, broker=b, qty=q,
                                qpx=qpx, gross=gross, trade_date=day, settle=settle,
                                t_utc=t_utc, client_ref=ref, order_ref=order_ref, cal=cal,
                                held_out_broker=b.held_out)
                    _emit(true, row, cfg, rng, ids, btypes, bprob, ours_rows, theirs_rows,
                          key_rows)

    return _write(cfg, out_root, inst, ours_rows, theirs_rows, key_rows)


def _emit(t, inst_row, cfg, rng, ids, btypes, bprob, ours_rows, theirs_rows, key_rows):
    b = t["broker"]
    btype = str(rng.choice(btypes, p=bprob)) if rng.random() < cfg.break_rate else ""
    detail = ""
    ours = dict(record_id=ids.new("T", 7), client_ref=t["client_ref"], broker_code=b.code,
                broker_name=b.our_name, account=f"ACC{t['account']:04d}", isin=t["isin"],
                ticker=t["ticker"], side=t["side"], quantity=t["qty"], price=t["qpx"],
                ccy=t["qccy"], gross=t["gross"], commission=_fee(t["gross"], b.comm_bps, b.min_fee),
                trade_date=t["trade_date"], settle_date=t["settle"], exec_time=t["t_utc"])

    # --- the broker's view, starting from the truth ---
    q_t, px_t, acct_t = t["qty"], t["qpx"], t["account"]
    td_t, sd_t = t["trade_date"], t["settle"]
    fee_mult, fee_add = 1.0, 0.0
    make_ours, make_theirs, dup_theirs, dup_ours = True, True, False, False
    if btype == "Price":
        s = rng.choice([-1, 1]) * rng.uniform(0.003, 0.03)
        px_t = _round_tick(px_t * (1 + s), t["qccy"])
        detail = f"price {t['qpx']} vs {px_t} ({s:+.2%})"
    elif btype == "Quantity":
        q_t, how = _bad_quantity(q_t, rng)
        detail = f"quantity {t['qty']} vs {q_t} ({how})"
    elif btype == "Fee":
        if rng.random() < 0.7:
            fee_mult = float(rng.uniform(1.6, 3.0))
            detail = f"commission x{fee_mult:.2f}"
        else:
            fee_add = 25.0
            detail = "commission +25.00"
    elif btype == "Date":
        if rng.random() < 0.7:
            n = int(rng.choice([-1, 1]))
            sd_t = add_business_days(sd_t, n, t["cal"])
            detail = f"settlement date {t['settle']} vs {sd_t}"
        else:
            td_t = add_business_days(td_t, -1, t["cal"])
            sd_t = add_business_days(sd_t, -1, t["cal"])
            detail = f"trade date {t['trade_date']} vs {td_t}"
    elif btype == "Account":
        while acct_t == t["account"]:
            acct_t = int(rng.integers(1, cfg.n_accounts + 1))
        detail = f"account {t['account']} vs {acct_t}"
    elif btype == "Missing":
        if rng.random() < 0.6:
            make_theirs, detail = False, "no confirmation from the broker"
        else:
            make_ours, detail = False, "trade not booked in our blotter"
    elif btype == "Duplicate":
        if rng.random() < 0.7:
            dup_theirs, detail = True, "broker sent the confirmation twice"
        else:
            dup_ours, detail = True, "trade booked twice in our blotter"

    lookalike = []
    if t["qccy"] == "GBX":
        if b.gbx_mode == "pence":
            rep, ccy, dp = px_t, "GBX", b.price_dp
            if cfg.pence_mislabel and rng.random() < b.mislabel:
                ccy = "GBP"
                lookalike.append("pence_mislabel")
        else:
            rep, ccy, dp = px_t / 100, "GBP", b.price_dp
    else:
        rep, ccy, dp = px_t, "EUR", b.price_dp
    if cfg.price_rounding:
        if round(rep, dp) != round(rep, 6):
            lookalike.append("rounding")
        rep = round(rep, dp)
    else:
        dp = 6
    major_t = px_t / 100 if t["qccy"] == "GBX" else px_t
    gross_t = round(q_t * major_t, 2)
    comm_t = round(_fee(gross_t, b.comm_bps, b.min_fee) * fee_mult + fee_add, 2)
    if not btype and rng.random() < cfg.fee_booked_next_day:
        comm_t = 0.0
        lookalike.append("fee_next_day")
    acct_str = b.acct_fmt.format(n=acct_t) if cfg.account_formats else f"ACC{acct_t:04d}"
    ref = t["client_ref"] if (not cfg.missing_client_ref or rng.random() < b.echo_ref) else ""
    if ref and b.layout == "CSV_B":
        ref = "cl-" + ref[2:]
    if not ref:
        lookalike.append("no_ref")
    t_rep = t["t_utc"] + timedelta(seconds=float(rng.uniform(0, b.latency_s)))
    if cfg.timezone_conventions and b.time_conv != "UTC":
        shift = uk_utc_offset(t["trade_date"]) + (1 if b.time_conv == "CET" else 0)
        if shift:
            t_rep += timedelta(hours=shift)
            lookalike.append("clock_offset")
    prefix = {"FIX": "EX", "CSV_A": "R", "CSV_B": "CF"}[b.layout]
    theirs = dict(record_id=ids.new(prefix), order_ref=t["order_ref"], client_ref=ref,
                  account=acct_str, ticker=t["ticker"], isin=t["isin"], side=t["side"],
                  quantity=q_t, price=rep, dp=dp, ccy=ccy, commission=comm_t, gross=gross_t,
                  trade_date=td_t, settle_date=sd_t, exec_time=t_rep, venue=t["venue"],
                  desc=describe(inst_row, rng), broker_code=b.code)

    common = dict(true_trade_id=t["tid"], break_type=btype,
                  reason_code=REASON_CODE.get(btype, ""), break_detail=detail,
                  broker_code=b.code, held_out_broker=t["held_out_broker"])
    if make_ours:
        ours_rows.append(ours)
        key_rows.append(dict(record_id=ours["record_id"], source="ours", copy="original",
                             lookalike="", **common))
        if dup_ours:
            o2 = dict(ours, record_id=ids.new("T", 7))
            ours_rows.append(o2)
            key_rows.append(dict(record_id=o2["record_id"], source="ours", copy="duplicate",
                                 lookalike="", **common))
    if make_theirs:
        theirs_rows.append(theirs)
        key_rows.append(dict(record_id=theirs["record_id"], source="theirs", copy="original",
                             lookalike=";".join(lookalike), **common))
        if dup_theirs:
            t2 = dict(theirs, record_id=ids.new(prefix),
                      exec_time=theirs["exec_time"] + timedelta(seconds=float(rng.uniform(0, 5))))
            theirs_rows.append(t2)
            key_rows.append(dict(record_id=t2["record_id"], source="theirs", copy="duplicate",
                                 lookalike=";".join(lookalike), **common))


def _write(cfg, out_root, inst, ours_rows, theirs_rows, key_rows) -> dict:
    out = Path(out_root) / cfg.split
    (out / "confirmations").mkdir(parents=True, exist_ok=True)
    for old in (out / "confirmations").glob("*"):
        old.unlink()
    ours_rows.sort(key=lambda r: r["exec_time"])
    formats.write_ours(out / "ours_blotter.csv", ours_rows)
    by_broker: dict[str, list] = {}
    for r in theirs_rows:
        by_broker.setdefault(r["broker_code"], []).append(r)
    layout = {b.code: b for b in BROKERS}
    files = {"ours_blotter.csv": len(ours_rows)}
    for code, rows in sorted(by_broker.items()):
        rows.sort(key=lambda r: r["exec_time"])
        b = layout[code]
        if b.layout == "FIX":
            name = f"{code}_confirmations.fix"
            formats.write_fix(out / "confirmations" / name, rows, sender=code)
        elif b.layout == "CSV_A":
            name = f"{code}_confirmations.csv"
            formats.write_csv_a(out / "confirmations" / name, rows)
        else:
            name = f"{code}_avis_execution.csv"
            formats.write_csv_b(out / "confirmations" / name, rows)
        files[f"confirmations/{name}"] = len(rows)
    key = pd.DataFrame(key_rows)
    # Fixed line ending, so the locked test set has the same checksum on Windows, macOS and Linux.
    key.to_csv(out / "answer_key.csv", index=False, lineterminator="\r\n")
    files["answer_key.csv"] = len(key)

    trades = key.drop_duplicates("true_trade_id")
    lk = key.loc[key.source == "theirs", "lookalike"].str.split(";").explode()
    manifest = {
        "split": cfg.split,
        "config": {k: v for k, v in asdict(cfg).items()},
        "days": sorted({r["trade_date"].isoformat() for r in ours_rows}),
        "true_trades": int(trades.shape[0]),
        "records": {"ours": len(ours_rows), "theirs": len(theirs_rows)},
        "breaks_by_type": trades["break_type"].replace("", "none").value_counts().to_dict(),
        "lookalikes_on_broker_side": lk[lk != ""].value_counts().to_dict(),
        "brokers": sorted(by_broker),
        "files": {name: {"rows": n, "sha256": _sha256(out / name)} for name, n in files.items()},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    return manifest
