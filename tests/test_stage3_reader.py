"""Checks for the Stage 3 reader (src/ingest) and its labels (src/scorecard).   Run:  python -m pytest -q

The data tests use the trial run; build it first with  python -m src.notegen --run trial
"""
import shutil
import sys
from pathlib import Path

import pandas as pd
import pytest
from pydantic import ValidationError

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.common.contracts import RECORD_COLUMNS, STAGE3_COLUMNS, TradeRecord, validate_records  # noqa: E402
from src.ingest.readers import read_stage3  # noqa: E402
from src.scorecard import labels  # noqa: E402

TRIAL = REPO / "data" / "notegen" / "trial"
needs_trial = pytest.mark.skipif(not (TRIAL / "manifest.json").exists(),
                                 reason="run  python -m src.notegen --run trial  first")


def _record(**kw):
    base = dict(record_id="X1", source="theirs", broker_code="CP01", account="A-00001", isin="GB00SM000381",
                side="B", quantity=10, price=1.5, currency="GBP", gross_amount=15, commission=0,
                trade_date="2026-08-06", settle_date="2026-08-10", exec_time="2026-08-06T11:19:47",
                file_name="f.csv")
    return TradeRecord(**{**base, **kw})


def test_contract_accepts_stage3_counterparties_and_m1_brokers():
    assert _record(broker_code="CP08").broker_code == "CP08"
    assert _record(broker_code="B12").broker_code == "B12"
    with pytest.raises(ValidationError):
        _record(broker_code="X01")


@needs_trial
def test_stage3_reader_gives_valid_records_with_prices_in_major_units():
    ours, theirs, notes, report = read_stage3(TRIAL)
    for df in (ours, theirs):
        assert list(df.columns) == RECORD_COLUMNS + STAGE3_COLUMNS
        assert validate_records(df, sample=None)["rows_failing_cheap_checks"] == 0
        assert (df["gross_amount"] > 0).all()
        buys = df["side"] == "B"
        assert (df.loc[buys, "consideration_signed"] <= 0).all() and (df.loc[~buys, "consideration_signed"] >= 0).all()
    raw = pd.read_csv(TRIAL / "counterparty" / "fills.csv", dtype=str, keep_default_na=False)
    minor = (raw["price_unit"] == "MINOR").values
    assert minor.any()
    assert (theirs.loc[minor, "price"] * 100 - raw.loc[minor, "price"].astype(float)).abs().max() < 1e-9
    assert set(ours["broker_code"]) <= {f"CP0{i}" for i in range(1, 9)}
    assert (ours["note_id"] == "").all() and (theirs["note_id"] != "").all()
    assert len(notes) > 0 and [r["rows"] for r in report] == [len(ours), len(theirs), len(notes)]


@needs_trial
def test_stage3_reader_works_without_the_key(tmp_path):
    for part in ("internal", "counterparty"):
        shutil.copytree(TRIAL / part, tmp_path / part)
    ours, theirs, _, _ = read_stage3(tmp_path)          # no key/ folder here at all
    assert len(ours) and len(theirs)


@needs_trial
def test_stage3_labels_train_only_and_test_locked():
    ours, theirs, _, _ = read_stage3(TRIAL)
    split = labels.stage3_splits("trial")
    tr_o, tr_t = ours[ours.record_id.map(split) == "train"], theirs[theirs.record_id.map(split) == "train"]
    pairs = (tr_o[["record_id", "venue_trade_id"]]
             .merge(tr_t[["record_id", "venue_trade_id"]], on="venue_trade_id", suffixes=("_o", "_t"))
             .rename(columns={"record_id_o": "ours_id", "record_id_t": "theirs_id"}))
    assert labels.label_pairs_stage3(pairs, "trial", "train").sum() > 0
    shuffled = pairs.assign(theirs_id=pairs["theirs_id"].sample(frac=1, random_state=0).values)
    assert labels.label_pairs_stage3(shuffled, "trial", "train").mean() < 0.05
    with pytest.raises(PermissionError):
        labels.load_stage3_key("trial", "test", purpose="train")
    with pytest.raises(PermissionError):
        labels.load_stage3_key("trial", "test", purpose="evaluate")
    with pytest.raises(PermissionError):
        labels.load_stage3_key("trial", "t1_slice", purpose="train")


def test_ingest_never_imports_the_generator():
    for f in (REPO / "src" / "ingest").glob("*.py"):
        text = f.read_text(encoding="utf-8")
        assert "src.notegen" not in text and "from ..notegen" not in text, f.name
