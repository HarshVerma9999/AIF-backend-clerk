"""Checks for the Stage 3 note generator (src/notegen).   Run:  python -m pytest -q"""
import sys
from datetime import date
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.notegen.config import load  # noqa: E402
from src.notegen.trades import consideration_minor, ptm_levy, tax_minor, cycle_days  # noqa: E402
from src.notegen.world import Calendars, lei_valid, make_isin, make_lei  # noqa: E402
from src.simulator.world import isin_check_digit  # noqa: E402


@pytest.fixture(scope="module")
def cfg():
    return load()


def test_stage2_settlement_examples(cfg):
    cal = Calendars(cfg)
    assert cal.add_bdays(date(2026, 12, 23), 2, "UK") == date(2026, 12, 29)
    assert cal.add_bdays(date(2026, 12, 23), 2, "TARGET") == date(2026, 12, 28)
    assert cycle_days(cfg, date(2027, 10, 8)) == 2 and cycle_days(cfg, date(2027, 10, 11)) == 1
    assert cal.add_bdays(date(2027, 10, 8), 2, "UK") == cal.add_bdays(date(2027, 10, 11), 1, "UK") == date(2027, 10, 12)


def test_money_rules(cfg):
    assert consideration_minor(3, 12_345) == 370            # 3 x 1.2345 = 3.7035 -> 3.70
    assert consideration_minor(1, 12_350) == 124            # 1.235 rounds half up to 1.24
    assert tax_minor(0.005, 100_000) == 500                 # SDRT 0.5% of GBP 1,000.00
    assert tax_minor(0.005, 30) == 0 and tax_minor(0.005, 100) == 1   # 0.15p -> 0p, 0.5p -> 1p
    assert ptm_levy(cfg, "GB", 1_000_001) == 150 and ptm_levy(cfg, "GB", 1_000_000) == 0
    assert ptm_levy(cfg, "DE", 5_000_000) == 0


def test_identifiers():
    isin = make_isin("GB", 7)
    assert len(isin) == 12 and isin_check_digit(isin[:11]) == isin[11]
    lei = make_lei("CFOILDEMO001")
    assert lei_valid(lei)
    assert not lei_valid(lei[:-1] + str((int(lei[-1]) + 1) % 10))


def test_config_refuses_unverified_enabled_tax(cfg):
    from src.notegen.config import Config
    bad = cfg.model_dump()
    bad["taxes"]["TTF_FR"]["enabled"] = True
    with pytest.raises(ValueError, match="TTF_FR is enabled but not verified"):
        Config.model_validate(bad)


def test_full_run_refused_without_holdouts(cfg):
    from src.notegen.__main__ import main
    if cfg.held_out.is_set():
        pytest.skip("hold-outs are set")
    with pytest.raises(SystemExit, match="held_out"):
        main(["--run", "full", "--confirm-full"])


def test_matcher_never_reads_the_notegen_key():
    for f in (REPO / "src" / "matcher").glob("*.py"):
        text = f.read_text(encoding="utf-8")
        assert "notegen" not in text and "note_key" not in text, f.name


def test_holdouts_come_only_from_the_ignored_local_file(tmp_path):
    from src.notegen.config import CONFIG
    import yaml
    local = tmp_path / "notegen.local.yaml"
    local.write_text(yaml.safe_dump({"held_out": {"break_type": "Fee", "layouts": ["L6"], "counterparties": ["CP08"]}}))
    assert load(CONFIG, local).held_out.is_set()
    tracked = tmp_path / "notegen.yaml"
    data = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    data["held_out"]["break_type"] = "Fee"
    tracked.write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError, match="leave held_out empty"):
        load(tracked, tmp_path / "absent.yaml")
    local.write_text(yaml.safe_dump({"seed": 1}))
    with pytest.raises(ValueError, match="only contain held_out"):
        load(CONFIG, local)


def test_local_holdout_file_is_git_ignored():
    assert "config/notegen.local.yaml" in (REPO / ".gitignore").read_text(encoding="utf-8")
