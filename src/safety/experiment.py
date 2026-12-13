"""The experiment: how many wrong automatic matches does each net catch, and at what cost?

The "person" is passed in as a function: it takes pairs (ours_id, theirs_id, stage, differences)
and returns one row per pair with a `verdict` column, in the same order. run_safety.py passes the
simulated clerk (task Y2, src/scorecard/clerk.py), which may open the answer key; nothing in
src/safety/ does.

Two measurements, always reported apart:
  the matcher's own matches   the wrong matches the matcher really made
  planted wrong matches       wrong matches this experiment makes on purpose by re-pairing matched
                              records, because a matcher that makes no wrong match gives the nets
                              nothing to catch. They are NOT the matcher's errors.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import pandas as pd

from .audit import SAMPLE_COLUMNS, draw, pick, running
from .displaced import displaced_partner
from .fit import CHECKS, block_fits, compare
from .inputs import Inputs
from .second import FLOOR, second_opinion

NETS = ("audit_sample", "displaced_partner", "second_opinion")
RIGHT_VERDICTS = {"same_trade", "real_break", "false_alarm"}      # the two records are the same trade
KINDS = ("swap", "partner_left_over", "both_partners_missing")
KIND_MEANING = {
    "swap": "two matches swap partners: two wrong matches, nothing left over",
    "partner_left_over": "one record is paired with another trade's partner; both real partners are left over",
    "both_partners_missing": "the same, but both real partners are taken out of the data: no trace is left",
}


@dataclass
class Settings:
    limit: float = 0.001        # the stated limit: at most 1 wrong in 1,000 automatic matches
    confidence: float = 0.95
    audit_share: float = 0.10   # Net 1: the chance that an automatic match is picked at random
    lowest_per_day: int = 2     # Net 1: lowest-scoring model matches also picked each day
    seed: int = 0
    floor: int = FLOOR          # Net 3: fewer agreeing details than this is a disagreement
    plant_per_kind: int = 10    # the experiment: planted cases of each kind (fewer if the data is small)

    def as_dict(self) -> dict:
        return asdict(self)


def pairs_of(df: pd.DataFrame) -> list[tuple[str, str]]:
    return list(zip(df["ours_id"], df["theirs_id"]))


def run_nets(inp: Inputs, s: Settings) -> dict:
    """What each net sends to a person. No answer key, no person: this is what runs every day."""
    sample = pick(inp.matches, inp.day_of(inp.matches["ours_id"]), s.audit_share, s.lowest_per_day, s.seed)
    return {"audit_sample": sample, "displaced_partner": displaced_partner(inp),
            "second_opinion": second_opinion(inp, s.floor)}


def judge(matches: pd.DataFrame, person) -> list[bool]:
    """True where the person says the two matched records are not the same trade."""
    if not len(matches):
        return []
    v = person(matches[["ours_id", "theirs_id", "stage", "differences"]].reset_index(drop=True))
    if len(v) != len(matches):
        raise ValueError("the person must give one verdict per pair")
    return [x not in RIGHT_VERDICTS for x in v["verdict"]]


def tally(matches: pd.DataFrame, wrong: list[bool], nets: dict, only: set | None = None) -> dict:
    """Per net: caught, missed and false alarms. `only` limits the wrong matches counted (one planted kind)."""
    pairs = pairs_of(matches)
    bad = {p for p, w in zip(pairs, wrong) if w}
    good = set(pairs) - bad
    if only is not None:
        bad &= only
    differ = {p for p, d in zip(pairs, matches["differences"]) if d}
    out = {"wrong_matches": len(bad)}
    sent_any: set = set()
    for net in NETS:
        sent = set(pairs_of(nets[net]))
        sent_any |= sent
        out[net] = {"caught": len(bad & sent), "missed": len(bad - sent)}
        if only is None:
            out[net] |= {"sent_to_a_person": len(sent), "false_alarms": len(good & sent),
                         "false_alarms_on_matches_already_flagged_with_differences": len(good & sent & differ)}
    out["caught_by_at_least_one_net"] = len(bad & sent_any)
    out["missed_by_every_net"] = len(bad - sent_any)
    return out


def audit_report(inp: Inputs, nets: dict, wrong: list[bool], s: Settings) -> dict:
    """The cost of Net 1 in checks a day, and its running count from the random picks."""
    sample = nets["audit_sample"]
    is_wrong = dict(zip(pairs_of(inp.matches), wrong))
    days = sorted({str(d) for d in inp.day_of(inp.matches["ours_id"])})
    per_day = sample.groupby("day").size().reindex(days, fill_value=0) if days else pd.Series(dtype=int)
    random = sample[sample["picked_because"] == "random"]
    checks = pd.DataFrame({"day": random["day"].to_numpy(), "wrong": [is_wrong[p] for p in pairs_of(random)]})
    return {"days_with_automatic_matches": len(days),
            "picked_at_random": int(len(random)), "picked_as_lowest_score": int(len(sample) - len(random)),
            "checks_a_day_mean": round(float(per_day.mean()), 2) if days else 0.0,
            "checks_a_day_max": int(per_day.max()) if days else 0,
            "running_count": running(checks, s.limit, s.confidence)}


def measure(inp: Inputs, person, s: Settings) -> tuple[dict, dict, list[bool]]:
    nets = run_nets(inp, s)
    wrong = judge(inp.matches, person)
    out = {"automatic_matches": int(len(inp.matches))} | tally(inp.matches, wrong, nets)
    out["audit_sample_cost"] = audit_report(inp, nets, wrong, s)
    return out, nets, wrong


def plant(inp: Inputs, right: set, per_kind: int, seed: int = 0) -> tuple[Inputs, pd.DataFrame]:
    """Make wrong matches on purpose. Returns the changed inputs and the planted pairs with their kind.

    Only matches in `right` (known to be right) are used. Each planted wrong match pairs our record
    with the most look-alike record of another matched trade in its block: the hardest case we can
    build from the data. A planted match keeps the stage and score of the match it replaces, so the
    lowest-score picks get no hint. The matcher's field comparison is not re-run on planted pairs.
    """
    m = inp.matches.reset_index(drop=True)
    ok = m[[p in right for p in pairs_of(m)]]
    row_of_ours = dict(zip(m["ours_id"], m.index))
    row_of_theirs = dict(zip(m["theirs_id"], m.index))
    f = block_fits(inp.ours.loc[ok["ours_id"]], inp.theirs.loc[ok["theirs_id"]])
    f["i"], f["j"] = f["ours_id"].map(row_of_ours), f["theirs_id"].map(row_of_theirs)
    f = f[f["i"] != f["j"]]
    # its own stream of draws: the audit sample's draws must not decide which pairs are planted
    f["u"] = [draw(f"plant-{seed}", o, t) for o, t in zip(f["ours_id"], f["theirs_id"])]
    f = f.sort_values(["fit", "u"], ascending=[False, True])

    used, chosen = set(), []
    for i, j in zip(f["i"], f["j"]):
        if len(chosen) == per_kind * len(KINDS):
            break
        if i not in used and j not in used:
            used |= {i, j}
            chosen.append((i, j))

    matches, status, ours, theirs = m.copy(), inp.status.copy(), inp.ours, inp.theirs
    planted, drop_rows, left_over, gone = [], [], [], []
    for n, (i, j) in enumerate(chosen):
        kind = KINDS[n % len(KINDS)]
        o_i, t_i, o_j, t_j = m.at[i, "ours_id"], m.at[i, "theirs_id"], m.at[j, "ours_id"], m.at[j, "theirs_id"]
        matches.at[i, "theirs_id"] = t_j
        planted.append([o_i, t_j, kind])
        if kind == "swap":
            matches.at[j, "theirs_id"] = t_i
            planted.append([o_j, t_i, kind])
        else:
            drop_rows.append(j)
            (left_over if kind == "partner_left_over" else gone).extend([o_j, t_i])
    matches = matches.drop(index=drop_rows).reset_index(drop=True)
    is_left = status["record_id"].isin(left_over)
    status.loc[is_left, "status"], status.loc[is_left, "reason"] = "unpaired", "planted: its partner was taken"
    status = status[~status["record_id"].isin(gone)].reset_index(drop=True)
    ours, theirs = ours[~ours.index.isin(gone)], theirs[~theirs.index.isin(gone)]
    return (inp.copy(matches=matches, status=status, ours=ours, theirs=theirs),
            pd.DataFrame(planted, columns=["ours_id", "theirs_id", "kind"]))


def planted_experiment(inp: Inputs, person, s: Settings, own_wrong: list[bool]) -> dict:
    """Plant wrong matches of each kind, run the nets again, and count per kind and per net."""
    right = {p for p, w in zip(pairs_of(inp.matches), own_wrong) if not w}
    changed, planted = plant(inp, right, s.plant_per_kind, s.seed)
    nets = run_nets(changed, s)
    wrong = judge(changed.matches, person)
    is_wrong = dict(zip(pairs_of(changed.matches), wrong))
    planted["wrong"] = [is_wrong[p] for p in pairs_of(planted)]
    fits = compare(changed.ours, changed.theirs, planted)["fit"]
    out = {"what_this_is": "Wrong matches made on purpose by this experiment, by re-pairing records the matcher had "
                           "matched correctly. They are not the matcher's errors.",
           "automatic_matches": int(len(changed.matches)),
           "planted_wrong_matches": int(planted["wrong"].sum()),
           "planted_pairs_the_person_called_right": int((~planted["wrong"]).sum()),
           "details_agreeing_in_planted_pairs": {
               "of": len(CHECKS), "min": int(fits.min()) if len(fits) else None,
               "median": float(fits.median()) if len(fits) else None, "max": int(fits.max()) if len(fits) else None},
           "by_kind": {}}
    for kind in KINDS:
        only = set(pairs_of(planted[(planted["kind"] == kind) & planted["wrong"]]))
        out["by_kind"][kind] = {"meaning": KIND_MEANING[kind]} | tally(changed.matches, wrong, nets, only)
    out["all_kinds"] = tally(changed.matches, wrong, nets, set(pairs_of(planted[planted["wrong"]])))
    out["false_alarms"] = {net: v["false_alarms"] for net, v in tally(changed.matches, wrong, nets).items()
                           if net in NETS}
    out["audit_sample_cost"] = audit_report(changed, nets, wrong, s)
    return out


__all__ = ["Settings", "NETS", "KINDS", "SAMPLE_COLUMNS", "run_nets", "judge", "tally", "measure", "plant",
           "planted_experiment", "pairs_of"]
