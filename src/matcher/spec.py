"""A domain's field roles, loaded from config/domains/<name>.yaml.

The engine (this package) never names a field of any back office itself: which fields are keys,
amounts, dates and names, how they are compared, the blocking keys and window, the tolerance rule
and the triage flags all come from a DomainSpec. A new back office is a new YAML file plus an
adapter in src/domains/ that reads its files and gives the engine labels for training.
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal, Optional

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

REPO = Path(__file__).resolve().parents[2]
DOMAINS = REPO / "config" / "domains"

PAIR_KINDS = {"rel_max", "log10_ratio_abs", "rel_ours", "rel_ours_units", "rel_floor", "theirs_zero",
              "theirs_missing", "bday_diff", "day_diff", "minutes_abs", "minutes_mod_hour", "equal",
              "both_present", "equal_both", "theirs_value", "name_similarity"}
CANDIDATE_KINDS = {"count_theirs", "count_ours", "rank"}          # computed by the engine after blocking
OPS = {"==", "!=", ">", ">=", "<", "<="}


class M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Feature(M):
    name: str
    kind: str
    field: str = ""              # the same field on both sides ...
    fields: list[str] = []       # ... or [ours field, theirs field]
    params: dict = {}
    abs: bool = False            # take the absolute value once candidates are chosen

    def sides(self) -> tuple[str, str]:
        return (self.fields[0], self.fields[1]) if self.fields else (self.field, self.field)


class Term(M):
    feature: str
    weight: float = 1.0
    transform: Literal["identity", "abs", "one_minus", "cap_div"] = "identity"
    cap: Optional[float] = None
    div: Optional[float] = None


class KeySpec(M):
    fields: list[str]
    rounded: list[tuple[str, int]] = []
    require_nonempty: list[str] = []


class Window(M):
    feature: str
    max_abs: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None


class Blocking(M):
    key_sets: list[list[str]]
    window: Window
    top_k: int
    prescore: list[Term]


class TriageSpec(M):
    features: list[str]
    flags: dict[str, list[tuple[str, str, float]]]
    twins: KeySpec
    always_to_person: list[str] = []     # flags whose cases are never answered by the model (a guardrail)
    use_comparison: bool = False         # each failed comparison check (A1) is also a flag and a feature


class ManyToOne(M):
    """One record on the 'one' side (a bank batch line) settles a group on the 'many' side."""
    one_key: str                 # the group reference on the one side
    many_key: str                # the same reference on the many side
    one_amount: str              # amount on the one side
    one_sign: int = 1            # multiply the one-side amount by this (debits are negative)
    many_amounts: list[str]      # summed per many-side record (missing counts as 0)
    one_extra: Optional[str] = None   # charges the one side adds on top of the group
    one_date: Optional[str] = None
    many_date: Optional[str] = None
    tolerance: float = 0.0       # in major units


class FieldCheck(M):
    """One field compared after pairing (A1): equal, within an absolute tolerance, or within the
    rounding of the decimals each side printed. See src/matcher/compare.py."""
    name: str
    kind: Literal["equal", "abs_tol", "printed_decimals"]
    field: str = ""              # the same field on both sides ...
    fields: list[str] = []       # ... or [ours field, theirs field]
    tol: float = 0.0             # abs_tol only
    group: list[str] = []        # printed_decimals: fields of the theirs side that share one way of printing
                                 # (sender, currency, unit); default: the spec's segment field

    def sides(self) -> tuple[str, str]:
        return (self.fields[0], self.fields[1]) if self.fields else (self.field, self.field)


class Check(M):
    when: list[tuple[str, str, float]]
    break_type: str
    field: str


class Investigation(M):
    """What the agents (M4) know about a domain: its break types, which differing field points to which
    break, where the money at risk is, and what the other side is called."""
    break_types: list[str]
    checks: list[Check]
    money_field: str
    reference_field: str
    counterparty: str


class DomainSpec(M):
    name: str
    segment_field: str
    segment_label: str
    report_segments: bool
    features: list[Feature]
    exact: KeySpec
    blocking: Blocking
    unresolved_if_empty: list[str] = []
    tolerance_rule: list[tuple[str, str, float]]
    triage: TriageSpec
    many_to_one: Optional[ManyToOne] = None
    comparison: list[FieldCheck] = []    # field comparison after pairing; empty: not compared
    investigation: Optional[Investigation] = None

    @property
    def feature_names(self) -> list[str]:
        return [f.name for f in self.features]

    @property
    def abs_features(self) -> list[str]:
        return [f.name for f in self.features if f.abs]

    def feature(self, name: str) -> Feature:
        return next(f for f in self.features if f.name == name)

    def source_fields(self) -> list[str]:
        """Every record field a pair feature reads, in first-use order."""
        out = []
        for f in self.features:
            if f.kind in PAIR_KINDS:
                for x in dict.fromkeys(f.sides()):
                    if x not in out:
                        out.append(x)
        return out

    @model_validator(mode="after")
    def _consistent(self):
        names = self.feature_names
        problems = [f"{f.name}: unknown kind {f.kind}" for f in self.features
                    if f.kind not in PAIR_KINDS | CANDIDATE_KINDS]
        problems += [f"{f.name}: needs field or fields" for f in self.features
                     if f.kind in PAIR_KINDS and not (f.field or len(f.fields) == 2)]
        if len(set(names)) != len(names):
            problems.append("feature names must be unique")
        used = [t.feature for t in self.blocking.prescore] + [self.blocking.window.feature] \
            + [c[0] for c in self.tolerance_rule] + [c[0] for cs in self.triage.flags.values() for c in cs]
        problems += [f"unknown feature {u}" for u in used if u not in names]
        problems += [f"triage feature {u} unknown" for u in self.triage.features
                     if u not in names and u not in {"kind", "same_side_twins", "n_cand"}]
        problems += [f"always_to_person flag {f} unknown" for f in self.triage.always_to_person
                     if f not in self.triage.flags]
        problems += [f"unknown operator {c[1]}" for c in self.tolerance_rule if c[1] not in OPS]
        problems += [f"unknown operator {c[1]}" for cs in self.triage.flags.values() for c in cs if c[1] not in OPS]
        problems += [f"comparison {c.name}: needs field or fields" for c in self.comparison
                     if not (c.field or len(c.fields) == 2)]
        if self.blocking.window.feature and self.feature(self.blocking.window.feature).kind not in PAIR_KINDS:
            problems.append("the window feature must be a pair feature")
        if problems:
            raise ValueError(f"domain {self.name}: " + "; ".join(problems))
        return self


def load_spec(name: str) -> DomainSpec:
    return DomainSpec.model_validate(yaml.safe_load((DOMAINS / f"{name}.yaml").read_text(encoding="utf-8")))


def compare(series, op: str, value: float):
    return {"==": series == value, "!=": series != value, ">": series > value, ">=": series >= value,
            "<": series < value, "<=": series <= value}[op]


def all_of(df, conditions) -> "pd.Series":  # noqa: F821
    mask = None
    for feat, op, value in conditions:
        m = compare(df[feat], op, value)
        mask = m if mask is None else (mask & m)
    return mask
