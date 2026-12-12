"""Four partner payout-report layouts (R1-R4), written as CSV.

Each partner sends one file per payout day in its own layout. Layouts differ in separator, line ending,
byte-order mark, header names, column order, date format, decimal and thousands marks, how the
beneficiary's name is written, the status word, and whether the partner's fee is on each line.
All amounts are positive; the file's currency column names the payout currency.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

FIELDS = ("partner_ref", "our_ref", "payout_date", "beneficiary_name", "beneficiary_account", "beneficiary_bank",
          "aed_amount", "fx_rate", "payout_amount", "payout_ccy", "partner_fee", "status", "batch_ref")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


@dataclass(frozen=True)
class Layout:
    sep: str
    newline: str
    bom: bool
    date_fmt: str       # strftime codes; %b is always English (written by hand, not by the locale)
    decimal: str
    thousands: str
    name_style: str     # "upper", "as_is" or "last_first"
    status: str
    columns: tuple      # ((field, header), ...) in file order

    def has(self, field: str) -> bool:
        return any(f == field for f, _ in self.columns)


LAYOUTS = {
    "R1": Layout(",", "\n", False, "%Y-%m-%d", ".", "", "upper", "PAID", (
        ("partner_ref", "TXN_ID"), ("our_ref", "REMITTER_REF"), ("payout_date", "PAYOUT_DATE"),
        ("beneficiary_name", "BENE_NAME"), ("beneficiary_account", "BENE_ACCOUNT"), ("beneficiary_bank", "BENE_IFSC"),
        ("aed_amount", "SOURCE_AMT_AED"), ("fx_rate", "FX_RATE"), ("payout_amount", "PAYOUT_AMT"),
        ("payout_ccy", "PAYOUT_CCY"), ("partner_fee", "CHARGES"), ("status", "STATUS"),
        ("batch_ref", "SETTLEMENT_BATCH"))),
    "R2": Layout(";", "\r\n", False, "%d/%m/%Y", ",", ".", "as_is", "Paid", (
        ("partner_ref", "Transaction No"), ("our_ref", "Sender Reference"), ("payout_date", "Paid Date"),
        ("beneficiary_name", "Beneficiary Name"), ("beneficiary_account", "Beneficiary IBAN"),
        ("aed_amount", "Amount AED"), ("fx_rate", "Rate"), ("payout_amount", "Amount Paid"),
        ("payout_ccy", "Currency"), ("partner_fee", "Commission"), ("status", "Status"), ("batch_ref", "Batch No"))),
    "R3": Layout(",", "\r\n", True, "%m/%d/%Y", ".", ",", "last_first", "CREDITED", (
        ("our_ref", "Reference No."), ("partner_ref", "Partner Ref"), ("payout_date", "Date Credited"),
        ("beneficiary_name", "Receiver"), ("beneficiary_account", "Account Number"), ("beneficiary_bank", "Bank Code"),
        ("aed_amount", "Principal (AED)"), ("fx_rate", "Conversion Rate"), ("payout_amount", "Amount Credited"),
        ("payout_ccy", "Currency"), ("status", "Status"), ("batch_ref", "Settlement Ref"))),
    "R4": Layout(",", "\n", False, "%d-%b-%Y", ".", "", "upper", "COMPLETED", (
        ("partner_ref", "payout_id"), ("our_ref", "client_reference"), ("payout_date", "value_date"),
        ("beneficiary_name", "beneficiary"), ("beneficiary_account", "iban"), ("aed_amount", "send_amount"),
        ("fx_rate", "exchange_rate"), ("payout_amount", "receive_amount"), ("payout_ccy", "receive_currency"),
        ("partner_fee", "fee"), ("status", "status"), ("batch_ref", "batch"))),
}


def fmt_date(d: date, lay: Layout) -> str:
    return d.strftime(lay.date_fmt.replace("%b", MONTHS[d.month - 1]))


def fmt_minor(minor: int, lay: Layout) -> str:
    """A positive amount in minor units, with the layout's thousands and decimal marks."""
    whole, cents = divmod(int(minor), 100)
    digits = f"{whole:,}".replace(",", lay.thousands)
    return f"{digits}{lay.decimal}{cents:02d}"


def fmt_rate(rate_e6: int, dp: int, lay: Layout) -> str:
    """A rate held in 1e-6 units, printed with dp decimals (it is already rounded to dp)."""
    text = f"{Decimal(int(rate_e6)) / 1_000_000:.{dp}f}"
    return text.replace(".", lay.decimal)


def fmt_name(name: tuple, lay: Layout) -> str:
    first, middle, last = name
    if lay.name_style == "last_first":
        return f"{last}, {' '.join(x for x in (first, middle) if x)}"
    text = " ".join(x for x in (first, middle, last) if x)
    return text.upper() if lay.name_style == "upper" else text


def render(lay: Layout, rows: list[dict]) -> bytes:
    """One partner report file. rows carry the partner's view of each payout."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=lay.sep, lineterminator=lay.newline, quoting=csv.QUOTE_MINIMAL)
    w.writerow([h for _, h in lay.columns])
    for r in rows:
        values = dict(
            partner_ref=r["partner_ref"], our_ref=r["our_ref"], payout_date=fmt_date(r["payout_date"], lay),
            beneficiary_name=fmt_name(r["name"], lay), beneficiary_account=r["account"], beneficiary_bank=r["bank"],
            aed_amount=fmt_minor(r["aed_minor"], lay), fx_rate=fmt_rate(r["rate_shown_e6"], r["rate_dp"], lay),
            payout_amount=fmt_minor(r["payout_minor"], lay), payout_ccy=r["payout_ccy"],
            partner_fee="" if r["fee_minor"] is None else fmt_minor(r["fee_minor"], lay),
            status=lay.status, batch_ref=r["batch_ref"])
        w.writerow([values[f] for f, _ in lay.columns])
    text = ("\ufeff" if lay.bom else "") + buf.getvalue()
    return text.encode("utf-8")
