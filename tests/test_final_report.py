"""Tests for final-submission/build_final_report.py (task K2)."""
import importlib.util
from datetime import date
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_final_report", REPO / "final-submission" / "build_final_report.py")
bfr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bfr)

RESULTS = {"stage3_hard": {"valid": {"share_auto": 0.9871, "n": 12345, "label": "ok"}, "list": [1, 2]}}


def test_placeholder_filled_and_formatted():
    text, pending = bfr.fill_placeholders(
        "Share {{stage3_hard.valid.share_auto|pct}}, n {{stage3_hard.valid.n|int}}, raw {{stage3_hard.valid.share_auto}}.", RESULTS)
    assert text == "Share 98.7%, n 12,345, raw 0.9871."
    assert pending == []


def test_missing_number_prints_pending_and_is_listed():
    text, pending = bfr.fill_placeholders("A {{learning.curve.r1}} B {{stage3_hard.valid.nope}}", RESULTS, where="5-results.md")
    assert text == "A PENDING B PENDING"
    assert len(pending) == 2 and pending[0].startswith("5-results.md:")


def test_placeholder_pointing_at_a_whole_block_is_pending():
    text, pending = bfr.fill_placeholders("{{stage3_hard.valid}}", RESULTS)
    assert text == "PENDING" and len(pending) == 1


REFS = """# References
Fellegi, I. P., & Sunter, A. B. (1969). A theory for record linkage. *Journal of the American Statistical Association*.
Fleming, M. J., & Garbade, K. D. (2005). Explaining settlement fails. *FRBNY Economic Policy Review*.
European Securities and Markets Authority (ESMA). (2020). Annual report.
Zadrozny, B. (2002). Transforming classifier scores. *KDD*.
"""


def test_citations_all_match():
    body = "Fellegi and Sunter (1969) set two thresholds. Fails persist (Fleming & Garbade, 2005; ESMA, 2020). Also Zadrozny (2002)."
    missing, unused = bfr.check_citations(body, REFS)
    assert missing == [] and unused == []


def test_citation_without_reference_is_reported():
    missing, unused = bfr.check_citations("Guo et al. (2017) calibrate. Fellegi and Sunter (1969).", REFS)
    assert missing == ["Guo (2017)"]


def test_reference_never_cited_is_reported():
    _, unused = bfr.check_citations("Fellegi and Sunter (1969).", REFS)
    assert len(unused) == 3 and any(u.startswith("Zadrozny") for u in unused)


def test_year_must_match():
    missing, _ = bfr.check_citations("Zadrozny (2003).", REFS)
    assert missing == ["Zadrozny (2003)"]


def test_section_files_exist_with_a_heading():
    for _, fname, _ in bfr.PARTS:
        text = (bfr.SECTIONS / fname).read_text(encoding="utf-8")
        assert text.lstrip().startswith("# ")


def test_rubric_order():
    assert [h for h, _, _ in bfr.PARTS] == ["Abstract", "Introduction", "Literature survey", "Data",
                                            "Formulation", "Results", "Conclusions"]


def test_header_has_four_names_and_no_student_ids():
    assert bfr.TEAM == ["Harsh Verma", "Krishna Mathur", "Atharva Soundankar", "Yash Petkar"]


def test_build_writes_docx_with_every_heading(tmp_path):
    pytest.importorskip("docx")
    from docx import Document
    sections = tmp_path / "sections"
    sections.mkdir()
    for _, fname, _ in bfr.PARTS:
        (sections / fname).write_text(f"# x\n", encoding="utf-8")
    (sections / "5-results.md").write_text("# Results\nShare {{stage3_hard.valid.share_auto|pct}} and {{missing.x}}.\n"
                                           "\n| a | b |\n|---|---|\n| 1 | 2 |\n\n- one\n- two\n", encoding="utf-8")
    (sections / "2-literature.md").write_text("# L\nFellegi and Sunter (1969) and Guo (2017).\n", encoding="utf-8")
    refs = tmp_path / "references.md"
    refs.write_text(REFS, encoding="utf-8")
    res = tmp_path / "results"
    res.mkdir()
    (res / "stage3_hard.json").write_text('{"valid": {"share_auto": 0.5}}', encoding="utf-8")
    out = tmp_path / "r.docx"
    r = bfr.build(sections, refs, res, out, today=date(2026, 12, 13))
    assert out.exists()
    heads = [p.text for p in Document(str(out)).paragraphs if p.style.name == "Heading 1"]
    assert heads == ["Contents", "Abstract", "1. Introduction", "2. Literature survey", "3. Data",
                     "4. Formulation", "5. Results", "6. Conclusions", "References"]
    assert r["pending"] == ["5-results.md: {{missing.x}}"]
    assert r["missing_refs"] == ["Guo (2017)"]
    assert "5-results.md" not in r["empty"] and "1-introduction.md" in r["empty"]
    text = "\n".join(p.text for p in Document(str(out)).paragraphs)
    assert "50.0%" in text and "13 December 2026" in text


def test_placeholder_key_with_a_dot():
    from importlib import util
    import pathlib
    spec = util.spec_from_file_location("bfr", pathlib.Path(__file__).resolve().parents[1] / "final-submission" / "build_final_report.py")
    m = util.module_from_spec(spec); spec.loader.exec_module(m)
    res = {"s": {"limit": {"0.001": {"need": 2995}}, "rows": [{"v": 1}]}}
    assert m._lookup("s.limit.0.001.need", res) == 2995 and m._lookup("s.rows.0.v", res) == 1
