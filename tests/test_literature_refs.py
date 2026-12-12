"""Tests for task K1: the literature section and the one reference list agree, and the citation check handles APA forms."""
import importlib.util
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_final_report", REPO / "final-submission" / "build_final_report.py")
bfr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bfr)

REFS_FILE = REPO / "final-submission" / "references.md"
SECTIONS = REPO / "final-submission" / "sections"


def all_section_text():
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(SECTIONS.glob("*.md")))


def test_every_citation_has_a_reference_and_every_reference_is_cited():
    missing, unused = bfr.check_citations(all_section_text(), REFS_FILE.read_text(encoding="utf-8"))
    assert missing == [], missing
    assert unused == [], unused


def test_no_date_and_full_date_references_are_matched():
    refs = "Swift. (n.d.). *Page*.\nESMA. (2026, October 16). *Release*.\n"
    missing, unused = bfr.check_citations("Swift (n.d.) says so (ESMA, 2026).", refs)
    assert missing == [] and unused == []


def test_accented_and_multi_word_authors_are_matched():
    refs = ("Šimsa, Š., & Šulc, M. (2023). DocILE.\n"
            "Accelerated Settlement Taskforce. (2024, March). *Report*.\n"
            "Deutsche Bank. (2026, November 11). *Five questions*.\n")
    body = "DocILE (Šimsa et al., 2023). The taskforce (Accelerated Settlement Taskforce, 2024). Deutsche Bank (2026)."
    missing, unused = bfr.check_citations(body, refs)
    assert missing == [] and unused == []


def test_regulation_counts_as_cited_by_its_number():
    refs = ("Regulation (EU) No 909/2014 of the European Parliament. (2014). *OJ*.\n"
            "Commission Delegated Regulation (EU) 2018/1229 supplementing Regulation (EU) No 909/2014. (2018). *OJ*.\n")
    _, unused = bfr.check_citations("CSDR (Regulation (EU) No 909/2014) set penalties.", refs)
    assert len(unused) == 1 and "2018/1229" in unused[0]


def test_removed_reference_is_reported():
    body = (SECTIONS / "2-literature.md").read_text(encoding="utf-8")
    refs = REFS_FILE.read_text(encoding="utf-8").replace("Chow, C. K. (1970)", "Removed")
    missing, _ = bfr.check_citations(body, refs)
    assert missing == ["Chow (1970)"]


def test_page_ranges_use_an_en_dash():
    text = REFS_FILE.read_text(encoding="utf-8")
    assert not re.search(r"pp\. \d+-\d+", text)
    assert not re.search(r"\), \d+-\d+\.", text)


def test_open_items_are_handled():
    lit = (SECTIONS / "2-literature.md").read_text(encoding="utf-8")
    assert "OCBC" not in lit                          # not called an "OCBC paper"
    assert "6,680" not in lit                         # DocILE count: the paper says about 6.7k
    assert "BloombergGPT" not in lit and "Wu et al." not in lit
    assert "read only in part" in lit                 # Jin et al. marked as only partly read
    assert "not checked" in lit                       # Bertsch figure marked as not checked
