"""Build the Stage 3 full-run data report (Markdown + Word) from the run's own files.

    python docs/stage3-data-report/build_stage3_report.py

Reads data/notegen/full/ and data/notegen/full_t1/ (git-ignored; written by
`python -m src.notegen --run full --confirm-full`). Every number comes from those files or from the
tracked config/notegen.yaml; none is typed by hand.

Rule 8: this report is public. It never prints the hold-out values, nor any count by break type,
layout or counterparty that would give them away. The script checks its own output for them and
stops if it finds any.
"""
from __future__ import annotations

import json
import re
from decimal import Decimal
from pathlib import Path

import pandas as pd
import yaml
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
RUN = REPO / "data" / "notegen" / "full"
T1 = REPO / "data" / "notegen" / "full_t1"
STEM = "AI-Back-Office-Clerk_Stage3_Data_Report"
REPORT_DATE = "9 December 2026"

CFG = yaml.safe_load((REPO / "config" / "notegen.yaml").read_text(encoding="utf-8"))
CHK = json.loads((RUN / "key" / "checks.json").read_text(encoding="utf-8"))
CHK_T1 = json.loads((T1 / "key" / "checks.json").read_text(encoding="utf-8"))
MAN = json.loads((RUN / "manifest.json").read_text(encoding="utf-8"))
MAN_T1 = json.loads((T1 / "manifest.json").read_text(encoding="utf-8"))
HELD = json.loads((RUN / "key" / "held_out.json").read_text(encoding="utf-8"))   # used only to check for leaks


def by_name(chk):
    return {c["check"]: c for c in chk["checks"]}


M, T = by_name(CHK), by_name(CHK_T1)
N_M, P_M = len(CHK["checks"]), sum(c["passed"] for c in CHK["checks"])
N_T, P_T = len(CHK_T1["checks"]), sum(c["passed"] for c in CHK_T1["checks"])


def grab(pattern, text, cast=int):
    m = re.search(pattern, text)
    if not m:
        raise SystemExit(f"could not read {pattern!r} from {text!r}")
    return cast(m.group(1).replace(",", ""))


VOL = M["projected size of the full run"]["detail"]
ROWS_INT = grab(r"(\d+) internal rows", VOL)
ROWS_CP = grab(r"(\d+) counterparty rows", VOL)
NOTES = grab(r"(\d+) notes", VOL)
FILLS = M["fills per parent trade between 1 and 8"]["detail"]
FILL_MEAN, FILL_MAX = grab(r"mean ([\d.]+)", FILLS, float), grab(r"max (\d+)", FILLS)
RATE = M["break rate within 4 standard errors of config"]["detail"]
BROKEN = grab(r"(\d+) broken trades", RATE)
RATE_SEEN = grab(r"^([\d.]+) vs", RATE, float)
CLEAN = M["clean pairs differ only by their listed harmless differences"]["detail"]
CLEAN_PAIRS = grab(r"of (\d+) differ", CLEAN)
NOTE_TOT = M["note totals = sum of lines; net = gross - commission - fees - tax - levy"]["detail"]
NOTE_N = grab(r"of (\d+)", NOTE_TOT)
SLIPS = grab(r"^(\d+) wrong", M["every planted break changed the field the key names"]["detail"])
MIX_NAME = "break-type mix within tolerance of config weights"
SLIP_NAME = "every planted break changed the field the key names"
FAILED = [c["check"] for c in CHK["checks"] if not c["passed"]]
if set(FAILED) != {MIX_NAME, SLIP_NAME} or not all(c["passed"] for c in CHK_T1["checks"]):
    raise SystemExit(f"the run's results changed ({FAILED}); update the report text before rebuilding")


# ---- 4.1: redo the break-mix check with the hold-out taken into account ----
def mix_recheck():
    key = pd.read_csv(RUN / "key" / "answer_key.csv", dtype=str, keep_default_na=False,
                      usecols=["trade_id", "split", "break_type"])
    tb = key[key.break_type != ""].drop_duplicates("trade_id")
    w = CFG["breaks"]["weights"]
    ws, held = sum(w.values()), HELD["break_type"]
    n_in = int((tb.split == CFG["held_out"]["split"]).sum())
    n_out = len(tb) - n_in
    worst = 0.0
    for b, wb in w.items():
        exp = n_in * wb / ws + (0 if b == held else n_out * wb / (ws - w[held]))
        tol = 4 * exp ** 0.5 + 2
        worst = max(worst, abs(int((tb.break_type == b).sum()) - exp) / tol)
    return worst


# ---- 4.2: confirm every slip is a price change hidden by the printed rounding ----
def slip_recheck():
    key = pd.read_csv(RUN / "key" / "answer_key.csv", dtype=str, keep_default_na=False,
                      usecols=["record_id", "source", "pair_record_id", "break_field"])
    k = key[(key.source == "counterparty") & (key.break_field == "price")]
    c = pd.read_csv(RUN / "counterparty" / "fills.csv", dtype=str, keep_default_na=False,
                    usecols=["cpty_record_id", "price", "price_unit", "gross_consideration_signed"]).set_index("cpty_record_id")
    i = pd.read_csv(RUN / "internal" / "fills.csv", dtype=str, keep_default_na=False,
                    usecols=["internal_record_id", "price", "gross_consideration_signed"]).set_index("internal_record_id")
    hidden = 0
    for rid, pid in zip(k.record_id, k.pair_record_id):
        a, b = c.loc[rid], i.loc[pid]
        shown = Decimal(a.price) / (100 if a.price_unit == "MINOR" else 1)
        if shown == Decimal(b.price) and a.gross_consideration_signed != b.gross_consideration_signed:
            hidden += 1
    return hidden


WORST = mix_recheck()
HIDDEN = slip_recheck()
if WORST > 1 or HIDDEN != SLIPS:
    raise SystemExit(f"diagnosis no longer holds (worst {WORST:.2f}, hidden {HIDDEN} vs {SLIPS}); update the text")


def n(x):
    return f"{x:,}"


def pct(x, dp=1):
    return f"{x * 100:.{dp}f}%"


# ---- what each check may show in public ----
WITHHELD = {MIX_NAME, SLIP_NAME, "every Account break changed exactly the named field",
            "every layout L1-L6 rendered at least once"}


def detail(c, main):
    name = c["check"]
    if name == MIX_NAME:
        return "Counts withheld (rule 8). The check's formula is wrong; see 4.1." if main else "Counts withheld (rule 8)."
    if name == SLIP_NAME:
        return f"{SLIPS} records; see 4.2." if main else "0 wrong."
    if name in WITHHELD:
        return "Counts withheld (rule 8)."
    d = c["detail"]
    d = re.sub(r";? ?first: \[\]", "", d)
    return d.strip()


GROUP = {"schema": "Schema", "arithmetic": "Arithmetic", "dates": "Dates", "key": "Answer key", "pdf": "PDF",
         "holdout": "Hold-outs", "leakage": "Leakage", "volume": "Volume"}


def check_rows():
    rows = [["Group", "Check", "Main (250,000)", "T+1 slice", "Detail (main run)"]]
    for c, t in zip(CHK["checks"], CHK_T1["checks"]):   # same checks in the same order; some names carry counts
        assert c["group"] == t["group"], (c, t)
        rows.append([GROUP.get(c["group"], c["group"]), c["check"], "Pass" if c["passed"] else "FAIL",
                     "Pass" if t["passed"] else "FAIL", detail(c, True)])
    return rows


# ---- the report as blocks: (kind, payload) ----
w = CFG["breaks"]["weights"]
splits = CFG["splits"]
B = []
add = lambda kind, *payload: B.append((kind, payload))

add("title", "Stage 3 practice data: full run report")
add("subtitle", f"AI Back-Office Clerk · AI in Finance (MAIB AI 217) · Data and evaluation design · {REPORT_DATE}")
add("meta", [["Prepared by", "Yash Petkar (data and evaluation design), drafted with Claude Code"],
             ["Tracks", "GitHub issue #6 (full Stage 3 run and hand-over to the matcher)"],
             ["Data type", "Simulated (made-up) trades only. Not a result of the matcher. Not real files."],
             ["Hold-outs", "Set in a git-ignored file. Their values are not in this report (CLAUDE.md rule 8)."]])

add("h1", "1. Summary in plain words")
add("bullets", [
    f"We generated **{n(MAN['parent_trades'])} made-up parent trades** over {CFG['window']['trading_days']} UK trading days "
    f"({MAN['window'][0]} to {MAN['window'][1]}), with both sides of each trade, contract notes and "
    f"{n(MAN['pdfs'])} PDF notes.",
    f"A further **{n(MAN_T1['parent_trades'])}-trade slice** covers the UK move to T+1 settlement "
    f"({MAN_T1['window'][0]} to {MAN_T1['window'][1]}).",
    f"Each run is tested by {N_M} automatic checks. The T+1 slice passes **{P_T} of {N_T}**. "
    f"The main run passes **{P_M} of {N_M}**.",
    "One failure is a mistake in the check itself, not in the data. Redone correctly, the check passes.",
    f"The other failure is real but small: **{SLIPS} of {n(BROKEN)}** planted breaks "
    f"({pct(SLIPS / BROKEN, 2)}) were hidden by the counterparty's price rounding, so the answer key names a field "
    "that looks unchanged.",
    "Next: fix both, re-run the data (about three hours), confirm every check passes, then share the data "
    "with the matcher without the answer key.",
])

add("h1", "2. What the data is")
add("p", "The generator (src/notegen) builds a world of invented firms, instruments and accounts, then writes "
         "two views of the same trades: our internal books and the counterparty's records. Every firm, person, "
         "account, ISIN, LEI and BIC-style code is invented, and prices are a random walk, not market data.")
add("table", [["Item", "Main run", "T+1 slice"],
              ["Seed", str(MAN["seed"]), f"{MAN_T1['seed']} (+1000 inside the generator)"],
              ["Trade dates", f"{MAN['window'][0]} to {MAN['window'][1]}", f"{MAN_T1['window'][0]} to {MAN_T1['window'][1]}"],
              ["Parent trades", n(MAN["parent_trades"]), n(MAN_T1["parent_trades"])],
              ["Internal fill rows", n(ROWS_INT), n(grab(r'(\d+) internal rows', T['projected size of the full run']['detail']))],
              ["Counterparty fill rows", n(ROWS_CP), n(grab(r'(\d+) counterparty rows', T['projected size of the full run']['detail']))],
              ["Contract notes", n(NOTES), n(grab(r'(\d+) notes', T['projected size of the full run']['detail']))],
              ["PDF notes rendered", n(MAN["pdfs"]), n(MAN_T1["pdfs"])],
              ["Files written", n(len(MAN["files"])), n(len(MAN_T1["files"]))],
              ["Size on disk", f"{CHK['total_bytes'] / 1e6:,.0f} MB", f"{CHK_T1['total_bytes'] / 1e6:,.0f} MB"],
              ["Build and check time", f"{CHK['seconds'] / 3600:.1f} hours", f"{CHK_T1['seconds'] / 60:.0f} minutes"]],
    "Table 1. Size of the run. Times include rebuilding every file a second time to prove the same seed gives the same bytes.")
add("bullets", [
    f"**Markets:** {', '.join(CFG['venues'])} (London, Paris, Frankfurt); currencies GBP and EUR; "
    f"{CFG['instruments']['per_venue']} invented shares per venue.",
    f"**Trades:** each parent trade has 1 to {CFG['parent_trade']['max_fills']} fills "
    f"(mean {FILL_MEAN:.2f}, max {FILL_MAX}). UK buys carry 0.5% SDRT; UK trades above GBP 10,000 carry the GBP 1.50 PTM levy.",
    f"**Counterparties:** {len(CFG['counterparties'])} invented brokers (CP01 to CP08), each with its own account "
    "format, price decimals and pence or pounds pricing. Notes are drawn in six PDF layouts (L1 to L6).",
    f"**Breaks:** {pct(CFG['breaks']['rate'], 0)} of parent trades get one planted break "
    f"(seen: {pct(RATE_SEEN, 2)}, {n(BROKEN)} trades). Seven types, weighted "
    + ", ".join(f"{k} {pct(v, 0)}" for k, v in w.items()) + ".",
    "**Harmless differences** on clean pairs: pence against pounds, price rounding to the counterparty's decimals, "
    "omitted optional fields, and a 1-penny or 1-cent gap on some note totals. The matcher must not call these breaks.",
    "**Splits by trade date:** " + ", ".join(f"{s['name']} {pct(s['fraction'], 0)}" for s in splits)
    + ". The held-out break type, layouts and counterparties appear only in the test part.",
])

add("h1", "3. How the data was checked")
add("p", f"Every run ends with {N_M} automatic checks in eight groups. They recompute the arithmetic from scratch, "
         "test every date against the UK and TARGET calendars, read every PDF back and compare it with the CSV, "
         "confirm the hold-outs stay in their part, confirm no answer-key column leaks into the data files, and "
         "rebuild the whole run to prove it is byte-identical.")
add("table", check_rows(), "Table 2. Every check, as written by the run. Details that would reveal the hold-outs are withheld.")

add("h1", "4. The two failed checks")
add("h2", "4.1 Break-type mix: the check is wrong, not the data")
add("p", "This check asks whether each break type appears about as often as the config says. It forgets one thing: "
         "outside the test part, the generator switches the held-out break type off, so its share moves to the "
         "other six types. Those six therefore appear more often than the plain weights predict, and on 250,000 "
         "trades the gap is larger than the check's tolerance. The T+1 slice has no such switch (the whole slice "
         "counts as held-out), and the 2,000-trade trial is small enough that the gap stayed inside the tolerance.")
add("p", f"**Evidence.** Redoing the check with the switch taken into account puts every type within tolerance. "
         f"The largest gap is **{WORST:.2f} of the allowed tolerance** (1.00 would be the limit).")
add("p", "**Fix.** One change in src/notegen/checks.py: compute the expected count per part of the data. "
         "The data itself does not change.")
add("h2", f"4.2 Price rounding hid {SLIPS} breaks: a real labelling slip")
add("p", "A price break moves the counterparty's price by a few ticks of 0.1%. Some counterparties print prices "
         "with fewer decimals. On a low-priced share, the rounding can swallow the change completely, so the printed "
         "price looks the same as ours. The money total still shows the break, because it was computed from the "
         "changed price.")
add("note", "Illustration (not a record from the data): our price 2.0000, planted price 1.9960. A counterparty "
            "that prints two decimals shows 2.00, which looks the same. For 50 shares, the totals are 100.00 and "
            "99.80, so only the total shows the 20 pence break.")
add("p", f"**Evidence.** The script that builds this report re-reads the data and finds exactly {HIDDEN} such "
         f"records, the same {SLIPS} the check flagged: {pct(SLIPS / BROKEN, 2)} of {n(BROKEN)} broken trades.")
add("p", "**Why it matters.** The answer key labels these records as breaks in the price field, but the price field "
         "looks unchanged. A scorer would count them as missed even though the only evidence is a few pence in the "
         "total. Fixing them before scoring keeps the final numbers fair.")
add("p", "**Fix.** In src/notegen/breaks.py: if the printed price would hide the change, move it on by whole ticks "
         "until it shows. This uses no extra random draws, so all other records should stay the same; the re-run "
         "will confirm it.")

add("h1", "5. What this means for the evaluation")
add("bullets", [
    "Everything here is **simulated data**. Results on it are reported apart from results on real files (rule 7).",
    "The answer key (key/) stays with the data owner. The matcher gets internal/, counterparty/, pdf/ and "
    "manifest.json only, and the Stage 3 reader never opens key/.",
    "The hold-outs are set and the checks confirm they appear only in the test part. Their values are not "
    "written anywhere in git (rule 8).",
    "The test part is locked: it is scored once, for the final report, and never used for tuning.",
    f"Apart from the two failures, the data passes every check: {CLEAN_PAIRS:,} clean pairs differ only by "
    f"listed harmless differences, all {n(NOTE_N)} note totals add up, and all {n(MAN['pdfs'])} PDFs read back "
    "match their CSV rows.",
])

add("h1", "6. Next steps")
add("numbered", [
    "Fix the break-mix check (src/notegen/checks.py) and the price-rounding slip (src/notegen/breaks.py).",
    "Re-run the full data with the same seed and the reproducibility check (about three hours).",
    f"Confirm {N_M} of {N_M} checks pass on both the main run and the T+1 slice, and rebuild this report.",
    "Zip internal/, counterparty/, pdf/ and manifest.json, without key/, for the matcher owner.",
    "Score the locked test part once, at the end, for the final report (due 11 January 2027).",
])

add("h1", "7. How to reproduce")
add("code", "python -m src.notegen --run trial                 # 2,000 trades, all checks, a few minutes\n"
            "python -m src.notegen --run full --confirm-full   # needs hold-outs in config/notegen.local.yaml\n"
            "python docs/stage3-data-report/build_stage3_report.py")
add("p", "The data is written to data/notegen/ and is git-ignored, because it contains the answer key. "
         "config/notegen.local.yaml (the hold-outs) is git-ignored too.")


# ---- leak guard: no hold-out value may appear ----
def all_text():
    out = []
    for kind, payload in B:
        for p in payload:
            if isinstance(p, str):
                out.append(p)
            elif isinstance(p, list):
                out.extend(" ".join(map(str, x)) if isinstance(x, list) else str(x) for x in p)
    return "\n".join(out)


TEXT = all_text()
for lay in HELD["layouts"]:
    rng = "L1 to L6", "L1-L6"
    if re.search(rf"\b{lay}\b", TEXT.replace(rng[0], "").replace(rng[1], "")):
        raise SystemExit("leak: a held-out layout appears in the report")
for cp in HELD["counterparties"]:
    if re.search(rf"\b{cp}\b", TEXT.replace("CP01 to CP08", "")):
        raise SystemExit("leak: a held-out counterparty appears in the report")
if re.search(rf"\b{HELD['break_type']}\s+\d{{2,}}(?![\d%])", TEXT):   # config weights ("20%") are public
    raise SystemExit("leak: a count for the held-out break type appears in the report")


# ---- Markdown ----
def to_md():
    md = []
    for kind, p in B:
        if kind == "title":
            md.append(f"# {p[0]}\n")
        elif kind == "subtitle":
            md.append(f"*{p[0]}*\n")
        elif kind == "meta":
            md.append("| | |\n|---|---|\n" + "\n".join(f"| **{a}** | {b} |" for a, b in p[0]) + "\n")
        elif kind == "h1":
            md.append(f"## {p[0]}\n")
        elif kind == "h2":
            md.append(f"### {p[0]}\n")
        elif kind == "p":
            md.append(p[0] + "\n")
        elif kind == "note":
            md.append(f"> {p[0]}\n")
        elif kind == "bullets":
            md.append("\n".join(f"- {x}" for x in p[0]) + "\n")
        elif kind == "numbered":
            md.append("\n".join(f"{i}. {x}" for i, x in enumerate(p[0], 1)) + "\n")
        elif kind == "code":
            md.append(f"```\n{p[0]}\n```\n")
        elif kind == "table":
            rows, cap = p
            md.append(f"*{cap}*\n")
            md.append("| " + " | ".join(rows[0]) + " |\n|" + "---|" * len(rows[0]) + "\n"
                      + "\n".join("| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in rows[1:]) + "\n")
    md.append("---\n*Built by `docs/stage3-data-report/build_stage3_report.py` from the run's checks and manifest. "
              "No number in this report is typed by hand.*\n")
    return "\n".join(md)


# ---- Word ----
NAVY, BLUE, MUTED = RGBColor(0x14, 0x23, 0x3C), RGBColor(0x17, 0x57, 0xAC), RGBColor(0x5B, 0x66, 0x75)
HEAD, BODY = "Cambria", "Calibri"
INLINE = re.compile(r"(\*\*.+?\*\*)")


def to_docx(path):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin = sec.bottom_margin = Cm(2.0)
    st = doc.styles["Normal"]
    st.font.name, st.font.size = BODY, Pt(10.5)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), BODY)
    st.paragraph_format.space_after = Pt(6)
    for lvl, size, color in ((1, 15, NAVY), (2, 12, BLUE)):
        hs = doc.styles[f"Heading {lvl}"]
        hs.font.name, hs.font.size, hs.font.bold, hs.font.color.rgb = HEAD, Pt(size), True, color
        rf = hs.element.rPr.rFonts
        for a in ("w:ascii", "w:hAnsi", "w:eastAsia"):
            rf.set(qn(a), HEAD)
        hs.paragraph_format.space_before = Pt(14 if lvl == 1 else 9)
        hs.paragraph_format.keep_with_next = True

    def runs(par, text, size=None, color=None, bold=False, italic=False, font=None):
        for part in INLINE.split(text):
            if not part:
                continue
            b = part.startswith("**") and part.endswith("**")
            r = par.add_run(part[2:-2] if b else part)
            r.bold = bold or b
            r.italic = italic
            if size:
                r.font.size = Pt(size)
            if color:
                r.font.color.rgb = color
            if font:
                r.font.name = font

    def shade(cell, fill):
        pr = cell._tc.get_or_add_tcPr()
        s = OxmlElement("w:shd")
        s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), fill)
        pr.append(s)

    def table(rows, widths, size=9, header=True, first_bold=False):
        t = doc.add_table(rows=len(rows), cols=len(rows[0]))
        t.style = doc.styles["Table Grid"]
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, tr in enumerate(t.rows):   # keep rows whole; repeat the header on a new page
            pr = tr._tr.get_or_add_trPr()
            pr.append(OxmlElement("w:cantSplit"))
            if header and i == 0:
                pr.append(OxmlElement("w:tblHeader"))
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                cell = t.cell(i, j)
                cell.width = Cm(widths[j])
                par = cell.paragraphs[0]
                par.paragraph_format.space_after = Pt(1)
                hdr = header and i == 0
                fail = str(val) == "FAIL"
                runs(par, str(val), size=size, bold=hdr or (first_bold and j == 0) or fail,
                     color=RGBColor(0xFF, 0xFF, 0xFF) if hdr else (RGBColor(0xB0, 0x1E, 0x1E) if fail else None))
                if hdr:
                    shade(cell, "14233C")
                elif i % 2 == 0:
                    shade(cell, "F2F5F9")
        doc.add_paragraph().paragraph_format.space_after = Pt(2)

    for kind, p in B:
        if kind == "title":
            par = doc.add_paragraph()
            runs(par, p[0], size=22, color=NAVY, bold=True, font=HEAD)
            par.paragraph_format.space_after = Pt(2)
        elif kind == "subtitle":
            par = doc.add_paragraph()
            runs(par, p[0], size=10.5, color=MUTED, italic=True)
            par.paragraph_format.space_after = Pt(10)
        elif kind == "meta":
            table(p[0], [3.6, 13.0], size=9.5, header=False, first_bold=True)
        elif kind == "h1":
            doc.add_heading(p[0], level=1)
        elif kind == "h2":
            doc.add_heading(p[0], level=2)
        elif kind == "p":
            runs(doc.add_paragraph(), p[0])
        elif kind == "note":
            t = doc.add_table(rows=1, cols=1)
            t.alignment = WD_TABLE_ALIGNMENT.CENTER
            c = t.cell(0, 0)
            c.width = Cm(16.6)
            shade(c, "E8F1FC")
            runs(c.paragraphs[0], p[0], size=9.5, italic=True)
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
        elif kind in ("bullets", "numbered"):
            for x in p[0]:
                par = doc.add_paragraph(style="List Bullet" if kind == "bullets" else "List Number")
                par.paragraph_format.space_after = Pt(3)
                runs(par, x)
        elif kind == "code":
            for line in p[0].splitlines():
                par = doc.add_paragraph()
                par.paragraph_format.space_after = Pt(0)
                runs(par, line, size=8.5, font="Consolas")
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
        elif kind == "table":
            rows, cap = p
            par = doc.add_paragraph()
            runs(par, cap, size=9, color=MUTED, italic=True)
            par.paragraph_format.keep_with_next = True
            widths = [5.0, 5.8, 5.8] if len(rows[0]) == 3 else [1.9, 5.6, 1.6, 1.5, 6.0]
            table(rows, widths, size=9 if len(rows[0]) == 3 else 8)
    par = doc.add_paragraph()
    runs(par, "Built by docs/stage3-data-report/build_stage3_report.py from the run's checks and manifest. "
              "No number in this report is typed by hand.", size=8.5, color=MUTED, italic=True)
    doc.save(path)


if __name__ == "__main__":
    md = to_md()
    (HERE / "README.md").write_bytes(md.encode("utf-8"))   # LF endings, shown by GitHub on the folder page
    to_docx(HERE / f"{STEM}.docx")
    print(f"main {P_M}/{N_M}, t1 {P_T}/{N_T}; mix worst {WORST:.2f}; hidden slips {HIDDEN}; wrote README.md and {STEM}.docx")
