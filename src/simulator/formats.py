"""Writers for the file layouts brokers really send. Owner: Yash Petkar (Data).

FIX 4.4 execution reports follow the standard: tag=value pairs split by the SOH byte (01),
with body length (tag 9) and checksum (tag 10) worked out exactly as FIX engines check them.
CSV_A is an English portal export. CSV_B is a continental layout: semicolons, decimal
commas, day/month/year dates, French column names and no ISIN (only the security's name).
"""
from __future__ import annotations

import csv
from pathlib import Path

SOH = "\x01"

CSV_A_HEADER = ["TradeRef", "ClientRef", "Account", "ISIN", "Security", "Side", "Quantity",
                "Price", "Ccy", "GrossAmount", "Commission", "TradeDate", "SettleDate", "ExecTime"]
CSV_B_HEADER = ["Ref courtier", "Votre ref", "Compte", "Libelle", "Sens", "Nominal", "Cours",
                "Devise", "Montant brut", "Frais", "Date operation", "Date valeur", "Heure"]


def fix_message(fields: list[tuple[int, str]], sender: str, seq: int, sending_time: str) -> str:
    head_fields = [(35, "8"), (49, sender), (56, "OURFIRM"), (34, str(seq)), (52, sending_time)]
    body = "".join(f"{t}={v}{SOH}" for t, v in head_fields + fields)
    msg = f"8=FIX.4.4{SOH}9={len(body.encode('ascii'))}{SOH}{body}"
    return f"{msg}10={sum(msg.encode('ascii')) % 256:03d}{SOH}"


def _num(x: float, dp: int, comma: bool = False) -> str:
    s = f"{x:.{dp}f}"
    return s.replace(".", ",") if comma else s


def write_fix(path: Path, rows: list[dict], sender: str) -> None:
    with open(path, "w", encoding="ascii", newline="") as f:
        for seq, r in enumerate(rows, start=1):
            fields = [(37, r["order_ref"]), (17, r["record_id"]), (150, "F"), (39, "2"),
                      (1, r["account"])]
            if r["client_ref"]:
                fields.append((11, r["client_ref"]))
            fields += [(55, r["ticker"]), (48, r["isin"]), (22, "4"),
                       (54, "1" if r["side"] == "B" else "2"),
                       (32, str(int(r["quantity"]))), (31, _num(r["price"], r["dp"])),
                       (15, r["ccy"]), (12, _num(r["commission"], 2)), (13, "3"),
                       (381, _num(r["gross"], 2)),
                       (75, r["trade_date"].strftime("%Y%m%d")),
                       (64, r["settle_date"].strftime("%Y%m%d")),
                       (60, r["exec_time"].strftime("%Y%m%d-%H:%M:%S.%f")[:-3]),
                       (30, r["venue"])]
            sending = r["exec_time"].strftime("%Y%m%d-%H:%M:%S.%f")[:-3]
            f.write(fix_message(fields, sender, seq, sending) + "\n")


def write_csv_a(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(CSV_A_HEADER)
        for r in rows:
            w.writerow([r["record_id"], r["client_ref"], r["account"], r["isin"], r["desc"],
                        "BUY" if r["side"] == "B" else "SELL", int(r["quantity"]),
                        _num(r["price"], r["dp"]), r["ccy"], _num(r["gross"], 2),
                        _num(r["commission"], 2), r["trade_date"].isoformat(),
                        r["settle_date"].isoformat(), r["exec_time"].strftime("%Y-%m-%d %H:%M:%S")])


def write_csv_b(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(CSV_B_HEADER)
        for r in rows:
            w.writerow([r["record_id"], r["client_ref"], r["account"], r["desc"],
                        "A" if r["side"] == "B" else "V", int(r["quantity"]),
                        _num(r["price"], r["dp"], True), r["ccy"], _num(r["gross"], 2, True),
                        _num(r["commission"], 2, True), r["trade_date"].strftime("%d/%m/%Y"),
                        r["settle_date"].strftime("%d/%m/%Y"), r["exec_time"].strftime("%H:%M:%S")])


OURS_HEADER = ["TradeID", "OrderID", "BrokerCode", "BrokerName", "Account", "ISIN", "Ticker",
               "Side", "Quantity", "Price", "Currency", "GrossAmount", "Commission",
               "TradeDate", "SettleDate", "ExecTimeUTC"]


def write_ours(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(OURS_HEADER)
        for r in rows:
            w.writerow([r["record_id"], r["client_ref"], r["broker_code"], r["broker_name"],
                        r["account"], r["isin"], r["ticker"], r["side"], int(r["quantity"]),
                        f"{r['price']:.4f}", r["ccy"], f"{r['gross']:.2f}",
                        f"{r['commission']:.2f}", r["trade_date"].isoformat(),
                        r["settle_date"].isoformat(),
                        r["exec_time"].strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]])
