"""Exact rules, blocking and pair features, for any domain.

Owner: Atharva Soundankar (Formulation). v0 drafted with Claude Code for the interim report;
made domain-generic in M2 (engine and adapter split): every field name now comes from the
domain spec (config/domains/<name>.yaml) and each domain's preparation lives in src/domains/.

Reads only the two sides' records. It never opens the answer key and never imports a simulator.
"""
from __future__ import annotations

import pandas as pd

from .features import apply_abs, one_feature, pair_features, prescore
from .spec import DomainSpec, KeySpec


def key_text(d: pd.DataFrame, k: KeySpec) -> pd.Series:
    """The fields of a key joined as text, then each rounded number."""
    out = d[k.fields].astype(str).agg("|".join, axis=1)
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
    p = o[keep].merge(tt[keep], on=keys, suffixes=("_o", "_t"))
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
