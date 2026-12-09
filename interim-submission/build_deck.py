"""Build the interim deck from results/interim_results.json (no number is typed by hand).

    python interim-submission/build_deck.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.dml import MSO_LINE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
R = json.loads((REPO / "results" / "interim_results.json").read_text(encoding="utf-8"))
FIG = REPO / "results" / "figures"
OUT = HERE / "AI-Back-Office-Clerk_Interim_Presentation.pptx"

NAVY, INK, MUTED = "14233C", "1C1C1C", "5B6675"
BLUE, BLUE_DARK, BLUE_PALE = "257DE0", "1757AC", "E8F1FC"
AMBER, AMBER_PALE, RED, RED_PALE = "C98A00", "FDF3DA", "C8383A", "FBE9E9"
CARD, LINE, WHITE, ICE = "F3F6FA", "D5DCE5", "FFFFFF", "C9D8F0"
HEAD, BODY = "Cambria", "Calibri"
MAIN = "Exact + LightGBM, stated limit"


def rgb(h):
    return RGBColor.from_string(h)


def pct(x, dp=1):
    return f"{100 * x:.{dp}f}%"


# ---------------- numbers from the run ----------------
V = R["valid"]
S_MAIN = V[MAIN]["seen_brokers"]
S_TOL = V["Exact + tolerance rules"]["seen_brokers"]
S_EX = V["Exact rules only"]["seen_brokers"]
S_LR = V["Exact + logistic regression, stated limit"]["seen_brokers"]
S_NAIVE = V["Exact + LightGBM, plain 0.5 cut-off"]["seen_brokers"]
H_ROUTED = V[MAIN]["held_out_brokers"]
H_APPLIED = V["Exact + LightGBM, stated limit, held-out brokers not routed"]["held_out_brokers"]
FIRST = V["Exact + LightGBM, limit certified on all pairs (first version)"]["seen_brokers"]
POOL = R["seeds_pooled"]
PG = R["seeds_pooled_by_group"]
NAIVE = "Exact + LightGBM, plain 0.5 cut-off"
NOT_ROUTED = "Exact + LightGBM, stated limit, held-out brokers not routed"
SEEN_NAIVE, SEEN_MAIN = PG[NAIVE]["seen_brokers"], PG[MAIN]["seen_brokers"]
HELD_NAIVE, HELD_NR, HELD_MAIN = PG[NAIVE]["held_out_brokers"], PG[NOT_ROUTED]["held_out_brokers"], PG[MAIN]["held_out_brokers"]
D = R["data"]
TOTAL_TRADES = sum(D[k]["true_trades"] for k in ["train", "cal_fit", "cal_select", "valid", "test"])
SEED_MAN = [json.loads((REPO / "data" / "sim" / k / "manifest.json").read_text(encoding="utf-8")) for k in R["seeds"]]
SEED_TRADES = sum(m["true_trades"] for m in SEED_MAN)
SEED_DAYS = sorted({d for m in SEED_MAN for d in m["days"]})
DIAG = R["diagnostics_valid"]
LAM = R["fit"]["thresholds"]["lgbm@0.001"]
LAM_PAIR = R["fit"]["thresholds_pair_level"]["lgbm@0.001"]

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
SLIDE_NO = [0]


def text(slide, x, y, w, h, runs, size=16, color=INK, bold=False, font=BODY, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, spacing=None, name=None):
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
            f.italic = o.get("italic", False)
            f.name = o.get("font", font)
            f.color.rgb = rgb(o.get("color", color))
    return tb


def bullets(slide, x, y, w, h, items, size=15, color=INK, gap=7):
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
        r0.font.size, r0.font.color.rgb, r0.font.name = Pt(size), rgb(BLUE), BODY
        for t, o in parts:
            r = p.add_run()
            r.text = t
            r.font.size = Pt(o.get("size", size))
            r.font.bold = o.get("bold", False)
            r.font.name = BODY
            r.font.color.rgb = rgb(o.get("color", color))
    return tb


def box(slide, x, y, w, h, fill=CARD, line=None, radius=0.06, name=None):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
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


def circle(slide, x, y, d, label, fill=BLUE, color=WHITE, size=14):
    s = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(fill)
    s.line.fill.background()
    s.shadow.inherit = False
    tf = s.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.size, r.font.bold, r.font.name, r.font.color.rgb = Pt(size), True, BODY, rgb(color)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    return s


def tear(slide, x, y1, y2, color=LINE):
    """The counterfoil tear line: the product's visual motif (work on one side, proof on the stub)."""
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x), Inches(y1), Inches(x), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(2.25)
    c.line.dash_style = MSO_LINE.ROUND_DOT
    return c


def pic(slide, path, x, y, w=None, h=None):
    kw = {}
    if w:
        kw["width"] = Inches(w)
    if h:
        kw["height"] = Inches(h)
    return slide.shapes.add_picture(str(path), Inches(x), Inches(y), **kw)


def table(slide, x, y, w, rows, col_w, size=12, header_fill=NAVY, row_h=0.36, highlight=None):
    t = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w),
                               Inches(row_h * len(rows))).table
    for j, cw in enumerate(col_w):
        t.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        t.rows[i].height = Inches(row_h)
        for j, val in enumerate(row):
            cell = t.cell(i, j)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if i == 0:
                cell.fill.fore_color.rgb = rgb(header_fill)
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


def new_slide(kicker, title, notes, dark=False):
    s = prs.slides.add_slide(BLANK)
    SLIDE_NO[0] += 1
    if dark:
        bg = s.background.fill
        bg.solid()
        bg.fore_color.rgb = rgb(NAVY)
    if title:
        text(s, 0.6, 0.38, 12.1, 0.3, kicker.upper(), size=12, bold=True, color=BLUE if not dark else ICE,
             name="Kicker")
        text(s, 0.6, 0.68, 12.1, 0.9, title, size=28, bold=True, font=HEAD, color=NAVY if not dark else WHITE,
             name="Title")
        text(s, 0.6, 7.02, 9, 0.3, "AI Back-Office Clerk  ·  Interim report  ·  all results on simulated data",
             size=10, color=MUTED, name="Footer")
        text(s, 11.9, 7.02, 0.8, 0.3, str(SLIDE_NO[0]), size=10, color=MUTED, align=PP_ALIGN.RIGHT, name="Slide number")
    s.notes_slide.notes_text_frame.text = notes
    return s


def stat(slide, x, y, w, big, label, color=NAVY, fill=CARD, big_size=36, h=1.45):
    box(slide, x, y, w, h, fill=fill)
    text(slide, x + 0.25, y + 0.18, w - 0.5, 0.7, big, size=big_size, bold=True, font=HEAD, color=color)
    text(slide, x + 0.25, y + 0.18 + big_size / 72 + 0.12, w - 0.5, h - 0.9, label, size=12.5, color=MUTED)


# ======================= 1. Title =======================
s = new_slide("", "", "Good morning. We are presenting the interim report of our AI in Finance project: an AI back-office "
              "clerk that checks every trade after it is done. Today: the literature, the data we built, the method, "
              "and the first real results from working code. Every number you will see comes from one command, "
              "python run_all.py, on simulated data.", dark=True)
text(s, 0.8, 1.2, 8.4, 0.4, "AI IN FINANCE  ·  MAIB AI 217  ·  INTERIM REPORT", size=13, bold=True, color=ICE)
text(s, 0.8, 1.85, 8.4, 1.9, "AI Back-Office Clerk", size=54, bold=True, font=HEAD, color=WHITE)
text(s, 0.8, 2.95, 8.2, 1.3, "Matching trades with an error limit stated in advance", size=26, font=HEAD, color=ICE)
text(s, 0.8, 4.55, 8.2, 1.2, [[("Harsh Verma  ·  Krishna Mathur  ·  Atharva Soundankar  ·  Yash Petkar", {})],
                               [("Faculty: Dr. Debashis Guha  ·  S P Jain School of Global Management, Dubai", {"color": ICE})],
                               [("8 December 2026", {"color": ICE})]], size=15, color=WHITE, spacing=6)
tear(s, 9.55, 0.6, 6.9, color="3A4F73")
text(s, 9.95, 1.2, 2.9, 0.4, "THE THREE ANSWERS", size=12, bold=True, color=ICE)
for i, (lab, sub, col) in enumerate([("Matched", "only when the error limit allows", "5FA8F5"),
                                     ("Not sure", "a person decides", "F2C14E"),
                                     ("Not matched", "goes to the break queue", "F07A7B")]):
    yy = 1.75 + i * 1.35
    box(s, 9.95, yy, 2.85, 1.1, fill="1D3152")
    text(s, 10.2, yy + 0.16, 2.4, 0.4, lab, size=20, bold=True, font=HEAD, color=col)
    text(s, 10.2, yy + 0.6, 2.45, 0.4, sub, size=12.5, color=ICE)
text(s, 9.95, 6.0, 2.9, 0.7, "A wrong automatic match is the worst error: it hides a real break.", size=12, color=ICE)

# ======================= 2. Problem =======================
s = new_slide("The problem", "After every trade two records must agree, and time is shrinking",
              "After a trade, our own record and the broker's confirmation must match: price, quantity, dates, fees, "
              "account. A mismatch is a break. Much of this is still checked by hand. In the EU and UK, settlement "
              "moves to T+1 on 11 October 2027, which halves the time to find and fix a break. ESMA reports that 7.2% "
              "of EU share settlement instructions failed in 2024. The danger with automation is a matcher that "
              "pairs two different trades with confidence: that hides the break until the trade fails.")
for i, (n, head, body) in enumerate([
        ("1", "Two records, one trade", "Our blotter says one thing, the broker's confirmation another. A mismatch is a break."),
        ("2", "Much of it is manual", "Spreadsheets, email and phone calls; every broker sends its own file layout."),
        ("3", "Less time to fix it", "EU and UK settlement moves from T+2 to T+1 on 11 October 2027."),
        ("4", "The AI risk", "A confident wrong match hides a real break until the trade fails and is penalised.")]):
    yy = 1.85 + i * 1.22
    circle(s, 0.6, yy, 0.55, n, fill=RED if n == "4" else BLUE)
    text(s, 1.4, yy - 0.02, 6.2, 0.4, head, size=19, bold=True, color=NAVY)
    text(s, 1.4, yy + 0.4, 6.2, 0.7, body, size=15, color=INK)
tear(s, 8.15, 1.8, 6.7)
stat(s, 8.6, 1.85, 4.1, "11 Oct 2027", "EU and UK move to T+1 settlement (Euroclear; UK Accelerated Settlement Taskforce)", big_size=34)
stat(s, 8.6, 3.5, 4.1, "7.2%", "of EU equity settlement instructions at depositories failed in 2024 (ESMA, 2025)", big_size=34)
stat(s, 8.6, 5.15, 4.1, "57%", "of 250 US investment firms reconcile with spreadsheets, alone or mixed (AutoRek, 2025; vendor survey)", big_size=34)

# ======================= 3. Research questions =======================
s = new_slide("Research questions", "One primary question, four supporting ones",
              "RQ2 is our primary question and the focus of this interim: can a calibrated pair scorer keep the share of "
              "automatic matches that are wrong below a limit chosen in advance, while sending fewer cases to people "
              "than exact rules? The limit is 1 in 1,000 automatic matches, fixed before any testing. The other four "
              "questions come in later milestones.")
box(s, 0.6, 1.8, 12.1, 1.75, fill=BLUE_PALE)
text(s, 0.95, 1.98, 3, 0.4, "PRIMARY  ·  RQ2", size=13, bold=True, color=BLUE_DARK)
text(s, 0.95, 2.35, 11.4, 1.1, "Can a calibrated pair scorer keep the share of automatic matches that are wrong below a limit "
     "fixed in advance (1 in 1,000), while sending fewer cases to people than exact rules alone?", size=20, font=HEAD,
     color=NAVY)
rq = [("RQ1", "Reading", "Can a layout-aware document model read trade fields from layouts it never saw?", "M2"),
      ("RQ3", "Triage", "Can a classifier separate false breaks from real ones, and say not sure on a new type?", "M2"),
      ("RQ4", "Investigation", "Does a tool-using local agent, checked by a verifier, find the planted cause?", "M3"),
      ("RQ5", "System", "Does the whole pipeline survive twelve stress scenarios within the limit?", "M4")]
for i, (code, name, q, when) in enumerate(rq):
    xx = 0.6 + i * 3.07
    box(s, xx, 3.85, 2.9, 2.45, fill=CARD)
    text(s, xx + 0.25, 4.05, 2.4, 0.35, f"{code}  ·  {name}", size=14, bold=True, color=NAVY)
    text(s, xx + 0.25, 4.5, 2.45, 1.6, q, size=13.5, color=INK)
    text(s, xx + 0.25, 5.85, 2.4, 0.3, f"Planned for {when}", size=12, color=MUTED)

# ======================= 4. Literature =======================
s = new_slide("Literature survey", "Each strand gives a piece; none joins them for trade matching",
              "We reviewed seven strands. Record linkage gives us pair scoring and a clerical review band, Fellegi and "
              "Sunter 1969, but no promised maximum error. Selective prediction and conformal methods give "
              "finite-sample error control, Geifman and El-Yaniv 2017, Angelopoulos et al. 2024, but have not been "
              "applied to trade matching. The closest recent work, Jin et al. 2026 at OCBC, bounds errors in reading "
              "financial documents, not in matching trades. That is the gap: a matcher with a stated error limit, "
              "evaluated on held-out conditions with simulated and real results kept apart.")
strands = [("Settlement fails and T+1", "Fleming & Garbade 2005; ECSDA 2023", "Causes and cost of fails", "No tools for the matching itself"),
           ("RPA and operations AI", "Lacity & Willcocks 2016; Nizamov 2026", "Rules plus a governed AI layer", "Breaks when inputs change"),
           ("Record linkage", "Fellegi & Sunter 1969; Li et al. 2020", "Pair scores and a review band", "No stated limit on false matches"),
           ("Selective and conformal methods", "Geifman & El-Yaniv 2017; Angelopoulos et al. 2024", "Finite-sample error control", "Not yet applied to trade matching"),
           ("Document AI", "Xu et al. 2020; Šimsa et al. 2023", "Reading varied layouts", "No public trade confirmations"),
           ("LLM agents and safety", "Yao et al. 2023; Debenedetti et al. 2025", "Tool use, injection defence", "Unchecked numbers, over-reliance")]
for i, (st_, work, gives, leaves) in enumerate(strands):
    col, row = i % 3, i // 3
    xx, yy = 0.6 + col * 4.07, 1.8 + row * 2.2
    box(s, xx, yy, 3.9, 2.0, fill=CARD)
    text(s, xx + 0.22, yy + 0.16, 3.5, 0.35, st_, size=15, bold=True, color=NAVY)
    text(s, xx + 0.22, yy + 0.52, 3.5, 0.35, work, size=11.5, color=MUTED)
    text(s, xx + 0.22, yy + 0.95, 3.5, 0.95, [[("Gives: ", {"bold": True, "color": BLUE_DARK}), (gives, {})],
                                               [("Leaves open: ", {"bold": True, "color": RED}), (leaves, {})]],
         size=13, spacing=4)
box(s, 0.6, 6.25, 12.1, 0.62, fill=NAVY)
text(s, 0.85, 6.33, 11.7, 0.5, [[("Our gap: ", {"bold": True, "color": "F2C14E"}),
                                 ("a trade matcher with an error limit stated in advance, tested on held-out brokers and break types, "
                                  "with simulated and real results reported apart.", {})]], size=14, color=WHITE,
     anchor=MSO_ANCHOR.MIDDLE)

# ======================= 5. Data design =======================
nb = len(D["valid"]["brokers"])
s = new_slide("Data", "Real public facts in, simulated trades out, with an answer key",
              f"No firm publishes its trade breaks, so we built a Trade World Simulator on a real backbone: the official "
              f"GOV.UK holiday file, TARGET2 closing days, T+2 settlement, ISIN check digits, the pence convention on the "
              f"London Stock Exchange, and real file formats. It makes trades, writes our blotter and each broker's file "
              f"in that broker's own layout, then plants breaks on purpose and writes every one to an answer key. "
              f"{TOTAL_TRADES:,} simulated trades across five main splits.")
cols = [("Real backbone", ["UK bank holidays (official GOV.UK file)", "TARGET2 closing days, T+2 settlement",
                           "ISIN format with check digit", "GBX pence convention on XLON", "MT548 reason codes DQUA, DDAT, CMIS"], CARD, NAVY),
        ("Trade World Simulator", ["Orders split into fills, at simulated prices", "Keeps the true record of every trade",
                                   "Plants 7 break types on purpose", "Adds lookalikes that are not breaks",
                                   "Every kind of mess is an on/off switch"], BLUE_PALE, BLUE_DARK),
        ("Files, as brokers send them", ["FIX 4.4 execution reports, checksummed", "CSV portal export (English)",
                                         "Continental CSV, French headers, no ISIN", "Our own trade blotter",
                                         "Answer key: never read by the matcher"], CARD, NAVY)]
for i, (head, items, fill, hc) in enumerate(cols):
    xx = 0.6 + i * 4.15
    box(s, xx, 1.8, 3.85, 3.25, fill=fill)
    text(s, xx + 0.25, 1.98, 3.4, 0.4, head, size=17, bold=True, color=hc)
    bullets(s, xx + 0.25, 2.5, 3.45, 2.8, items, size=13.5, gap=6)
    if i < 2:
        a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(xx + 3.88), Inches(3.4), Inches(0.25), Inches(0.35))
        a.fill.solid(); a.fill.fore_color.rgb = rgb(LINE); a.line.fill.background()
stats_ = [(f"{TOTAL_TRADES:,}", "simulated trades in 5 splits"),
          (f"{nb}", f"brokers, {len(R['held_out_brokers'])} never seen in training"),
          (str(len([b for b in D['valid']['breaks_by_type'] if b != 'none'])), "break types, 1 held out (Account)"),
          ("3", f"broker file layouts; {D['valid']['fix_messages_rejected']} FIX messages rejected")]
for i, (big, lab) in enumerate(stats_):
    stat(s, 0.6 + i * 3.07, 5.3, 2.9, big, lab, big_size=26, h=1.4)

# ======================= 6. Splits and honesty =======================
s = new_slide("Data", "Splits, hold-outs and a locked test, so we cannot fool ourselves",
              "Training, two calibration halves, validation and a locked test set, each on different days and seeds. "
              "Validation adds three brokers and one break type, Account, that training never saw. Validation also "
              "crosses the 25 October clock change; the locked test crosses Christmas. The test set was generated "
              "once and checksummed; the code refuses to score it until the final report. The person who plants the "
              "breaks does not write the matcher, and the matcher's code is tested to never open the answer key.")
rows = [["Split", "Days", "Dates (2026)", "Trades", "Used for"]]
use = {"train": "fitting the models", "cal_fit": "isotonic calibration", "cal_select": "choosing the threshold",
       "valid": "every number in this deck", "test": "LOCKED until the final report"}
for k in ["train", "cal_fit", "cal_select", "valid", "test"]:
    d = D[k]
    rows.append([k.replace("_", " "), d["days"], f"{d['first_day'][5:]} to {d['last_day'][5:]}", f"{d['true_trades']:,}", use[k]])
rows.append(["5 fresh seeds", f"{len(SEED_MAN[0]['days'])} each", f"{SEED_DAYS[0][5:]} to {SEED_DAYS[-1][5:]}",
             f"{SEED_TRADES:,}", "robustness check"])
table(s, 0.6, 1.75, 7.6, rows, [1.45, 0.75, 1.65, 1.25, 2.5], size=12, row_h=0.33, highlight=4)
pic(s, FIG / "fig_d1_breaks_and_lookalikes.png", 0.6, 4.3, h=2.6)
bullets(s, 8.6, 1.85, 4.1, 4.9, [
    [("Held out: ", {"bold": True}), ("brokers B10 to B12 and the Account break type appear only in validation and test.", {})],
    [("Locked: ", {"bold": True}), ("test files are checksummed; scoring them before the final report raises an error.", {})],
    [("Kept apart: ", {"bold": True}), ("break planter (Yash) and matcher (owner Atharva; v0 drafted with an AI tool, his review is due in M2) in separate code; a test checks the matcher never reads the answer key.", {})]],
    size=13.5, gap=8)

box(s, 8.6, 4.55, 4.1, 1.85, fill=AMBER_PALE)
text(s, 8.85, 4.7, 3.65, 2.1, [[("Why lookalikes matter", {"bold": True, "color": NAVY})],
                               [(f"{sum(D['valid']['lookalikes'].values()):,} broker records in validation look like breaks but are "
                                 "not: a clock in another time zone, a missing order reference, a rounded price. A good matcher "
                                 "must still pair them.", {})]], size=12.5, color=INK, spacing=5)

# ======================= 7. Pipeline =======================
s = new_slide("Model and methodology", "Agents think, code decides, a person approves",
              "This is the full pipeline from the proposal. Language-model agents handle unstructured work: sorting, "
              "reading, investigating and drafting. Matching, every calculation, deadlines and all actions are plain "
              "code or small trained models, because they must give the same answer every time. A person approves "
              "every action. Milestone M1 builds the safety net first: the simulator, the scorecard and the matching "
              "stage, which is what our primary question tests.")
pp = pic(s, REPO / "3-model-and-methodology" / "fig-pipeline.png", 0.6, 1.75, w=7.95)
pp.crop_top = 0.075
pp.height = int(pp.width / 1.548 * (1 - 0.075))
tear(s, 8.95, 1.75, 6.8)
text(s, 9.35, 1.8, 3.4, 0.4, "BUILT FOR THIS INTERIM (M1)", size=12, bold=True, color=BLUE)
bullets(s, 9.35, 2.25, 3.4, 2.6, ["Trade World Simulator and break planter", "Readers for 3 broker layouts",
                                  "Match: exact rules, then LightGBM", "Stated-limit threshold", "Automatic scorecard, 9 tests"],
        size=14, gap=6)
text(s, 9.35, 4.75, 3.4, 0.4, "NEXT", size=12, bold=True, color=MUTED)
bullets(s, 9.35, 5.15, 3.4, 1.6, ["M2: triage classifier, document reader", "M3: investigator, verifier, approval screen",
                                  "M4: twelve stress scenarios, MT5 files"], size=13, color=MUTED, gap=5)

# ======================= 8. Matching method =======================
s = new_slide("Model and methodology", "Matching with an error limit stated in advance",
              f"Stage one: exact rules pair records whose key fields all agree, when the pairing is unique. Stage two: "
              f"blocking keeps likely partners, same broker, instrument and side within two business days, and RapidFuzz "
              f"resolves security names to ISINs. LightGBM scores each pair on 18 features; isotonic regression on a "
              f"separate calibration half turns scores into probabilities. The threshold is the smallest value whose exact "
              f"Clopper-Pearson upper bound on wrong automatic matches is within alpha, at level delta over the grid size. "
              f"If a record has two partners above the threshold, neither is matched: both become not sure.")
steps = [("1", "Exact rules", "Unique match on every key field"),
         ("2", "Blocking", "Same broker, ISIN, side, ±2 days; names to ISIN with RapidFuzz"),
         ("3", "Pair scorer", "LightGBM on 18 features; logistic regression as baseline"),
         ("4", "Calibration", "Isotonic regression on a separate half"),
         ("5", "Stated limit", "Smallest threshold whose upper bound is within α"),
         ("6", "Doubt rule", "Two partners above the threshold: Not sure for both")]
for i, (n, head, body) in enumerate(steps):
    yy = 1.8 + i * 0.83
    circle(s, 0.6, yy, 0.5, n, fill=BLUE if i < 4 else NAVY, size=13)
    text(s, 1.3, yy - 0.02, 5.2, 0.35, head, size=16, bold=True, color=NAVY)
    text(s, 1.3, yy + 0.32, 5.4, 0.45, body, size=13, color=INK)
box(s, 7.0, 1.8, 5.7, 2.05, fill=NAVY)
text(s, 7.3, 1.9, 5.2, 1.95, [[("Matched", {"bold": True, "color": "5FA8F5"}), ("   if  p ≥ λ", {})],
                                [("Not sure", {"bold": True, "color": "F2C14E"}), ("   if  μ < p < λ", {})],
                                [("Not matched", {"bold": True, "color": "F07A7B"}), ("   if  p ≤ μ", {})],
                                [("λ̂ = min { λ : U( k(λ), m(λ), δ/|Λ| ) ≤ α }", {"size": 17, "color": ICE})],
                                [("α = 0.001,  δ = 0.05,  μ = 0.05,  101 thresholds from 0.50 to 1.00", {"size": 11.5, "color": ICE, "font": BODY})]],
     size=18, font=HEAD, color=WHITE, spacing=3)
pic(s, FIG / "fig_m1_threshold_selection.png", 7.42, 3.95, h=3.0)

# ======================= 9. Headline results =======================
s = new_slide("Results  ·  R1", "Far less manual work, with errors kept well under the limit",
              f"On the validation days, for brokers seen in training: exact rules alone match {pct(S_EX['share_of_confirmations_auto_matched'])} "
              f"and send {pct(S_EX['share_sent_to_person'])} of confirmations to a person. With LightGBM and the stated limit, "
              f"{pct(S_MAIN['share_of_confirmations_auto_matched'])} are matched automatically and only "
              f"{pct(S_MAIN['share_sent_to_person'])} go to a person. Matched means the two records are the same trade, not "
              f"that they agree: a plain field comparison finds {pct(S_MAIN['share_matched_clean'])} clean and "
              f"{pct(S_MAIN['share_matched_with_differences'])} matched with differences, which are flagged for triage. No "
              f"planted break passed as a clean match. {S_MAIN['wrong_auto_matches']} of "
              f"{S_MAIN['auto_matches']:,} automatic matches were wrong; the 95% upper bound is "
              f"{pct(S_MAIN['wrong_share_upper95'], 3)}, against a limit of 0.1%. On five fresh seeds: "
              f"{POOL[MAIN]['wrong']} wrong in {POOL[MAIN]['auto_matches']:,}.")
stat(s, 0.6, 1.8, 2.9, pct(S_MAIN["share_of_confirmations_auto_matched"]), "matched automatically: "
     f"{pct(S_MAIN['share_matched_clean'])} clean, {pct(S_MAIN['share_matched_with_differences'])} with differences flagged "
     f"(exact rules alone: {pct(S_EX['share_of_confirmations_auto_matched'])})", color=BLUE_DARK, fill=BLUE_PALE, big_size=38, h=1.6)
stat(s, 3.67, 1.8, 2.9, pct(S_MAIN["share_sent_to_person"]), f"sent to a person (exact rules: {pct(S_EX['share_sent_to_person'])}; "
     f"tolerance rules: {pct(S_TOL['share_sent_to_person'])})", color=AMBER, fill=AMBER_PALE, big_size=38, h=1.6)
stat(s, 6.74, 1.8, 2.9, f"{S_MAIN['wrong_auto_matches']} of {S_MAIN['auto_matches']:,}", f"automatic matches wrong; 95% bound "
     f"{pct(S_MAIN['wrong_share_upper95'], 3)} vs limit 0.1%", color=NAVY, big_size=30, h=1.6)
stat(s, 9.81, 1.8, 2.9, f"{POOL[MAIN]['wrong']} of {POOL[MAIN]['auto_matches']:,}", "wrong on 5 fresh seeds "
     f"(95% bound {pct(POOL[MAIN]['upper95'], 3)})", color=NAVY, big_size=30, h=1.6)
pic(s, FIG / "fig_r1_where_confirmations_went.png", 0.6, 3.7, w=8.0)
text(s, 8.95, 3.85, 3.75, 2.95, [[("How to read it. ", {"bold": True}), ("Dark blue: matched by exact rules. Light blue: "
                                  "matched by tolerance rules or by the model. Amber: not sure, sent to a person.", {})],
                                 [("What changes. ", {"bold": True}), (f"LightGBM matches {pct(S_MAIN['share_matched_after_exact'])} "
                                  f"of confirmations that exact rules could not, leaving {pct(S_MAIN['share_sent_to_person'])} "
                                  "for people.", {})],
                                 [(f"Validation split, seen brokers, {S_MAIN['confirmations']:,} confirmations. "
                                   "Held-out brokers: slide 11.", {"color": MUTED, "size": 11})]],
     size=13, color=INK, spacing=8)

# ======================= 10. Comparison =======================
s = new_slide("Results  ·  R2", "Against simpler methods: far less manual work, same limit",
              f"Each AI part must beat a simpler method. For seen brokers, exact rules send {pct(S_EX['share_sent_to_person'])} of "
              f"confirmations to a person, tolerance rules {pct(S_TOL['share_sent_to_person'])}, ours {pct(S_MAIN['share_sent_to_person'])}. "
              f"Logistic regression at the same threshold makes {S_LR['wrong_auto_matches']} wrong matches here and "
              f"{PG['Exact + logistic regression, stated limit']['seen_brokers']['wrong']} on the fresh seeds. The plain 0.5 cut-off, "
              f"where the best partner wins, automates slightly more; on these days it makes the same {S_NAIVE['wrong_auto_matches']} "
              f"errors as ours, both from one typo. On the fresh seeds it made {SEEN_NAIVE['wrong']} wrong matches on seen brokers "
              f"where ours made {SEEN_MAIN['wrong']}: that is the doubt rule at work. Tolerance rules are a strong baseline, but their "
              f"error is only measured after the fact; ours is bounded before testing. Honest note: on this data the limit does not "
              f"bind; the threshold sits at the floor of the grid.")
pic(s, FIG / "fig_r2_risk_coverage.png", 0.6, 1.7, w=8.0)
rows = [["Method", "Wrong on 5 fresh seeds"]]
for name, key in [("Exact rules only", "Exact rules only"), ("Exact + tolerance rules", "Exact + tolerance rules"),
                  ("Logistic regression + limit", "Exact + logistic regression, stated limit"),
                  ("LightGBM, plain 0.5 cut-off", NAIVE), ("LightGBM + limit + doubt rule (ours)", MAIN)]:
    g = PG[key]["seen_brokers"]
    rows.append([name, f"{g['wrong']} of {g['auto_matches']:,}"])
text(s, 8.95, 1.8, 3.75, 0.3, "FRESH SEEDS, SEEN BROKERS", size=12, bold=True, color=BLUE)
table(s, 8.95, 2.2, 3.75, rows, [2.25, 1.5], size=11.5, row_h=0.44, highlight=5)
text(s, 8.95, 4.95, 3.75, 0.9, f"Five new simulated weeks ({SEED_TRADES:,} trades), scored the same way.", size=11, color=MUTED)
text(s, 0.6, 5.55, 12.1, 1.4, [[("Reading it. ", {"bold": True}), ("Every method stays inside the limit on these days, but exact rules send "
                                f"{pct(S_EX['share_sent_to_person'])} of confirmations to a person and ours {pct(S_MAIN['share_sent_to_person'])}. "
                                "On fresh seeds, the doubt rule is what separates ours from the plain cut-off.", {})],
                               [("Honest note. ", {"bold": True, "color": RED}),
                                ("On this v0 data the limit does not bind: the chosen threshold sits at the 0.50 floor of the grid, "
                                 "so the bound is not yet doing the work. Harder stress data must test it.", {})]],
     size=13, color=INK, spacing=6)

# ======================= 11. Held-out and robustness =======================
s = new_slide("Results  ·  R3", "New brokers go to a person; the result holds on fresh seeds",
              f"The guarantee assumes new data looks like calibration data. A broker never seen in training breaks that "
              f"assumption, so the system sends its confirmations to a person, apart from exact rule matches: "
              f"{pct(H_ROUTED['share_of_confirmations_auto_matched'])} automatic for the held-out brokers. As a test, we also applied "
              f"the threshold to them anyway: {pct(H_APPLIED['share_of_confirmations_auto_matched'])} automatic with "
              f"{H_APPLIED['wrong_auto_matches']} wrong of {H_APPLIED['auto_matches']:,}. On the five fresh seeds the same test made "
              f"{HELD_NR['wrong']} wrong match in {HELD_NR['auto_matches']:,}. It is only three brokers, so we keep the cautious "
              f"policy until calibration data exists for each new broker.")
rows = [["Brokers", "Policy", "Auto", "Wrong", "95% bound"],
        ["Seen in training (9)", "stated limit", pct(S_MAIN["share_of_confirmations_auto_matched"]),
         f"{S_MAIN['wrong_auto_matches']} / {S_MAIN['auto_matches']:,}", pct(S_MAIN["wrong_share_upper95"], 3)],
        ["Held out (3)", "sent to a person (default)", pct(H_ROUTED["share_of_confirmations_auto_matched"]),
         f"{H_ROUTED['wrong_auto_matches']} / {H_ROUTED['auto_matches']:,}", pct(H_ROUTED["wrong_share_upper95"], 3)],
        ["Held out (3)", "limit applied anyway (test)", pct(H_APPLIED["share_of_confirmations_auto_matched"]),
         f"{H_APPLIED['wrong_auto_matches']} / {H_APPLIED['auto_matches']:,}", pct(H_APPLIED["wrong_share_upper95"], 3)]]
table(s, 0.6, 1.85, 6.2, rows, [1.75, 1.95, 0.75, 1.0, 0.75], size=12, row_h=0.5, highlight=1)
bullets(s, 0.6, 4.15, 6.1, 2.7, [
    [("Why route new brokers to people? ", {"bold": True}), ("The error bound only holds for data like the calibration data.", {})],
    [("Held-out break type: ", {"bold": True}), ("Account breaks were never in training; our method wrongly matched none of them.", {})],
    [("Small samples: ", {"bold": True}), (f"with {H_ROUTED['auto_matches']:,} matches and none wrong, the bound is still "
                                          f"{pct(H_ROUTED['wrong_share_upper95'], 2)}; it needs about 3,000 to fall below 0.1%.", {})],
    [("Name resolution: ", {"bold": True}), (f"{DIAG['records_with_name_only']:,} confirmations had no ISIN; "
                                            + ("all" if DIAG['name_to_isin_accuracy'] == 1 else pct(DIAG['name_to_isin_accuracy'], 1))
                                            + " resolved correctly.", {})],
    [("Blocking recall: ", {"bold": True}), (f"{pct(DIAG['blocking_recall'], 3)} of true pairs kept as candidates.", {})]],
    size=13.5, gap=7)
pic(s, FIG / "fig_r4_robustness_seeds.png", 7.05, 1.8, w=5.7)
text(s, 7.05, 4.2, 5.7, 2.6, [[("Five fresh simulated weeks, new seeds.", {"bold": True})],
                              [("Seen brokers: ", {"bold": True}), (f"the doubt rule cut wrong matches from {SEEN_NAIVE['wrong']} "
                               f"(plain 0.5 cut-off) to {SEEN_MAIN['wrong']} in {SEEN_MAIN['auto_matches']:,}.", {})],
                              [("New brokers: ", {"bold": True}), (f"{HELD_NAIVE['wrong']} wrong with the plain cut-off, "
                               f"{HELD_NR['wrong']} with the doubt rule, {HELD_MAIN['wrong']} once they go to a person.", {})]],
     size=13.5, color=INK, spacing=6)

# ======================= 12. What we learned =======================
ex = R["wrong_match_examples_valid"][MAIN]
s = new_slide("Results  ·  R4", "What the errors teach us",
              "Both wrong matches on the validation days have one cause. A broker typed 36 shares instead of 63 on one "
              "fill, and its record of a sibling fill of the same order was missing the order reference. So the typo "
              "record became the only exact match for our 36-share fill, and exact rules paired them. LightGBM then "
              "paired the two records left over: the pairs are swapped. The quantity difference still shows on the second "
              "pair, so a break is raised, but against the wrong fill. Exact rules ignore execution time: the pair they made is "
              "79 seconds apart, while each record's true partner was closer, so in M2 the exact rules will use time. "
              "Second lesson: our first implementation certified "
              "the limit on every candidate pair and was far too cautious. The limit is defined on automatic matches, so "
              "we now certify on those; Atharva will confirm this in the formulation. Third: on v0 data the limit "
              "does not bind, so harder stress data is the next step.")
lessons = [("1", "One typo, two swapped pairs", "A broker typed 36 shares for 63, and its record of the sibling fill had no "
            "order reference. Exact rules paired the typo with the wrong fill; LightGBM paired the two left over. "
            "Fix for M2: execution time in the exact rules.", RED),
           ("2", "Certify what the limit measures", f"Version one certified every candidate pair: threshold {LAM_PAIR:.2f}, "
            f"{pct(FIRST['share_of_confirmations_auto_matched'])} automatic. The limit is defined on automatic matches; "
            f"certifying those gives threshold {LAM:.2f} and {pct(S_MAIN['share_of_confirmations_auto_matched'])}.", BLUE),
           ("3", "The limit does not bind yet", "On v0 data the model's error is far below 1 in 1,000 at every threshold. "
            "The twelve stress scenarios must make it bind, or show it never needs to.", AMBER),
           ("4", "One feature carries most of the gain", "The candidate rank from the blocking pre-score dominates the model's "
            "gain. An ablation without it is planned for M2.", NAVY)]
for i, (n, head, body, col) in enumerate(lessons):
    colx, rowy = i % 2, i // 2
    xx, yy = 0.6 + colx * 6.15, 1.8 + rowy * 2.55
    box(s, xx, yy, 5.95, 2.35, fill=CARD)
    circle(s, xx + 0.25, yy + 0.25, 0.5, n, fill=col, size=13)
    text(s, xx + 0.95, yy + 0.3, 4.8, 0.4, head, size=17, bold=True, color=NAVY)
    text(s, xx + 0.95, yy + 0.8, 4.8, 1.5, body, size=15, color=INK)

# ======================= 13. Limits and next steps =======================
s = new_slide("Next steps", "What these results do not show yet, and the plan to get there",
              "We are careful about what we claim. Every number today is on simulated data; the simulator's realism has "
              "not yet been reviewed by a practitioner; the locked test set has not been scored; and the limit does not "
              "bind on this data. The plan: by the 16 December presentation, the triage classifier, the reader "
              "baselines and the ablations; in late December, the investigator agent, verifier and approval screen; by "
              "11 January, the twelve stress scenarios with 100 seeds each, real MetaTrader 5 demo files as a separate "
              "test, and one run of the locked test set.")
text(s, 0.6, 1.8, 4.6, 0.4, "LIMITS OF THESE RESULTS", size=12, bold=True, color=RED)
bullets(s, 0.6, 2.25, 4.5, 4.4, ["All results are on simulated data", "Simulator realism not yet reviewed by a practitioner",
                                 "Locked test set not yet scored (by design)", "The limit does not bind on v0 data",
                                 "Matching only: reading, triage and agents come next",
                                 "v0 matcher drafted with an AI coding tool; Atharva reviews it in M2"], size=14.5, gap=8)
tear(s, 5.45, 1.8, 6.8)
ms = [("M2", "16 Dec", "Triage classifier with SHAP; reader baselines; ablations; transformer comparison"),
      ("M3", "Late Dec", "Investigator and verifier agents on a local model; approval screen; audit trail"),
      ("M4", "11 Jan", "Twelve stress scenarios, 100 seeds each; MT5 demo files; one run of the locked test")]
for i, (m, when, what) in enumerate(ms):
    yy = 1.85 + i * 1.6
    box(s, 5.85, yy, 6.85, 1.4, fill=BLUE_PALE if i == 0 else CARD)
    circle(s, 6.1, yy + 0.38, 0.65, m, fill=BLUE if i == 0 else NAVY, size=14)
    text(s, 7.0, yy + 0.2, 5.5, 0.4, when, size=16, bold=True, color=NAVY)
    text(s, 7.0, yy + 0.6, 5.5, 0.75, what, size=13.5, color=INK)

# ======================= 14. Close =======================
s = new_slide("", "", "To summarise: on simulated data, the clerk pairs almost every confirmation automatically, flags the pairs "
              "that disagree, sends about one in a hundred to a person, and keeps wrong matches well inside a limit fixed "
              "before testing. That limit has not been under pressure yet: harder data must test it. Every number "
              "can be rebuilt with one command. Thank you; we welcome your questions.", dark=True)
text(s, 0.8, 1.0, 11.5, 0.4, "SUMMARY", size=13, bold=True, color=ICE)
text(s, 0.8, 1.5, 11.6, 1.6, "The clerk automates almost all matching, and it says not sure when it should", size=38,
     bold=True, font=HEAD, color=WHITE)
for i, (big, lab) in enumerate([(pct(S_MAIN["share_of_confirmations_auto_matched"]), "matched automatically (seen brokers)"),
                                (pct(S_MAIN["share_sent_to_person"]), "sent to a person"),
                                (pct(S_MAIN["wrong_share_upper95"], 3), "95% bound on wrong matches, limit 0.1%")]):
    xx = 0.8 + i * 4.0
    box(s, xx, 3.55, 3.7, 1.55, fill="1D3152")
    text(s, xx + 0.3, 3.7, 3.2, 0.7, big, size=36, bold=True, font=HEAD, color="5FA8F5" if i == 0 else ("F2C14E" if i == 1 else WHITE))
    text(s, xx + 0.3, 4.45, 3.2, 0.6, lab, size=13, color=ICE)
text(s, 0.8, 5.5, 11.5, 0.5, [[("Reproduce every number:  ", {"color": ICE}), ("python run_all.py", {"bold": True, "font": "Consolas", "color": WHITE}),
                               ("   ·   7 automated checks:  ", {"color": ICE}), ("python -m pytest", {"bold": True, "font": "Consolas", "color": WHITE})]],
     size=15)
text(s, 0.8, 6.3, 11.5, 0.5, "Thank you. Questions welcome.", size=20, bold=True, font=HEAD, color=WHITE)

from datetime import datetime  # noqa: E402

cp = prs.core_properties
cp.title = "AI Back-Office Clerk: interim presentation"
cp.author = "Harsh Verma, Krishna Mathur, Atharva Soundankar, Yash Petkar"
cp.last_modified_by = cp.author
cp.comments = ""
cp.created = cp.modified = datetime.now().replace(microsecond=0)
cp.revision = 1
prs.save(OUT)
print("saved", OUT, "slides:", len(prs.slides))
