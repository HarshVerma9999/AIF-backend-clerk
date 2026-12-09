"""Readers: every file layout in, one record format out. Owner: Yash Petkar (file formats).

Plain code, no AI: structured formats are parsed, never guessed. A FIX message whose
body length or checksum is wrong is rejected and counted, exactly as a FIX engine would.
Pence (GBX) become pounds here, using only the currency the file itself states.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.common.contracts import RECORD_COLUMNS, STAGE3_COLUMNS

SOH = "\x01"


def _pence_to_pounds(df: pd.DataFrame) -> pd.DataFrame:
    gbx = df["currency"] == "GBX"
    df.loc[gbx, "price"] = df.loc[gbx, "price"] / 100
    df.loc[gbx, "currency"] = "GBP"
    return df


def _finish(df: pd.DataFrame, source: str, file_name: str, extra: list[str] | None = None) -> pd.DataFrame:
    extra = extra or []
    df["source"] = source
    df["file_name"] = file_name
    for c in RECORD_COLUMNS + extra:
        if c not in df.columns:
            df[c] = ""
    for c in ["quantity", "price", "gross_amount", "commission"]:
        df[c] = df[c].astype(float)
    for c in ["record_id", "account", "isin", "ticker", "instrument_desc", "client_ref"]:
        df[c] = df[c].fillna("").astype(str)
    return _pence_to_pounds(df)[RECORD_COLUMNS + extra]


def read_ours(path: Path) -> pd.DataFrame:
    raw = pd.read_csv(path, dtype=str)
    df = pd.DataFrame({
        "record_id": raw["TradeID"], "client_ref": raw["OrderID"], "broker_code": raw["BrokerCode"],
        "account": raw["Account"], "isin": raw["ISIN"], "ticker": raw["Ticker"],
        "side": raw["Side"], "quantity": raw["Quantity"], "price": raw["Price"],
        "currency": raw["Currency"], "gross_amount": raw["GrossAmount"],
        "commission": raw["Commission"],
        "trade_date": pd.to_datetime(raw["TradeDate"]).dt.date,
        "settle_date": pd.to_datetime(raw["SettleDate"]).dt.date,
        "exec_time": pd.to_datetime(raw["ExecTimeUTC"]),
    })
    return _finish(df, "ours", path.name)


def check_fix(msg: str) -> bool:
    """Body length (tag 9) and checksum (tag 10), as every FIX engine checks them."""
    try:
        start = msg.index(SOH, msg.index(SOH + "9=") + 1) + 1
        end = msg.rindex(SOH + "10=") + 1
        tags = dict(f.split("=", 1) for f in msg.split(SOH) if f)
        return (end - start == int(tags["9"])
                and sum(msg[:end].encode("ascii")) % 256 == int(tags["10"]))
    except (ValueError, KeyError):
        return False


def read_fix(path: Path, broker_code: str) -> tuple[pd.DataFrame, int]:
    rows, rejected = [], 0
    for line in path.read_text(encoding="ascii").splitlines():
        if not line:
            continue
        if not check_fix(line):
            rejected += 1
            continue
        t = dict(f.split("=", 1) for f in line.split(SOH) if f)
        rows.append({
            "record_id": t["17"], "client_ref": t.get("11", ""), "account": t["1"],
            "isin": t.get("48", ""), "ticker": t.get("55", ""),
            "side": {"1": "B", "2": "S"}[t["54"]], "quantity": t["32"], "price": t["31"],
            "currency": t["15"], "gross_amount": t["381"], "commission": t.get("12", "0"),
            "trade_date": t["75"], "settle_date": t["64"], "exec_time": t["60"],
        })
    df = pd.DataFrame(rows)
    df["broker_code"] = broker_code
    df["trade_date"] = pd.to_datetime(df["trade_date"], format="%Y%m%d").dt.date
    df["settle_date"] = pd.to_datetime(df["settle_date"], format="%Y%m%d").dt.date
    df["exec_time"] = pd.to_datetime(df["exec_time"], format="%Y%m%d-%H:%M:%S.%f")
    return _finish(df, "theirs", path.name), rejected


def read_csv_a(path: Path, broker_code: str) -> pd.DataFrame:
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    df = pd.DataFrame({
        "record_id": raw["TradeRef"], "client_ref": raw["ClientRef"], "account": raw["Account"],
        "isin": raw["ISIN"], "instrument_desc": raw["Security"],
        "side": raw["Side"].map({"BUY": "B", "SELL": "S"}), "quantity": raw["Quantity"],
        "price": raw["Price"], "currency": raw["Ccy"], "gross_amount": raw["GrossAmount"],
        "commission": raw["Commission"],
        "trade_date": pd.to_datetime(raw["TradeDate"]).dt.date,
        "settle_date": pd.to_datetime(raw["SettleDate"]).dt.date,
        "exec_time": pd.to_datetime(raw["ExecTime"]),
    })
    df["broker_code"] = broker_code
    return _finish(df, "theirs", path.name)


def read_csv_b(path: Path, broker_code: str) -> pd.DataFrame:
    raw = pd.read_csv(path, dtype=str, sep=";", keep_default_na=False)
    num = lambda s: s.str.replace(",", ".", regex=False)  # noqa: E731  decimal comma
    td = pd.to_datetime(raw["Date operation"], format="%d/%m/%Y")
    df = pd.DataFrame({
        "record_id": raw["Ref courtier"], "client_ref": raw["Votre ref"], "account": raw["Compte"],
        "isin": "", "instrument_desc": raw["Libelle"],
        "side": raw["Sens"].map({"A": "B", "V": "S"}), "quantity": raw["Nominal"],
        "price": num(raw["Cours"]), "currency": raw["Devise"],
        "gross_amount": num(raw["Montant brut"]), "commission": num(raw["Frais"]),
        "trade_date": td.dt.date,
        "settle_date": pd.to_datetime(raw["Date valeur"], format="%d/%m/%Y").dt.date,
        "exec_time": td + pd.to_timedelta(raw["Heure"]),
    })
    df["broker_code"] = broker_code
    return _finish(df, "theirs", path.name)


def read_split(split_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame, list[dict]]:
    """Read our blotter and every broker file in a split folder. Never opens answer_key.csv."""
    split_dir = Path(split_dir)
    ours = read_ours(split_dir / "ours_blotter.csv")
    parts, report = [], [{"file": "ours_blotter.csv", "layout": "blotter CSV",
                          "rows": len(ours), "rejected": 0}]
    for path in sorted((split_dir / "confirmations").glob("*")):
        code = path.name.split("_")[0]
        if path.suffix == ".fix":
            df, rej = read_fix(path, code)
            layout = "FIX 4.4"
        elif "avis" in path.name:
            df, rej, layout = read_csv_b(path, code), 0, "CSV_B (continental)"
        else:
            df, rej, layout = read_csv_a(path, code), 0, "CSV_A (portal export)"
        parts.append(df)
        report.append({"file": path.name, "layout": layout, "rows": len(df), "rejected": rej})
    return ours, pd.concat(parts, ignore_index=True), report


# ---------------- Stage 3: the confirmation-note generator's files ----------------
# One row per fill. Our side is internal/fills.csv; the counterparty's side is
# counterparty/fills.csv plus its notes in counterparty/notes.csv. The answer key lives in
# key/, which this reader never opens: labels come only through src.scorecard.labels.

_SIDE = {"BUY": "B", "SELL": "S"}
_STAGE3_MONEY = ["consideration_signed", "venue_fee", "transaction_tax_amount", "regulatory_levy_amount"]


def _utc_naive(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, utc=True).dt.tz_localize(None)


def _stage3_common(raw: pd.DataFrame, record_id: str) -> pd.DataFrame:
    df = pd.DataFrame({
        "record_id": raw[record_id], "broker_code": raw["counterparty_id"], "account": raw["account_ref"],
        "isin": raw["isin"], "instrument_desc": raw["instrument_name"], "side": raw["side"].map(_SIDE),
        "quantity": raw["quantity"], "price": raw["price"], "currency": raw["price_currency"],
        "gross_amount": pd.to_numeric(raw["gross_consideration_signed"]).abs(),
        "commission": raw["commission_amount"],
        "trade_date": pd.to_datetime(raw["trade_date"]).dt.date,
        "settle_date": pd.to_datetime(raw["intended_settlement_date"]).dt.date,
        "exec_time": _utc_naive(raw["execution_time_utc"]), "client_ref": raw["order_id"],
        "consideration_signed": raw["gross_consideration_signed"],
    })
    for c in STAGE3_COLUMNS:
        if c in raw.columns and c not in df.columns:
            df[c] = raw[c]
    return df


def _stage3_finish(df: pd.DataFrame, source: str, file_name: str) -> pd.DataFrame:
    out = _finish(df, source, file_name, STAGE3_COLUMNS)
    for c in _STAGE3_MONEY:
        out[c] = pd.to_numeric(out[c].replace("", None))
    out["fill_seq"] = pd.to_numeric(out["fill_seq"]).astype("Int64")
    return out


def read_stage3(run_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, list[dict]]:
    """Our fills, the counterparty's fills and notes, in the shared record format.

    Returns (ours, theirs, notes, report). A price the counterparty printed in minor units
    (price_unit MINOR, i.e. GBX) becomes major units; the printed unit stays in `price_unit`.
    Never opens key/.
    """
    run_dir = Path(run_dir)
    raw_o = pd.read_csv(run_dir / "internal" / "fills.csv", dtype=str, keep_default_na=False)
    ours = _stage3_common(raw_o, "internal_record_id")
    ours["price_unit"] = "MAJOR"
    ours = _stage3_finish(ours, "ours", "internal/fills.csv")

    raw_t = pd.read_csv(run_dir / "counterparty" / "fills.csv", dtype=str, keep_default_na=False)
    theirs = _stage3_common(raw_t, "cpty_record_id")
    minor = raw_t["price_unit"] == "MINOR"
    theirs["price"] = pd.to_numeric(theirs["price"])
    theirs.loc[minor, "price"] = theirs.loc[minor, "price"] / 100
    theirs = _stage3_finish(theirs, "theirs", "counterparty/fills.csv")

    notes = pd.read_csv(run_dir / "counterparty" / "notes.csv", dtype=str, keep_default_na=False)
    for c in [c for c in notes.columns if c.startswith("note_") and c not in ("note_id", "note_issue_date")]:
        notes[c] = pd.to_numeric(notes[c])
    for c in ["trade_date", "note_issue_date"]:
        notes[c] = pd.to_datetime(notes[c]).dt.date

    report = [{"file": "internal/fills.csv", "layout": "Stage 3 internal CSV", "rows": len(ours), "rejected": 0},
              {"file": "counterparty/fills.csv", "layout": "Stage 3 counterparty CSV", "rows": len(theirs),
               "rejected": 0},
              {"file": "counterparty/notes.csv", "layout": "Stage 3 notes CSV", "rows": len(notes), "rejected": 0}]
    return ours, theirs, notes, report
