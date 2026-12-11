"""Checks for the UAE exchange-house payouts simulator (src/payoutsim) and its readers (src/ingest/payouts.py).

Run:  python -m pytest -q tests/test_payoutsim.py
The build tests make small runs in a temporary folder with made-up hold-outs; they never read or
change config/payoutsim.local.yaml.
"""
import ast
import re
import shutil
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.ingest.payouts import read_mt940, read_partner_report, read_run  # noqa: E402
from src.payoutsim import config as cfgmod  # noqa: E402
from src.payoutsim.__main__ import build  # noqa: E402
from src.payoutsim.checks import run_checks  # noqa: E402
from src.payoutsim.config import CONFIG, Config, Fee, RunSize, load  # noqa: E402
from src.payoutsim.mt940 import statement_text  # noqa: E402
from src.payoutsim.world import (Calendars, canonical_name, convert, different_name, display_name,  # noqa: E402
                                 fee_minor, half_up_div, iban_valid, make_iban, name_variant, round_rate,
                                 rounding_bound, FIRST, LAST)

NO_LOCAL = REPO / "config" / "_no_such_local_file_.yaml"


@pytest.fixture(scope="module")
def cfg():
    return load(local=NO_LOCAL)


def _tiny(tmp_path: Path, name: str, held: dict, days: int = 5, per_day: int = 60, **breaks):
    """A small run with made-up hold-outs (not the real ones) and its check report."""
    local = tmp_path / f"{name}.local.yaml"
    local.write_text(yaml.safe_dump({"held_out": held}), encoding="utf-8")
    c = load(CONFIG, local)
    c.runs["trial"] = RunSize(days=days, transfers_per_day=per_day)
    for k, v in breaks.items():
        setattr(c.breaks, k, v)
    out, info = build(c, "trial", tmp_path / name)
    return c, out, info, run_checks(out, c, days, per_day)


# ---------- rules ----------
def test_calendars(cfg):
    cal = Calendars(cfg)
    assert cal.is_bday(date(2026, 12, 4), "AE") and not cal.is_bday(date(2026, 12, 5), "AE")     # UAE: Fri open
    assert not cal.is_bday(date(2026, 12, 4), "EG") and cal.is_bday(date(2026, 12, 6), "EG")     # Egypt: Fri shut, Sun open
    assert cal.is_bday(date(2026, 12, 5), "IN") and not cal.is_bday(date(2026, 12, 12), "IN")    # India: 1st Sat open, 2nd shut
    assert cal.add_bdays(date(2026, 12, 10), 2, "EG") == date(2026, 12, 14)
    assert cal.add_bdays(date(2026, 12, 7), -1, "AE") == date(2026, 12, 4)
    assert cal.same_or_next(date(2026, 12, 4), "EG") == date(2026, 12, 6)


def test_money_rules():
    assert half_up_div(5, 10) == 1 and half_up_div(-5, 10) == -1 and half_up_div(4, 10) == 0
    assert convert(100_000, 24_123_456) == 2_412_346           # AED 1,000.00 x 24.123456 = 24,123.456 -> 24,123.46
    assert round_rate(24_123_450, 4) == 24_123_500 and round_rate(24_123_449, 4) == 24_123_400
    assert rounding_bound(100_000, 4) == 6                      # 1,000 x 0.00005 = 0.05, plus one unit of rounding
    fee = Fee(flat_minor=4000, high_minor=6000, band_aed_minor=500_000)
    assert fee_minor(fee, 500_000) == 4000 and fee_minor(fee, 500_001) == 6000


def test_iban_check_digits():
    assert iban_valid("GB82WEST12345698765432")                 # the standard published example
    pk = make_iban("PK", "SIMA0000001234567890")
    assert len(pk) == 24 and iban_valid(pk)
    assert not iban_valid(pk[:-1] + str((int(pk[-1]) + 1) % 10))
    assert not iban_valid(pk[:-1])                              # wrong length for PK


def test_names_spelt_two_ways_are_one_name():
    same = [("Mohammed Abdul Rahman", "Muhammad Abdulrahman"), ("Maria Dela Cruz", "Maria De La Cruz"),
            ("Maria Dela Cruz", "Maria Delacruz"), ("Mohamed El-Sayed", "Muhammad Elsayed"),
            ("Imran Khan", "Khan Imran"), ("Abdel Rahman Hassan", "Abdul Rahman Hassan")]
    for a, b in same:
        assert canonical_name(a) == canonical_name(b), (a, b)
    assert canonical_name("Imran Khan") != canonical_name("Imran Malik")
    rng = np.random.default_rng(0)
    for c in FIRST:
        for _ in range(200):
            name = (FIRST[c][rng.integers(len(FIRST[c]))], "", LAST[c][rng.integers(len(LAST[c]))])
            if name[0] == name[2]:
                continue
            v = name_variant(name, rng)
            assert canonical_name(display_name(v)) == canonical_name(display_name(name))
            assert display_name(v) != display_name(name)
            assert canonical_name(display_name(different_name(name, c, rng))) != canonical_name(display_name(name))


def test_mt940_written_and_read_back(tmp_path):
    e1 = dict(record_id="FP1261231", amount=500_000_00, value_date=date(2026, 12, 31), booking_date=date(2026, 12, 31),
              narrative="/FUND/FP1261231/ORDP/DEMO", bank_ref="SB0000000001")
    e2 = dict(record_id="BP1261231", amount=-123_456_78, value_date=date(2026, 12, 31), booking_date=date(2027, 1, 1),
              narrative="/BATCH/BP1261231/LINES/3/CHGS/75,00", bank_ref="SB0000000002")
    s = dict(partner_id="P1", date=date(2027, 1, 1), prev_date=date(2026, 12, 31), account="SIMIINBBXXX/004512000187",
             number=7, ccy="INR", opening=-1_000_00, closing=-1_000_00 + 500_000_00 - 123_456_78, lines=[e1, e2])
    path = tmp_path / "x.mt940"
    path.write_bytes(statement_text(s).encode("ascii"))
    assert b"\r\n" in path.read_bytes() and statement_text(s).endswith("-\r\n")
    df, st = read_mt940(path, "x.mt940")
    assert len(st) == 1 and st[0]["opening"] == -1000.0 and st[0]["closing"] == pytest.approx(375_543.22)
    assert list(df.kind) == ["funding", "batch"] and list(df.amount_signed) == [500_000.0, -123_456.78]
    assert df.booking_date.iloc[1] == date(2027, 1, 1)          # booking date MMDD crosses the year
    assert df.lines.iloc[1] == 3 and df.charges.iloc[1] == 75.0 and df.batch_ref.iloc[1] == "BP1261231"


def test_reader_refuses_an_unknown_layout(tmp_path):
    f = tmp_path / "p.csv"
    f.write_text("REF,AMOUNT\nX1,1.00\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no known partner layout"):
        read_partner_report(f, "P1", "p.csv")


# ---------- config and hold-outs ----------
def test_holdouts_come_only_from_the_ignored_local_file(tmp_path):
    local = tmp_path / "l.yaml"
    local.write_text(yaml.safe_dump({"held_out": {"break_type": "Late", "layouts": ["R3"]}}), encoding="utf-8")
    assert load(CONFIG, local).held_out.is_set()
    tracked = tmp_path / "t.yaml"
    data = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    data["held_out"]["layouts"] = ["R3"]
    tracked.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ValueError, match="leave held_out empty"):
        load(tracked, NO_LOCAL)
    local.write_text(yaml.safe_dump({"seed": 1}), encoding="utf-8")
    with pytest.raises(ValueError, match="only contain held_out"):
        load(CONFIG, local)


def test_config_errors_never_echo_holdout_values(tmp_path):
    local = tmp_path / "l.yaml"
    local.write_text(yaml.safe_dump({"held_out": {"break_type": "Sneaky", "layouts": ["R9"]}}), encoding="utf-8")
    with pytest.raises(ValueError) as e:
        load(CONFIG, local)
    assert "Sneaky" not in str(e.value) and "R9" not in str(e.value)


def test_config_refuses_inconsistencies(cfg):
    bad = cfg.model_dump()
    bad["calendars"]["AE"]["holidays"] = [date(2026, 12, 2)]
    with pytest.raises(ValueError, match="holidays_verified is false"):
        Config.model_validate(bad)
    bad = cfg.model_dump()
    bad["partners"]["P1"]["fee_at_settlement"] = True
    with pytest.raises(ValueError, match="fee_at_settlement must match"):
        Config.model_validate(bad)
    bad = cfg.model_dump()
    bad["partners"]["P2"]["layout"] = "R1"
    with pytest.raises(ValueError, match="its own layout"):
        Config.model_validate(bad)


def test_local_files_are_git_ignored():
    text = (REPO / ".gitignore").read_text(encoding="utf-8")
    assert "config/payoutsim.local.yaml" in text and "data/payoutsim/" in text


def test_full_run_refused_without_holdouts(monkeypatch):
    from src.payoutsim.__main__ import main
    monkeypatch.setattr(cfgmod, "LOCAL", NO_LOCAL)
    with pytest.raises(SystemExit, match="held_out"):
        main(["--run", "full", "--confirm-full"])


def test_pick_holdouts_writes_a_valid_choice_and_shows_nothing(tmp_path, monkeypatch, capsys):
    from src.payoutsim import pick_holdouts
    local = tmp_path / "payoutsim.local.yaml"
    monkeypatch.setattr(cfgmod, "LOCAL", local)
    assert pick_holdouts.main([]) == 0
    held = load(CONFIG, local).held_out
    assert held.is_set()
    shown = capsys.readouterr().out
    assert held.break_type not in shown and held.layouts[0] not in shown
    with pytest.raises(SystemExit, match="already exists"):
        pick_holdouts.main([])


# ---------- separation ----------
def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add("." * node.level + (node.module or ""))
    return names


def test_readers_never_import_the_generator():
    for f in (REPO / "src" / "ingest").glob("*.py"):
        assert not [n for n in _imports(f) if "payoutsim" in n], f.name


def test_matcher_never_mentions_payoutsim():
    for f in (REPO / "src" / "matcher").glob("*.py"):
        assert "payoutsim" not in f.read_text(encoding="utf-8"), f.name


# ---------- small builds ----------
def test_tiny_build_passes_every_check_and_rebuilds_identically(tmp_path):
    c, out, info, rep = _tiny(tmp_path, "a", {"break_type": "Missing", "layouts": ["R2"]})
    assert rep.ok, rep.text()
    _, again = build(c, "trial", tmp_path / "b")
    assert again["manifest"]["files"] == info["manifest"]["files"]
    shutil.rmtree(out / "key")                                   # the readers never need the key
    ours, pay, bank, _, _ = read_run(out)
    assert len(ours) == info["rows"]["ledger"] and len(pay) == info["rows"]["payouts"]
    assert len(bank) == info["rows"]["bank_entries"]


def test_every_break_type_exercised_at_high_rates(tmp_path):
    c, out, info, rep = _tiny(tmp_path, "hi", {"break_type": None, "layouts": []}, rate=0.4, batch_rate=0.5)
    assert rep.ok, rep.text()
    key = (out / "key" / "answer_key.csv").read_text(encoding="utf-8")
    for bt in ("Amount", "FxRate", "Missing", "Duplicate", "Late", "Beneficiary", "BatchTotal"):
        assert f",{bt}," in key, bt


def test_printed_report_does_not_reveal_the_holdouts(tmp_path):
    texts = []
    for name, held in (("x", {"break_type": "FxRate", "layouts": ["R2"]}),
                       ("y", {"break_type": "BatchTotal", "layouts": ["R4"]})):
        _, _, _, rep = _tiny(tmp_path, name, held)
        assert rep.ok, rep.text()
        assert not re.search(r"\bP[1-4]\b|\bR[1-4]\b", rep.text())    # no partner or layout named
        texts.append(re.sub(r"\d+", "#", rep.text()))
    assert texts[0] == texts[1]                                  # only the counts differ
