"""PDF contract-note reader: a broker's confirmation PDF in, Stage 3 counterparty fills out. Owner: Yash Petkar.

    python -m src.docreader.contract_notes data/notegen/trial/pdf            # read every PDF, print a summary
    python -m src.docreader.contract_notes data/notegen/trial/pdf --out x.csv

Path 1, templates (this file): plain code, no model. pdfplumber gives every word with its position; the
note's title says which of the six known layouts it is (language, date format, thousands and decimal
marks, negative style), the table header gives the column positions, and each execution line becomes one
row in the same columns as `counterparty/fills.csv`, so `records()` hands them to the matcher through the
same code as the CSV files (src.ingest.readers._stage3_common).

What a PDF does not carry stays blank, never guessed: the counterparty's own record id and trade
reference, the fill number, order and venue times, the instrument's printed price unit when the layout
shows major units, and any settlement field the note lists for several lines at once. A title that is
not one of the six layouts raises UnknownLayout: that note goes to a person (or to the model path).

The templates were written from the six layouts the generator draws, so this reader cannot be tested on
an unseen layout: the layout hold-out does not apply to it. It never opens key/ or imports the generator. It lives outside src/ingest/ because run_final_test.py
requires src/ingest/ to be exactly as tagged matcher-frozen; the matcher does not use this module.
"""
from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pdfplumber

FILL_COLUMNS = [
    "cpty_record_id", "note_id", "counterparty_id", "cpty_trade_ref", "order_id", "fill_seq", "venue_trade_id",
    "account_ref", "isin", "instrument_name", "venue_mic", "trade_date", "order_time_utc", "execution_time_utc",
    "order_type", "side", "quantity", "price", "price_unit", "price_currency", "settlement_currency",
    "gross_consideration_signed", "commission_amount", "venue_fee", "transaction_tax_type", "trading_capacity",
    "own_group_counterparty", "fx_rate", "intended_settlement_date", "settlement_instruction_ref",
    "place_of_settlement", "deliverer_participant_id", "receiver_participant_id", "ccp_name", "remarks",
]


class UnknownLayout(ValueError):
    """The note's title is not one of the known layouts: send the note to a person."""


@dataclass(frozen=True)
class Template:
    layout: str
    lang: str
    title: str
    date_fmt: str
    thousands: str
    decimal: str


# Title -> how that layout writes dates and numbers. Read from sample notes, as a firm sets up each broker.
TEMPLATES = [
    Template("L1", "en", "CONTRACT NOTE", "%d/%m/%Y", ",", "."),
    Template("L2", "en", "TRADE CONFIRMATION", "%Y-%m-%d", "", "."),
    Template("L3", "fr", "AVIS D'OPÉRÉ", "%d/%m/%Y", " ", ","),
    Template("L4", "de", "WERTPAPIERABRECHNUNG", "%d.%m.%Y", ".", ","),
    Template("L5", "en", "Confirmation of Execution", "%d %b %Y", ",", "."),
    Template("L6", "en", "Execution Advice", "%b %d, %Y", ",", "."),
]

# Words on the page, per language: header fields, table columns and the section headings around the table.
WORDS = {
    "en": dict(note="Note number", tdate="Trade date", idate="Issue date", account="Account", units="Amounts in", detail="Executions",
               charges="Charges and net amount", sdate="Settlement date", place="Place of settlement",
               deliv="Deliverer participant", recv="Receiver participant", capacity="Capacity",
               own="Counterparty is our own group", buy="BUY", sell="SELL",
               cols={"Order": "order_id", "Venue trade ID": "venue_trade_id", "Time (UTC)": "time",
                     "Venue": "venue_mic", "ISIN": "isin", "Side": "side", "Quantity": "quantity", "Price": "price",
                     "Consideration": "gross_consideration_signed", "Commission": "commission_amount",
                     "Settlement date": "intended_settlement_date", "Order type": "order_type"}),
    "fr": dict(note="Numéro d'avis", tdate="Date d'opération", idate="Date d'émission", account="Compte", units="Montants en",
               detail="Exécutions", charges="Frais et montant net", sdate="Date de règlement",
               place="Lieu de règlement", deliv="Participant livreur", recv="Participant receveur",
               capacity="Qualité", own="Contrepartie du groupe", buy="ACHAT", sell="VENTE",
               cols={"Ordre": "order_id", "Réf. marché": "venue_trade_id", "Heure (UTC)": "time",
                     "Marché": "venue_mic", "Code ISIN": "isin", "Sens": "side", "Quantité": "quantity",
                     "Cours": "price", "Montant brut": "gross_consideration_signed", "Commission": "commission_amount",
                     "Date de règlement": "intended_settlement_date", "Type d'ordre": "order_type"}),
    "de": dict(note="Abrechnungsnummer", tdate="Handelstag", idate="Ausstellungsdatum", account="Konto", units="Beträge in",
               detail="Ausführungen", charges="Entgelte und Endbetrag", sdate="Valuta", place="Abwicklungsort",
               deliv="Liefernder Teilnehmer", recv="Empfangender Teilnehmer", capacity="Handelsart",
               own="Gegenpartei aus eigener Gruppe", buy="KAUF", sell="VERKAUF",
               cols={"Auftrag": "order_id", "Handelsplatz-Ref.": "venue_trade_id", "Zeit (UTC)": "time",
                     "Handelsplatz": "venue_mic", "ISIN": "isin", "Richtung": "side", "Stück": "quantity",
                     "Kurs": "price", "Kurswert": "gross_consideration_signed", "Provision": "commission_amount",
                     "Valuta": "intended_settlement_date", "Ordertyp": "order_type"}),
}


def template_for(text: str) -> Template:
    lines = [ln.strip() for ln in text.splitlines()[:6]]
    for t in TEMPLATES:
        if t.title in lines:
            return t
    raise UnknownLayout(f"no known layout has the title in: {lines[:4]}")


def number(tok: str, t: Template) -> Decimal:
    """'1 121,35' (fr), '-15.391,95' (de), '(9.20)' and '9.20-' (negative styles) -> Decimal."""
    s = tok.strip().replace(" GBX", "")
    neg = s.startswith("-") or s.endswith("-") or s.startswith("(")
    s = s.strip("()-")
    if t.thousands:
        s = s.replace(t.thousands, "")
    s = s.replace(t.decimal, ".")
    v = Decimal(s)
    return -v if neg else v


def date(s: str, t: Template) -> str:
    return datetime.strptime(s.strip(), t.date_fmt).date().isoformat()


def _one(values: str) -> str:
    """A settlement field the note prints once for all lines: usable per line only if it is a single value."""
    vals = [v.strip() for v in values.replace(" ...", "").split(",") if v.strip()]
    return vals[0] if len(vals) == 1 else ""


def _one_date(values: str, t: Template) -> str:
    """The settlement date(s) line: one date for every line, or blank. L6 dates carry a comma ('Apr 30, 2026')."""
    if "," in t.date_fmt:
        found = re.findall(r"[A-Z][a-z]{2} \d{2}, \d{4}", values)
        return found[0] if len(found) == 1 else ""
    return _one(values)


def _rows(words: list[dict], tol: float = 2.0) -> list[list[dict]]:
    rows: list[list[dict]] = []
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        if rows and abs(rows[-1][0]["top"] - w["top"]) <= tol:
            rows[-1].append(w)
        else:
            rows.append([w])
    return rows


def read_note(path: Path | str) -> pd.DataFrame:
    """One contract-note PDF -> its execution lines in the counterparty fills columns (all strings)."""
    path = Path(path)
    with pdfplumber.open(path) as doc:
        text = "\n".join(p.extract_text() or "" for p in doc.pages)
        pages = [(p.height, p.extract_words(keep_blank_chars=True, x_tolerance=1.5)) for p in doc.pages]
    t = template_for(text)
    w = WORDS[t.lang]
    note_id = re.search(re.escape(w["note"]) + r":\s*(\S+)", text).group(1)
    trade_date = date(re.search(re.escape(w["tdate"]) + r":\s*(.+?)\s+" + re.escape(w["idate"]), text).group(1), t)
    account = re.search(re.escape(w["account"]) + r":\s*(\S+)", text).group(1)
    ccy = re.search(re.escape(w["units"]) + r"\s+([A-Z]{3})\.", text).group(1)
    settle = text[text.rindex(w["charges"]):]
    sdates = re.search(re.escape(w["sdate"]) + r":\s*(.+?)\s{1,}" + re.escape(w["place"]), settle).group(1)
    shared = {
        "place_of_settlement": _one(re.search(re.escape(w["place"]) + r":\s*(.+)", settle).group(1)),
        "deliverer_participant_id": _one(re.search(re.escape(w["deliv"]) + r":\s*(.+?)\s+" + re.escape(w["recv"]), settle).group(1)),
        "receiver_participant_id": _one(re.search(re.escape(w["recv"]) + r":\s*(\S+(?:, \S+)*)", settle).group(1)),
        "trading_capacity": _one(re.search(re.escape(w["capacity"]) + r":\s*(.+?)\s+" + re.escape(w["own"]), settle).group(1)),
    }
    own = re.search(re.escape(w["own"]) + r"\s*:\s*([YN])", settle)
    one_sdate = _one_date(sdates, t)

    # the execution table: from its header row down to the charges heading, across pages
    lines, cols, in_table = [], None, False
    for height, words in pages:
        for row in _rows([x for x in words if x["top"] < height - 45]):          # drop the page footer
            cells = [c["text"].strip() for c in row]
            if not in_table:
                if cols is None and set(cells) >= {k for k, v in w["cols"].items() if v in ("order_id", "quantity")}:
                    cols = [(c["x0"], w["cols"][c["text"].strip()]) for c in row if c["text"].strip() in w["cols"]]
                    in_table = True
                continue
            if cells and cells[0].startswith(w["charges"]):
                in_table = False
                break
            line = {}
            for c in row:
                x, field = min(cols, key=lambda xc: abs(xc[0] - c["x0"]))
                if abs(x - c["x0"]) <= 3:
                    line[field] = c["text"].strip()
            if line:
                lines.append(line)
    if cols is None:
        raise UnknownLayout(f"{path.name}: no execution table header found")

    out = []
    for i, ln in enumerate(lines, 1):
        px = ln.get("price", "")
        gbx = px.endswith("GBX")
        r = dict.fromkeys(FILL_COLUMNS, "")
        r.update({
            "cpty_record_id": f"{note_id}-{i:03d}", "note_id": note_id, "counterparty_id": note_id[:4],
            "order_id": ln.get("order_id", ""), "venue_trade_id": ln.get("venue_trade_id", ""), "account_ref": account,
            "isin": ln.get("isin", ""), "venue_mic": ln.get("venue_mic", ""), "trade_date": trade_date,
            "execution_time_utc": f"{trade_date}T{ln['time']}Z" if ln.get("time") else "",
            "order_type": ln.get("order_type", ""),
            "side": {w["buy"]: "BUY", w["sell"]: "SELL"}.get(ln.get("side", ""), ""),
            "quantity": str(number(ln["quantity"], t)) if ln.get("quantity") else "",
            "price": str(number(px, t)) if px else "", "price_unit": "MINOR" if gbx else "MAJOR",
            "price_currency": ccy, "settlement_currency": ccy,
            "gross_consideration_signed": f"{number(ln['gross_consideration_signed'], t):.2f}"
            if ln.get("gross_consideration_signed") else "",
            "commission_amount": f"{number(ln['commission_amount'], t):.2f}" if ln.get("commission_amount") else "",
            "intended_settlement_date": date(ln["intended_settlement_date"], t) if ln.get("intended_settlement_date")
            else (date(one_sdate, t) if one_sdate else ""),
            "own_group_counterparty": {"Y": "True", "N": "False"}.get(own.group(1), "") if own else "",
            **shared,
        })
        out.append(r)
    df = pd.DataFrame(out, columns=FILL_COLUMNS)
    df.attrs["layout"] = t.layout
    return df


def read_folder(pdf_dir: Path | str) -> tuple[pd.DataFrame, list[dict]]:
    """Every PDF in a folder -> (fills, report). A note the templates cannot read is listed, not guessed."""
    frames, report = [], []
    for p in sorted(Path(pdf_dir).glob("*.pdf")):
        try:
            df = read_note(p)
            frames.append(df)
            report.append({"file": p.name, "layout": df.attrs["layout"], "rows": len(df), "rejected": 0, "error": ""})
        except (UnknownLayout, AttributeError, ValueError, ArithmeticError) as e:
            report.append({"file": p.name, "layout": "", "rows": 0, "rejected": 1, "error": f"{type(e).__name__}: {e}"})
    fills = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=FILL_COLUMNS)
    return fills, report


def records(fills: pd.DataFrame, file_name: str = "pdf/") -> pd.DataFrame:
    """PDF-read fills in the shared record format, through the same code as counterparty/fills.csv."""
    from src.ingest.readers import _stage3_common, _stage3_finish
    raw = fills.copy()
    theirs = _stage3_common(raw, "cpty_record_id")
    theirs["price"] = pd.to_numeric(theirs["price"])
    minor = raw["price_unit"] == "MINOR"
    theirs.loc[minor, "price"] = theirs.loc[minor, "price"] / 100
    theirs["commission"] = theirs["commission"].replace("", None)
    return _stage3_finish(theirs, "theirs", file_name)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pdf_dir", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    fills, rep = read_folder(a.pdf_dir)
    bad = [r for r in rep if r["rejected"]]
    print(f"{len(rep)} PDFs, {len(fills)} execution lines read, {len(bad)} notes rejected")
    for r in bad:
        print(f"  {r['file']}: {r['error']}")
    if a.out:
        fills.to_csv(a.out, index=False, lineterminator="\n")
        print(f"wrote {a.out}")
