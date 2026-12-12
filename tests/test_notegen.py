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


# ---------------- difficulty profiles (task H2) ----------------
# Checksums of the easy trial's data files as built from main on 12 December 2026, before the
# difficulty switches were added. PDFs are left out: their bytes depend on the reportlab version.
EASY_TRIAL_MAIN = {
    "counterparty/fills.csv": "96dabcdbfe5090f0f90c03677b7296e9345668096136685b869ff449e0b6a5b0",
    "counterparty/notes.csv": "73c04b1945ccac14ee226f7c285b3b33f88072d0c2f8c1f2b44023c332f9fee6",
    "internal/fills.csv": "f9489d7c245aa98205cc14dd89018d365445959061fe7768039da6d32a794fa4",
    "key/answer_key.csv": "7a35e6d8696ef96c3c374e9dcfdbd9f3bb0a663c592daba6bf47f0f9bf36154a",
    "key/note_key.csv": "4219830efc7bfa9d8da22443b7f670f4d5a48f139227db0cc07ad39269ff3391",
}
PACK_FILES = {"counterparty/fills.csv", "counterparty/notes.csv", "internal/fills.csv", "key/answer_key.csv",
              "key/difficulty_key.csv", "manifest.json"}


def _build(profile, root):
    """The trial (2,000 trades) with 6 PDFs, without anyone's local hold-outs, and its check report."""
    from src.notegen.__main__ import build
    from src.notegen.checks import run_checks, save
    from src.notegen.config import CONFIG, RunSize
    cfg = load(CONFIG, root / "no-local-file.yaml", profile=profile)
    cfg.runs["trial"] = RunSize(parent_trades=2000, pdfs=6)
    out, info = build(cfg, "trial", root, "main")
    rep = run_checks(out, cfg, 2000, 6, cfg.held_out.split)
    save(rep, out, dict(meta=info["meta"]))
    return cfg, out, info, rep


def _csv(path):
    import pandas as pd
    return pd.read_csv(path, dtype=str, keep_default_na=False)


@pytest.fixture(scope="module")
def hard(tmp_path_factory):
    root = tmp_path_factory.mktemp("hard")
    return (root,) + _build("hard", root)


def test_profiles_load_and_easy_is_all_off(cfg):
    from src.notegen.config import CONFIG, Config, Difficulty
    assert cfg.profile == "easy" and not cfg.diff.on and cfg.diff == Difficulty()
    assert load(profile="medium").diff.on and load(profile="hard").diff.on
    with pytest.raises(ValueError, match="profile nightmare unknown"):
        load(profile="nightmare")
    bad = cfg.model_dump()
    bad["difficulty"]["easy"]["venue_trade_id_blank_rate"] = 0.1
    with pytest.raises(ValueError, match="difficulty.easy must leave every switch off"):
        Config.model_validate(bad)
    bad = cfg.model_dump()
    bad["difficulty"]["hard"]["stretch_average_price_line_rate"] = 0.05
    with pytest.raises(ValueError, match="stretch item and is not built"):
        Config.model_validate(bad)
    assert "profile:" not in CONFIG.read_text(encoding="utf-8").replace("--profile", "")


def test_easy_profile_gives_the_same_files_as_main(tmp_path):
    _, out, info, rep = _build("easy", tmp_path)
    assert out.name == "trial" and rep.ok
    assert {k: info["manifest"]["files"][k] for k in EASY_TRIAL_MAIN} == EASY_TRIAL_MAIN
    assert not (out / "key" / "difficulty_key.csv").exists()


def test_hard_trial_passes_every_check(hard):
    _, _, out, _, rep = hard
    assert out.name == "trial_hard"
    assert rep.ok, [i for i in rep.items if not i["passed"]]
    assert sum(i["group"] == "difficulty" for i in rep.items) == 19


def test_hard_same_seed_rebuilds_the_same_bytes(hard, tmp_path):
    from src.notegen.__main__ import build
    cfg, info = hard[1], hard[3]
    _, again = build(cfg, "trial", tmp_path, "main")
    assert again["manifest"]["files"] == info["manifest"]["files"]


def test_hard_takes_away_the_fields_that_gave_the_pair_away(hard):
    out = hard[2]
    ours = _csv(out / "internal" / "fills.csv").set_index("internal_record_id")
    theirs = _csv(out / "counterparty" / "fills.csv").set_index("cpty_record_id")
    key = _csv(out / "key" / "answer_key.csv")
    pairs = key[(key.source == "counterparty") & (key.pair_record_id != "")]
    a, b = theirs.loc[pairs.record_id], ours.loc[pairs.pair_record_id]
    same = lambda col: float((a[col].to_numpy() == b[col].to_numpy()).mean())  # noqa: E731
    # on easy data each of these is the same on 100% of true pairs
    assert same("venue_trade_id") < 0.4 and same("order_id") < 0.6 and same("fill_seq") < 0.4
    assert same("settlement_instruction_ref") < 0.4 and same("execution_time_utc") < 0.4
    assert float((a.index.str[1:] == b.index.str[1:]).mean()) < 0.01
    assert not ours.index.str.endswith("D").any()
    # every switch left its name in the key
    from src.notegen.difficulty import SWITCH_TOKENS
    listed = set(";".join(key.harmless_diff_types).split(";"))
    assert set(SWITCH_TOKENS) <= listed
    assert {"price_tick", "quantity_digit_swap"} <= set(key.break_field)
    groups = _csv(out / "key" / "difficulty_key.csv")
    assert (groups.equal_fill_group != "").any() and (groups.repeat_group != "").any()


def _tampered_checks(hard, tmp_path, change):
    """Copy the hard run, change one counterparty record with `change`, and run the checks again."""
    import shutil
    from src.notegen.checks import run_checks
    cfg, out = hard[1], hard[2]
    copy = tmp_path / out.name
    shutil.copytree(out, copy)
    theirs, key = _csv(copy / "counterparty" / "fills.csv"), _csv(copy / "key" / "answer_key.csv")
    clean = key[(key.source == "counterparty") & (key.pair_record_id != "") & (key.break_type == "")]
    change(theirs, key, clean)
    theirs.to_csv(copy / "counterparty" / "fills.csv", index=False)
    key.to_csv(copy / "key" / "answer_key.csv", index=False)
    rep = run_checks(copy, cfg, 2000, 6, cfg.held_out.split)
    return {i["check"]: i["passed"] for i in rep.items}


CLEAN_CHECK = "clean pairs differ only by their listed harmless differences"


def test_checks_catch_a_difference_the_key_does_not_list(hard, tmp_path):
    def one_second_late(theirs, key, clean):
        rid = clean.record_id.iloc[0]
        row = theirs.index[theirs.cpty_record_id == rid][0]
        t = theirs.at[row, "execution_time_utc"]
        theirs.at[row, "execution_time_utc"] = t[:17] + f"{(int(t[17:19]) + 1) % 60:02d}Z"
    assert _tampered_checks(hard, tmp_path, one_second_late)[CLEAN_CHECK] is False


def test_checks_catch_a_listed_difference_that_is_not_there(hard, tmp_path):
    def claim_blank_venue_id(theirs, key, clean):
        has_id = theirs.set_index("cpty_record_id").venue_trade_id.reindex(clean.record_id) != ""
        rid = has_id.index[has_id.to_numpy()][0]
        row = key.index[key.record_id == rid][0]
        key.at[row, "harmless_diff_types"] = (key.at[row, "harmless_diff_types"] + ";venue_id_blank").strip(";")
    assert _tampered_checks(hard, tmp_path, claim_blank_venue_id)[CLEAN_CHECK] is False


def test_reader_reads_the_hard_set(hard):
    from src.ingest.readers import read_stage3
    out = hard[2]
    ours, theirs, notes, _ = read_stage3(out)
    assert len(theirs) == len(_csv(out / "counterparty" / "fills.csv")) and len(ours) and len(notes)
    assert theirs.exec_time.notna().all() and ours.exec_time.notna().all()
    assert theirs.fill_seq.isna().any() and ours.fill_seq.notna().all()


def test_pack_holds_no_test_labels(hard, tmp_path):
    import io
    import zipfile
    import pandas as pd
    from src.notegen.pack import write_pack
    out = hard[2]
    zip_path = write_pack(out, tmp_path / "pack.zip")
    with zipfile.ZipFile(zip_path) as z:
        names = set(z.namelist())
        files = {n: z.read(n) for n in names}
    assert names == {f"trial_hard/{f}" for f in PACK_FILES}
    assert not [n for n in names if "held_out" in n or "note_key" in n or "checks" in n or "pdf" in n]
    full = _csv(out / "key" / "answer_key.csv")
    test_ids = set(full.loc[full.split == "test", "record_id"])
    assert len(test_ids) > 500
    for name in ("key/answer_key.csv", "key/difficulty_key.csv"):
        rows = pd.read_csv(io.BytesIO(files[f"trial_hard/{name}"]), dtype=str, keep_default_na=False)
        assert set(rows.split) == {"train", "cal"}
        assert not test_ids & set(rows.record_id)
    packed = pd.read_csv(io.BytesIO(files["trial_hard/key/answer_key.csv"]), dtype=str, keep_default_na=False)
    assert len(packed) == int(full.split.isin(["train", "cal"]).sum())
    # the test-period records themselves are in the pack, without labels
    theirs = pd.read_csv(io.BytesIO(files["trial_hard/counterparty/fills.csv"]), dtype=str, keep_default_na=False)
    assert test_ids & set(theirs.cpty_record_id)
    # the same run always gives the same zip
    assert write_pack(out, tmp_path / "again.zip").read_bytes() == zip_path.read_bytes()


def test_label_door_works_on_the_unpacked_pack(hard, tmp_path, monkeypatch):
    import zipfile
    from src.notegen.pack import write_pack
    from src.scorecard import labels
    with zipfile.ZipFile(write_pack(hard[2], tmp_path / "pack.zip")) as z:
        z.extractall(tmp_path / "unpacked")
    monkeypatch.setattr(labels, "STAGE3_ROOT", tmp_path / "unpacked")
    assert labels.check_stage3_files(tmp_path / "unpacked" / "trial_hard")
    assert len(labels.load_stage3_key("trial_hard", "train", "train")) > 1000
    assert len(labels.load_stage3_key("trial_hard", "test", "evaluate", final=True)) == 0


def test_pack_refuses_a_run_without_a_passing_check_report(hard, tmp_path):
    import shutil
    from src.notegen.pack import write_pack
    copy = tmp_path / "trial_hard"
    shutil.copytree(hard[2], copy)
    (copy / "key" / "checks.json").unlink()
    with pytest.raises(SystemExit, match="no passing check report"):
        write_pack(copy, tmp_path / "pack.zip")


def test_difficulty_helpers_against_worked_examples():
    from datetime import datetime
    import numpy as np
    from src.notegen import difficulty as dz
    from src.notegen.breaks import _visible
    # UK and EU summer time in 2026: 29 March 01:00 UTC to 25 October 01:00 UTC
    assert not dz.eu_summer_time(datetime(2026, 3, 29, 0, 59, 59)) and dz.eu_summer_time(datetime(2026, 3, 29, 1, 0))
    assert dz.eu_summer_time(datetime(2026, 10, 25, 0, 59, 59)) and not dz.eu_summer_time(datetime(2026, 10, 25, 1, 0))
    assert dz.local_offset_hours("GB", datetime(2026, 1, 15, 10)) == 0
    assert dz.local_offset_hours("GB", datetime(2026, 7, 15, 10)) == 1
    assert dz.local_offset_hours("FR", datetime(2026, 1, 15, 10)) == 1
    assert dz.local_offset_hours("DE", datetime(2026, 7, 15, 10)) == 2
    # 10:15:50 UTC, 25 seconds late, Paris in July (+2 hours), cut to the minute -> 12:16:00
    t = datetime(2026, 7, 15, 10, 15, 50)
    assert dz.sent_time(t, 25, "FR", True) == datetime(2026, 7, 15, 12, 16, 0)
    assert dz.sent_time(t, 0, None, False) == t
    assert dz.time_tokens(t, 25, "FR", True, dz.TIME_SHIFT) == [dz.TIME_SHIFT, dz.TIME_LOCAL, dz.TIME_MINUTE]
    assert dz.time_tokens(datetime(2026, 1, 15, 10, 15, 0), 0, "GB", True, dz.TIME_SHIFT) == []
    # one keying mistake
    assert dz.one_edit_apart("OT0001234", "OT0001243") and dz.one_edit_apart("OT0001234", "OT0001239")
    assert dz.one_edit_apart("OT0001234", "OT000123") and not dz.one_edit_apart("OT0001234", "OT0001234")
    assert not dz.one_edit_apart("OT0001234", "OT0004321") and not dz.one_edit_apart("OT0001234", "")
    rng = np.random.default_rng(1)
    assert all(dz.one_edit_apart("OT0001234", dz.typo("OT0001234", rng)) for _ in range(300))
    # swapped digits
    assert {dz.swap_digits(1250, rng) for _ in range(100)} == {2150, 1520, 1205}
    assert dz.swap_digits(10, rng) is None and dz.swap_digits(111, rng) is None and dz.swap_digits(7, rng) is None
    # ticks: 0.5p at or above GBP 1, 0.1p below; 1 cent at or above EUR 10, 0.2 cent below
    assert [dz.tick_e4(25_000, "GBP"), dz.tick_e4(5_000, "GBP"), dz.tick_e4(250_000, "EUR"), dz.tick_e4(50_000, "EUR")] \
        == [50, 10, 100, 20]
    # one share at GBP 0.5000: one tick (0.1p) does not move the consideration, so the break is widened to 1p
    assert consideration_minor(1, 5_000) == consideration_minor(1, 5_010) == 50
    assert _visible(1, 5_000, 5_010) == 5_050 and consideration_minor(1, 5_050) == 51
    assert _visible(1000, 25_000, 25_050) == 25_050
    # a counterparty that prints two decimals: 2.0000 -> 1.9960 would still print 2.00, so the break is widened
    # by whole steps until the printed price changes (2.0000 -> 1.9920 prints 1.99)
    two_dp = lambda p_e4: f"{round(p_e4 / 100) / 100:.2f}"  # noqa: E731
    assert two_dp(20_000) == two_dp(19_960) == "2.00"
    assert _visible(50, 20_000, 19_960, two_dp) == 19_920 and two_dp(19_920) == "1.99"
