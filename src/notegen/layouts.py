"""Six confirmation-note layouts (L1-L6), drawn with reportlab.

Structure follows Stage 1: header, summary lines (one per instrument and side) where the layout has
them, an order-level table, note-level charges, settlement block, footnotes and a tax key.
Layouts differ in language, labels, date and number formats, negative style, GBX display,
column order, page orientation and whether a summary table appears.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas


@dataclass(frozen=True)
class Layout:
    lang: str
    title: str
    date_fmt: str
    thousands: str
    decimal: str
    neg: str          # "minus", "parens" or "trailing"
    summary: bool
    gbx_minor: bool   # show GBX instruments in pence
    landscape: bool


LAYOUTS = {
    "L1": Layout("en", "CONTRACT NOTE", "%d/%m/%Y", ",", ".", "minus", True, True, False),
    "L2": Layout("en", "TRADE CONFIRMATION", "%Y-%m-%d", "", ".", "minus", False, False, False),
    "L3": Layout("fr", "AVIS D'OPÉRÉ", "%d/%m/%Y", " ", ",", "minus", True, False, False),
    "L4": Layout("de", "WERTPAPIERABRECHNUNG", "%d.%m.%Y", ".", ",", "minus", False, False, False),
    "L5": Layout("en", "Confirmation of Execution", "%d %b %Y", ",", ".", "parens", True, True, True),
    "L6": Layout("en", "Execution Advice", "%b %d, %Y", ",", ".", "trailing", False, False, False),
}

LABELS = {
    "en": dict(note="Note number", tdate="Trade date", idate="Issue date", client="Client", account="Account",
               lei="LEI", reg="Regulatory ID", summary="Summary by instrument", detail="Executions",
               instr="Instrument", isin="ISIN", side="Side", qty="Quantity", avg="Average price", px="Price",
               cons="Consideration", comm="Commission", otype="Order type", vtid="Venue trade ID", order="Order",
               time="Time (UTC)", venue="Venue", sdate="Settlement date", charges="Charges and net amount",
               gross="Gross consideration", commt="Total commission", tax="Transaction tax", levy="Regulatory levy",
               vfee="Venue fees", net="Net amount (payable shown negative)", settle="Settlement",
               place="Place of settlement", deliv="Deliverer participant", recv="Receiver participant",
               ssi="Settlement instruction", capacity="Capacity", vat="VAT: exempt (share dealing).",
               onreq="An itemised breakdown of costs is available on request.", page="Page",
               buy="BUY", sell="SELL", units="Amounts in", own="Counterparty is our own group: ",
               decl="We confirm the following transactions executed on your behalf."),
    "fr": dict(note="Numéro d'avis", tdate="Date d'opération", idate="Date d'émission", client="Client",
               account="Compte", lei="LEI", reg="Identifiant réglementaire", summary="Récapitulatif",
               detail="Exécutions", instr="Valeur", isin="Code ISIN", side="Sens", qty="Quantité", avg="Cours moyen",
               px="Cours", cons="Montant brut", comm="Commission", otype="Type d'ordre", vtid="Réf. marché",
               order="Ordre", time="Heure (UTC)", venue="Marché", sdate="Date de règlement",
               charges="Frais et montant net", gross="Montant brut total", commt="Commission totale",
               tax="Taxe sur les transactions", levy="Prélèvement réglementaire", vfee="Frais de marché",
               net="Montant net (débit négatif)", settle="Règlement-livraison", place="Lieu de règlement",
               deliv="Participant livreur", recv="Participant receveur", ssi="Instruction de règlement",
               capacity="Qualité", vat="TVA : exonérée.", onreq="Détail des frais disponible sur demande.",
               page="Page", buy="ACHAT", sell="VENTE", units="Montants en", own="Contrepartie du groupe : ",
               decl="Nous vous confirmons l'exécution des opérations suivantes pour votre compte."),
    "de": dict(note="Abrechnungsnummer", tdate="Handelstag", idate="Ausstellungsdatum", client="Kunde",
               account="Konto", lei="LEI", reg="Aufsichts-ID", summary="Übersicht", detail="Ausführungen",
               instr="Wertpapier", isin="ISIN", side="Richtung", qty="Stück", avg="Durchschnittskurs", px="Kurs",
               cons="Kurswert", comm="Provision", otype="Ordertyp", vtid="Handelsplatz-Ref.", order="Auftrag",
               time="Zeit (UTC)", venue="Handelsplatz", sdate="Valuta", charges="Entgelte und Endbetrag",
               gross="Kurswert gesamt", commt="Provision gesamt", tax="Transaktionssteuer",
               levy="Regulatorische Abgabe", vfee="Börsenentgelt", net="Endbetrag (Belastung negativ)",
               settle="Abwicklung", place="Abwicklungsort", deliv="Liefernder Teilnehmer",
               recv="Empfangender Teilnehmer", ssi="Abwicklungsanweisung", capacity="Handelsart",
               vat="USt.: steuerfrei.", onreq="Eine Aufstellung der Kosten erhalten Sie auf Anfrage.",
               page="Seite", buy="KAUF", sell="VERKAUF", units="Beträge in", own="Gegenpartei aus eigener Gruppe: ",
               decl="Wir bestätigen die folgenden für Sie ausgeführten Geschäfte."),
}

TAX_KEY = {"SDRT_UK": "SDRT_UK = UK stamp duty reserve tax, 0.5% of consideration on purchases",
           "PTM_UK": "PTM = UK Panel on Takeovers and Mergers levy, GBP 1.50 per trade above GBP 10,000",
           "NONE": "NONE = no transaction tax applies"}


# ---------- number and date formats ----------
def fmt_num(value: Decimal, dp: int, lay: Layout) -> str:
    q = value.quantize(Decimal(1).scaleb(-dp), rounding=ROUND_HALF_UP)
    neg = q < 0
    whole, _, frac = f"{abs(q):.{dp}f}".partition(".")
    groups = []
    while len(whole) > 3:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    groups.insert(0, whole)
    s = lay.thousands.join(groups) + (lay.decimal + frac if dp else "")
    if not neg:
        return s
    return {"minus": f"-{s}", "parens": f"({s})", "trailing": f"{s}-"}[lay.neg]


def number_pattern(lay: Layout) -> re.Pattern:
    t = re.escape(lay.thousands) if lay.thousands else ""
    d = re.escape(lay.decimal)
    body = rf"\d{{1,3}}(?:{t}\d{{3}})+(?:{d}\d+)?|\d+(?:{d}\d+)?" if t else rf"\d+(?:{d}\d+)?"
    return re.compile(rf"\(?-?(?:{body})\)?-?")


def parse_num(tok: str, lay: Layout) -> Decimal:
    neg = tok.startswith("-") or tok.endswith("-") or tok.startswith("(")
    core = tok.strip("()-")
    if lay.thousands:
        core = core.replace(lay.thousands, "")
    core = core.replace(lay.decimal, ".")
    v = Decimal(core)
    return -v if neg else v


def fmt_date(d, lay: Layout) -> str:
    return pd.Timestamp(d).strftime(lay.date_fmt)


def money(minor: int) -> Decimal:
    return Decimal(minor) / 100


def price_value(printed: str, printed_unit: str, quote_unit: str, lay: Layout) -> tuple[Decimal, str]:
    """The counterparty's printed price, converted exactly to this layout's unit (pence or major)."""
    major = Decimal(printed) / (100 if printed_unit == "MINOR" else 1)
    if quote_unit == "GBX" and lay.gbx_minor:
        return major * 100, "GBX"
    return major, ""


def price_dp(v: Decimal) -> int:
    return max(2, -v.normalize().as_tuple().exponent)


# ---------- drawing ----------
class _Pager:
    def __init__(self, path: Path, lay: Layout, footer: str, lab: dict):
        self.size = landscape(A4) if lay.landscape else A4
        self.c = canvas.Canvas(str(path), pagesize=self.size, invariant=1)
        self.c.setTitle(footer)
        self.w, self.h = self.size
        self.y = self.h - 50
        self.page = 1
        self.footer, self.lab = footer, lab

    def line(self, text: str, size: float = 8, x: float = 40, bold: bool = False, gap: float = 11):
        if self.y < 60:
            self.new_page()
        self.c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        self.c.drawString(x, self.y, text)
        self.y -= gap

    def row(self, cells: list[str], xs: list[float], size: float = 7, bold: bool = False):
        if self.y < 60:
            self.new_page()
        self.c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        for cell, x in zip(cells, xs):
            self.c.drawString(x, self.y, cell)
        self.y -= 10

    def _foot(self):
        self.c.setFont("Helvetica", 6.5)
        self.c.drawString(40, 30, self.footer)
        self.c.drawRightString(self.w - 40, 30, f"{self.lab['page']} {self.page}")

    def new_page(self):
        self._foot()
        self.c.showPage()
        self.page += 1
        self.y = self.h - 50

    def close(self):
        self._foot()
        self.c.save()


def render(path: Path, note: pd.Series, fills: pd.DataFrame, cp, omit_optional: bool) -> None:
    lay = LAYOUTS[note.layout_id]
    lab = LABELS[lay.lang]
    ccy = note.settlement_currency
    pg = _Pager(path, lay, f"{note.issuer_name} | {lab['note']} {note.note_id} | {lab['account']} {note.account_ref}", lab)
    sign_side = {"BUY": lab["buy"], "SELL": lab["sell"]}
    n = lambda v, dp=2: fmt_num(v, dp, lay)  # noqa: E731

    pg.line(note.issuer_name, 12, bold=True, gap=14)
    pg.line(f"Unit {int(note.counterparty_id[2:])}, Sample Quay, Testville  |  {lab['reg']} {note.issuer_regulatory_id}"
            f"  |  {lab['lei']} {note.issuer_lei}", 7, gap=22)
    pg.line(lay.title, 14, bold=True, gap=18)
    pg.line(f"{lab['note']}: {note.note_id}    {lab['tdate']}: {fmt_date(note.trade_date, lay)}    "
            f"{lab['idate']}: {fmt_date(note.note_issue_date, lay)}", 8)
    pg.line(f"{lab['client']}: {note.recipient_name}    {lab['lei']} {note.recipient_lei}    "
            f"{lab['account']}: {note.account_ref}", 8)
    pg.line(f"{lab['decl']}  {lab['units']} {ccy}.", 7, gap=16)

    gbx = (fills.quote_unit == "GBX").any() and lay.gbx_minor
    if lay.summary:
        pg.line(lab["summary"], 9, bold=True)
        xs = [40, 190, 270, 310, 370, 450]
        pg.row([lab["instr"], lab["isin"], lab["side"], lab["qty"], lab["avg"], lab["cons"]], xs, bold=True)
        for (isin, side), g in fills.groupby(["isin", "side"], sort=True):
            qty = int(g.quantity.sum())
            wap_e4 = Decimal(int((g.quantity * g.price_e4).sum())) / qty
            unit = "GBX" if g.quote_unit.iloc[0] == "GBX" and lay.gbx_minor else ""
            scale = Decimal(100) if unit else Decimal(10_000)
            pg.row([g.instrument_name.iloc[0][:28], isin, sign_side[side], n(Decimal(qty), 0),
                    f"{n(wap_e4 / scale, 4)} {unit}".strip(), n(money(int(g.cons_signed.sum())))], xs)
        pg.y -= 6

    pg.line(lab["detail"], 9, bold=True)
    cols = [("order", 40), ("vtid", 95)]
    cols += [("time", 165), ("venue", 218)] if lay.lang == "en" else [("venue", 165), ("time", 218)]
    cols += [("isin", 265), ("side", 333), ("qty", 375), ("px", 418), ("cons", 470)]
    if not omit_optional:
        cols += [("comm", 528)]
    if lay.landscape:
        cols += [("sdate", 600)] + ([("otype", 670)] if not omit_optional else [])
    pg.row([lab[k] for k, _ in cols], [x for _, x in cols], bold=True)
    # on the harder profiles the order reference and fill number may be blank, so the planter sets the line order
    line_order = ["print_order"] if "print_order" in fills.columns else ["order_id", "fill_seq", "copy"]
    for f in fills.sort_values(line_order).itertuples():
        pv, unit = price_value(f.price_text, f.price_unit, f.quote_unit, lay)
        vals = dict(order=f.order_id, vtid=f.venue_trade_id, time=pd.Timestamp(f.execution_time_utc).strftime("%H:%M:%S"),
                    venue=f.venue_mic, isin=f.isin, side=sign_side[f.side], qty=n(Decimal(int(f.quantity)), 0),
                    px=f"{n(pv, price_dp(pv))} {unit}".strip(), cons=n(money(int(f.cons_signed))),
                    comm=n(money(int(f.commission_minor))), sdate=fmt_date(f.intended_settlement_date, lay),
                    otype=f.order_type)
        pg.row([vals[k] for k, _ in cols], [x for _, x in cols])
    pg.y -= 6

    pg.line(lab["charges"], 9, bold=True)
    taxes = sorted(set(fills.transaction_tax_type) - {"NONE"}) or ["NONE"]
    for label, v in [(lab["gross"], note.note_gross_signed), (lab["commt"], note.note_commission_total),
                     (f"{lab['tax']} ({', '.join(taxes)})", note.note_tax_total),
                     (f"{lab['levy']} (PTM)", note.note_levy_total), (lab["vfee"], note.note_venue_fee_total)]:
        pg.line(f"{label}: {n(money(int(v)))} {ccy}", 8)
    pg.line(f"{lab['net']}: {n(money(int(note.note_net_settlement_amount_signed)))} {ccy}", 9, bold=True, gap=16)

    pg.line(lab["settle"], 9, bold=True)
    pg.line(f"{lab['sdate']}: {', '.join(sorted({fmt_date(d, lay) for d in fills.intended_settlement_date}))}    "
            f"{lab['place']}: {', '.join(sorted(set(fills.place_of_settlement)))}", 8)
    pg.line(f"{lab['deliv']}: {', '.join(sorted(set(fills.deliverer_participant_id)))}    "
            f"{lab['recv']}: {', '.join(sorted(set(fills.receiver_participant_id)))}    "
            f"{lab['ssi']}: {', '.join(sorted(set(fills.settlement_instruction_ref))[:3])}"
            f"{' ...' if fills.settlement_instruction_ref.nunique() > 3 else ''}", 8)
    pg.line(f"{lab['capacity']}: {', '.join(sorted(set(fills.trading_capacity)))}    "
            f"{lab['own']}{'Y' if fills.own_group_counterparty.any() else 'N'}", 8, gap=16)

    for t in taxes + (["PTM_UK"] if note.note_levy_total else []):
        pg.line(TAX_KEY[t], 6.5, gap=8)
    if gbx:
        pg.line("GBX = pence sterling; GBP amounts are in pounds.", 6.5, gap=8)
    pg.line(lab["vat"] + " " + lab["onreq"], 6.5, gap=8)
    pg.line(f"Generated {pd.Timestamp(note.note_issue_date):%Y-%m-%d} 06:30:00 UTC. Simulated document for research; "
            "all parties and identifiers are invented.", 6.5, gap=8)
    pg.close()
