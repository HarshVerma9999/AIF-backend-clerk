"""The PDF contract-note reader (src/docreader/contract_notes.py) and its scorer (src/scorecard/reader.py).

The fast tests draw one small note in each of the six layouts with the generator's own drawing code, in a
temporary folder, and read it back: no generated data needed. The last test reads the trial run's PDFs when
they are on this machine (python -m src.notegen --run trial) and is skipped otherwise.
"""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from src.docreader import contract_notes as cn
from src.notegen.layouts import LAYOUTS, render

REPO = Path(__file__).resolve().parents[1]


def _note(layout: str, gbp: bool) -> tuple[pd.Series, pd.DataFrame]:
    ccy = "GBP" if gbp else "EUR"
    isin = "GB00SM000019" if gbp else "FR00SM000541"
    fills = pd.DataFrame({
        "order_id": ["OT0000026", "OT0000026", "OT0000027"], "fill_seq": [1, 2, 1], "copy": [0, 0, 0],
        "venue_trade_id": ["XL2604280000001", "XL2604280000002", "XL2604280000003"],
        "execution_time_utc": ["2026-04-28T12:15:08Z", "2026-04-28T12:16:12Z", "2026-04-28T13:01:00Z"],
        "venue_mic": ["XLON"] * 3, "isin": [isin] * 3, "instrument_name": ["Kelalber plc (SIM)"] * 3,
        "side": ["SELL", "SELL", "BUY"], "quantity": [1351, 374, 20],
        # prices as the counterparty printed them (pence for GBP shares), with their exact value x 10,000
        "price_text": (["2626.50", "2623.5", "2600"] if gbp else ["37.45", "37.3", "5.484"]),
        "price_unit": ["MINOR"] * 3 if gbp else ["MAJOR"] * 3,
        "quote_unit": ["GBX"] * 3 if gbp else ["EUR"] * 3,
        "price_e4": ([262650, 262350, 260000] if gbp else [374500, 373000, 54840]),
        "cons_signed": ([3548378, 981189, -52000] if gbp else [5059495, 1395020, -10968]),
        "commission_minor": [1213, 336, 90], "intended_settlement_date": ["2026-04-30"] * 3,
        "order_type": ["LIMIT", "LIMIT", "MARKET"], "transaction_tax_type": ["NONE"] * 3,
        "place_of_settlement": ["SIMCGB2L"] * 3, "deliverer_participant_id": ["SIMOGB2LXXX"] * 3,
        "receiver_participant_id": ["SIMDDEFF"] * 3, "settlement_instruction_ref": ["SIRT1", "SIRT2", "SIRT3"],
        "trading_capacity": ["AGENT"] * 3, "own_group_counterparty": [False] * 3,
    })
    gross = int(fills.cons_signed.sum())
    note = pd.Series({
        "note_id": "CP04260428001003", "layout_id": layout, "counterparty_id": "CP04", "settlement_currency": ccy,
        "issuer_name": "Dornfeld Wertpapierhandel (SIM) AG", "issuer_regulatory_id": "SIMREG000004",
        "issuer_lei": "SIMU00CPTYCP04000025", "recipient_name": "Counterfoil Demo Fund Services (SIM) Ltd",
        "recipient_lei": "SIMU00CFOILDEMO00173", "account_ref": "DE.00204.EUR", "trade_date": "2026-04-28",
        "note_issue_date": "2026-04-29", "note_gross_signed": gross, "note_commission_total": 1639,
        "note_tax_total": 0, "note_levy_total": 150, "note_venue_fee_total": 0,
        "note_net_settlement_amount_signed": gross - 1789,
    })
    return note, fills


@pytest.mark.parametrize("layout", sorted(LAYOUTS))
@pytest.mark.parametrize("gbp", [True, False])
def test_every_layout_reads_back(tmp_path, layout, gbp):
    note, fills = _note(layout, gbp)
    pdf = tmp_path / f"{note.note_id}.pdf"
    render(pdf, note, fills, None, omit_optional=False)
    got = cn.read_note(pdf)
    assert got.attrs["layout"] == layout
    assert list(got.columns) == cn.FILL_COLUMNS
    assert len(got) == 3
    printed = fills.sort_values(["order_id", "fill_seq"]).reset_index(drop=True)
    assert list(got.venue_trade_id) == list(printed.venue_trade_id)
    assert list(got.order_id) == list(printed.order_id)
    assert list(got.side) == list(printed.side)
    assert [int(q) for q in got.quantity] == list(printed.quantity)
    assert list(got.execution_time_utc) == list(printed.execution_time_utc)
    assert set(got.trade_date) == {"2026-04-28"} and set(got.account_ref) == {"DE.00204.EUR"}
    # money as printed, to the cent; prices compared in major units
    assert [Decimal(c) for c in got.gross_consideration_signed] == [Decimal(c) / 100 for c in printed.cons_signed]
    major = [Decimal(p) / (100 if u == "MINOR" else 1) for p, u in zip(got.price, got.price_unit)]
    want = [Decimal(p) / (100 if u == "MINOR" else 1) for p, u in zip(printed.price_text, printed.price_unit)]
    assert major == want
    assert [Decimal(c) for c in got.commission_amount] == [Decimal(c) / 100 for c in printed.commission_minor]
    assert set(got.intended_settlement_date) == {"2026-04-30"}
    assert set(got.place_of_settlement) == {"SIMCGB2L"} and set(got.trading_capacity) == {"AGENT"}
    # not on the PDF, so left blank rather than guessed
    assert set(got.fill_seq) == {""} and set(got.cpty_trade_ref) == {""} and set(got.order_time_utc) == {""}


def test_unknown_layout_is_refused(tmp_path):
    from reportlab.pdfgen import canvas
    p = tmp_path / "odd.pdf"
    c = canvas.Canvas(str(p))
    c.drawString(40, 800, "Some Broker Ltd")
    c.drawString(40, 780, "STATEMENT OF ACCOUNT")
    c.save()
    with pytest.raises(cn.UnknownLayout):
        cn.read_note(p)
    fills, report = cn.read_folder(tmp_path)
    assert fills.empty and report[0]["rejected"] == 1


@pytest.mark.parametrize("tok,lay,want", [("1 121,35", "L3", "1121.35"), ("-15.391,95", "L4", "-15391.95"),
                                           ("(9.20)", "L5", "-9.20"), ("9.20-", "L6", "-9.20"),
                                           ("2,626.50 GBX", "L1", "2626.50"), ("7.384", "L2", "7.384")])
def test_number_formats(tok, lay, want):
    t = next(t for t in cn.TEMPLATES if t.layout == lay)
    assert cn.number(tok, t) == Decimal(want)


def test_records_feed_the_shared_format(tmp_path):
    from src.common.contracts import RECORD_COLUMNS, STAGE3_COLUMNS
    note, fills = _note("L1", True)
    render(tmp_path / "n.pdf", note, fills, None, omit_optional=False)
    rec = cn.records(cn.read_note(tmp_path / "n.pdf"))
    assert list(rec.columns) == RECORD_COLUMNS + STAGE3_COLUMNS
    assert set(rec.source) == {"theirs"} and set(rec.currency) == {"GBP"}
    assert rec.price.round(4).tolist() == [26.265, 26.235, 26.0]       # pence became pounds


def test_reader_never_opens_the_key():
    import ast
    tree = ast.parse((REPO / "src" / "docreader" / "contract_notes.py").read_text(encoding="utf-8"))
    mods = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    mods |= {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not any(m.startswith(("src.notegen", "src.scorecard")) for m in mods), mods
    strings = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    assert not any("key" in s.split("/") or "answer_key" in s for s in strings[1:])


@pytest.mark.skipif(not (REPO / "data" / "notegen" / "trial" / "pdf").exists(), reason="trial run not generated")
def test_trial_pdfs_read_without_a_wrong_value():
    from src.scorecard.reader import score
    run_dir = REPO / "data" / "notegen" / "trial"
    fills, report = cn.read_folder(run_dir / "pdf")
    res = score(run_dir, fills, report)
    assert res["rejected_notes"] == 0 and len(res["by_layout"]) == 6
    assert res["lines_read"] == res["truth_lines"] == res["lines_paired"]
    assert res["overall_printed_fields"]["precision"] == 1.0
