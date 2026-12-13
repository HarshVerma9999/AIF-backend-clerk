"""Check the final deck against task H4's rules.

    python3 final-submission/deck/check_deck.py

It checks, and prints one line per check:

1. The deck file opens and has at most 10 slides.
2. Every slide has speaker notes that start with "Presenter: <a team member>".
3. Every slide shows the same presenter on the slide itself, and each team member presents at least one slide.
4. No number is typed by hand in the slide text or notes: after the {{...}} placeholders are taken out, the only
   digits left are fixed settings (the limit of 1 in 1,000, 0.1%, 95%, the T+1 date, RQ1 to RQ5, years in
   citations, November 2026 for the competitor check), not results.
5. The deck file is up to date: rebuilding it from today's results/ gives exactly the same text and chart values.
6. No placeholder is left unfilled ({{ in the text). Numbers that are still PENDING are listed; they are allowed
   only for result files that do not exist yet.

Exit code 0 when every check passes.
"""
from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

from pptx import Presentation

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_deck as B  # noqa: E402

MAX_SLIDES = 10
PLACEHOLDER = re.compile(r"\{\{[^{}]*\}\}")
# Fixed settings and labels that may be typed. Everything else with a digit must come from a placeholder.
ALLOWED = [
    r"1 in 1,000", r"0\.1%", r"95%", r"11 October 2027", r"November 2026", r"T\+1",
    r"\bRQ[1-5]\b", r"\b(?:19|20)\d{2}\b",            # years, as in citations
    r"^[1-3]  ",                                        # the numbered stage boxes on the method slide
]


def template_strings(x, out=None):
    """Every string in the slide spec that is drawn or spoken, except presenter names and file paths."""
    out = [] if out is None else out
    if isinstance(x, str):
        out.append(x)
    elif isinstance(x, (list, tuple)):
        for v in x:
            template_strings(v, out)
    elif isinstance(x, dict):
        for k, v in x.items():
            if k in ("presenter", "path", "series", "kind", "fill"):
                continue
            template_strings(v, out)
    return out


def hand_typed_numbers() -> list[str]:
    bad = []
    for n, s in enumerate(B.SLIDES, start=1):
        for t in template_strings(s):
            rest = PLACEHOLDER.sub(" ", t)
            for pat in ALLOWED:
                rest = re.sub(pat, " ", rest)
            if re.search(r"\d", rest):
                bad.append(f"slide {n}: {t[:90]!r}")
    return bad


def deck_text(path: Path) -> list[dict]:
    prs = Presentation(str(path))
    slides = []
    for slide in prs.slides:
        texts, charts = [], []
        for sh in slide.shapes:
            if sh.has_text_frame:
                texts.append(sh.text_frame.text)
            if sh.has_table:
                texts += [c.text_frame.text for row in sh.table.rows for c in row.cells]
            if sh.has_chart:
                charts += [(s.name, tuple(s.values)) for s in sh.chart.plots[0].series]
        notes = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
        slides.append({"text": texts, "charts": charts, "notes": notes})
    return slides


def main() -> int:
    ok = True

    def report(passed: bool, line: str, details=()):
        nonlocal ok
        ok &= passed
        print(f"[{'PASS' if passed else 'FAIL'}] {line}")
        for d in details:
            print(f"       {d}")

    if not B.OUT.exists():
        report(False, f"deck file exists: {B.OUT.name} (run build_deck.py first)")
        return 1
    slides = deck_text(B.OUT)
    report(len(slides) <= MAX_SLIDES, f"deck opens and has {len(slides)} slides (at most {MAX_SLIDES})")

    no_notes, mismatch, presenters = [], [], set()
    for n, s in enumerate(slides, start=1):
        m = re.match(r"Presenter: (.+)", s["notes"])
        name = m.group(1).strip() if m else None
        if not name or name not in B.TEAM or len(s["notes"].strip()) < 200:
            no_notes.append(f"slide {n}: notes missing, too short, or no 'Presenter: <team member>' line")
            continue
        presenters.add(name)
        if not any(f"Presenter: {name}" in t for t in s["text"]):
            mismatch.append(f"slide {n}: the slide does not show 'Presenter: {name}'")
    report(not no_notes, "every slide has speaker notes naming a presenter", no_notes)
    report(not mismatch, "every slide shows its presenter", mismatch)
    missing = [p for p in B.TEAM if p not in presenters]
    report(not missing, "every team member presents at least one slide", [f"no slide for {p}" for p in missing])

    bad = hand_typed_numbers()
    report(not bad, "no number typed by hand (all results come from placeholders)", bad)

    with tempfile.TemporaryDirectory() as tmp:
        fresh_path = Path(tmp) / "fresh.pptx"
        pending = B.build(fresh_path)
        fresh = deck_text(fresh_path)
    report(fresh == slides, "deck file matches a fresh build from today's results/",
           [] if fresh == slides else ["rerun: python3 final-submission/deck/build_deck.py"])

    left = [f"slide {n}" for n, s in enumerate(slides, start=1)
            if any("{{" in t for t in s["text"] + [s["notes"]])]
    report(not left, "no unfilled {{placeholder}} left in the deck", left)

    missing_files = sorted({re.match(r".*\{\{(\w+)\.", p).group(1) for p in pending})
    absent = [f for f in missing_files if not (B.REPO / "results" / f"{f}.json").exists()]
    present_but_pending = [p for p in pending if re.match(r".*\{\{(\w+)\.", p).group(1) not in absent]
    report(not present_but_pending, f"PENDING numbers: {len(pending)}, all from result files that do not exist yet"
           + (f" ({', '.join(f + '.json' for f in absent)})" if absent else ""), present_but_pending)

    print("\nALL CHECKS PASSED" if ok else "\nSOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
