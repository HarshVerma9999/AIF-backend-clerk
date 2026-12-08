"""Readers: every file layout in, one record format out. Owner: Yash Petkar (file formats).

Plain code, no AI: structured formats are parsed, never guessed. A FIX message whose
body length or checksum is wrong is rejected and counted, exactly as a FIX engine would.
Pence (GBX) become pounds here, using only the currency the file itself states.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.common.contracts import RECORD_COLUMNS

SOH = "\x01"


def _pence_to_pounds(df: pd.DataFrame) -> pd.DataFrame:
    gbx = df["currency"] == "GBX"
    df.loc[gbx, "price"] = df.loc[gbx, "price"] / 100
    df.loc[gbx, "currency"] = "GBP"
    return df


def _finish(df: pd.DataFrame, source: str, file_name: str) -> pd.DataFrame:
    df["source"] = source
    df["file_name"] = file_name
    for c in RECORD_COLUMNS:
        if c not in df.columns:
            df[c] = ""
    for c in ["quantity", "price", "gross_amount", "commission"]:
        df[c] = df[c].astype(float)
    for c in ["record_id", "account", "isin", "ticker", "instrument_desc", "client_ref"]:
        df[c] = df[c].fillna("").astype(str)
    return _pence_to_pounds(df)[RECORD_COLUMNS]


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
