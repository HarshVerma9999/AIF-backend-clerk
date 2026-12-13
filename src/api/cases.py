"""Cases for the clerk's review queue (K3). Owner: Krishna Mathur.

Built from the files the matcher wrote (MASTER_INSTRUCTIONS 4b) and from the records read through
src.ingest.readers.read_stage3. Plain code only: it never imports the matcher and never opens the answer key.
The 4b files cover the validation days, so nothing from the test split reaches the dashboard.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
STATUSES = ("not_sure", "unpaired")
SOURCES = ("ours", "theirs")
# The shared record fields the clerk compares, in the order shown.
FIELDS = [("isin", "Instrument"), ("side", "Side"), ("quantity", "Quantity"), ("price", "Price"),
          ("currency", "Currency"), ("trade_date", "Trade date"), ("settle_date", "Settlement date"),
          ("exec_time", "Exec time"), ("client_ref", "Order ref"), ("account", "Account"),
          ("commission", "Commission"), ("gross_amount", "Gross amount")]


@dataclass
class RunFiles:
    status: pd.DataFrame
    matches: pd.DataFrame
    candidates: pd.DataFrame
    model: dict


def out_dir(run: str, profile: str) -> Path:
    return REPO / "data" / "out" / run / profile


def load_run(folder: Path | str) -> RunFiles:
    """The four 4b files of one run. A missing file names the command that writes it."""
    folder = Path(folder)
    missing = [n for n in ("status.csv", "matches.csv", "candidates.csv", "model.json") if not (folder / n).exists()]
    if missing:
        raise FileNotFoundError(f"Missing {', '.join(missing)} in {folder}. "
                                "Write them with: python3 run_stage3.py --run <run> --profile <profile>")
    read = lambda n: pd.read_csv(folder / n, dtype=str, keep_default_na=False)  # noqa: E731
    return RunFiles(read("status.csv"), read("matches.csv"), read("candidates.csv"),
                    json.loads((folder / "model.json").read_text(encoding="utf-8")))


def _text(v) -> str:
    """Every value as the clerk reads it: dates as ISO, blanks as empty."""
    if v is None:
        return ""
    try:
        if pd.isna(v):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(v, datetime):
        return v.isoformat(sep=" ")
    if hasattr(v, "isoformat"):
        return v.isoformat()
    if isinstance(v, float):
        return f"{v:.10g}"
    return str(v)


class RecordBook:
    """Both sides' records by id, every value a string."""

    def __init__(self, ours: pd.DataFrame, theirs: pd.DataFrame):
        self._by = {"ours": self._index(ours), "theirs": self._index(theirs)}

    @staticmethod
    def _index(df: pd.DataFrame) -> dict:
        return {str(r["record_id"]): {k: _text(v) for k, v in r.items()} for r in df.to_dict("records")}

    def get(self, source: str, record_id: str) -> dict | None:
        return self._by.get(source, {}).get(str(record_id))


PROFILES = ("easy", "medium", "hard")


def data_folder(run: str, profile: str) -> Path:
    """Where a run's records live (H2): easy is data/notegen/<run>/, medium and hard are <run>_<profile>/."""
    if profile not in PROFILES:
        raise ValueError(f"profile must be one of {', '.join(PROFILES)}, not {profile!r}")
    return REPO / "data" / "notegen" / (run if profile == "easy" else f"{run}_{profile}")


def stage3_records(run: str, profile: str = "easy") -> RecordBook:
    """The records of one run and profile, through Yash's reader (which never opens key/)."""
    from src.ingest.readers import read_stage3
    folder = data_folder(run, profile)
    if not folder.exists():
        raise FileNotFoundError(f"No records in {folder}")
    ours, theirs, _, _ = read_stage3(folder)
    return RecordBook(ours, theirs)


def make_case_id(run: str, profile: str, source: str, record_id: str) -> str:
    return f"{run}/{profile}/{source}/{record_id}"


def parse_case_id(cid: str) -> tuple[str, str, str, str]:
    parts = (cid or "").split("/", 3)
    if len(parts) != 4 or parts[2] not in SOURCES or not parts[3]:
        raise ValueError(f"Not a case id: {cid}")
    return parts[0], parts[1], parts[2], parts[3]


def _other(source: str) -> str:
    return "theirs" if source == "ours" else "ours"


def partners(rf: RunFiles, source: str, record_id: str) -> list[dict]:
    """Every scored candidate partner of one record, highest score first."""
    me, other = ("ours_id", "theirs_id") if source == "ours" else ("theirs_id", "ours_id")
    c = rf.candidates[rf.candidates[me] == record_id]
    c = c.assign(_s=pd.to_numeric(c["score"], errors="coerce").fillna(0.0)).sort_values("_s", ascending=False, kind="stable")
    return [{"record_id": r[other], "score": round(float(r["_s"]), 4)} for r in c.to_dict("records")]


def _num(s: str) -> float | None:
    try:
        return float(str(s).replace(",", ""))
    except ValueError:
        return None


def _why(field: str, a: str, b: str) -> str:
    """A plain reason for one difference, so the clerk sees at a glance what kind it is."""
    if not a or not b:
        return "missing on one side"
    if field == "exec_time":
        try:
            ta, tb = datetime.fromisoformat(a), datetime.fromisoformat(b)
        except ValueError:
            return "differs"
        d = abs((ta - tb).total_seconds())
        if d < 60 and (ta.second == 0 or tb.second == 0):
            return "cut to the minute"
        if d and d % 3600 == 0:
            h = int(d // 3600)
            return f"exactly {h} hour{'s' if h > 1 else ''} apart, time zone?"
        return f"{int(d)} s apart" if d < 3600 else f"{d / 60:.0f} min apart"
    na, nb = _num(a), _num(b)
    if field == "quantity" and na is not None and nb is not None and na.is_integer() and nb.is_integer() \
            and sorted(str(int(na))) == sorted(str(int(nb))):
        return "same digits, order differs"
    if na is not None and nb is not None:
        return f"differs by {abs(na - nb):.10g}"
    return "differs"


def compare_records(ours: dict | None, theirs: dict | None) -> list[dict]:
    """Field by field. Numbers compare as numbers, so 412.50 and 412.5 are equal."""
    out = []
    for f, label in FIELDS:
        a, b = (ours or {}).get(f, ""), (theirs or {}).get(f, "")
        na, nb = _num(a), _num(b)
        same = (na == nb) if (na is not None and nb is not None) else (a == b)
        out.append({"field": f, "label": label, "ours": a, "theirs": b, "differs": not same,
                    "why": "" if same else _why(f, a, b)})
    return out


def _pair(records: RecordBook, source: str, me: dict, top: dict | None) -> tuple[dict | None, dict | None]:
    them = records.get(_other(source), top["record_id"]) if top else None
    return (me, them) if source == "ours" else (them, me)


def list_cases(rf: RunFiles, records: RecordBook, run: str, profile: str, status: str = "not_sure") -> list[dict]:
    """The queue: lowest score first, cases with no candidate last."""
    if status not in STATUSES:
        raise ValueError(f"status must be one of {', '.join(STATUSES)}")
    out = []
    for r in rf.status[rf.status["status"] == status].to_dict("records"):
        src, rid = r["source"], r["record_id"]
        me = records.get(src, rid) or {"record_id": rid}
        ps = partners(rf, src, rid)
        top = ps[0] if ps else None
        ours, theirs = _pair(records, src, me, top)
        diffs = [f["label"] for f in compare_records(ours, theirs) if f["differs"]] if (ours and theirs) else []
        out.append({"case_id": make_case_id(run, profile, src, rid), "record_id": rid, "source": src, "status": status,
                    "reason": r["reason"], "broker": me.get("broker_code", ""), "score": top["score"] if top else None,
                    "partner_id": top["record_id"] if top else "", "first_difference": diffs[0] if diffs else "",
                    "n_rivals": max(len(ps) - 1, 0)})
    out.sort(key=lambda c: (c["score"] is None, c["score"] or 0.0))
    return out


def case_detail(rf: RunFiles, records: RecordBook, cid: str, notes=()) -> dict:
    """One case: both records, the fields that differ, the rival partners and earlier notes."""
    _, _, src, rid = parse_case_id(cid)
    row = rf.status[(rf.status["source"] == src) & (rf.status["record_id"] == rid)]
    if row.empty:
        raise KeyError(cid)
    r = row.iloc[0]
    me = records.get(src, rid) or {"record_id": rid}
    ps = partners(rf, src, rid)
    top = ps[0] if ps else None
    ours, theirs = _pair(records, src, me, top)
    return {"case_id": cid, "status": r["status"], "reason": r["reason"], "source": src, "record_id": rid,
            "broker": me.get("broker_code", ""), "ours": ours, "theirs": theirs, "score": top["score"] if top else None,
            "fields": compare_records(ours, theirs) if (ours and theirs) else [],
            "rivals": [p | {"record": records.get(_other(src), p["record_id"])} for p in ps[1:5]],
            "model_version": rf.model.get("model_version", ""), "notes": list(notes)}
