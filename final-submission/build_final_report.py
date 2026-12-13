"""Build the final report (Word) from the section files and the results files.

    python3 final-submission/build_final_report.py            # writes final-submission/build/*.docx
    python3 final-submission/build_final_report.py --strict   # exit code 1 if anything is PENDING or unmatched

What it reads
    final-submission/sections/0-abstract.md ... 6-conclusions.md   one Markdown file per owner
    final-submission/references.md                                 the one APA reference list (Krishna, K1)
    final-submission/sections/appendix*.md                         optional, added after the references
    results/*.json                                                 every number in the text

Numbers enter the text only as placeholders, for example {{stage3_hard.valid.share_auto}}:
    the first word is a results file (results/stage3_hard.json), the rest is the path inside it.
    Add |pct for a share (0.987 -> 98.7%) or |int for a count (12345 -> 12,345).
A number that cannot be found prints as PENDING, and the build lists each one.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SECTIONS = HERE / "sections"
RESULTS = REPO / "results"
REFERENCES = HERE / "references.md"
OUT_DIR = HERE / "build"
OUT_NAME = "AI-Back-Office-Clerk_Final_Report.docx"

TITLE = "AI Back-Office Clerk"
SUBTITLE = "Matching trades with an error limit stated in advance"
COURSE = "AI in Finance (MAIB AI 217)"
SCHOOL = "S P Jain School of Global Management, Dubai"
FACULTY = "Dr. Debashis Guha"
TEAM = ["Harsh Verma", "Krishna Mathur", "Atharva Soundankar", "Yash Petkar"]   # no student IDs, ever

# The rubric order. (heading shown in the report, file, numbered?)
PARTS = [
    ("Abstract", "0-abstract.md", False),
    ("Introduction", "1-introduction.md", True),
    ("Literature survey", "2-literature.md", True),
    ("Data", "3-data.md", True),
    ("Formulation", "4-formulation.md", True),
    ("Results", "5-results.md", True),
    ("Conclusions", "6-conclusions.md", True),
]

PLACEHOLDER = re.compile(r"\{\{\s*([^{}|]+?)\s*(?:\|\s*(\w+)\s*)?\}\}")


# ------------------------------------------------------------------ placeholders
def load_results(results_dir: Path = RESULTS) -> dict:
    """Every results/*.json, keyed by file name without .json. A file that does not parse is skipped."""
    out = {}
    for f in sorted(Path(results_dir).glob("*.json")):
        try:
            out[f.stem] = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
    return out


def _lookup(path: str, results: dict):
    """Walk a dotted path. A key that itself holds dots (such as a limit "0.001") is matched longest first."""
    parts = path.split(".")
    node = results.get(parts[0])
    if node is None:
        raise KeyError(path)
    i = 1
    while i < len(parts):
        for j in range(len(parts), i, -1):
            key = ".".join(parts[i:j])
            if isinstance(node, dict) and key in node:
                node, i = node[key], j
                break
        else:
            p = parts[i]
            if isinstance(node, list) and p.isdigit() and int(p) < len(node):
                node, i = node[int(p)], i + 1
            else:
                raise KeyError(path)
    if isinstance(node, (dict, list)) or node is None:
        raise KeyError(path)
    return node


def _format(value, how: str | None) -> str:
    if how == "pct" and isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{100 * value:.1f}%"
    if how == "int" and isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{round(value):,}"
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def fill_placeholders(text: str, results: dict, where: str = "") -> tuple[str, list[str]]:
    """Replace every {{file.path|fmt}}. Returns the new text and the list of placeholders that were PENDING."""
    pending: list[str] = []

    def sub(m: re.Match) -> str:
        path, how = m.group(1), m.group(2)
        try:
            return _format(_lookup(path, results), how)
        except KeyError:
            pending.append(f"{where}: {{{{{path}}}}}" if where else f"{{{{{path}}}}}")
            return "PENDING"

    return PLACEHOLDER.sub(sub, text), pending


# ------------------------------------------------------------------ citations
YEAR = r"(?:\d{4}[a-z]?|n\.d\.)"                     # 2020, 2020a, or n.d. (no date)
NAME = r"[A-ZÀ-ÖØ-ÞĀ-Ž][\w'’\-]+"                     # a capitalised word; accents allowed (Šimsa)
NARRATIVE = re.compile(rf"({NAME}(?:\s+(?:and|&)\s+{NAME}|\s+et al\.)?),?\s+\(({YEAR})\)")
PAREN = re.compile(r"\(([^()]*(?:\b\d{4}[a-z]?\b|\bn\.d\.)[^()]*)\)")
PIECE = re.compile(rf"^\s*(?:e\.g\.,?\s*|see\s+|cf\.\s*)?({NAME}(?:\s+{NAME})*(?:\s+(?:and|&)\s+{NAME}|\s+et al\.)?)\s*,?\s+({YEAR})")
LAW_ID = re.compile(r"\b(\d{3,4}/\d{4})\b")            # a regulation cited by its number, such as 909/2014


def _tokens(name: str) -> list[str]:
    return [t.lower() for t in re.findall(NAME, name)]


def citations_in(text: str) -> set[tuple[str, str]]:
    """In-text citations as (first-author word, year). Author-year style: Smith (2020), Smith and Lee (2020), (Smith et al., 2020; Lee, 2019)."""
    found: set[tuple[str, str]] = set()
    for m in NARRATIVE.finditer(text):
        toks = _tokens(m.group(1))
        if toks:
            found.add((toks[0], m.group(2)))
    for m in PAREN.finditer(text):
        for piece in m.group(1).split(";"):
            pm = PIECE.match(piece)
            if pm:
                toks = _tokens(pm.group(1))
                if toks:
                    found.add((toks[0], pm.group(2)))
    return found


def references_in(text: str) -> list[dict]:
    """One entry per reference line. Each gets the set of words that may stand for its first author."""
    refs = []
    for raw in text.splitlines():
        line = raw.strip().lstrip("-*•").strip()
        if not line or line.startswith("#"):
            continue
        ym = re.search(rf"\(({YEAR})(?:,[^)]*)?\)", line)          # (2020) or (2026, October 16) or (n.d.)
        if not ym:
            continue
        head = line[: ym.start()]
        first_author = re.split(r",|&|\band\b", head)[0]
        words = set(_tokens(first_author)[-1:]) | set(_tokens(head)[:1])
        words |= {w.lower() for w in re.findall(r"\(([A-Z][A-Za-z]+)\)", head)}      # an abbreviation such as (ESMA)
        law = LAW_ID.search(head)
        refs.append({"line": line, "year": ym.group(1), "words": words, "law_id": law.group(1) if law else None})
    return refs


def check_citations(body_text: str, refs_text: str) -> tuple[list[str], list[str]]:
    """Returns (cited but not in the reference list, in the reference list but never cited).

    A regulation counts as cited when its number (such as 909/2014) appears in the text."""
    cites = citations_in(body_text)
    refs = references_in(refs_text)
    missing = sorted(f"{w.capitalize()} ({y})" for w, y in cites
                     if not any(y == r["year"] and w in r["words"] for r in refs))

    def used(r):
        if r["law_id"] and r["law_id"] in body_text:
            return True
        return any(y == r["year"] and w in r["words"] for w, y in cites)

    unused = sorted(r["line"][:90] for r in refs if not used(r))
    return missing, unused


# ------------------------------------------------------------------ markdown to Word
INLINE = re.compile(r"(\*\*.+?\*\*|\*.+?\*)")
IMAGE = re.compile(r"^!\[(.*?)\]\((.+?)\)\s*$")
BULLET = re.compile(r"^\s*[-*]\s+(.*)$")
NUMBERED = re.compile(r"^\s*\d+[.)]\s+(.*)$")


def _is_table_row(line: str) -> bool:
    return line.strip().startswith("|") and line.strip().endswith("|")


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


class Writer:
    """A thin layer over python-docx. python-docx is imported here, so the pure functions above need none."""

    def __init__(self):
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Cm, Pt, RGBColor

        self.WD_ALIGN, self.OxmlElement, self.qn, self.Cm, self.Pt = WD_ALIGN_PARAGRAPH, OxmlElement, qn, Cm, Pt
        self.navy, self.blue, self.muted = RGBColor(0x14, 0x23, 0x3C), RGBColor(0x17, 0x57, 0xAC), RGBColor(0x5B, 0x66, 0x75)
        self.RGB = RGBColor
        self.doc = Document()
        self.missing_figures: list[str] = []
        self.fig_n = 0
        sec = self.doc.sections[0]
        sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
        sec.left_margin = sec.right_margin = Cm(2.3)
        sec.top_margin = sec.bottom_margin = Cm(2.2)
        self.text_w = 21.0 - 4.6
        normal = self.doc.styles["Normal"]
        normal.font.name, normal.font.size = "Calibri", Pt(11)
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
        normal.paragraph_format.space_after = Pt(6)
        normal.paragraph_format.line_spacing = 1.12
        for lvl, size, color in ((1, 16, self.navy), (2, 13, self.navy), (3, 11.5, self.blue)):
            hs = self.doc.styles[f"Heading {lvl}"]
            hs.font.name, hs.font.size, hs.font.bold, hs.font.color.rgb = "Cambria", Pt(size), True, color
            rf = hs.element.rPr.rFonts
            for a in ("w:ascii", "w:hAnsi", "w:eastAsia"):
                rf.set(qn(a), "Cambria")
            hs.paragraph_format.space_before = Pt(14 if lvl == 1 else 10)
            hs.paragraph_format.space_after = Pt(5)
            hs.paragraph_format.keep_with_next = True
        self._footer(sec)

    def _footer(self, sec):
        p = sec.footer.paragraphs[0]
        p.alignment = self.WD_ALIGN.CENTER
        r = p.add_run("AI Back-Office Clerk  ·  Final report  ·  page ")
        r.font.size, r.font.color.rgb = self.Pt(8.5), self.muted
        r = p.add_run()
        for tag, val in (("begin", None), ("instr", " PAGE "), ("separate", None), ("text", "1"), ("end", None)):
            if tag == "instr":
                e = self.OxmlElement("w:instrText"); e.set(self.qn("xml:space"), "preserve"); e.text = val
            elif tag == "text":
                e = self.OxmlElement("w:t"); e.text = val
            else:
                e = self.OxmlElement("w:fldChar"); e.set(self.qn("w:fldCharType"), tag)
            r._r.append(e)
        r.font.size, r.font.color.rgb = self.Pt(8.5), self.muted

    # --- text
    def runs(self, p, text, size=None, color=None):
        for part in INLINE.split(text):
            if not part:
                continue
            if part.startswith("**") and part.endswith("**") and len(part) > 4:
                r = p.add_run(part[2:-2]); r.bold = True
            elif part.startswith("*") and part.endswith("*") and len(part) > 2:
                r = p.add_run(part[1:-1]); r.italic = True
            else:
                r = p.add_run(part)
            if size:
                r.font.size = self.Pt(size)
            if color is not None:
                r.font.color.rgb = color
        return p

    def para(self, text, style=None, size=None, color=None, after=None, before=None, align=None):
        p = self.doc.add_paragraph(style=style)
        self.runs(p, text, size, color)
        if after is not None:
            p.paragraph_format.space_after = self.Pt(after)
        if before is not None:
            p.paragraph_format.space_before = self.Pt(before)
        if align is not None:
            p.alignment = align
        return p

    def heading(self, text, level=1):
        return self.doc.add_heading(text, level=level)

    def page_break(self):
        from docx.enum.text import WD_BREAK
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    def shade(self, cell, fill):
        tcPr = cell._tc.get_or_add_tcPr()
        shd = self.OxmlElement("w:shd")
        shd.set(self.qn("w:val"), "clear"); shd.set(self.qn("w:color"), "auto"); shd.set(self.qn("w:fill"), fill)
        tcPr.append(shd)

    def table(self, rows):
        if not rows:
            return
        ncol = max(len(r) for r in rows)
        t = self.doc.add_table(rows=len(rows), cols=ncol)
        t.style = self.doc.styles["Table Grid"]
        for i, row in enumerate(rows):
            for j in range(ncol):
                c = t.cell(i, j)
                c.text = ""
                p = c.paragraphs[0]
                p.paragraph_format.space_after = self.Pt(0)
                self.runs(p, row[j] if j < len(row) else "", size=9.5)
                if i == 0:
                    self.shade(c, "14233C")
                    for r in p.runs:
                        r.font.color.rgb = self.RGB(0xFF, 0xFF, 0xFF); r.bold = True
                elif i % 2 == 0:
                    self.shade(c, "F3F6FA")
        trPr = t.rows[0]._tr.get_or_add_trPr()
        th = self.OxmlElement("w:tblHeader"); th.set(self.qn("w:val"), "true"); trPr.append(th)
        self.doc.add_paragraph().paragraph_format.space_after = self.Pt(2)

    def figure(self, caption, path, where):
        img = (REPO / path) if not Path(path).is_absolute() else Path(path)
        if not img.exists():
            self.missing_figures.append(f"{where}: {path}")
            self.para(f"[MISSING FIGURE: {path}]", color=self.muted)
            return
        p = self.doc.add_paragraph()
        p.alignment = self.WD_ALIGN.CENTER
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(img), width=self.Cm(min(14.5, self.text_w)))
        self.fig_n += 1
        cp = self.doc.add_paragraph()
        r = cp.add_run(f"Figure {self.fig_n}. "); r.bold = True; r.font.size = self.Pt(9.5); r.font.color.rgb = self.navy
        self.runs(cp, caption, size=9.5, color=self.muted)

    def toc(self):
        p = self.doc.add_paragraph()
        r = p.add_run()
        b = self.OxmlElement("w:fldChar"); b.set(self.qn("w:fldCharType"), "begin")
        i = self.OxmlElement("w:instrText"); i.set(self.qn("xml:space"), "preserve"); i.text = 'TOC \\o "1-2" \\h \\z \\u'
        s = self.OxmlElement("w:fldChar"); s.set(self.qn("w:fldCharType"), "separate")
        t = self.OxmlElement("w:t"); t.text = "Right-click and choose Update Field to build the table of contents."
        e = self.OxmlElement("w:fldChar"); e.set(self.qn("w:fldCharType"), "end")
        for x in (b, i, s, t, e):
            r._r.append(x)

    def markdown(self, text: str, where: str, hanging: bool = False):
        """Render a small Markdown subset: ## ### headings, paragraphs, - bullets, 1. numbers, pipe tables, images."""
        lines = text.splitlines()
        i = 0
        para_buf: list[str] = []

        def flush():
            if para_buf:
                p = self.para(" ".join(s.strip() for s in para_buf))
                if hanging:
                    p.paragraph_format.left_indent = self.Cm(1.0)
                    p.paragraph_format.first_line_indent = self.Cm(-1.0)
                para_buf.clear()

        while i < len(lines):
            line = lines[i]
            if not line.strip():
                flush(); i += 1; continue
            hm = re.match(r"^(#{2,4})\s+(.*)$", line)
            if hm:
                flush(); self.heading(hm.group(2).strip(), level=min(len(hm.group(1)) - 1, 3)); i += 1; continue
            im = IMAGE.match(line.strip())
            if im:
                flush(); self.figure(im.group(1), im.group(2), where); i += 1; continue
            if _is_table_row(line):
                flush()
                block = []
                while i < len(lines) and _is_table_row(lines[i]):
                    block.append(lines[i]); i += 1
                rows = [_cells(r) for r in block if not re.fullmatch(r"\|?[\s:\-|]+\|?", r.strip())]
                self.table(rows)
                continue
            bm, nm = BULLET.match(line), NUMBERED.match(line)
            if bm or nm:
                flush()
                p = self.doc.add_paragraph(style="List Bullet" if bm else "List Number")
                self.runs(p, (bm or nm).group(1))
                p.paragraph_format.space_after = self.Pt(3)
                i += 1; continue
            if hanging:                      # a reference list: one entry per line
                flush(); para_buf.append(line); flush(); i += 1; continue
            para_buf.append(line); i += 1
        flush()


# ------------------------------------------------------------------ the build
def split_title(md: str) -> tuple[str, str]:
    """Return (first '# ' heading or '', the rest). The builder prints its own rubric heading."""
    lines = md.splitlines()
    for k, ln in enumerate(lines):
        if ln.strip():
            if ln.startswith("# "):
                return ln[2:].strip(), "\n".join(lines[k + 1:])
            break
    return "", md


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def build(sections_dir: Path = SECTIONS, references: Path = REFERENCES, results_dir: Path = RESULTS,
          out: Path | None = None, today: date | None = None) -> dict:
    """Build the report. Returns a dict with the output path and every problem found."""
    out = out or (OUT_DIR / OUT_NAME)
    today = today or date.today()
    results = load_results(results_dir)
    pending: list[str] = []
    empty: list[str] = []
    w = Writer()

    # title page
    w.para("AI IN FINANCE  ·  MAIB AI 217  ·  FINAL REPORT", size=10.5, color=w.blue, before=60, after=14)
    p = w.para(TITLE, size=34, color=w.navy, after=4)
    for r in p.runs:
        r.font.name, r.bold = "Cambria", True
    p = w.para(SUBTITLE, size=17, color=w.blue, after=40)
    for r in p.runs:
        r.font.name = "Cambria"
    w.para(f"**Course:** {COURSE}", after=2)
    w.para(f"**Faculty:** {FACULTY}", after=2)
    w.para(SCHOOL, after=2)
    w.para(f"**Team:** {', '.join(TEAM)}", after=2)
    w.para(f"**Date:** {today.day} {today.strftime('%B %Y')}", after=20)
    w.page_break()
    w.heading("Contents", 1)
    w.toc()
    w.page_break()

    bodies = []
    num = 0
    for heading, fname, numbered in PARTS:
        raw = read(sections_dir / fname)
        _, body = split_title(raw)
        body, pend = fill_placeholders(body, results, where=fname)
        pending += pend
        bodies.append(body)
        if numbered:
            num += 1
        w.heading(f"{num}. {heading}" if numbered else heading, 1)
        if body.strip():
            w.markdown(body, where=fname)
        else:
            empty.append(fname)
            w.para(f"[Not yet written: {fname}]", color=w.muted)

    # references
    refs_raw = read(references)
    _, refs_body = split_title(refs_raw)
    refs_body, pend = fill_placeholders(refs_body, results, where=references.name)
    pending += pend
    w.heading("References", 1)
    if refs_body.strip():
        w.markdown(refs_body, where=references.name, hanging=True)
    else:
        empty.append(references.name)
        w.para(f"[Not yet written: {references.name}]", color=w.muted)

    # optional appendices
    for ap in sorted(sections_dir.glob("appendix*.md")):
        title, body = split_title(read(ap))
        body, pend = fill_placeholders(body, results, where=ap.name)
        pending += pend
        bodies.append(body)
        w.heading(f"Appendix: {title or ap.stem}", 1)
        w.markdown(body, where=ap.name)

    missing, unused = check_citations("\n".join(bodies), refs_body)

    out.parent.mkdir(parents=True, exist_ok=True)
    w.doc.save(str(out))
    return {"out": out, "pending": pending, "empty": empty, "missing_refs": missing,
            "unused_refs": unused, "missing_figures": w.missing_figures}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build the final report.")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any number is PENDING or any citation does not match")
    ap.add_argument("--out", type=Path, help=f"output file (default final-submission/build/{OUT_NAME})")
    args = ap.parse_args(argv)
    r = build(out=args.out)
    print(f"Wrote {r['out']}")

    def show(title, items):
        print(f"\n{title}: {len(items)}")
        for it in items:
            print(f"  - {it}")

    show("PENDING numbers", r["pending"])
    show("Cited but not in references.md", r["missing_refs"])
    show("In references.md but never cited", r["unused_refs"])
    show("Missing figures", r["missing_figures"])
    show("Empty sections", r["empty"])
    bad = r["pending"] or r["missing_refs"] or r["unused_refs"] or r["missing_figures"]
    return 1 if (args.strict and bad) else 0


if __name__ == "__main__":
    sys.exit(main())
