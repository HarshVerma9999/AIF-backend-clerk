"""Exact rules, blocking and pair features.

Owner: Atharva Soundankar (Formulation). v0 drafted with Claude Code for the interim
report; Atharva reviews and owns it from milestone M2.

Reads only the two sides' records and public reference data (the instrument master).
It never opens the answer key and never imports the simulator.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process

from src.common.calendar import REPO, bday_diff

TOP_K = 8                      # candidates kept per broker confirmation after blocking
DATE_WINDOW = 2                # business days either side
RESOLVE_CUTOFF = 85            # RapidFuzz score needed to resolve a security name to an ISIN

# Standard market abbreviations on contract notes, and words that carry no identity.
_EXPAND = {"GRP": "GROUP", "HLDGS": "HOLDINGS", "INDS": "INDUSTRIES", "TECH": "TECHNOLOGIES",
           "PROPS": "PROPERTIES", "ENG": "ENGINEERING", "RES": "RESOURCES", "INS": "INSURANCE",
           "LOGS": "LOGISTICS", "TEL": "TELECOM", "CHEM": "CHEMICALS", "UTIL": "UTILITIES"}
_NOISE = {"ORD", "SHS", "PLC", "SA", "AG", "SE", "NV", "10P"}

FEATURES = ["qty_rel", "qty_log_ratio", "px_rel", "px_rel_unit", "gross_rel", "comm_rel",
            "comm_theirs_zero", "td_diff", "sd_diff", "time_diff_min", "time_mod_hour",
            "acct_equal", "ref_both", "ref_equal", "inst_score", "n_cand_theirs",
            "n_cand_ours", "rank_in_theirs"]


def norm_account(s: pd.Series) -> pd.Series:
    return s.str.replace(r"\D", "", regex=True).str.lstrip("0")


def norm_ref(s: pd.Series) -> pd.Series:
    return s.str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)


def _name_key(s: str) -> str:
    toks = [_EXPAND.get(t, t) for t in re.sub(r"[^A-Z0-9 ]", " ", s.upper()).split()]
    return " ".join(t for t in toks if t not in _NOISE)


def load_instruments() -> pd.DataFrame:
    return pd.read_csv(REPO / "data" / "reference" / "instruments.csv", dtype=str)


def resolve_instruments(theirs: pd.DataFrame, inst: pd.DataFrame) -> pd.DataFrame:
    """Fill a missing ISIN from the security name, with RapidFuzz against the instrument master."""
    t = theirs.copy()
    t["inst_score"] = 100.0
    need = t["isin"] == ""
    if need.any():
        keys = [_name_key(n) for n in inst["name"]]
        cache = {}
        for desc in t.loc[need, "instrument_desc"].unique():
            hit = process.extractOne(_name_key(desc), keys, scorer=fuzz.token_sort_ratio)
            cache[desc] = (inst["isin"].iloc[hit[2]], hit[1]) if hit else ("", 0.0)
        res = t.loc[need, "instrument_desc"].map(cache)
        t.loc[need, "isin"] = [r[0] if r[1] >= RESOLVE_CUTOFF else "" for r in res]
        t.loc[need, "inst_score"] = [float(r[1]) for r in res]
    return t


def prepare(ours: pd.DataFrame, theirs: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    o, t = ours.copy(), resolve_instruments(theirs, load_instruments())
    o["inst_score"] = 100.0
    for d in (o, t):
        d["acct_n"] = norm_account(d["account"])
        d["ref_n"] = norm_ref(d["client_ref"])
    return o, t


def exact_rules(o: pd.DataFrame, t: pd.DataFrame) -> pd.DataFrame:
    """Stage 1. Pair records whose key fields agree completely, when the pairing is unique."""
    cols = ["broker_code", "isin", "side", "quantity", "trade_date", "settle_date", "acct_n", "ref_n"]

    def keyed(d):
        k = d[cols].astype(str).agg("|".join, axis=1) + "|" + d["price"].round(4).astype(str)
        return d.assign(_k=k)[(d["ref_n"] != "") & (d["isin"] != "")]

    ko, kt = keyed(o), keyed(t)
    ko = ko[ko["_k"].map(ko["_k"].value_counts()) == 1]
    kt = kt[kt["_k"].map(kt["_k"].value_counts()) == 1]
    m = ko[["record_id", "_k"]].merge(kt[["record_id", "_k"]], on="_k", suffixes=("_o", "_t"))
    return pd.DataFrame({"ours_id": m["record_id_o"], "theirs_id": m["record_id_t"],
                         "stage": "exact", "score": 1.0})


def candidate_pairs(o: pd.DataFrame, t: pd.DataFrame) -> pd.DataFrame:
    """Stage 2. Blocking: same broker, instrument and side, trade dates within two days.

    Then a cheap pre-score keeps the TOP_K most likely partners per confirmation, and the
    features below are computed for each surviving pair.
    """
    keep = ["record_id", "broker_code", "isin", "side", "quantity", "price", "gross_amount",
            "commission", "trade_date", "settle_date", "exec_time", "acct_n", "ref_n", "inst_score"]
    tt = t[t["isin"] != ""][keep]
    p = o[keep].merge(tt, on=["broker_code", "isin", "side"], suffixes=("_o", "_t"))
    p["td_diff"] = bday_diff(p["trade_date_o"].values, p["trade_date_t"].values)
    p = p[p["td_diff"].abs() <= DATE_WINDOW].copy()
    p = pair_differences(p)
    p["pre"] = (2 * p["qty_rel"] + 20 * p["px_rel_unit"] + np.minimum(p["time_mod_hour"], 60) / 30
                + 0.5 * p["td_diff"].abs() + 0.5 * (1 - p["ref_equal"]) + 0.5 * (1 - p["acct_equal"]))
    p["rank_in_theirs"] = p.groupby("record_id_t")["pre"].rank(method="first")
    p = p[p["rank_in_theirs"] <= TOP_K].copy()
    p["n_cand_theirs"] = p.groupby("record_id_t")["record_id_o"].transform("size")
    p["n_cand_ours"] = p.groupby("record_id_o")["record_id_t"].transform("size")
    p["td_diff"] = p["td_diff"].abs()
    p["sd_diff"] = p["sd_diff"].abs()
    p = p.rename(columns={"record_id_o": "ours_id", "record_id_t": "theirs_id",
                          "broker_code": "broker_code"})
    return p[["ours_id", "theirs_id", "broker_code"] + FEATURES].reset_index(drop=True)


def pair_differences(p: pd.DataFrame) -> pd.DataFrame:
    """Field-by-field differences for merged pairs (columns suffixed _o and _t). td_diff must be
    present; the other difference features are added here. Shared by blocking and triage."""
    p = p.copy()
    p["sd_diff"] = bday_diff(p["settle_date_o"].values, p["settle_date_t"].values)
    qo, qt = p["quantity_o"].values, p["quantity_t"].values
    po, pt = p["price_o"].values, p["price_t"].values
    p["qty_rel"] = np.abs(qo - qt) / np.maximum(qo, qt)
    p["qty_log_ratio"] = np.abs(np.log10(qt / qo))
    p["px_rel"] = np.abs(po - pt) / po
    p["px_rel_unit"] = np.minimum.reduce([p["px_rel"].values, np.abs(po * 100 - pt) / (po * 100),
                                          np.abs(po / 100 - pt) / (po / 100)])
    p["gross_rel"] = np.abs(p["gross_amount_o"] - p["gross_amount_t"]) / p["gross_amount_o"]
    p["comm_rel"] = np.abs(p["commission_o"] - p["commission_t"]) / np.maximum(p["commission_o"], 1)
    p["comm_theirs_zero"] = (p["commission_t"] == 0).astype(int)
    dt = (p["exec_time_t"] - p["exec_time_o"]).dt.total_seconds().values / 60
    p["time_diff_min"] = np.abs(dt)
    p["time_mod_hour"] = np.min(np.abs(dt[:, None] - 60 * np.arange(-2, 3)[None, :]), axis=1)
    p["acct_equal"] = (p["acct_n_o"] == p["acct_n_t"]).astype(int)
    p["ref_both"] = ((p["ref_n_o"] != "") & (p["ref_n_t"] != "")).astype(int)
    p["ref_equal"] = ((p["ref_n_o"] == p["ref_n_t"]) & (p["ref_both"] == 1)).astype(int)
    p["inst_score"] = p["inst_score_t"]
    return p
