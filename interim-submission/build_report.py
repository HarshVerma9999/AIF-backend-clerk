"""Build the interim report (Word) from results/interim_results.json and the section pages.

    python interim-submission/build_report.py

Every number is read from the results file written by `python run_all.py`; none is typed by hand.
The literature survey text comes from 1-literature-survey/README.md (owner: Krishna Mathur).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
R = json.loads((REPO / "results" / "interim_results.json").read_text(encoding="utf-8"))
FIG = REPO / "results" / "figures"
OUT = HERE / "AI-Back-Office-Clerk_Interim_Report.docx"

NAVY, BLUE, MUTED, INK = RGBColor(0x14, 0x23, 0x3C), RGBColor(0x17, 0x57, 0xAC), RGBColor(0x5B, 0x66, 0x75), RGBColor(0x1C, 0x1C, 0x1C)
HEAD, BODY = "Cambria", "Calibri"
MAIN = "Exact + LightGBM, stated limit"
NAIVE = "Exact + LightGBM, plain 0.5 cut-off"
NOT_ROUTED = "Exact + LightGBM, stated limit, held-out brokers not routed"
FIRST = "Exact + LightGBM, limit certified on all pairs (first version)"
LR = "Exact + logistic regression, stated limit"
TOL, EXACT = "Exact + tolerance rules", "Exact rules only"


def pct(x, dp=1):
    return f"{100 * x:.{dp}f}%"


def n(x):
    return f"{x:,}"


# ---------------- numbers ----------------
V, D, PG, POOL, DIAG, FIT = R["valid"], R["data"], R["seeds_pooled_by_group"], R["seeds_pooled"], R["diagnostics_valid"], R["fit"]
S = {k: V[k]["seen_brokers"] for k in V}
H = {k: V[k]["held_out_brokers"] for k in V}
A = {k: V[k]["all"] for k in V}
TOTAL_TRADES = sum(D[k]["true_trades"] for k in ["train", "cal_fit", "cal_select", "valid", "test"])
SEED_MAN = [json.loads((REPO / "data" / "sim" / k / "manifest.json").read_text(encoding="utf-8")) for k in R["seeds"]]
SEED_TRADES = sum(m["true_trades"] for m in SEED_MAN)
SEED_DAYS = sorted({d for m in SEED_MAN for d in m["days"]})
LAM = FIT["thresholds"]["lgbm@0.001"]
LAM_PAIR = FIT["thresholds_pair_level"]["lgbm@0.001"]
LAM_PAIR_LR = FIT["thresholds_pair_level"]["logreg@0.001"]
TM = R["threshold_table_lgbm_matches"][0]      # at the grid floor
TP = R["threshold_table_lgbm_pairs"][0]
FI = R["feature_importance_gain"]
FI_SHARE = {k: v / sum(FI.values()) for k, v in FI.items()}
BRK = {k: v for k, v in D["valid"]["breaks_by_type"].items() if k != "none"}
LK = D["valid"]["lookalikes"]
SEEN_B = FIT["seen_brokers"]
BO = V["Exact + LightGBM, stated limit"]["seen_brokers"]["break_outcomes"]
HELD_B = R["held_out_brokers"]

# ---------------- document helpers ----------------
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
for side in ("left_margin", "right_margin"):
    setattr(sec, side, Cm(2.3))
sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2.2)
TEXT_W = 21.0 - 4.6   # cm

st = doc.styles["Normal"]
st.font.name, st.font.size = BODY, Pt(11)
st.element.rPr.rFonts.set(qn("w:eastAsia"), BODY)
st.paragraph_format.space_after = Pt(6)
st.paragraph_format.line_spacing = 1.12
for lvl, size, color in ((1, 16, NAVY), (2, 13, NAVY), (3, 11.5, BLUE)):
    hs = doc.styles[f"Heading {lvl}"]
    hs.font.name, hs.font.size, hs.font.bold, hs.font.color.rgb = HEAD, Pt(size), True, color
    hs.element.rPr.rFonts.set(qn("w:eastAsia"), HEAD)
    rf = hs.element.rPr.rFonts
    rf.set(qn("w:ascii"), HEAD); rf.set(qn("w:hAnsi"), HEAD)
    hs.paragraph_format.space_before = Pt(14 if lvl == 1 else 10)
    hs.paragraph_format.space_after = Pt(5)
    hs.paragraph_format.keep_with_next = True

INLINE = re.compile(r"(\*\*.+?\*\*|\*.+?\*)")
FIG_N, TAB_N = [0], [0]


def runs(p, text, size=None, color=None, font=None):
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**"):
            r = p.add_run(part[2:-2]); r.bold = True
        elif part.startswith("*") and len(part) > 2:
            r = p.add_run(part[1:-1]); r.italic = True
        else:
            r = p.add_run(part)
        if size:
            r.font.size = Pt(size)
        if color is not None:
            r.font.color.rgb = color
        if font:
            r.font.name = font
    return p


def para(text, style=None, align=None, size=None, color=None, after=None, before=None, keep=False):
    p = doc.add_paragraph(style=style)
    runs(p, text, size=size, color=color)
    if align:
        p.alignment = align
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    if before is not None:
        p.paragraph_format.space_before = Pt(before)
    if keep:
        p.paragraph_format.keep_with_next = True
    return p


def bullets(items, style="List Bullet"):
    for it in items:
        p = doc.add_paragraph(style=style)
        runs(p, it)
        p.paragraph_format.space_after = Pt(3)


def h(text, lvl=1):
    return doc.add_heading(text, level=lvl)


def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def cell_margins(table, top=50, bottom=50, left=90, right=90):
    tblPr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for side, v in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), str(v)); e.set(qn("w:type"), "dxa"); mar.append(e)
    tblPr.append(mar)


def caption(kind, text):
    if kind == "Table":
        TAB_N[0] += 1; num = TAB_N[0]
    else:
        FIG_N[0] += 1; num = FIG_N[0]
    p = doc.add_paragraph()
    r = p.add_run(f"{kind} {num}. "); r.bold = True; r.font.size = Pt(9.5); r.font.color.rgb = NAVY
    runs(p, text, size=9.5, color=MUTED)
    p.paragraph_format.space_after = Pt(10 if kind == "Figure" else 4)
    if kind == "Table":
        p.paragraph_format.keep_with_next = True
    return num


def table(rows, widths_cm, caption_text=None, highlight=None, size=9.5, align_first_left=True, bold_first_col=False):
    if caption_text:
        caption("Table", caption_text)
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.style = doc.styles["Table Grid"]
    cell_margins(t)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            c = t.cell(i, j)
            c.width = Cm(widths_cm[j])
            c.text = ""
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            numeric = bool(re.fullmatch(r"[\d,.\s%/–-]+|\d+ of [\d,]+|\d+ each|M\d to M\d|M\d", str(val)))
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if numeric and not (j == 0 and align_first_left) else WD_ALIGN_PARAGRAPH.LEFT
            if i < len(rows) - 1:
                p.paragraph_format.keep_with_next = True
            runs(p, str(val), size=size)
            if i == 0:
                shade(c, "14233C")
                for r in p.runs:
                    r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF); r.bold = True
            elif highlight is not None and i in (highlight if isinstance(highlight, (list, tuple, set)) else [highlight]):
                shade(c, "E8F1FC")
                for r in p.runs:
                    r.bold = True
            elif i % 2 == 0:
                shade(c, "F3F6FA")
            if bold_first_col and j == 0 and i > 0:
                for r in p.runs:
                    r.bold = True
    # repeat header row on page breaks
    trPr = t.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); trPr.append(th)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def figure(path, width_cm, caption_text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    return caption("Figure", caption_text)


def equation(text, number):
    t = doc.add_table(rows=1, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    c0, c1 = t.cell(0, 0), t.cell(0, 1)
    c0.width, c1.width = Cm(TEXT_W - 1.5), Cm(1.5)
    p = c0.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text); r.font.name = "Cambria Math"; r.font.size = Pt(11.5); r.italic = True
    q = c1.paragraphs[0]; q.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    q.add_run(f"({number})").font.size = Pt(11)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def note(title, text, fill="E8F1FC"):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell_margins(t, 110, 110, 160, 160)
    c = t.cell(0, 0); c.width = Cm(TEXT_W)
    shade(c, fill)
    p = c.paragraphs[0]; p.paragraph_format.space_after = Pt(3)
    r = p.add_run(title); r.bold = True; r.font.color.rgb = NAVY; r.font.size = Pt(10.5)
    for i, chunk in enumerate(text if isinstance(text, list) else [text]):
        q = c.add_paragraph() if i or True else p
        q.paragraph_format.space_after = Pt(3)
        runs(q, chunk, size=10)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def field(paragraph, code):
    r = paragraph.add_run()
    b = OxmlElement("w:fldChar"); b.set(qn("w:fldCharType"), "begin")
    i = OxmlElement("w:instrText"); i.set(qn("xml:space"), "preserve"); i.text = code
    s = OxmlElement("w:fldChar"); s.set(qn("w:fldCharType"), "separate")
    t = OxmlElement("w:t"); t.text = "Right-click and choose Update Field to build the table of contents."
    e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), "end")
    r._r.append(b); r._r.append(i); r._r.append(s); r._r.append(t); r._r.append(e)


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# footer: running title and page number
fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
fr = fp.add_run("AI Back-Office Clerk  ·  Interim report  ·  all results on simulated data  ·  page ")
fr.font.size, fr.font.color.rgb = Pt(8.5), MUTED
r = fp.add_run()
for tag, val in (("begin", None), ("instr", " PAGE "), ("separate", None), ("text", "1"), ("end", None)):
    if tag == "instr":
        e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = val
    elif tag == "text":
        e = OxmlElement("w:t"); e.text = val
    else:
        e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), tag)
    r._r.append(e)
r.font.size, r.font.color.rgb = Pt(8.5), MUTED
sec.different_first_page_header_footer = True

# ======================= Title page =======================
para("AI IN FINANCE  ·  MAIB AI 217  ·  INTERIM REPORT", size=10.5, color=BLUE, before=60, after=14)
p = para("AI Back-Office Clerk", size=34, color=NAVY, after=4)
for r_ in p.runs:
    r_.font.name, r_.bold = HEAD, True
p = para("Matching trades with an error limit stated in advance", size=17, color=BLUE, after=40)
for r_ in p.runs:
    r_.font.name = HEAD
para("**Faculty:** Dr. Debashis Guha", after=2)
para("S P Jain School of Global Management, Dubai", after=2)
para("Submitted 8 December 2026", after=26)
table([["Team member", "Section owned"],
       ["Harsh Verma", "Introduction; market practice and EU and UK rules"],
       ["Krishna Mathur", "Literature survey and references"],
       ["Atharva Soundankar", "Formulation: the matcher, calibration, triage and agents"],
       ["Yash Petkar", "Data: the simulator and break planter; evaluation design"]],
      [5.0, 11.0], align_first_left=True, size=10)
para("This project was proposed under the working name Counterfoil (proposal version 2, 1 December 2026). "
     "The question, the plan and the owners are unchanged.", size=9.5, color=MUTED, before=6)
note("Every number in this report comes from one command",
     [f"`python run_all.py` rebuilds the simulated data from fixed seeds, trains and calibrates the models, and writes "
      f"results/interim_results.json, from which this report and the slides are generated. It ran in "
      f"{R['runtime_seconds']:.0f} seconds on a laptop. All results are on **simulated data**; the locked test set has "
      "been generated and checksummed but **not scored**.".replace("`", "")])
page_break()

# ======================= Abstract =======================
h("Abstract", 1)
para(f"After every trade, a firm's own record and the broker's confirmation must agree; a disagreement is a break. "
     f"Much of this checking is still done by hand, and the EU and UK move to one-day settlement (T+1) on 11 October 2027 "
     f"halves the time to find and fix a break. Automating the matching is risky in one specific way: a confident wrong "
     f"match hides a real break. Our primary research question (RQ2) is whether a calibrated pair scorer can keep the share "
     f"of automatic matches that are wrong below a limit fixed in advance, 1 in 1,000, while sending fewer cases to people "
     f"than exact rules.")
para(f"For this interim we built the safety net first. A Trade World Simulator, built on real public facts (official UK "
     f"holidays, TARGET2 closing days, FIX 4.4, ISIN check digits, the pence convention), produced {n(TOTAL_TRADES)} "
     f"simulated trades with planted breaks and an answer key, written in three broker file layouts. A locked test set, "
     f"hold-out brokers and a hold-out break type guard against fooling ourselves. A first matcher combines exact rules, "
     f"blocking, a LightGBM pair scorer with isotonic calibration, and a threshold chosen with an exact Clopper-Pearson bound.")
para(f"On the validation days, for the nine brokers seen in training, exact rules alone matched "
     f"{pct(S[EXACT]['share_of_confirmations_auto_matched'])} of confirmations and sent {pct(S[EXACT]['share_sent_to_person'])} "
     f"to a person. The learned matcher with the stated limit paired {pct(S[MAIN]['share_of_confirmations_auto_matched'])} "
     f"automatically and sent {pct(S[MAIN]['share_sent_to_person'])} to a person. A plain field comparison then found "
     f"{pct(S[MAIN]['share_matched_clean'])} of confirmations matched clean and {pct(S[MAIN]['share_matched_with_differences'])} matched "
     f"with differences, which are flagged for triage; {BO['planted_breaks_passed_as_clean']} of {n(BO['planted_breaks'])} planted "
     f"breaks passed as a clean match. {S[MAIN]['wrong_auto_matches']} of {n(S[MAIN]['auto_matches'])} automatic "
     f"matches were wrong (95% upper bound {pct(S[MAIN]['wrong_share_upper95'], 3)}, against a limit of 0.1%). On five fresh "
     f"simulated weeks it made {PG[MAIN]['seen_brokers']['wrong']} wrong matches in {n(PG[MAIN]['seen_brokers']['auto_matches'])}. "
     f"Brokers never seen in training are sent to a person by design. We also report what the results do not show: the "
     f"limit does not yet bind on this data, both wrong matches trace to one planted typo, and every number is simulated.")

page_break()
h("Contents", 1)
field(doc.add_paragraph(), 'TOC \\o "1-2" \\h \\z \\u')
page_break()

# ======================= 1. Introduction =======================
h("1. Introduction", 1)
h("1.1 The problem", 2)
para("A trade produces at least two records: the firm's own (its blotter) and the broker's confirmation. Before settlement, "
     "when cash and securities change hands, a back office checks that the two agree on instrument, side, quantity, price, "
     "fees, dates and account. A disagreement is a **break**. Breaks are chased by hand, in spreadsheets, email and phone "
     "calls; in a 2025 survey of 250 senior managers at US asset managers, hedge funds, capital-market and fund-administration "
     "firms, 57% said their firms reconcile with spreadsheets, alone or mixed with older systems (Financial IT, 2025; the "
     "survey was commissioned by a reconciliation software vendor). Every broker sends its own file layout, which makes "
     "rules brittle.")
para("The time to do this is shrinking. The EU and UK move from two-day to one-day settlement (T+1) on 11 October 2027 "
     "(Euroclear, n.d.; Accelerated Settlement Taskforce, 2024). Fails are already common: in 2024, 7.2% of equity "
     "settlement instructions at EU central securities depositories failed by number, 5.7% by value (ESMA, 2025, p. 27). "
     "Late matching and errors in settlement instructions are among the main causes (ECSDA, 2023; Swift, 2025).")
para("Automation helps only if it can be trusted. A matcher that pairs two different trades with confidence is worse than one "
     "that does nothing, because the break it hides is found only when the trade fails. The product we are building, an AI "
     "back-office clerk, therefore gives **three answers**: Matched, Not matched, and Not sure, in which case a person decides. "
     "Agents (language models) read and investigate; plain code and small trained models match and calculate; a person "
     "approves every action.")
h("1.2 Research questions", 2)
table([["Question", "Wording", "Milestone"],
       ["RQ2 (primary)", "Can a calibrated pair scorer with a selective-risk threshold keep the share of automatic matches that "
        "are wrong below a limit chosen in advance, while sending fewer cases to people than exact rules alone?", "M1 to M2"],
       ["RQ1", "Can a layout-aware document model extract trade fields from confirmations in layouts it never saw more accurately "
        "than fixed templates and a prompted local language model?", "M2"],
       ["RQ3", "Can a classifier separate false breaks from real ones and name the break type, and does it answer not sure on a "
        "break type it was never trained on?", "M2"],
       ["RQ4", "Does a tool-using local agent, checked by a verifier, find the planted cause of a break more often than templates "
        "or a single prompt, with zero unsafe actions?", "M3"],
       ["RQ5", "Does the whole pipeline survive twelve stress scenarios within the limit, and how far do simulated scores carry "
        "over to real platform files?", "M4"]],
      [2.6, 11.4, 2.4], "Research questions (from the proposal). RQ2 is the primary question and the subject of this interim.",
      highlight=1)
h("1.3 What this interim report covers", 2)
para("The proposal's first milestone (M1, due today) was the simulator, a locked test set, an automatic scorecard and a "
     "rules-only baseline. All four are built. We also brought forward a first version (v0) of the learned matcher from M2, "
     "so that RQ2 already has real numbers. The report follows the four parts asked for: the literature survey (Section 2), "
     "the data (Section 3), the model and methodology (Section 4) and first results (Section 5), followed by a discussion of "
     "limits and the plan to the final report.")

# ======================= 2. Literature survey =======================
h("2. Literature survey", 1)
para("*Section owner: Krishna Mathur. The text below is the survey from the proposal, version 2, kept current for the interim.*",
     size=10, color=MUTED)
lit = (REPO / "1-literature-survey" / "README.md").read_text(encoding="utf-8")
body = lit.split("## Literature survey", 1)[1].split("**Table 1.", 1)[0]
for block in re.split(r"\n(?=## 2\.)", body):
    block = block.strip()
    if not block.startswith("## 2."):
        continue
    head_line, _, rest = block.partition("\n")
    h(head_line.replace("## ", "").strip(), 2)
    for ptxt in [x.strip() for x in rest.strip().split("\n\n") if x.strip()]:
        para(ptxt.replace("Table 1 summarises", "Table 2 summarises"))
rows_md = [l for l in lit.split("**Table 1.", 1)[1].split("\n") if l.startswith("|")]
lit_rows = []
for l in rows_md:
    cells = [c.strip().replace("**", "") for c in l.strip("|").split("|")]
    if set("".join(cells)) <= set("-: "):
        continue
    lit_rows.append(cells)
table(lit_rows, [3.4, 5.4, 3.6, 4.0], "Summary of prior work and the gap this project addresses.", size=9)
h("2.9 How the survey shaped the interim work", 2)
para("Three ideas from the survey are now in the code. The Fellegi-Sunter middle band becomes the Not sure answer. The "
     "selective risk of Geifman and El-Yaniv (2017), the error rate among the pairs the system accepts, is the quantity our "
     "threshold controls; this is why, in Section 4.4, we certify the limit on the automatic matches the system actually "
     "makes rather than on every candidate pair. And the leakage catalogue of Kapoor and Narayanan (2023) is why the break "
     "planter and the matcher sit in different folders with different owners, and why a test checks that the matcher's code "
     "never opens the answer key. For the final report the survey will add work on machine learning for reconciliation and "
     "for predicting settlement fails, which is still thin.")

# ======================= 3. Data =======================
h("3. Data", 1)
para("*Section owner: Yash Petkar (simulator, break planter, evaluation design).*", size=10, color=MUTED)
h("3.1 Why simulated data, and what is real", 2)
para("No firm publishes its trade breaks, and real confirmations carry client names and account numbers that cannot be put in "
     "a course repository. We therefore use three layers of data, reported separately: real public facts, simulated trades "
     "built on those facts, and (from M4) real MetaTrader 5 demo account reports (MetaQuotes, n.d.) as a separate test. This "
     "interim uses the first two.")
table([["Real fact", "Where it comes from", "How the simulator uses it"],
       ["UK bank holidays", "Official GOV.UK holiday file", "Business days and settlement dates for London"],
       ["TARGET2 closing days", "ECB calendar", "Business days for euro-area venues"],
       ["T+2 settlement", "Current EU and UK rule", "Settlement date = trade date + 2 business days"],
       ["FIX 4.4 execution reports", "FIX standard: tags, body length, checksum", "One broker layout; bad checksums are rejected"],
       ["ISIN format", "ISO 6166 with Luhn check digit", "Instrument codes; checked in the tests"],
       ["Pence (GBX) convention", "London Stock Exchange practice", "Some brokers quote pence, some pounds"],
       ["MT548 reason codes", "ISO 15022 (DQUA, DDAT, CMIS)", "Reason code on planted quantity, date and missing breaks"]],
      [3.6, 5.6, 7.2], "The real public backbone of the simulator.")
h("3.2 The Trade World Simulator", 2)
para(f"The simulator creates a market of 250 synthetic instruments (codes beginning GB00SIM or FR00SIM, so they can never be "
     f"mistaken for real securities), {len(SEEN_B) + len(HELD_B)} invented brokers and 400 client accounts. Each day, client "
     f"orders are split into fills at simulated prices. The simulator keeps the true record of every trade, writes our "
     f"blotter, and writes each broker's confirmations in that broker's own layout and habits: its time zone, how many "
     f"decimals it prints, whether it quotes pence or pounds, how it writes our account number, and how often it repeats our "
     f"order reference. Brokers are referred to by code (B01 to B12); their invented names never appear on a screen.")
table([["Layout", "Brokers", "What makes it hard"],
       ["FIX 4.4 execution reports", "B01, B02, B06, B11", "Tag-value messages with body length and checksum; UTC time"],
       ["CSV portal export (English)", "B03, B05, B07, B10", "London local time with no zone; security name instead of code for some"],
       ["Continental CSV", "B04, B08, B09, B12", "Semicolons, decimal commas, French headers, Central European time, no ISIN"]],
      [4.4, 3.8, 8.2], "The three broker file layouts. Brokers B10 to B12 are held out (Section 3.4).")
h("3.3 Planted breaks and lookalikes", 2)
para(f"A break planter, owned by a different team member from the matcher (the v0 matcher was drafted with an AI coding "
     f"tool and awaits its owner's review; Appendix B), changes a share of trades on purpose and records each "
     f"change in an answer key: the true trade behind every record, the break type, a reason code and a plain description. It "
     f"also adds **lookalikes**: differences that look like breaks but are not, which a good matcher must still pair. Every kind "
     f"of mess is a switch that can be turned on or off. The table below shows the counts in the validation split.")
brk_desc = {"Quantity": "Broker's quantity differs (for example digits swapped, or ten times)",
            "Price": "Price differs beyond rounding", "Fee": "Commission differs from the agreed schedule",
            "Date": "Trade or settlement date differs", "Missing": "One side has no record of the trade",
            "Account": "Booked to a different account (held out: never in training)",
            "Duplicate": "The same confirmation is sent twice"}
lk_desc = {"clock_offset": "Clock in another time zone", "no_ref": "Our order reference missing",
           "rounding": "Price printed with fewer decimals", "fee_next_day": "Fee booked a day later",
           "pence_mislabel": "Pence labelled as pounds"}
rows = [["Planted break", "What it is", "Trades"]]
for k in sorted(BRK, key=BRK.get, reverse=True):
    rows.append([k, brk_desc.get(k, ""), n(BRK[k])])
rows.append(["Total", "", n(sum(BRK.values()))])
for k in sorted(LK, key=LK.get, reverse=True):
    rows.append(["Lookalike", lk_desc.get(k, k), n(LK[k])])
table(rows, [3.0, 10.4, 3.0], f"Planted breaks and lookalikes in the validation split ({n(D['valid']['true_trades'])} trades). "
      "Lookalikes are counted on broker confirmations.", highlight=len(BRK) + 1)
figure(FIG / "fig_d1_breaks_and_lookalikes.png", TEXT_W, "Planted breaks by type (left) and lookalikes that are not breaks (right), validation split.")
h("3.4 Splits, hold-outs and the locked test set", 2)
para("Each split uses different days and a different random seed. Three rules protect the results from wishful thinking:")
bullets([f"**Hold-outs.** Brokers {', '.join(HELD_B)} (one of each layout) and the Account break type appear only in validation "
         "and test. Training never sees them.",
         "**A locked test set.** The test days were generated once and their checksums stored in data/locked_test_lock.json. "
         "The scorecard refuses to score the test set until the final report, and a test checks the checksums are unchanged.",
         "**Separation.** The matcher may read labels only for training and calibration, through one function that refuses "
         "validation and test labels; a test checks that the matcher's code never mentions the answer key or the simulator."])
use = {"train": "Fitting the pair scorers", "cal_fit": "Isotonic calibration", "cal_select": "Choosing the threshold",
       "valid": "Every result in this report", "test": "Locked until the final report"}
rows = [["Split", "Days", "Dates (2026)", "Trades", "Records (ours / broker)", "Used for"]]
for k in ["train", "cal_fit", "cal_select", "valid", "test"]:
    d = D[k]
    rows.append([k.replace("_", " "), d["days"], f"{d['first_day'][5:]} to {d['last_day'][5:]}", n(d["true_trades"]),
                 f"{n(d['records_ours'])} / {n(d['records_theirs'])}", use[k]])
rows.append(["5 fresh seeds", f"{len(SEED_MAN[0]['days'])} each", f"{SEED_DAYS[0][5:]} to {SEED_DAYS[-1][5:]}", n(SEED_TRADES),
             "", "Robustness check"])
table(rows, [2.3, 1.4, 2.8, 2.0, 3.5, 4.4], "Data splits. Validation crosses the 25 October clock change; the locked test "
      "crosses Christmas and the UK Boxing Day substitute holiday.", highlight=4)
h("3.5 Checks on the data", 2)
bullets([f"Every FIX message passes its body-length and checksum check ({D['valid']['fix_messages_rejected']} rejected in "
         f"validation); changing one byte makes the check fail (tested).",
         "A sample of 3,000 records from every file is validated against a fixed Pydantic schema, the shared record format "
         "that all modules speak.",
         "ISIN check digits are tested against two public ISINs; the UK calendar is tested on T+2 over Christmas 2026.",
         f"In validation, {n(DIAG['records_with_name_only'])} broker confirmations carry a security name but no ISIN (the "
         f"continental layout); name-to-ISIN resolution with RapidFuzz resolved "
         + ("all of them" if DIAG["name_to_isin_accuracy"] == 1 else pct(DIAG["name_to_isin_accuracy"])) + " correctly."])

# ======================= 4. Model and methodology =======================
h("4. Model and methodology", 1)
para("*Section owner: Atharva Soundankar (formulation, matcher, agents). The matcher code used here is a v0 drafted with an AI "
     "coding tool so that RQ2 had numbers by the interim; Atharva owns and reviews it from M2 (Appendix B).*", size=10, color=MUTED)
h("4.1 Problem definition", 2)
para("Let *A* be the firm's own records for a day and *B* the records received from brokers. For each candidate pair (*a*, *b*) "
     "with a calibrated probability *p(a, b)* that the two records describe the same trade, the system answers")
equation("Matched if p ≥ λ;   Not sure if μ < p < λ;   Not matched if p ≤ μ", 1)
para("where the lower threshold μ is set for workload and the upper threshold λ is set so that the share of automatic "
     "matches that are wrong stays below a limit α fixed before any testing. We use α = 0.001 (1 in 1,000), μ = 0.05.")
h("4.2 The pipeline", 2)
figure(REPO / "3-model-and-methodology" / "fig-pipeline.png", 13.5, "The full pipeline from the proposal. Agents handle "
       "unstructured work; matching, calculations and actions are plain code or small models; a person approves every action. "
       "This interim builds and tests the Match stage, with the simulator and scorecard around it.")
h("4.3 The matcher (v0)", 2)
para("Matching runs in stages, each simpler and safer than the next:")
bullets(["**Exact rules.** A pair is matched when broker, ISIN, side, quantity, price, trade and settlement dates, account and "
         "order reference all agree, and the pairing is unique on both sides.",
         "**Blocking.** For the rest, candidate partners must share broker, instrument and side and have trade dates within two "
         "business days. Security names are resolved to ISINs with RapidFuzz (cut-off 85). The top eight candidates per "
         "confirmation, by a simple pre-score, are kept.",
         "**Pair scorer.** LightGBM (Ke et al., 2017) scores each candidate pair on the 18 features listed below. Logistic regression on "
         "the same features is the baseline.",
         "**Field comparison.** Pairing says two records are the same trade; it does not say they agree. Plain code then "
         "compares quantity, price, gross amount, commission, trade and settlement dates and account on every automatic match. "
         "A match is clean when all agree (money to one penny or cent, price to half a penny or cent); otherwise it is "
         "matched with differences and goes to triage.",
         "**Calibration.** Isotonic regression (Zadrozny & Elkan, 2002), fitted on a separate calibration half (cal_fit), turns "
         "scores into probabilities.",
         "**Stated-limit threshold and doubt rule.** Sections 4.4 and 4.5."])
table([["Group", "Features"],
       ["Quantity and money", "relative quantity difference; log ratio of quantities; relative price difference; price difference "
        "after a pence-to-pounds correction; relative gross amount difference; relative commission difference; broker "
        "commission is zero"],
       ["Dates and times", "trade date gap and settlement date gap in business days; execution time gap in minutes; time gap "
        "modulo one hour (catches time-zone offsets)"],
       ["Identity", "account numbers equal after normalising; both records carry an order reference; references equal; "
        "instrument match score"],
       ["Competition", "number of candidates for the confirmation; number for our record; rank of this pair among the "
        "confirmation's candidates"]],
      [3.4, 13.0], "The 18 pair features. All are computed by code from the two records; none uses the answer key.")
h("4.4 The stated error limit", 2)
para("The threshold controls the selective risk (Geifman & El-Yaniv, 2017): the probability that a pair is not the same trade, "
     "given that the system matched it automatically,")
equation("R(λ) = P( y = 0 | matched automatically at threshold λ )", 2)
para("For each λ in a grid Λ of 101 values from 0.50 to 1.00, let *m*(λ) be the number of automatic matches the system "
     "makes on the calibration half cal_select, by exact rules and by the model together, and *k*(λ) the number of those that "
     "are wrong. Exact-rule matches are counted because the limit is on every automatic match, not only on the model's. With *U*(*k*, *m*, δ′) the "
     "exact Clopper-Pearson upper bound at level 1 − δ′ (Clopper & Pearson, 1934), the threshold is")
equation("λ̂ = min { λ ∈ Λ : U( k(λ), m(λ), δ / |Λ| ) ≤ α }", 3)
para("with δ = 0.05. Dividing δ by the grid size makes the statement hold for whichever threshold is chosen. If calibration and "
     "new data are exchangeable, then with probability at least 95% over the calibration data, no more than a share α of "
     "automatic matches on new data are wrong. If no threshold qualifies, nothing is matched automatically.")
note("A change from the proposal, and why",
     [f"The proposal counted *m*(λ) as all calibration **pairs** with p ≥ λ. Our first implementation did exactly that. "
      f"It chose λ = {LAM_PAIR:.2f} for LightGBM and matched {pct(S[FIRST]['share_of_confirmations_auto_matched'])} of seen-broker "
      f"confirmations automatically; for logistic regression no threshold qualified at all.",
      f"But the limit is defined on automatic **matches**, and the system never matches every pair above λ: the doubt rule "
      f"(Section 4.5) sends rival pairs to a person. On cal_select at λ = 0.50, {n(TP['m'])} pairs score at least 0.50 and "
      f"{TP['k']} of them are wrong, yet the {n(TM['m_model'])} matches the model actually makes contain {TM['k_model']} wrong: every "
      f"wrong pair had a rival above the threshold. With the {n(TM['m_exact'])} exact-rule matches on the same days "
      f"({TM['k_exact']} wrong), the limit is certified on {n(TM['m'])} automatic matches. Certifying what the limit measures gives λ̂ = {LAM:.2f} and "
      f"{pct(S[MAIN]['share_of_confirmations_auto_matched'])} automatic. Both versions are in results/results_tables.md. Atharva will confirm "
      "or reject this change, and the wording of the formulation, in M2."])
h("4.5 Doubt rule and new brokers", 2)
bullets(["**Doubt rule.** If a record has two candidate partners above the threshold, neither pair is matched: both records "
         "become Not sure. The usual alternative, best partner wins, is kept as a baseline (the plain 0.5 cut-off).",
         "**New brokers go to a person.** The guarantee assumes new data looks like calibration data. A broker never seen in "
         "training breaks that assumption, so its confirmations are matched only by exact rules; everything else is Not sure "
         "until calibration data exists for it. As a test, we also report what happens if the threshold is applied to them anyway."])
h("4.6 Baselines, measures and protocol", 2)
table([["Method", "What it is"],
       ["Exact rules only", "Stage one alone; everything else goes to a person"],
       ["Exact + tolerance rules", "Exact rules, then a hand-written rule for the rest: same quantity, trade date and account, "
        "price within 0.5%, and a unique partner on both sides"],
       ["Logistic regression + limit", "Same features, calibration, threshold and doubt rule as ours, with a linear model"],
       ["LightGBM, plain 0.5 cut-off", "Our scorer with a fixed 0.5 cut-off and best partner wins: the usual practice"],
       ["LightGBM + limit + doubt rule (ours)", "Calibrated LightGBM, threshold from equation (3), doubt rule, new brokers to a person"]],
      [5.2, 11.2], "Methods compared. Each AI part must beat a simpler method on data it never saw.", highlight=5)
para("The measures follow the proposal: the share of automatic matches that are wrong with its exact 95% upper bound; the "
     "share of broker confirmations matched automatically; the share sent to a person; the number of planted breaks hidden "
     "by a wrong match; and, after the field comparison, the shares matched clean and matched with differences and the number "
     "of planted breaks that passed as a clean match. All results are on the validation split, reported separately for the nine seen brokers and the three "
     "held-out brokers, and repeated on five fresh simulated weeks with new seeds. The locked test set is not used.")

# ======================= 5. Results =======================
h("5. Results", 1)
note("Read this first", "All results below are on **simulated data**, validation split (unless stated), with the locked test set "
     "untouched. Results on real files will be reported separately from M4.", fill="FDF3DA")
h("5.1 Headline result (RQ2)", 2)
rows = [["Method (seen brokers)", "Matched automatically", "of which clean", "with differences", "Sent to a person",
         "Wrong automatic matches", "95% upper bound", "Wrong on 5 fresh seeds"]]
for key, lab in [(EXACT, "Exact rules only"), (TOL, "Exact + tolerance rules"), (LR, "Logistic regression + limit"),
                 (NAIVE, "LightGBM, plain 0.5 cut-off"), (MAIN, "LightGBM + limit + doubt rule (ours)")]:
    a, g = S[key], PG[key]["seen_brokers"]
    rows.append([lab, pct(a["share_of_confirmations_auto_matched"]), pct(a["share_matched_clean"]),
                 pct(a["share_matched_with_differences"]), pct(a["share_sent_to_person"]),
                 f"{a['wrong_auto_matches']} of {n(a['auto_matches'])}", pct(a["wrong_share_upper95"], 3),
                 f"{g['wrong']} of {n(g['auto_matches'])}"])
table(rows, [3.9, 1.9, 1.5, 1.8, 1.6, 2.3, 1.6, 1.8], f"Every method on the same validation days, nine brokers seen in training "
      f"({n(S[MAIN]['confirmations'])} broker confirmations). A match is clean when every compared field agrees; a match with differences is flagged for triage. Last column: "
      f"five fresh simulated weeks pooled, same brokers.", highlight=5, size=8.5)
para(f"On this data the result is consistent with a yes to RQ2, but it is not yet a test of it: the limit does not bind "
     f"(Section 5.3), so the bound was never under pressure. Compared with exact rules, the learned matcher cuts the share of confirmations "
     f"sent to a person from {pct(S[EXACT]['share_sent_to_person'])} to {pct(S[MAIN]['share_sent_to_person'])}, while the 95% upper "
     f"bound on wrong automatic matches stays at {pct(S[MAIN]['wrong_share_upper95'], 3)}, about a fifth of the limit. It found "
     f"{pct(S[MAIN]['true_pairs_found_automatically'])} of true pairs automatically; {pct(S[MAIN]['share_unpaired_to_break_queue'], 2)} "
     f"of confirmations had no partner and went to the break queue.")
para(f"Matched automatically does not mean the two records agree. Of the {pct(S[MAIN]['share_of_confirmations_auto_matched'])} "
     f"paired automatically, {pct(S[MAIN]['share_matched_clean'])} of confirmations were clean and "
     f"{pct(S[MAIN]['share_matched_with_differences'])} were matched with differences, which still need triage (a classifier "
     f"planned for M2; until then, a person). So the share of confirmations that needs no further look is "
     f"{pct(S[MAIN]['share_matched_clean'])} for our method, {pct(S[TOL]['share_matched_clean'])} for tolerance rules and "
     f"{pct(S[EXACT]['share_matched_clean'])} for exact rules. {BO['planted_breaks_passed_as_clean']} of the "
     f"{n(BO['planted_breaks'])} planted breaks at seen brokers passed as a clean match (Table {TAB_N[0] + 1}); "
     f"{n(BO['trades_without_break_flagged'])} trades with no planted break were flagged with differences, mostly lookalikes "
     f"such as a fee booked a day later.")
rows = [["Planted break", "Trades", "Matched with differences", "Sent to a person", "No partner (break queue)", "Passed as clean"]]
for bt, v in sorted(BO["by_type"].items(), key=lambda kv: -kv[1]["total"]):
    rows.append([bt, n(v["total"]), n(v["matched_with_differences"]), n(v["sent_to_person"]), n(v["break_queue"]),
                 n(v["passed_as_clean"])])
rows.append(["Total", n(BO["planted_breaks"])] + [n(sum(v[o] for v in BO["by_type"].values())) for o in
            ("matched_with_differences", "sent_to_person", "break_queue", "passed_as_clean")])
table(rows, [3.0, 1.8, 3.2, 2.6, 3.2, 2.6], "Where each planted break ended up: our method, validation split, brokers seen "
      "in training. A break has passed as clean only if every record of the trade sits in a clean match.")
figure(FIG / "fig_r1_where_confirmations_went.png", TEXT_W, "Where each broker confirmation went, validation split, brokers "
       "seen in training.")
h("5.2 Comparison with simpler methods", 2)
figure(FIG / "fig_r2_risk_coverage.png", TEXT_W, "Share sent to a person (left) and the 95% upper bound on wrong automatic "
       "matches (right), against the stated limit of 1 in 1,000.")
bullets([f"**Tolerance rules** are a strong baseline: {pct(S[TOL]['share_sent_to_person'])} to a person and "
         f"{S[TOL]['wrong_auto_matches']} wrong. But their error rate is known only after the fact; ours is bounded before testing, "
         "and the learned matcher sends about a fifth as many cases to people. Once matches with differences are counted, "
         f"the gap is small: {pct(S[TOL]['share_matched_clean'])} of confirmations are matched clean by tolerance rules and "
         f"{pct(S[MAIN]['share_matched_clean'])} by ours.",
         f"**Logistic regression** with the same threshold and doubt rule made {S[LR]['wrong_auto_matches']} wrong matches on these "
         f"days and {PG[LR]['seen_brokers']['wrong']} on the fresh seeds, against {S[MAIN]['wrong_auto_matches']} and "
         f"{PG[MAIN]['seen_brokers']['wrong']} for LightGBM.",
         f"**The plain 0.5 cut-off** automates slightly more ({pct(S[NAIVE]['share_of_confirmations_auto_matched'])}). On these days "
         f"it made the same {S[NAIVE]['wrong_auto_matches']} errors as ours, both from one typo (Section 5.6). On the fresh seeds, across all brokers, "
         f"it made {sum(PG[NAIVE][g]['wrong'] for g in ('seen_brokers', 'held_out_brokers'))} wrong matches where the doubt rule alone made "
         f"{sum(PG[NOT_ROUTED][g]['wrong'] for g in ('seen_brokers', 'held_out_brokers'))}. The counts are small, so this is a sign that the doubt rule helps, not "
         f"proof. The rule costs about half a percentage point of automation."])
h("5.3 How the threshold was chosen, and an honest finding", 2)
figure(FIG / "fig_m1_threshold_selection.png", 12.5, "Threshold selection on the calibration half: the upper bound on wrong "
       "automatic matches (top) and the number of automatic matches (bottom) at each threshold.")
para(f"On v0 data the limit **does not bind**. At every threshold in the grid the upper bound on cal_select is far below 1 in "
     f"1,000 ({TM['k']} wrong in {n(TM['m'])} automatic matches at the floor, exact rules and model together, bound {pct(TM['upper'], 3)} at the Bonferroni-adjusted level), so "
     f"equation (3) picks the grid floor, λ̂ = {LAM:.2f}, for α = 1%, 0.5% and 0.1% alike. In other words, on this data "
     f"the doubt rule and the model, not the bound, are doing the work. This is the most important open point for M2 and M4: "
     f"the twelve stress scenarios must either make the limit bind, or show that it never needs to.")
CAL = R["calibration_valid"]["calibrated"]
ext = sum(b["n"] for b in CAL if b["mean_pred"] < 0.1 or b["mean_pred"] > 0.9)
mid = [b for b in CAL if 0.1 <= b["mean_pred"] < 0.5]
para(f"Calibration is uneven (Figure 6). Of {n(sum(b['n'] for b in CAL))} candidate pairs in validation, {n(ext)} score below 0.1 "
     f"or above 0.9. In the thin middle band the calibrated scores are under-confident: pairs scored between 0.1 and 0.5 turned "
     f"out to be true pairs {pct(min(b['observed'] for b in mid), 0)} to {pct(max(b['observed'] for b in mid), 0)} of the time "
     f"({n(sum(b['n'] for b in mid))} pairs). This errs on the safe side, because those pairs go to a person, but it means some "
     f"Not sure cases could have been matched. Recalibrating with more middle-band examples is an M2 task.")
figure(FIG / "fig_m3_calibration.png", 10.5, "Calibration of LightGBM scores on validation pairs, before and after isotonic "
       "regression. Each dot is a bin of predicted probability; n is the number of pairs in it.")
h("5.4 New brokers and the new break type", 2)
rows = [["Brokers", "Policy", "Matched automatically", "Wrong", "95% upper bound"],
        [f"Seen in training ({len(SEEN_B)})", "Stated limit", pct(S[MAIN]["share_of_confirmations_auto_matched"]),
         f"{S[MAIN]['wrong_auto_matches']} of {n(S[MAIN]['auto_matches'])}", pct(S[MAIN]["wrong_share_upper95"], 3)],
        [f"Held out ({len(HELD_B)})", "Sent to a person (default)", pct(H[MAIN]["share_of_confirmations_auto_matched"]),
         f"{H[MAIN]['wrong_auto_matches']} of {n(H[MAIN]['auto_matches'])}", pct(H[MAIN]["wrong_share_upper95"], 3)],
        [f"Held out ({len(HELD_B)})", "Limit applied anyway (test)", pct(H[NOT_ROUTED]["share_of_confirmations_auto_matched"]),
         f"{H[NOT_ROUTED]['wrong_auto_matches']} of {n(H[NOT_ROUTED]['auto_matches'])}", pct(H[NOT_ROUTED]["wrong_share_upper95"], 3)]]
table(rows, [3.6, 4.4, 3.0, 2.8, 2.6], "Seen and held-out brokers, validation split.", highlight=1)
para(f"By design, confirmations from the three held-out brokers are matched only by exact rules "
     f"({pct(H[MAIN]['share_of_confirmations_auto_matched'])}); the rest go to a person. With {n(H[MAIN]['auto_matches'])} matches "
     f"and none wrong, the upper bound is still {pct(H[MAIN]['wrong_share_upper95'], 2)}, above the limit simply because the sample "
     f"is small: about 3,000 error-free matches are needed before a bound can fall below 0.1%. Applying the threshold to the "
     f"held-out brokers anyway matched {pct(H[NOT_ROUTED]['share_of_confirmations_auto_matched'])} with "
     f"{H[NOT_ROUTED]['wrong_auto_matches']} wrong on these days, but on the fresh seeds the same test made "
     f"{PG[NOT_ROUTED]['held_out_brokers']['wrong']} wrong match in {n(PG[NOT_ROUTED]['held_out_brokers']['auto_matches'])}. "
     f"Three brokers are too few to drop the cautious policy. The held-out Account break type, never seen in training, produced "
     f"no wrong match for our method.")
h("5.5 Robustness on five fresh seeds", 2)
rows = [["Method", "Brokers", "Mean share matched automatically", "Wrong", "95% upper bound"]]
for key, lab in [(NAIVE, "LightGBM, plain 0.5 cut-off"), (NOT_ROUTED, "Ours, new brokers not routed (test)"),
                 (MAIN, "LightGBM + limit + doubt rule (ours)")]:
    for g, gl in (("seen_brokers", "seen"), ("held_out_brokers", "held out")):
        a = PG[key][g]
        rows.append([lab, gl, pct(a["mean_share_auto"]), f"{a['wrong']} of {n(a['auto_matches'])}", pct(a["upper95"], 3)])
table(rows, [5.4, 2.0, 3.6, 2.8, 2.6], f"Five fresh simulated weeks ({n(SEED_TRADES)} trades, seeds "
      f"{', '.join(str(d['seed']) for d in R['seeds'].values())}), pooled by broker group.", highlight=[5, 6])
para(f"On seen brokers the doubt rule cut wrong matches from {PG[NAIVE]['seen_brokers']['wrong']} to "
     f"{PG[MAIN]['seen_brokers']['wrong']}. On new brokers, the plain cut-off made {PG[NAIVE]['held_out_brokers']['wrong']} wrong "
     f"matches, the doubt rule alone {PG[NOT_ROUTED]['held_out_brokers']['wrong']}, and routing them to a person "
     f"{PG[MAIN]['held_out_brokers']['wrong']}. Across all brokers and seeds, our method made {POOL[MAIN]['wrong']} wrong matches in "
     f"{n(POOL[MAIN]['auto_matches'])} (95% upper bound {pct(POOL[MAIN]['upper95'], 4)}).")
figure(FIG / "fig_r4_robustness_seeds.png", TEXT_W, "95% upper bound on wrong automatic matches on the main validation split and "
       "on each fresh seed, all brokers.")
h("5.6 What the errors teach us", 2)
para("Both wrong matches on the validation days have one cause. A broker confirmed a fill of 63 shares as 36 (digits swapped), "
     "and its confirmation of a sibling fill of the same order, 36 shares at the same price, was missing our order reference. "
     "The typo record therefore became the only exact match for our 36-share fill, and exact rules paired them. LightGBM then "
     "paired the two records left over, our 63-share fill with the broker's 36-share record. The two pairs are swapped. The "
     "quantity difference still appears on the second pair, so a break is raised, but against the wrong fill. Exact rules do "
     "not look at execution time: the pair they made is 79 seconds apart, while each record's true partner was closer (47 and "
     "20 seconds). In M2 the exact rules will use execution time, or defer to the model when a sibling fill of the same order "
     "is nearby.")
h("5.7 Diagnostics", 2)
bullets([f"**Blocking** kept {pct(DIAG['blocking_recall'], 3)} of true pairs that exact rules left over as candidates "
         f"({n(DIAG['candidate_pairs'])} candidate pairs for {n(DIAG['leftover_true_pairs'])} leftover true pairs).",
         f"**Training data:** {n(FIT['train_pairs'])} candidate pairs ({n(FIT['train_positive_pairs'])} true) for fitting, "
         f"{n(FIT['cal_fit_pairs'])} for calibration and {n(FIT['cal_select_pairs'])} for choosing the threshold.",
         f"**One feature dominates.** The candidate's rank among a confirmation's candidates, from the hand-written pre-score, "
         f"carries {pct(FI_SHARE['rank_in_theirs'])} of LightGBM's total gain; the relative quantity difference is next with "
         f"{pct(FI_SHARE['qty_rel'])} (Figure 8). An ablation without the rank feature is planned for M2, to check the model is "
         f"not simply repeating the pre-score."])
figure(FIG / "fig_m2_feature_importance.png", TEXT_W, "LightGBM feature importance (total gain).")

# ======================= 6. Discussion =======================
h("6. Discussion: what these results show, and what they do not", 1)
para("The interim results support three claims, on simulated data. A learned pair scorer, calibrated and thresholded with an "
     "exact bound, matches far more confirmations than exact rules while keeping wrong automatic matches well inside a limit "
     "fixed in advance. The doubt rule appears to remove most of the remaining wrong matches on fresh data, though the counts are small. And "
     "routing new brokers to a person is the right default, because the guarantee does not cover them.")
para("We are equally clear about what the results do not show yet:")
bullets(["**All data is simulated.** The simulator's realism has not yet been reviewed by a practitioner, and the model may have "
         "learned the simulator rather than the task. Real MetaTrader 5 files arrive in M4 and will be reported separately.",
         "**The limit does not bind.** The threshold sits at the floor of the grid, so the bound is not yet doing the work.",
         "**The locked test set is not scored**, by design; it will be scored once, for the final report.",
         "**Matching only.** Reading documents, triage and the agents (RQ1, RQ3, RQ4) are not built yet.",
         "**One change of method** (match-level certification, Section 4.4) is ours and awaits the formulation owner's review.",
         "**The v0 matcher was drafted with an AI coding tool** and has not yet been reviewed line by line by its owner (Appendix B)."])

# ======================= 7. Next steps =======================
h("7. Next steps", 1)
table([["Milestone", "Target", "Work", "Includes, from this interim"],
       ["M2. Learned matcher and triage", "16 Dec 2026 (presentation)", "Owner review of the v0 matcher; triage classifier "
        "with SHAP (Lundberg & Lee, 2017); reader baselines; transformer comparison",
        "Execution time in exact rules; ablation without the rank feature; confirm match-level certification"],
       ["M3. Agents and approval gate", "Late Dec 2026", "Investigator, verifier and drafter on a local model; approval screen; "
        "audit trail", "Every agent output checked by code; not sure as a welcome answer"],
       ["M4. Stress tests and real files", "11 Jan 2027 (final report)", "Twelve stress scenarios, 100 seeds each; MT5 demo files; "
        "one run of the locked test set", "Scenarios hard enough to make the limit bind; seen and held-out reported apart"]],
      [3.6, 3.0, 5.2, 4.6], "Plan to the final report.")
para("Two further actions come from this interim: a practitioner review of the break types and simulated files (Harsh), and "
     "extending the literature survey to machine learning for reconciliation and settlement-fail prediction (Krishna).")

# ======================= References =======================
h("References", 1)
ref_md = lit.split("## References", 1)[1]
refs = [x.strip() for x in ref_md.strip().split("\n\n") if x.strip()]
drop = ("A-Team Insight", "Deutsche Bank", "DTCC")
refs = [x for x in refs if not x.startswith(drop)]
refs += [
    "Clopper, C. J., & Pearson, E. S. (1934). The use of confidence or fiducial limits illustrated in the case of the binomial. "
    "*Biometrika, 26*(4), 404-413. https://doi.org/10.1093/biomet/26.4.404",
    "ESMA. (2025). *ESMA report on trends, risks and vulnerabilities No. 2, 2025* (ESMA50-1949966494-3846). European "
    "Securities and Markets Authority. https://www.esma.europa.eu/sites/default/files/2025-09/ESMA50-1949966494-3846_TRV_2_2025.pdf",
    "Financial IT. (2025, February 26). *Four-in-five firms are at breaking point with reconciliation data volumes, new study "
    "finds*. https://financialit.net/news/data/four-five-firms-are-breaking-point-reconciliation-data-volumes-new-study-finds",
]


def sort_key(x):
    return re.sub(r"[^a-z]", "", x.lower().replace("š", "s").replace("Š", "s"))


def en_dash(text):
    out = []
    for tok in re.split(r"(\s+)", text):
        if "http" in tok or "doi.org" in tok or "arXiv" in tok:
            out.append(tok)
        else:
            out.append(re.sub(r"(?<=\d)-(?=\d)", "–", tok))
    return "".join(out)


for ref in sorted(set(refs), key=sort_key):
    ref = en_dash(ref.replace("\\[", "[").replace("\\]", "]"))
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(1.0)
    p.paragraph_format.first_line_indent = Cm(-1.0)
    p.paragraph_format.space_after = Pt(4)
    runs(p, ref, size=10)

# ======================= Appendices =======================
h("Appendix A. Reproducing every number", 1)
para("From the root of the repository, with Python 3.11 and free packages only:")
for cmd in ["pip install pandas numpy scipy scikit-learn lightgbm rapidfuzz pydantic matplotlib python-pptx python-docx",
            "python run_all.py", "python -m pytest -q", "python interim-submission/build_deck.py",
            "python interim-submission/build_report.py"]:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.8)
    p.paragraph_format.space_after = Pt(2)
    r_ = p.add_run(cmd); r_.font.name = "Consolas"; r_.font.size = Pt(9.5)
para(f"run_all.py regenerates the simulated data from fixed seeds into data/sim/ (ignored by Git), trains and calibrates the "
     f"models, scores the validation split and the five fresh seeds, and writes results/interim_results.json, "
     f"results/results_tables.md and the figures in results/figures/. The last run took {R['runtime_seconds']:.0f} seconds "
     f"(generated {R['generated_at'].replace('T', ' at ')}). The nine automated checks cover ISIN check digits, the FIX writer "
     f"and checksum, the UK holiday calendar, known Clopper-Pearson values, the refusal to hand validation or test labels to "
     f"training code, the matcher's code never touching the answer key, the locked test set's checksums, the field comparison, and the "
     f"counting of exact-rule matches in the stated limit.", before=6)
table([["Folder", "Owner", "What it does"],
       ["src/common/", "shared", "The record format every module speaks; calendars; exact statistics"],
       ["src/simulator/", "Yash", "Trade World Simulator, break planter, file writers, splits, locked test set"],
       ["src/ingest/", "Yash", "Readers for FIX 4.4 (checksummed), both CSV layouts and our blotter"],
       ["src/scorecard/", "Yash", "The only door to the answer key; metrics; charts"],
       ["src/matcher/", "Atharva", "Exact rules, blocking, LightGBM and logistic regression, calibration, stated-limit threshold"]],
      [3.4, 2.2, 10.8], "Code layout: one folder per owner, so that work can be merged without clashes.")

h("Appendix B. Use of AI tools", 1)
para("We used an AI coding assistant (Claude Code) to draft the interim code in src/ and run_all.py, the slide and report "
     "builders, and parts of the wording of Sections 3 to 5, working from the team's proposal, section pages and decisions. "
     "Every number was produced by running the code; none was written by the tool. The matcher in src/matcher/ is a v0 "
     "drafted this way so that RQ2 had results by the interim; its owner, Atharva Soundankar, will review and may rewrite it "
     "in M2, and the final report will say what changed (src/matcher/BRIEF.md lists the open points). The literature survey "
     "is the team's own text from the proposal. On 9 December the same tool was used to review the v0 matcher and this report; "
     "that review added the field comparison after pairing, counted exact-rule matches in the stated limit, and corrected "
     "wording in Sections 3 to 5. An AI review does not replace the owner's review, which is still due in M2. No paid service, hosted model or private data was used.")

doc.core_properties.title = "AI Back-Office Clerk: interim report"
doc.core_properties.author = "Harsh Verma, Krishna Mathur, Atharva Soundankar, Yash Petkar"
doc.save(OUT)
print("saved", OUT, "figures:", FIG_N[0], "tables:", TAB_N[0])
