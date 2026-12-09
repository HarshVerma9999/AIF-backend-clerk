"""Build the short (5-slide) interim deck from results/interim_results.json (no number is typed by hand).

One slide per section owner: 1 Introduction (Harsh), 2 Literature (Krishna), 3 Data (Yash),
4 Model and methodology (Atharva), 5 Results and next steps (Yash, then Harsh closes).

    python interim-submission/build_deck_5.py
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
R = json.loads((REPO / "results" / "interim_results.json").read_text(encoding="utf-8"))
OUT = HERE / "AI-Back-Office-Clerk_Interim_Presentation_5-slides.pptx"

NAVY, INK, MUTED = "14233C", "1C1C1C", "5B6675"
BLUE, BLUE_DARK, BLUE_PALE = "257DE0", "1757AC", "E8F1FC"
AMBER, AMBER_PALE, RED = "C98A00", "FDF3DA", "C8383A"
CARD, LINE, WHITE, ICE, PANEL = "F3F6FA", "D5DCE5", "FFFFFF", "C9D8F0", "1D3152"
HEAD, BODY = "Cambria", "Calibri"


def rgb(h):
    return RGBColor.from_string(h)


def pct(x, dp=1):
    return f"{100 * x:.{dp}f}%"


# ---------------- numbers from the run ----------------
MAIN = "Exact + LightGBM, stated limit"
NAIVE = "Exact + LightGBM, plain 0.5 cut-off"
NOT_ROUTED = "Exact + LightGBM, stated limit, held-out brokers not routed"
EXACT, TOL, LOGREG = "Exact rules only", "Exact + tolerance rules", "Exact + logistic regression, stated limit"
V = R["valid"]
S = {k: V[k]["seen_brokers"] for k in [EXACT, TOL, LOGREG, NAIVE, MAIN]}
S_MAIN, S_EX, S_TOL = S[MAIN], S[EXACT], S[TOL]
H_ROUTED = V[MAIN]["held_out_brokers"]
H_APPLIED = V[NOT_ROUTED]["held_out_brokers"]
FIRST = V["Exact + LightGBM, limit certified on all pairs (first version)"]["seen_brokers"]
PG = R["seeds_pooled_by_group"]
SEEN_MAIN = PG[MAIN]["seen_brokers"]
HELD_NAIVE, HELD_NR, HELD_MAIN = (PG[NAIVE]["held_out_brokers"], PG[NOT_ROUTED]["held_out_brokers"],
                                  PG[MAIN]["held_out_brokers"])
D = R["data"]
SPLITS = ["train", "cal_fit", "cal_select", "valid", "test"]
TOTAL_TRADES = sum(D[k]["true_trades"] for k in SPLITS)
SEED_MAN = [json.loads((REPO / "data" / "sim" / k / "manifest.json").read_text(encoding="utf-8")) for k in R["seeds"]]
SEED_TRADES = sum(m["true_trades"] for m in SEED_MAN)
SEED_DAYS = sorted({d for m in SEED_MAN for d in m["days"]})
VALID_BREAKS = sum(n for t, n in D["valid"]["breaks_by_type"].items() if t != "none")
VALID_LOOKALIKES = sum(D["valid"]["lookalikes"].values())
N_BREAK_TYPES = len([t for t in D["valid"]["breaks_by_type"] if t != "none"])
N_BROKERS = len(D["valid"]["brokers"])
N_HELD = len(R["held_out_brokers"])
LAM = R["fit"]["thresholds"]["lgbm@0.001"]
LAM_PAIR = R["fit"]["thresholds_pair_level"]["lgbm@0.001"]
GAIN = R["feature_importance_gain"]
RANK_SHARE = GAIN["rank_in_theirs"] / sum(GAIN.values())
N_FEATURES = len(GAIN)
CAL_M = R["threshold_table_lgbm_matches"][0]["m"]
CAL_K = R["threshold_table_lgbm_matches"][0]["k"]
CAL_U = R["threshold_table_lgbm_matches"][0]["upper"]

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
SLIDE_NO = [0]


# ---------------- drawing helpers (same look as build_deck.py) ----------------
def text(slide, x, y, w, h, runs, size=14, color=INK, bold=False, font=BODY, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, spacing=None, name=None, italic=False):
    """runs: str, or list of paragraphs; a paragraph is str or list of (text, {opts})."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        if spacing:
            p.space_after = Pt(spacing)
        parts = para if isinstance(para, list) else [(para, {})]
        for t, o in parts:
            r = p.add_run()
            r.text = t
            f = r.font
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", italic)
            f.name = o.get("font", font)
            f.color.rgb = rgb(o.get("color", color))
    return tb


def bullets(slide, x, y, w, h, items, size=12, color=INK, gap=4, dot=BLUE):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        parts = it if isinstance(it, list) else [(it, {})]
        r0 = p.add_run()
        r0.text = "•  "
        r0.font.size, r0.font.color.rgb, r0.font.name = Pt(size), rgb(dot), BODY
        for t, o in parts:
            r = p.add_run()
            r.text = t
            r.font.size = Pt(o.get("size", size))
            r.font.bold = o.get("bold", False)
            r.font.name = BODY
            r.font.color.rgb = rgb(o.get("color", color))
    return tb


def box(slide, x, y, w, h, fill=CARD, line=None, radius=0.06, shape=MSO_SHAPE.ROUNDED_RECTANGLE, name=None):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(fill)
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(1)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    if name:
        s.name = name
    return s


def circle(slide, x, y, d, label, fill=BLUE, color=WHITE, size=12):
    s = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(fill)
    s.line.fill.background()
    s.shadow.inherit = False
    tf = s.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.size, r.font.bold, r.font.name, r.font.color.rgb = Pt(size), True, BODY, rgb(color)
    return s


def arrow(slide, x, y, w=0.16, h=0.26, color=LINE):
    a = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    a.fill.solid()
    a.fill.fore_color.rgb = rgb(color)
    a.line.fill.background()
    a.shadow.inherit = False
    return a


def tear(slide, x, y1, y2, color=LINE):
    """Dotted tear line between the two halves of a slide: the deck's visual motif."""
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x), Inches(y1), Inches(x), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(2.25)
    c.line.dash_style = MSO_LINE.ROUND_DOT
    return c


def table(slide, x, y, rows, col_w, size=11, row_h=0.3, head_h=None, highlight=None, name=None):
    heights = [head_h or row_h] + [row_h] * (len(rows) - 1)
    gf = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(sum(col_w)),
                                Inches(sum(heights)))
    if name:
        gf.name = name
    t = gf.table
    for j, cw in enumerate(col_w):
        t.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        t.rows[i].height = Inches(heights[i])
        for j, val in enumerate(row):
            cell = t.cell(i, j)
            cell.margin_left = cell.margin_right = Inches(0.07)
            cell.margin_top = cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if i == 0:
                cell.fill.fore_color.rgb = rgb(NAVY)
            elif highlight is not None and i == highlight:
                cell.fill.fore_color.rgb = rgb(BLUE_PALE)
            else:
                cell.fill.fore_color.rgb = rgb(WHITE if i % 2 else CARD)
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = str(val)
            r.font.size = Pt(size)
            r.font.name = BODY
            r.font.bold = i == 0 or (highlight is not None and i == highlight)
            r.font.color.rgb = rgb(WHITE if i == 0 else INK)
    return t


def stat(slide, x, y, w, h, big, label, color=NAVY, fill=CARD, big_size=28, label_size=11.5):
    box(slide, x, y, w, h, fill=fill)
    text(slide, x + 0.2, y + 0.12, w - 0.4, 0.5, big, size=big_size, bold=True, font=HEAD, color=color)
    text(slide, x + 0.2, y + 0.16 + big_size / 72 + 0.06, w - 0.4, h - 0.3 - big_size / 72, label,
         size=label_size, color=MUTED)


def kicker(slide, x, y, w, label, color=BLUE):
    return text(slide, x, y, w, 0.25, label.upper(), size=11, bold=True, color=color)


def new_slide(kick, title, notes, owner, footer_x=0.6, footer=None):
    s = prs.slides.add_slide(BLANK)
    SLIDE_NO[0] += 1
    if title:
        text(s, 0.6, 0.34, 9.5, 0.25, kick.upper(), size=11, bold=True, color=BLUE, name="Kicker")
        text(s, 9.9, 0.34, 2.83, 0.25, owner, size=11, color=MUTED, align=PP_ALIGN.RIGHT, name="Presenter")
        text(s, 0.6, 0.6, 12.13, 0.6, title, size=24, bold=True, font=HEAD, color=NAVY, name="Title")
    text(s, footer_x, 7.08, 11.3 - footer_x, 0.25,
         footer or "AI Back-Office Clerk  ·  Interim report  ·  all results on simulated data",
         size=10, color=MUTED, name="Footer")
    text(s, 11.93, 7.08, 0.8, 0.25, f"{SLIDE_NO[0]} / 5", size=10, color=MUTED, align=PP_ALIGN.RIGHT,
         name="Slide number")
    s.notes_slide.notes_text_frame.text = notes
    return s


# ======================= 1. Introduction: problem and question =======================
s = new_slide("", "", (
    "HARSH. Good morning. We are presenting the interim report of our AI in Finance project, the AI Back-Office "
    "Clerk. After every trade, our own record and the broker's confirmation must agree: price, quantity, dates, fees "
    "and account. A mismatch is called a break. Much of this is still checked by hand, and the time to fix a break is "
    "about to halve: the EU and UK move to T+1 settlement on 11 October 2027. ESMA reports that 7.2% of EU equity "
    "settlement instructions failed in 2024. The danger with AI here is a matcher that pairs two different trades "
    "with confidence, because that hides a real break. So our clerk gives three answers: Matched, Not sure, Not "
    "matched. Our primary question, RQ2, is whether it can keep wrong automatic matches below a limit fixed in "
    "advance, 1 in 1,000, while sending fewer cases to people than exact rules. RQ1, 3, 4 and 5 come in later "
    "milestones. Krishna will now show where this sits in the literature."), "Harsh", footer_x=5.35)
box(s, 0, 0, 4.85, 7.5, fill=NAVY, shape=MSO_SHAPE.RECTANGLE, name="Title panel")
text(s, 0.55, 0.55, 3.9, 0.55, [[("AI IN FINANCE  ·  MAIB AI 217", {})], [("INTERIM REPORT  ·  DECEMBER 2026", {})]],
     size=11, bold=True, color=ICE, spacing=2)
text(s, 0.55, 1.3, 3.95, 1.3, [[("AI Back-Office", {})], [("Clerk", {})]], size=36, bold=True, font=HEAD, color=WHITE)
text(s, 0.55, 2.75, 3.9, 0.8, "Matching trades with an error limit stated in advance", size=17, font=HEAD, color=ICE)
text(s, 0.55, 3.72, 3.9, 1.1, [[("Harsh Verma  ·  Krishna Mathur", {})], [("Atharva Soundankar  ·  Yash Petkar", {})],
                              [("Faculty: Dr. Debashis Guha", {"color": ICE})],
                              [("S P Jain School of Global Management, Dubai", {"color": ICE})]],
     size=12.5, color=WHITE, spacing=2)
text(s, 0.55, 5.0, 3.9, 0.25, "THE THREE ANSWERS", size=11, bold=True, color=ICE)
for i, (lab, sub, col) in enumerate([("Matched", "only when the error limit allows", "5FA8F5"),
                                     ("Not sure", "a person decides", "F2C14E"),
                                     ("Not matched", "goes to the break queue", "F07A7B")]):
    yy = 5.3 + i * 0.44
    box(s, 0.55, yy, 3.85, 0.38, fill=PANEL)
    text(s, 0.72, yy, 1.3, 0.38, lab, size=13, bold=True, font=HEAD, color=col, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 2.02, yy, 2.35, 0.38, sub, size=11.5, color=ICE, anchor=MSO_ANCHOR.MIDDLE)
text(s, 0.55, 6.62, 3.9, 0.42, "A wrong automatic match is the worst error: it hides a real break.", size=11,
     color=ICE, italic=True)

kicker(s, 5.35, 0.45, 5.5, "Introduction  ·  the problem")
text(s, 10.9, 0.45, 1.83, 0.25, "Harsh", size=11, color=MUTED, align=PP_ALIGN.RIGHT)
text(s, 5.35, 0.74, 7.4, 0.8, "After every trade two records must agree, and the time to fix a mismatch is halving",
     size=20, bold=True, font=HEAD, color=NAVY)
text(s, 5.35, 1.62, 7.4, 0.95, (
    "Our record of a trade and the broker's confirmation must agree on price, quantity, dates, fees and account; a "
    "mismatch is a break. Much of this is still checked by hand, in spreadsheets and email, and every broker sends its "
    "own file layout. The risk with AI: a confident wrong match hides a real break until the trade fails."),
    size=13, color=INK)
for i, (big, lab) in enumerate([("11 Oct 2027", "EU and UK settlement moves from T+2 to T+1"),
                                ("7.2%", "of EU equity settlement instructions failed in 2024 (ESMA, 2025)"),
                                ("57%", "of 250 US firms reconcile partly or fully in spreadsheets (AutoRek 2025 vendor survey)")]):
    stat(s, 5.35 + i * 2.535, 2.68, 2.33, 1.25, big, lab, big_size=22, label_size=11)
kicker(s, 5.35, 4.1, 7.4, "Research questions")
box(s, 5.35, 4.4, 7.4, 1.25, fill=BLUE_PALE)
text(s, 5.6, 4.5, 7.0, 0.25, "PRIMARY  ·  RQ2  ·  THE FOCUS OF THIS INTERIM", size=11, bold=True, color=BLUE_DARK)
text(s, 5.6, 4.8, 6.95, 0.8, "Can a calibrated pair scorer keep the share of automatic matches that are wrong below "
     "a limit fixed in advance (1 in 1,000), while sending fewer cases to people than exact rules alone?",
     size=14.5, font=HEAD, color=NAVY)
for i, (code, q) in enumerate([("RQ1  Reading (M2)", "Read trade fields from layouts never seen in training?"),
                               ("RQ3  Triage (M2)", "Tell real breaks from false alarms, and say not sure on a new type?"),
                               ("RQ4  Investigation (M3)", "Does a local agent, checked by a verifier, find the planted cause?"),
                               ("RQ5  System (M4)", "Does the whole pipeline stay within the limit in twelve stress tests?")]):
    xx, yy = 5.35 + (i % 2) * 3.8, 5.8 + (i // 2) * 0.6
    box(s, xx, yy, 3.6, 0.52, fill=CARD)
    text(s, xx + 0.12, yy + 0.04, 3.38, 0.46, [[(code + "  ", {"bold": True, "color": NAVY}), (q, {})]], size=11,
         color=INK, anchor=MSO_ANCHOR.MIDDLE)

# ======================= 2. Literature survey =======================
s = new_slide("Literature survey", "Each strand gives a piece; none joins them for trade matching", (
    "KRISHNA. We reviewed six strands. Work on settlement fails explains why breaks are costly, but offers no tool for "
    "the matching itself. Robotic process automation gives rules plus a governed AI layer, but breaks when inputs "
    "change. Entity matching, going back to Fellegi and Sunter in 1969, gives us pair scores and a clerical review "
    "band, but no promised maximum error. Conformal and selective methods give error control that holds on a finite "
    "sample, but have not been applied to trade matching; the closest recent work, Jin et al. 2026, bounds errors in "
    "reading financial documents, not in matching trades. Document AI reads varied layouts, but there are no public "
    "trade confirmations. And language-model agents can use tools, but they cite numbers nobody checked. Three ideas "
    "are already in our code: the review band became our Not sure answer; selective risk is exactly what our "
    "threshold controls; and the leakage catalogue is why the break planter and the matcher sit in separate code with separate owners. Our gap: "
    "a trade matcher with an error limit stated in advance, tested on held-out conditions. Yash will show the data."),
    "Krishna")
strands = [("Settlement fails and T+1", "Fleming & Garbade 2005; Gurrola-Perez et al. 2019; ECSDA 2023",
            "Causes and cost of fails", "No tools for the matching work itself"),
           ("RPA and operations AI", "Lacity & Willcocks 2016; van der Aalst et al. 2018; Nizamov 2026",
            "Rules plus a governed AI layer", "Breaks when inputs change; little testing on data"),
           ("Entity matching", "Fellegi & Sunter 1969; Li et al. 2020; Peeters et al. 2025",
            "Pair scoring and a review band", "No stated limit on false matches"),
           ("Conformal and selective methods", "Bates et al. 2021; Angelopoulos et al. 2024; Jin et al. 2026",
            "Finite-sample error control", "Not yet applied to trade matching"),
           ("Document AI", "Xu et al. 2020; Šimsa et al. 2023", "Reading varied layouts", "No public trade confirmations"),
           ("LLM agents and safety", "Yao et al. 2023; Debenedetti et al. 2025", "Tool use, injection defence",
            "Unchecked numbers, over-reliance")]
for i, (name, work, gives, leaves) in enumerate(strands):
    xx, yy = 0.6 + (i % 3) * 4.1, 1.42 + (i // 3) * 1.92
    box(s, xx, yy, 3.93, 1.78, fill=CARD)
    text(s, xx + 0.2, yy + 0.13, 3.55, 0.3, name, size=14, bold=True, color=NAVY)
    text(s, xx + 0.2, yy + 0.45, 3.55, 0.4, work, size=11, color=MUTED)
    text(s, xx + 0.2, yy + 0.92, 3.55, 0.8, [[("Gives: ", {"bold": True, "color": BLUE_DARK}), (gives, {})],
                                              [("Leaves open: ", {"bold": True, "color": RED}), (leaves, {})]],
         size=12, spacing=3)
kicker(s, 0.6, 5.3, 6, "How the survey shaped our code")
for i, (src, use) in enumerate([("Review band (Fellegi & Sunter):", "becomes our Not sure answer"),
                                ("Selective risk (Geifman & El-Yaniv):", "our threshold controls errors among the "
                                 "matches made"),
                                ("Leakage catalogue (Kapoor & Narayanan):", "planter and matcher in separate code, "
                                 "checked by a test")]):
    xx = 0.6 + i * 4.1
    box(s, xx, 5.58, 3.93, 0.72, fill=BLUE_PALE)
    text(s, xx + 0.18, 5.6, 3.6, 0.68, [[(src + " ", {"bold": True, "color": BLUE_DARK}), (use, {})]], size=11.5,
         anchor=MSO_ANCHOR.MIDDLE)
box(s, 0.6, 6.43, 12.13, 0.55, fill=NAVY)
text(s, 0.85, 6.43, 11.7, 0.55, [[("Our gap: ", {"bold": True, "color": "F2C14E"}),
                                  ("a trade matcher with an error limit stated in advance, tested on brokers and break "
                                   "types it never saw in training.", {})]],
     size=13.5, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)

# ======================= 3. Data =======================
s = new_slide("Data", "Real public facts in, simulated trades out, with an answer key", (
    f"YASH. No firm publishes its trade breaks, so we built a Trade World Simulator on a real backbone: the official "
    f"GOV.UK holiday file, TARGET2 closing days, T+2 settlement, ISIN check digits, the pence convention on the London "
    f"Stock Exchange and real message formats. It makes trades, writes our own blotter and each broker's file in that "
    f"broker's layout, plants breaks on purpose and writes every one to an answer key, which only the scorecard reads. "
    f"In total {TOTAL_TRADES:,} simulated trades in five splits. The splits are on different days: training, two "
    f"calibration halves, validation, and a locked test set that is checksummed and cannot be scored before the final "
    f"report. Validation adds {N_HELD} brokers and one break type, Account, that training never saw. It also has "
    f"{VALID_LOOKALIKES:,} lookalikes: records that look wrong but are not, such as a clock in another time zone. "
    f"I plant the breaks and Atharva owns the matcher. Its first version was drafted with an AI coding tool and "
    f"still awaits his review. A test checks the matcher never opens the answer key. "
    f"Atharva will now explain the method."), "Yash")
cols = [("Real backbone", ["UK bank holidays (official GOV.UK file)", "TARGET2 closing days, T+2 settlement",
                           "ISIN format with check digit", "GBX pence convention on XLON",
                           "MT548 reason codes DQUA, DDAT, CMIS"], CARD, NAVY),
        ("Trade World Simulator", ["Orders split into fills, at simulated prices", "Keeps the true record of every trade",
                                   f"Plants {N_BREAK_TYPES} break types on purpose", "Adds lookalikes that are not breaks",
                                   "Every kind of mess is an on/off switch"], BLUE_PALE, BLUE_DARK),
        ("Files, as brokers send them", ["FIX 4.4 execution reports, checksummed", "CSV portal export (English)",
                                         "Continental CSV, French headers, no ISIN", "Our own trade blotter",
                                         "Answer key: never read by the matcher"], CARD, NAVY)]
for i, (head, items, fill, hc) in enumerate(cols):
    xx = 0.6 + i * 4.14
    box(s, xx, 1.42, 3.85, 1.98, fill=fill)
    text(s, xx + 0.22, 1.54, 3.4, 0.3, head, size=15, bold=True, color=hc)
    bullets(s, xx + 0.22, 1.92, 3.5, 1.45, items, size=12, gap=2.5)
    if i < 2:
        arrow(s, xx + 3.92, 2.28)
for i, (big, lab) in enumerate([(f"{TOTAL_TRADES:,}", "simulated trades in 5 splits"),
                                (str(N_BROKERS), f"brokers, {N_HELD} never seen in training"),
                                (str(N_BREAK_TYPES), "break types, 1 held out (Account)"),
                                ("3", f"broker file layouts; {D['valid']['fix_messages_rejected']} FIX messages rejected")]):
    xx = 0.6 + i * 3.075
    box(s, xx, 3.55, 2.92, 0.72, fill=CARD)
    text(s, xx + 0.18, 3.55, 1.25, 0.72, big, size=21, bold=True, font=HEAD, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
    text(s, xx + 1.42 if len(big) > 2 else xx + 0.75, 3.55, 1.45 if len(big) > 2 else 2.05, 0.72, lab, size=11,
         color=MUTED, anchor=MSO_ANCHOR.MIDDLE)
kicker(s, 0.6, 4.42, 7, "Splits: different days, so we cannot fool ourselves")
rows = [["Split", "Days", "Dates (2026)", "Trades", "Used for"]]
use = {"train": "fitting the models", "cal_fit": "isotonic calibration", "cal_select": "choosing the threshold",
       "valid": "every number in this deck", "test": "LOCKED until the final report"}
for k in SPLITS:
    d = D[k]
    rows.append([k.replace("_", " "), d["days"], f"{d['first_day'][5:]} to {d['last_day'][5:]}",
                 f"{d['true_trades']:,}", use[k]])
rows.append(["5 fresh seeds", f"{len(SEED_MAN[0]['days'])} each", f"{SEED_DAYS[0][5:]} to {SEED_DAYS[-1][5:]}",
             f"{SEED_TRADES:,}", "robustness check"])
table(s, 0.6, 4.7, rows, [1.35, 0.75, 1.55, 0.95, 2.5], size=11, row_h=0.3, highlight=4, name="Splits table")
tear(s, 7.92, 4.45, 6.95)
bullets(s, 8.17, 4.45, 4.56, 1.55, [
    [("Held out: ", {"bold": True}), (f"brokers B10 to B12 and the Account break type appear only in validation "
                                      "and test.", {})],
    [("Locked: ", {"bold": True}), ("test files are checksummed; scoring them early raises an error.", {})],
    [("Kept apart: ", {"bold": True}), ("break planter (Yash) and matcher (owner Atharva; v0 drafted with an AI tool, his review is due in M2) in separate code; a test checks the matcher never reads the answer key.", {})]], size=11.5, gap=3)
box(s, 8.17, 6.05, 4.56, 0.93, fill=AMBER_PALE)
text(s, 8.33, 6.07, 4.26, 0.89, [[("Validation: ", {"bold": True, "color": NAVY}),
                                  (f"{VALID_BREAKS:,} real breaks hidden among {VALID_LOOKALIKES:,} lookalikes: "
                                   "records that look wrong but are not (a clock in another time zone, a missing "
                                   "order reference, a rounded price).", {})]], size=11.5, anchor=MSO_ANCHOR.MIDDLE)

# ======================= 4. Model and methodology =======================
s = new_slide("Model and methodology", "Code decides every match, under an error limit fixed in advance", (
    f"ATHARVA. The full pipeline: agents, meaning language models, handle unstructured work such as sorting and "
    f"investigating. Matching, every calculation and every action are plain code or small trained models, because they "
    f"must give the same answer every time, and a person approves every action. For this interim we built the "
    f"matching stage. Step one, exact rules pair records whose key fields all agree. Step two, blocking keeps likely "
    f"partners and RapidFuzz turns security names into ISINs. Step three, LightGBM scores each pair on {N_FEATURES} "
    f"features, with logistic regression as the baseline. Step four, isotonic regression on a separate half turns "
    f"scores into probabilities. Step five, the stated limit: the threshold is the smallest one whose exact "
    f"Clopper-Pearson 95% upper bound on wrong automatic matches is within alpha, 1 in 1,000. Step six, the doubt "
    f"rule: if a record has two partners above the threshold, neither is matched; both are Not sure. Brokers never "
    f"seen in training go to a person, because the bound only holds for data like the calibration data. The chart "
    f"shows the calibration data: {CAL_K} wrong in {CAL_M:,} automatic matches, exact rules and model together, a bound of {pct(CAL_U, 3)}, under the "
    f"limit at every threshold, so the threshold is {LAM:.2f}. Yash will now show the results."), "Atharva")
kicker(s, 0.6, 1.36, 12, "The pipeline  ·  agents think, code decides, a person approves")
stages = [("Sort", "agent (language model)", CARD, NAVY, MUTED),
          ("Read", "parsers now; model in M2", CARD, NAVY, MUTED),
          ("Match", "rules + LightGBM · BUILT", BLUE, WHITE, WHITE),
          ("Triage", "classifier · M2", CARD, NAVY, MUTED),
          ("Investigate", "agent + verifier · M3", CARD, NAVY, MUTED),
          ("Approve", "a person · audit trail · M3", AMBER_PALE, NAVY, MUTED)]
for i, (st, sub, fill, hc, sc) in enumerate(stages):
    xx = 0.6 + i * 2.06
    box(s, xx, 1.64, 1.85, 0.72, fill=fill)
    text(s, xx + 0.12, 1.66, 1.65, 0.68, [[(st, {"bold": True, "size": 13.5, "color": hc, "font": HEAD})],
                                          [(sub, {"color": sc})]], size=11, align=PP_ALIGN.CENTER,
         anchor=MSO_ANCHOR.MIDDLE)
    if i < 5:
        arrow(s, xx + 1.88, 1.87, w=0.15, h=0.24)
text(s, 0.6, 2.44, 12.13, 0.25, "Also built for this interim (M1): the simulator and break planter, readers for 3 broker "
     "layouts, and an automatic scorecard with 9 checks.", size=11, color=MUTED, italic=True)
kicker(s, 0.6, 2.86, 6, "The matcher, step by step")
steps = [("1", "Exact rules", "Pair records whose key fields all agree, when the pairing is unique"),
         ("2", "Blocking", "Same broker, ISIN and side, ±2 days; RapidFuzz maps names to ISINs"),
         ("3", "Pair scorer", f"LightGBM on {N_FEATURES} features; logistic regression as the baseline"),
         ("4", "Calibration", "Isotonic regression on a separate half gives probabilities"),
         ("5", "Stated limit", "Smallest threshold whose 95% upper bound on wrong matches is within α"),
         ("6", "Doubt rule", "Two partners above the threshold: Not sure for both; new brokers go to a person")]
for i, (n, head, body) in enumerate(steps):
    yy = 3.16 + i * 0.62
    circle(s, 0.6, yy + 0.04, 0.42, n, fill=BLUE if i < 4 else NAVY, size=12)
    text(s, 1.2, yy, 5.2, 0.27, head, size=13.5, bold=True, color=NAVY)
    text(s, 1.2, yy + 0.27, 5.25, 0.32, body, size=11.5, color=INK)
tear(s, 6.62, 2.9, 6.95)
box(s, 6.9, 2.86, 5.83, 1.58, fill=NAVY)
text(s, 7.15, 2.94, 5.4, 1.48, [[("Matched", {"bold": True, "color": "5FA8F5"}), ("   if  p ≥ λ", {})],
                                [("Not sure", {"bold": True, "color": "F2C14E"}), ("   if  μ < p < λ", {})],
                                [("Not matched", {"bold": True, "color": "F07A7B"}), ("   if  p ≤ μ", {})],
                                [("λ̂ = min { λ : U( k(λ), m(λ), δ/|Λ| ) ≤ α }", {"size": 14, "color": ICE})],
                                [("α = 0.001,  δ = 0.05,  μ = 0.05,  101 thresholds from 0.50 to 1.00", {"size": 11,
                                                                                                       "color": ICE,
                                                                                                       "font": BODY})]],
     size=14.5, font=HEAD, color=WHITE, spacing=1, anchor=MSO_ANCHOR.MIDDLE)
cd = XyChartData()
s1 = cd.add_series("95% upper bound on wrong automatic matches")
for row in R["threshold_table_lgbm_matches"]:
    s1.add_data_point(row["lambda"], row["upper"])
s2 = cd.add_series("Stated limit: 1 in 1,000")
s2.add_data_point(0.5, R["alpha"])
s2.add_data_point(1.0, R["alpha"])
gf = s.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER_LINES_NO_MARKERS, Inches(6.9), Inches(4.52), Inches(5.83),
                        Inches(2.46), cd)
gf.name = "Threshold chart"
ch = gf.chart
ch.font.size, ch.font.name = Pt(11), BODY
ch.font.color.rgb = rgb(MUTED)
ch.has_title = True
ch.chart_title.text_frame.text = f"Calibration data: bound under the limit everywhere, so λ = {LAM:.2f}"
tp = ch.chart_title.text_frame.paragraphs[0]
tp.runs[0].font.size, tp.runs[0].font.bold, tp.runs[0].font.color.rgb = Pt(11.5), True, rgb(NAVY)
tp.runs[0].font.name = BODY
ch.has_legend = True
ch.legend.position = XL_LEGEND_POSITION.BOTTOM
ch.legend.include_in_layout = False
ch.legend.font.size, ch.legend.font.name = Pt(10.5), BODY
xa, ya = ch.category_axis, ch.value_axis
xa.minimum_scale, xa.maximum_scale, xa.major_unit = 0.5, 1.0, 0.1
xa.tick_labels.number_format, xa.tick_labels.number_format_is_linked = "0.0", False
xa.has_major_gridlines = False
xa.format.line.color.rgb = rgb(LINE)
ya.minimum_scale, ya.maximum_scale, ya.major_unit = 0, 0.0015, 0.0005
ya.tick_labels.number_format, ya.tick_labels.number_format_is_linked = "0.00%", False
ya.major_gridlines.format.line.color.rgb = rgb("E6EAF0")
ya.format.line.fill.background()
for ser, col, dash in zip(ch.plots[0].series, [BLUE, RED], [None, MSO_LINE.DASH]):
    ser.smooth = False
    ser.format.line.color.rgb = rgb(col)
    ser.format.line.width = Pt(2.25)
    if dash:
        ser.format.line.dash_style = dash

# ======================= 5. Results and next steps =======================
s = new_slide("Results  ·  validation days, simulated data", "Far less manual work, with wrong matches well under the limit", (
    f"YASH. These are the validation days, for brokers seen in training. Exact rules alone match "
    f"{pct(S_EX['share_of_confirmations_auto_matched'])} of confirmations and send "
    f"{pct(S_EX['share_sent_to_person'])} to a person. With LightGBM and the stated limit, "
    f"{pct(S_MAIN['share_of_confirmations_auto_matched'])} are matched automatically and only "
    f"{pct(S_MAIN['share_sent_to_person'])} go to a person. Matched means the two records are the same trade, not that "
    f"they agree: a plain field comparison finds {pct(S_MAIN['share_matched_clean'])} clean and "
    f"{pct(S_MAIN['share_matched_with_differences'])} matched with differences, which are flagged for triage. No planted "
    f"break passed as a clean match. {S_MAIN['wrong_auto_matches']} of "
    f"{S_MAIN['auto_matches']:,} automatic matches were wrong; the 95% upper bound is "
    f"{pct(S_MAIN['wrong_share_upper95'], 3)}, against a limit of 0.1%. On five fresh simulated weeks: "
    f"{SEEN_MAIN['wrong']} wrong in {SEEN_MAIN['auto_matches']:,}. The table compares simpler methods: tolerance rules are "
    f"strong but their error is only measured afterwards; logistic regression makes more errors; the plain 0.5 cut-off "
    f"made {sum(PG[NAIVE][g]['wrong'] for g in ('seen_brokers', 'held_out_brokers'))} wrong matches on the fresh seeds, "
    f"across all brokers, where the doubt rule alone made "
    f"{sum(PG[NOT_ROUTED][g]['wrong'] for g in ('seen_brokers', 'held_out_brokers'))}: small counts, so a sign that the "
    f"doubt rule helps, not proof. New brokers go to a person by default; even when we applied the threshold to them as a "
    f"test, none of {H_APPLIED['auto_matches']:,} matches was wrong. Honest notes: both wrong matches come from one "
    f"broker typo that swapped two pairs; and on this data the limit does not bind yet. "
    f"HARSH closes. Limits: all of this is simulated data and the locked test set is not scored yet. Next: by 16 "
    f"December the triage classifier and ablations; late December the investigator agent, verifier and approval "
    f"screen; by 11 January the twelve stress scenarios and real MT5 demo files. Every number can be rebuilt with one "
    f"command. Thank you; we welcome your questions."), "Yash, then Harsh",
    footer="AI Back-Office Clerk  ·  all results on simulated data  ·  rebuild every number: python run_all.py")
for i, (big, lab, col, fill) in enumerate([
        (pct(S_MAIN["share_of_confirmations_auto_matched"]),
         f"matched automatically: {pct(S_MAIN['share_matched_clean'])} clean, "
         f"{pct(S_MAIN['share_matched_with_differences'])} with differences flagged (exact rules: "
         f"{pct(S_EX['share_of_confirmations_auto_matched'])})",
         BLUE_DARK, BLUE_PALE),
        (pct(S_MAIN["share_sent_to_person"]),
         f"sent to a person (exact rules {pct(S_EX['share_sent_to_person'])}, tolerance rules "
         f"{pct(S_TOL['share_sent_to_person'])})", AMBER, AMBER_PALE),
        (f"{S_MAIN['wrong_auto_matches']} of {S_MAIN['auto_matches']:,}",
         f"automatic matches wrong; 95% bound {pct(S_MAIN['wrong_share_upper95'], 3)} vs limit 0.1%", NAVY, CARD),
        (f"{SEEN_MAIN['wrong']} of {SEEN_MAIN['auto_matches']:,}",
         f"wrong on five fresh simulated weeks (95% bound {pct(SEEN_MAIN['upper95'], 3)})", NAVY, CARD)]):
    stat(s, 0.6 + i * 3.075, 1.38, 2.92, 1.12, big, lab, color=col, fill=fill, big_size=26, label_size=11)
kicker(s, 0.6, 2.66, 7, "Against simpler methods  ·  brokers seen in training")
rows = [["Method", "Automatic", "To a person", "Wrong (validation)", "Wrong (5 seeds)"]]
for name, key in [("Exact rules only", EXACT), ("Exact + tolerance rules", TOL), ("Logistic regression + limit", LOGREG),
                  ("LightGBM, plain 0.5 cut-off", NAIVE), ("LightGBM + limit + doubt rule (ours)", MAIN)]:
    v, g = S[key], PG[key]["seen_brokers"]
    rows.append([name, pct(v["share_of_confirmations_auto_matched"]), pct(v["share_sent_to_person"]),
                 f"{v['wrong_auto_matches']} of {v['auto_matches']:,}", f"{g['wrong']} of {g['auto_matches']:,}"])
table(s, 0.6, 2.94, rows, [2.75, 0.95, 1.0, 1.3, 1.25], size=11, row_h=0.31, head_h=0.34, highlight=5,
      name="Comparison table")
tear(s, 8.1, 2.7, 6.95)
kicker(s, 8.4, 2.66, 4.4, "Brokers never seen in training (3)")
rows = [["Policy", "Automatic", "Wrong", "95% bound"],
        ["Sent to a person (default)", pct(H_ROUTED["share_of_confirmations_auto_matched"]),
         f"{H_ROUTED['wrong_auto_matches']} of {H_ROUTED['auto_matches']:,}", pct(H_ROUTED["wrong_share_upper95"], 3)],
        ["Limit applied anyway (test)", pct(H_APPLIED["share_of_confirmations_auto_matched"]),
         f"{H_APPLIED['wrong_auto_matches']} of {H_APPLIED['auto_matches']:,}", pct(H_APPLIED["wrong_share_upper95"], 3)]]
table(s, 8.4, 2.94, rows, [1.95, 0.85, 0.85, 0.68], size=11, row_h=0.31, head_h=0.34, name="Held-out table")
text(s, 8.4, 4.03, 4.33, 0.9, [[("Fresh seeds, new brokers: ", {"bold": True}),
                                (f"{HELD_NAIVE['wrong']} wrong with the plain cut-off, {HELD_NR['wrong']} with the "
                                 f"doubt rule, {HELD_MAIN['wrong']} once they go to a person. ", {}),
                                ("New break type (Account): ", {"bold": True}), ("none wrongly matched.", {})]],
     size=11, color=INK)
kicker(s, 0.6, 5.0, 7, "What we learned, honestly", color=RED)
bullets(s, 0.6, 5.28, 7.3, 1.7, [
    "One broker typo (36 shares for 63) swapped two pairs: both wrong matches. M2 adds time to the exact rules.",
    f"The limit does not bind yet: the threshold sits at the {LAM:.2f} floor of the grid. Stress data must test it.",
    f"Certifying every candidate pair, not the matches made, was too cautious: {pct(FIRST['share_of_confirmations_auto_matched'])} automatic.",
    f"One feature, the candidate's rank, carries {pct(RANK_SHARE)} of the model's gain; an ablation follows in M2.",
    "Simulated data only; the locked test is not scored yet; realism still needs a practitioner's review."],
    size=11, gap=5, dot=RED)
kicker(s, 8.4, 5.0, 4.4, "Next steps")
for i, (m, when, what) in enumerate([("M2", "16 Dec", "triage classifier with SHAP, reader baselines, ablations"),
                                     ("M3", "late Dec", "investigator and verifier agents, approval screen, audit trail"),
                                     ("M4", "11 Jan", "12 stress scenarios × 100 seeds, MT5 demo files, one locked-test run")]):
    yy = 5.3 + i * 0.57
    circle(s, 8.4, yy + 0.04, 0.42, m, fill=BLUE if i == 0 else NAVY, size=11)
    text(s, 8.95, yy, 3.8, 0.52, [[(when + "  ", {"bold": True, "color": NAVY}), (what, {})]], size=11, color=INK,
         anchor=MSO_ANCHOR.MIDDLE)

cp = prs.core_properties
cp.title = "AI Back-Office Clerk: interim presentation (5 slides)"
cp.author = "Harsh Verma, Krishna Mathur, Atharva Soundankar, Yash Petkar"
cp.last_modified_by = cp.author
cp.comments = ""
cp.created = cp.modified = datetime.now().replace(microsecond=0)
cp.revision = 1
prs.save(OUT)
print("saved", OUT, "slides:", len(prs.slides))
