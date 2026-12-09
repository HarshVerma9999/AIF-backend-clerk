"""Checks that guard the rules the results depend on.   Run:  python -m pytest -q"""
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.common.calendar import add_business_days, is_business_day  # noqa: E402
from src.common.stats import cp_upper  # noqa: E402
from src.ingest.readers import check_fix  # noqa: E402
from src.simulator.formats import fix_message  # noqa: E402
from src.simulator.world import isin_check_digit  # noqa: E402


def test_isin_check_digit_on_real_isins():
    # Public ISINs used only to test the check-digit rule.
    assert isin_check_digit("US037833100") == "5"
    assert isin_check_digit("GB000263494") == "6"


def test_fix_writer_matches_the_standard_sample():
    # The repo's hand-checked sample (2-data/samples) must pass our reader's check...
    sample = (REPO / "2-data" / "samples" / "fix44_execution_report.txt").read_text().strip().replace("|", "\x01")
    assert check_fix(sample)
    # ...and every message our writer makes must pass it too, and fail if one byte changes.
    msg = fix_message([(55, "EXMP"), (54, "1"), (32, "5000"), (31, "431.20")], "B01", 1, "20261112-14:03:22.118")
    assert check_fix(msg)
    assert not check_fix(msg.replace("5000", "5001"))


def test_uk_calendar_uses_official_holidays():
    from datetime import date
    assert not is_business_day(date(2026, 12, 25), "UK")
    assert not is_business_day(date(2026, 12, 28), "UK")       # Boxing Day substitute
    assert add_business_days(date(2026, 12, 24), 2, "UK") == date(2026, 12, 30)   # T+2 over Christmas


def test_clopper_pearson_known_values():
    assert cp_upper(0, 2995) == pytest.approx(0.001, rel=0.01)   # the "rule of three": 3/n
    assert cp_upper(0, 0) == 1.0
    assert 0.0005 < cp_upper(5, 10000) < 0.0012


def test_answer_key_is_locked_away_from_the_matcher():
    from src.scorecard.labels import load_key
    with pytest.raises(PermissionError):
        load_key("valid", purpose="train")
    with pytest.raises(PermissionError):
        load_key("test", purpose="evaluate")          # locked test set


def test_matcher_code_never_touches_the_answer_key_or_simulator():
    for f in (REPO / "src" / "matcher").glob("*.py"):
        text = f.read_text(encoding="utf-8")
        assert "answer_key" not in text, f.name
        assert "src.simulator.world" not in text and "src.simulator.generate" not in text, f.name


def test_locked_test_set_unchanged():
    from src.simulator.splits import LOCK_FILE, check_lock
    if not LOCK_FILE.exists():
        pytest.skip("data not generated yet: run python run_all.py")
    assert check_lock()


def test_field_comparison_flags_what_disagrees():
    import pandas as pd
    from datetime import date
    from src.matcher.compare import differences
    base = dict(quantity=100.0, price=4.312, gross_amount=431.20, commission=5.0,
                trade_date=date(2026, 10, 20), settle_date=date(2026, 10, 22), acct_n="42")
    o = pd.DataFrame([dict(record_id="T1", **base), dict(record_id="T2", **base)])
    t = pd.DataFrame([dict(record_id="B1", **{**base, "price": 4.31}),                       # rounded price: clean
                      dict(record_id="B2", **{**base, "quantity": 10.0, "gross_amount": 43.12})])
    m = pd.DataFrame({"ours_id": ["T1", "T2"], "theirs_id": ["B1", "B2"]})
    assert list(differences(m, o, t)) == ["", "quantity;gross"]


def test_stated_limit_counts_exact_rule_matches():
    import numpy as np
    import pandas as pd
    from src.matcher.pipeline import select_threshold_on_matches
    cand = pd.DataFrame({"ours_id": [f"T{i}" for i in range(4000)], "theirs_id": [f"B{i}" for i in range(4000)]})
    p, y = np.full(4000, 0.9), np.ones(4000, dtype=int)
    lam, table = select_threshold_on_matches(cand, p, y, alpha=0.001, m_exact=6000, k_exact=0)
    assert lam == 0.5 and table.iloc[0]["m"] == 10000
    lam_bad, table_bad = select_threshold_on_matches(cand, p, y, alpha=0.001, m_exact=6000, k_exact=30)
    assert lam_bad is None and table_bad.iloc[0]["k"] == 30          # wrong exact matches count against the limit
