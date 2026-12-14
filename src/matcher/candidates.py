"""Exact rules, blocking and pair features, for any domain.

Owner: Atharva Soundankar (Formulation). v0 drafted with Claude Code for the interim report;
made domain-generic in M2 (engine and adapter split): every field name now comes from the
domain spec (config/domains/<name>.yaml) and each domain's preparation lives in src/domains/.

Reads only the two sides' records. It never opens the answer key and never imports a simulator.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.common.calendar import holidays

from .features import apply_abs, one_feature, pair_features, prescore
from .spec import DomainSpec, KeySpec


def key_text(d: pd.DataFrame, k: KeySpec) -> pd.Series:
    """The fields of a key joined as text, then each rounded number."""
    out = d[k.fields[0]].astype(str)
    for field in k.fields[1:]:          # column-wise, not row by row: the same text, far faster
        out = out + "|" + d[field].astype(str)
    for field, dp in k.rounded:
        out = out + "|" + d[field].round(dp).astype(str)
    return out


def exact_rules(o: pd.DataFrame, t: pd.DataFrame, spec: DomainSpec) -> pd.DataFrame:
    """Stage 1. Pair records whose key fields agree completely, when the pairing is unique."""
    def keyed(d):
        keep = pd.Series(True, index=d.index)
        for f in spec.exact.require_nonempty:
            keep &= d[f] != ""
        return d.assign(_k=key_text(d, spec.exact))[keep]

    ko, kt = keyed(o), keyed(t)
    ko = ko[ko["_k"].map(ko["_k"].value_counts()) == 1]
    kt = kt[kt["_k"].map(kt["_k"].value_counts()) == 1]
    m = ko[["record_id", "_k"]].merge(kt[["record_id", "_k"]], on="_k", suffixes=("_o", "_t"))
    return pd.DataFrame({"ours_id": m["record_id_o"], "theirs_id": m["record_id_t"],
                         "stage": "exact", "score": 1.0})


def _block(o: pd.DataFrame, t: pd.DataFrame, keys: list[str], keep: list[str], spec: DomainSpec) -> pd.DataFrame:
    tt = t
    for k in keys:
        if tt[k].dtype == object:
            tt = tt[tt[k] != ""]
    p = _join_in_window(o[keep], tt[keep], keys, spec)
    for k in keys:              # keys are not suffixed by the merge; features may still read them per side
        p[f"{k}_o"] = p[k]
        p[f"{k}_t"] = p[k]
    w = spec.blocking.window
    p[w.feature] = one_feature(p, spec.feature(w.feature))
    ok = pd.Series(True, index=p.index)
    if w.max_abs is not None:
        ok &= p[w.feature].abs() <= w.max_abs
    if w.min is not None:
        ok &= p[w.feature] >= w.min
    if w.max is not None:
        ok &= p[w.feature] <= w.max
    return p[ok].copy()


def _join_in_window(o: pd.DataFrame, t: pd.DataFrame, keys: list[str], spec: DomainSpec) -> pd.DataFrame:
    """Join on the keys, keeping only pairs the window can accept. For a day or business-day window the date
    goes into the join: one join per allowed offset on a day number, where business days are counted with
    np.busday_count (additive, so the number gap equals bday_diff exactly). The old join paired every record
    with every record of the same keys across the whole run and ran out of memory on the full pack (#26).
    Rows come back in the order of the plain join (left row, then right row), so ties in the pre-score rank
    break as before. Any other window falls back to the plain join; _block filters exactly either way."""
    w = spec.blocking.window
    f = spec.feature(w.feature)
    lo = -w.max_abs if w.max_abs is not None else w.min
    hi = w.max_abs if w.max_abs is not None else w.max
    if f.kind not in ("bday_diff", "day_diff") or lo is None or hi is None:
        return o.merge(t, on=keys, suffixes=("_o", "_t"))
    fo, ft = f.sides()

    def day_number(dates: pd.Series) -> np.ndarray:
        d = np.asarray(dates, dtype="datetime64[D]")
        if f.kind == "day_diff":
            return d.astype("int64")
        hol = np.array(holidays(f.params.get("calendar", "UK")), dtype="datetime64[D]")
        return np.busday_count(np.datetime64("1970-01-01"), d, holidays=hol)

    oo = o.assign(_n=day_number(o[fo]), _io=np.arange(len(o)))
    tt = t.assign(_n=day_number(t[ft]), _it=np.arange(len(t)))
    parts = [oo.assign(_n=oo["_n"] + k).merge(tt, on=keys + ["_n"], suffixes=("_o", "_t"))
             for k in range(int(np.ceil(lo)), int(np.floor(hi)) + 1)]
    p = pd.concat(parts, ignore_index=True).sort_values(["_io", "_it"], kind="stable")
    return p.drop(columns=["_n", "_io", "_it"]).reset_index(drop=True)


def candidate_pairs(o: pd.DataFrame, t: pd.DataFrame, spec: DomainSpec) -> pd.DataFrame:
    """Stage 2. Blocking: the records share every field of a key set and the window feature is in
    range. A cheap pre-score then keeps the top_k most likely partners per theirs record, and every
    feature of the spec is computed for each surviving pair."""
    seg = spec.segment_field
    keys = list(dict.fromkeys(k for ks in spec.blocking.key_sets for k in ks))
    keep = list(dict.fromkeys(["record_id"] + keys + [seg] + spec.source_fields()))
    blocks = [_block(o, t, ks, keep, spec) for ks in spec.blocking.key_sets]
    if len(blocks) == 1:
        p = blocks[0]
    else:      # several key sets: the union of their candidates, each pair once
        p = pd.concat(blocks, ignore_index=True).drop_duplicates(["record_id_o", "record_id_t"])
    p = pair_features(p, spec, skip={spec.blocking.window.feature})
    p["pre"] = prescore(p, spec)
    p["rank_in_theirs"] = p.groupby("record_id_t")["pre"].rank(method="first")
    p = p[p["rank_in_theirs"] <= spec.blocking.top_k].copy()
    p["n_cand_theirs"] = p.groupby("record_id_t")["record_id_o"].transform("size")
    p["n_cand_ours"] = p.groupby("record_id_o")["record_id_t"].transform("size")
    p = apply_abs(p, spec)
    if seg not in p:
        p[seg] = p[f"{seg}_t"]
    p = p.rename(columns={"record_id_o": "ours_id", "record_id_t": "theirs_id"})
    return p[["ours_id", "theirs_id", seg] + spec.feature_names].reset_index(drop=True)


def pair_differences(p: pd.DataFrame, spec: DomainSpec) -> pd.DataFrame:
    """Field-by-field differences for merged pairs (columns suffixed _o and _t): every pair feature
    of the spec, signed. Shared by blocking and triage."""
    return pair_features(p, spec)
