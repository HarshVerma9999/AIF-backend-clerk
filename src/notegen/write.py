"""Write one run: internal/, counterparty/, pdf/, key/ (answer key, kept apart) and manifest.json."""
from __future__ import annotations

import hashlib
import json
import shutil
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd

from .config import CONFIG, Config
from .layouts import render

INTERNAL_COLS = ["internal_record_id", "trade_id", "order_id", "fill_seq", "venue_trade_id", "client_id",
                 "counterparty_id", "account_ref", "isin", "instrument_name", "instrument_type", "issuer_country",
                 "venue_mic", "trade_date", "order_time_utc", "execution_time_utc", "order_type", "side", "quantity",
                 "price", "price_currency", "settlement_currency", "gross_consideration_signed", "commission_amount",
                 "venue_fee", "transaction_tax_type", "transaction_tax_rate", "transaction_tax_amount",
                 "regulatory_levy_amount", "trading_capacity", "own_group_counterparty", "fx_rate",
                 "intended_settlement_date", "settlement_cycle", "settlement_instruction_ref", "place_of_settlement",
                 "deliverer_participant_id", "receiver_participant_id"]
CPTY_COLS = ["cpty_record_id", "note_id", "counterparty_id", "cpty_trade_ref", "order_id", "fill_seq", "venue_trade_id",
             "account_ref", "isin", "instrument_name", "venue_mic", "trade_date", "order_time_utc",
             "execution_time_utc", "order_type", "side", "quantity", "price", "price_unit", "price_currency",
             "settlement_currency", "gross_consideration_signed", "commission_amount", "venue_fee",
             "transaction_tax_type", "trading_capacity", "own_group_counterparty", "fx_rate",
             "intended_settlement_date", "settlement_instruction_ref", "place_of_settlement",
             "deliverer_participant_id", "receiver_participant_id", "ccp_name", "remarks"]
NOTE_COLS = ["note_id", "counterparty_id", "issuer_name", "issuer_lei", "issuer_regulatory_id", "recipient_name",
             "recipient_lei", "account_ref", "trade_date", "note_issue_date", "settlement_currency",
             "note_gross_signed", "note_commission_total", "note_venue_fee_total", "note_tax_total", "note_levy_total",
             "note_net_settlement_amount_signed", "vat_treatment"]
KEY_COLS = ["record_id", "source", "trade_id", "fill_seq", "copy", "pair_record_id", "same_trade", "note_id",
            "break_type", "break_field", "harmless_diff_types", "split", "counterparty_id"]
# Written only on the medium and hard profiles (key/difficulty_key.csv): the look-alike groups made by
# switches (e) and (f), and how far each counterparty time was moved by switch (d).
DIFFICULTY_KEY_COLS = ["record_id", "source", "split", "equal_fill_group", "repeat_group", "time_shift_seconds",
                       "order_time_shift_seconds"]


def _m(minor) -> str:
    return f"{Decimal(int(minor)) / 100:.2f}"


def _ts(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s).dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _money(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["gross_consideration_signed"] = df.cons_signed.map(_m)
    df["commission_amount"] = df.commission_minor.map(_m)
    df["venue_fee"] = df.venue_fee_minor.map(_m)
    for c in ("order_time_utc", "execution_time_utc"):
        df[c] = _ts(df[c])
    return df


def write_run(out: Path, cfg: Config, internal, cpty, notes, key, n_pdfs: int, rng: np.random.Generator, meta: dict):
    if out.exists():
        shutil.rmtree(out)
    for sub in ("internal", "counterparty", "pdf", "key"):
        (out / sub).mkdir(parents=True)

    i = _money(internal)
    i["price"] = i.price_e4.map(lambda p: f"{Decimal(int(p)) / 10_000:.4f}")
    i["transaction_tax_amount"] = i.transaction_tax_minor.map(_m)
    i["regulatory_levy_amount"] = i.levy_minor.map(_m)
    i.sort_values(["trade_id", "fill_seq", "copy"])[INTERNAL_COLS].to_csv(out / "internal" / "fills.csv", index=False, lineterminator="\n")

    c = _money(cpty)
    c["price"] = c.price_text
    c["ccp_name"] = ""
    c["remarks"] = ""
    c.sort_values("cpty_record_id")[CPTY_COLS].to_csv(out / "counterparty" / "fills.csv", index=False, lineterminator="\n")

    nn = notes.copy()
    for col in ("note_gross_signed", "note_commission_total", "note_venue_fee_total", "note_tax_total",
                "note_levy_total", "note_net_settlement_amount_signed"):
        nn[col] = nn[col].map(_m)
    nn[NOTE_COLS].to_csv(out / "counterparty" / "notes.csv", index=False, lineterminator="\n")

    key.sort_values(["source", "record_id"])[KEY_COLS].to_csv(out / "key" / "answer_key.csv", index=False, lineterminator="\n")
    notes[["note_id", "layout_id", "split", "rounding_gap"]].to_csv(out / "key" / "note_key.csv", index=False, lineterminator="\n")
    if cfg.diff.on:
        key.sort_values(["source", "record_id"])[DIFFICULTY_KEY_COLS].to_csv(out / "key" / "difficulty_key.csv",
                                                                             index=False, lineterminator="\n")

    # PDFs: one note per layout first, so every layout is exercised, then a random sample.
    chosen = list(notes.groupby("layout_id").head(1).index)
    rest = notes.index.difference(chosen).to_numpy()
    chosen += list(rng.choice(rest, size=max(0, min(n_pdfs - len(chosen), len(rest))), replace=False))
    chosen = sorted(chosen)[:n_pdfs]
    by_note = cpty.groupby("note_id").indices
    manifest_rows = []
    for ix in chosen:
        note = notes.loc[ix]
        cp = cfg.counterparties[note.counterparty_id]
        render(out / "pdf" / f"{note.note_id}.pdf", note, cpty.iloc[by_note[note.note_id]], cp, cp.omit_optional)
        manifest_rows.append(dict(note_id=note.note_id, file=f"{note.note_id}.pdf"))   # layout only in key/note_key.csv
    pd.DataFrame(manifest_rows).to_csv(out / "pdf" / "manifest.csv", index=False, lineterminator="\n")

    files = {str(p.relative_to(out)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(out.rglob("*")) if p.is_file()}
    manifest = dict(meta, config_sha256=hashlib.sha256(CONFIG.read_bytes()).hexdigest(), files=files)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    return manifest
