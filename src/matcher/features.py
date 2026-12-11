"""Generic pair features: each compares one field (or one field pair) of the two records in a pair.

A merged pair table has every record field twice, suffixed _o (ours) and _t (theirs). Which field
each feature reads, and how, comes from the domain spec; the arithmetic here is the same for every
back office. Each kind is written exactly as the M1/M2 trade matcher computed it, so the trade
numbers do not move.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from rapidfuzz import fuzz

from src.common.calendar import bday_diff

from .spec import PAIR_KINDS, DomainSpec, Feature


def _minutes(p: pd.DataFrame, fo: str, ft: str) -> np.ndarray:
    return (p[f"{ft}_t"] - p[f"{fo}_o"]).dt.total_seconds().values / 60


def one_feature(p: pd.DataFrame, f: Feature):
    fo, ft = f.sides()
    if f.kind == "bday_diff":
        return bday_diff(p[f"{fo}_o"].values, p[f"{ft}_t"].values, f.params.get("calendar", "UK"))
    if f.kind == "day_diff":
        return (pd.to_datetime(p[f"{ft}_t"]) - pd.to_datetime(p[f"{fo}_o"])).dt.days.values
    if f.kind == "minutes_abs":
        return np.abs(_minutes(p, fo, ft))
    if f.kind == "minutes_mod_hour":
        dt = _minutes(p, fo, ft)
        return np.min(np.abs(dt[:, None] - 60 * np.arange(-2, 3)[None, :]), axis=1)
    if f.kind == "equal":
        return (p[f"{fo}_o"] == p[f"{ft}_t"]).astype(int)
    if f.kind == "both_present":
        return ((p[f"{fo}_o"] != "") & (p[f"{ft}_t"] != "")).astype(int)
    if f.kind == "equal_both":
        both = (p[f"{fo}_o"] != "") & (p[f"{ft}_t"] != "")
        return ((p[f"{fo}_o"] == p[f"{ft}_t"]) & both).astype(int)
    if f.kind == "theirs_value":
        return p[f"{ft}_t"]
    if f.kind == "theirs_zero":
        return (p[f"{ft}_t"] == 0).astype(int)
    if f.kind == "theirs_missing":
        return p[f"{ft}_t"].isna().astype(int)
    if f.kind == "name_similarity":
        return np.array([fuzz.token_sort_ratio(str(a).lower(), str(b).lower()) / 100
                         for a, b in zip(p[f"{fo}_o"], p[f"{ft}_t"])])
    o = p[f"{fo}_o"].values.astype(float)
    t = p[f"{ft}_t"].values.astype(float)
    if "fill" in f.params:
        o, t = np.nan_to_num(o, nan=f.params["fill"]), np.nan_to_num(t, nan=f.params["fill"])
    if f.kind == "rel_max":
        return np.abs(o - t) / np.maximum(o, t)
    if f.kind == "log10_ratio_abs":
        return np.abs(np.log10(t / o))
    if f.kind == "rel_ours":
        return np.abs(o - t) / o
    if f.kind == "rel_ours_units":       # the smallest gap allowing for one side quoting in minor units
        k = f.params["factor"]
        return np.minimum.reduce([np.abs(o - t) / o, np.abs(o * k - t) / (o * k), np.abs(o / k - t) / (o / k)])
    if f.kind == "rel_floor":
        return np.abs(o - t) / np.maximum(o, f.params.get("floor", 1))
    raise ValueError(f"unknown feature kind {f.kind}")


def pair_features(p: pd.DataFrame, spec: DomainSpec, skip: set = frozenset()) -> pd.DataFrame:
    """Every pair feature of the spec, added to a merged pair table (signed; see apply_abs)."""
    p = p.copy()
    for f in spec.features:
        if f.kind in PAIR_KINDS and f.name not in skip:
            p[f.name] = one_feature(p, f)
    return p


def apply_abs(p: pd.DataFrame, spec: DomainSpec) -> pd.DataFrame:
    for name in spec.abs_features:
        if name in p:
            p[name] = p[name].abs()
    return p


def prescore(p: pd.DataFrame, spec: DomainSpec) -> pd.Series:
    """The cheap score that keeps the top_k partners per record: terms summed in spec order."""
    total = None
    for term in spec.blocking.prescore:
        x = p[term.feature]
        if term.transform == "abs":
            x = x.abs()
        elif term.transform == "one_minus":
            x = 1 - x
        if term.transform == "cap_div":
            v = np.minimum(x, term.cap) / term.div
        else:
            v = x if term.weight == 1 else term.weight * x
        total = v if total is None else total + v
    return total
