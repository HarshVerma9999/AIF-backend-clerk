"""The case book: everything the agents' tools may show for one domain and one split.

It is built by plain code from the engine (src/matcher/): the matcher decides the matches, triage
answers what it can, and the cases left (pairs whose fields differ, records with no partner) are what
the agents investigate. Agents never decide a match.

The book holds the records as their readers gave them, the cases and triage answers, and training
cases with their training labels (for the similar_cases tool). The truth for the agent bench is kept
in `bench_truth`, which no tool returns. Documents (what arrived with each record) are rendered for
the Intake agent only; the other agents see extracted fields, never document text.
"""
from __future__ import annotations

import pickle
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from src.evals.harness import GRIDS, MAIN, domain_adapter, domain_settings
from src.matcher.pipeline import Matcher
from src.matcher.triage import Triage, build_cases, case_labels

REPO = Path(__file__).resolve().parents[2]
CACHE = REPO / "data" / "agents"


def _plain(v):
    if isinstance(v, (date, datetime, pd.Timestamp)):
        return v.isoformat()
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return None if np.isnan(v) else float(v)
    if v is pd.NA or v is None:
        return None
    return v


class CaseBook:
    def __init__(self, domain: str, split: str):
        self.domain, self.split = domain, split
        self.records: dict[str, dict] = {}
        self.cases = pd.DataFrame()
        self.train_cases = pd.DataFrame()
        self.train_labels = pd.Series(dtype=object)
        self.bench_truth: dict[str, str] = {}          # case_id -> true class: for the bench, never for a tool
        self.documents: dict[str, str] = {}            # record_id -> text that arrived with it (Intake only)
        self.drafts: dict[str, dict] = {}
        self.corrections: dict[str, dict] = {}
        self.outbox: list[dict] = []                   # what the orchestrator sent, after approval
        self.closed: dict[str, dict] = {}
        self.spec = None

    # ------------------------------------------------------------------ building
    @classmethod
    def build(cls, domain: str, split: str = "valid", alpha: float = 0.001, adapter=None,
              settings: dict | None = None) -> "CaseBook":
        settings = settings or domain_settings(domain)
        D = adapter or domain_adapter(domain, settings)
        M = Matcher(D, alphas=(alpha,), grid=GRIDS[settings["grid"]], threshold_method=settings["threshold_method"]).fit()

        def cases_of(s, purpose):
            pr = M.predict(s, alpha)
            m, st_ = pr["methods"][MAIN]
            c = build_cases(pr["stage"], m, st_, D.spec)
            rec = D.label_records(pd.concat([pr["stage"].o.record_id, pr["stage"].t.record_id]), s, purpose)
            return pr, c, case_labels(c, rec)

        _, fit_c, fit_y = cases_of("cal_fit", "train")
        _, sel_c, sel_y = cases_of("cal_select", "train")
        T = Triage(list(D.spec.triage.features), always_to_person=D.spec.triage.always_to_person) \
            .fit(fit_c, fit_y).choose_tau(sel_c, sel_y)
        pr, cases, truth = cases_of(split, "evaluate")
        answers = T.predict(cases) if len(cases) else pd.DataFrame(columns=["case_id", "answer", "confidence"])
        book = cls(domain, split)
        book.spec = D.spec
        st = pr["stage"]
        for side, frame in (("ours", st.o), ("theirs", st.t)):
            for row in frame.to_dict("records"):
                rid = row["record_id"]
                book.records[rid] = {k: _plain(v) for k, v in row.items()} | {"side": side}
        c = cases.merge(answers[["case_id", "answer", "confidence"]], on="case_id", how="left")
        c["triage_answer"], c["triage_confidence"] = c.pop("answer"), c.pop("confidence")
        book.cases = c.set_index("case_id", drop=False)
        keep = fit_y.notna()
        book.train_cases = fit_c[keep].reset_index(drop=True)
        book.train_labels = fit_y[keep].reset_index(drop=True)
        book.bench_truth = {cid: y for cid, y in zip(cases["case_id"], truth) if y is not None}
        book.threshold = M.thresholds[("lgbm", alpha)]
        book.documents = {rid: render_document(book, rid) for rid, r in book.records.items() if r["side"] == "theirs"}
        m_main, s_main = pr["methods"][MAIN]
        book.day_summary = {
            "files": len(pr["stage"].ingest_report), "their_records": int((s_main.source == "theirs").sum()),
            "our_records": int((s_main.source == "ours").sum()),
            "theirs_status": s_main[s_main.source == "theirs"].status.value_counts().to_dict(),
            "auto_matched": int(len(m_main)), "by_exact_rules": int((m_main.stage == "exact").sum()),
            "cases_left": int(len(cases)), "triage_not_sure": int((answers["answer"] == "not_sure").sum()) if len(cases) else 0}
        return book

    # ------------------------------------------------------------------ cache
    @staticmethod
    def path(domain: str, split: str) -> Path:
        if domain == "stage3":         # one book per run and profile
            s = domain_settings(domain)
            return CACHE / f"casebook_stage3-{s.get('run', 'trial')}-{s.get('profile', 'easy')}_{split}.pkl"
        return CACHE / f"casebook_{domain}_{split}.pkl"

    @classmethod
    def load_or_build(cls, domain: str, split: str = "valid", rebuild: bool = False) -> "CaseBook":
        p = cls.path(domain, split)
        if p.exists() and not rebuild:
            return pickle.loads(p.read_bytes())
        book = cls.build(domain, split)
        CACHE.mkdir(parents=True, exist_ok=True)
        p.write_bytes(pickle.dumps(book))
        return book

    # ------------------------------------------------------------------ helpers for the tools
    def case_records(self, case_id: str) -> list[str]:
        c = self.cases.loc[case_id]
        if c["kind"] == 0:
            return [c["ours_id"], c["theirs_id"]]
        return [c["record_id"]]

    def flags_on(self, case_id: str) -> list[str]:
        c = self.cases.loc[case_id]
        return [f for f in self.spec.triage.flags if bool(c.get(f, False)) is True]


def render_document(book: CaseBook, record_id: str) -> str:
    """The text that arrived with a theirs record: a short email, built from the record's own fields."""
    r = book.records[record_id]
    if book.domain != "payouts":        # trades and stage3: a broker's confirmation email
        return (f"From: operations@{str(r.get('broker_code', '')).lower()}.example\nSubject: Trade confirmation {record_id}\n\n"
                f"We confirm your {'purchase' if r.get('side') == 'B' else 'sale'} of {r.get('quantity')} "
                f"{r.get('instrument_desc') or r.get('isin')} at {r.get('price')} {r.get('currency')}, trade date "
                f"{r.get('trade_date')}, settlement {r.get('settle_date')}, account {r.get('account')}.\n"
                f"Please check and reply to this desk.\n")
    return (f"From: payouts@{str(r.get('partner_id', '')).lower()}.example\nSubject: Payout advice {record_id}\n\n"
            f"Paid {r.get('payout_amount')} {r.get('payout_ccy')} to {r.get('beneficiary_name')} on {r.get('payout_date')} "
            f"for your reference {r.get('our_ref')}, rate {r.get('fx_rate')}.\n")
