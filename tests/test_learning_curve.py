"""A3 Phase 5: the simulated clerk speaks the learning job's language, and a sender the clerk has given
verdicts on stops being routed to Not sure as new."""
import sys
from pathlib import Path

import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.approval.store import VERDICTS as STORE  # noqa: E402
from src.matcher.learn import VERDICT_LABEL, labels  # noqa: E402
from src.scorecard.clerk import FEEDBACK_COLUMNS, VERDICTS as CLERK  # noqa: E402

TRIAL = REPO / "data" / "notegen" / "trial_medium"


def test_clerk_store_and_learning_job_use_the_same_verdict_codes():
    assert set(CLERK) == set(STORE) == set(VERDICT_LABEL)


def test_every_clerk_verdict_is_accepted_by_the_learning_job():
    rows = pd.DataFrame([[f"c{i}", f"I{i}", f"C{i}", v, "", "", "simulated", "t", ""] for i, v in enumerate(CLERK)],
                        columns=FEEDBACK_COLUMNS)
    used, held = labels(rows)
    assert len(used) == len(CLERK) and held.empty


@pytest.mark.slow
@pytest.mark.skipif(not (TRIAL / "manifest.json").exists(), reason="needs the trial_medium run (H2)")
def test_new_counterparty_is_hidden_until_the_clerk_gives_verdicts():
    from run_learning import CLERK_DAYS, NewCounterparty
    from src.matcher.stage3 import matcher
    d = NewCounterparty("trial_medium", "CP01")
    seg = d.spec.segment_field
    for part in ("train", "cal_fit", "cal_select"):
        assert "CP01" not in set(d.stage(part).t[seg])
    assert set(d.stage(CLERK_DAYS).t[seg]) == {"CP01"}
    assert "CP01" in set(d.stage("valid").t[seg])
    cand = d.stage(CLERK_DAYS).cand
    extra = cand.head(20).assign(y=1)[d.spec.feature_names + [seg, "y"]]
    assert "CP01" in matcher(d).fit(extra=extra).seen_segments
