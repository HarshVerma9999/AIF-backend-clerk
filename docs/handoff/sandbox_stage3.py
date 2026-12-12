"""Sandbox run of the v0 matcher on Stage 3 data. Not part of the repo.
usage: python3 sandbox.py <run>   (run = trial | full), from the repo root on main
Uses only train and cal (labels allowed there). The test split is never read for scoring."""
import sys, json, warnings, time; warnings.filterwarnings("ignore")
sys.path.insert(0, ".")
from pathlib import Path
import numpy as np, pandas as pd
from src.ingest.readers import read_stage3
from src.scorecard.labels import stage3_splits, label_pairs_stage3, load_stage3_key
from src.matcher import candidates as C
from src.matcher.scorer import PairScorer, GRID
from src.matcher.pipeline import unique_above
from src.common.stats import cp_upper

run = sys.argv[1]; t0 = time.time()
ours, theirs, notes, rep = read_stage3(Path("data/notegen") / run)
sp = stage3_splits(run)
ours["split"] = ours["record_id"].map(sp); theirs["split"] = theirs["record_id"].map(sp)
ours = ours[ours.split.isin(["train", "cal"])]; theirs = theirs[theirs.split.isin(["train", "cal"])]

def parts(df, name, cuts):
    d = df[df.split == name]; days = np.array(sorted(d.trade_date.unique()))
    edges = [days[int(len(days) * c)] for c in cuts]
    return np.searchsorted(edges, d.trade_date.values, side="right"), d
# four sandbox parts by date: fit | calibrate | choose threshold | validate
lab_o = pd.Series("", index=ours.index); lab_t = pd.Series("", index=theirs.index)
for df, lab in ((ours, lab_o), (theirs, lab_t)):
    k, d = parts(df, "train", [0.7]); lab.loc[d.index] = np.where(k == 0, "fit", "calibrate")
    k, d = parts(df, "cal", [0.5]);   lab.loc[d.index] = np.where(k == 0, "select", "validate")
ours["part"], theirs["part"] = lab_o, lab_t
# an order's fills stay in one part: use our side's part for the whole split boundary (dates differ by breaks only)

EXTRA = ["place_of_settlement", "deliverer_participant_id", "receiver_participant_id"]
def stage(part):
    o, t = ours[ours.part == part], theirs[theirs.part == part]
    o, t = C.prepare(o, t)
    ex = C.exact_rules(o, t)
    lo = o[~o.record_id.isin(ex.ours_id)]; lt = t[~t.record_id.isin(ex.theirs_id)]
    days = np.array(sorted(set(lo.trade_date) | set(lt.trade_date)))
    chunk = {d: i // 10 for i, d in enumerate(days)}
    cands = []
    for i in sorted(set(chunk.values())):
        a = lo[lo.trade_date.map(chunk) == i]; b = lt[lt.trade_date.map(chunk) == i]
        if len(a) and len(b): cands.append(C.candidate_pairs(a, b))
    cand = pd.concat(cands, ignore_index=True)
    return dict(o=o, t=t, exact=ex, cand=cand)

def labels(pairs, part):
    sp_name = "train" if part in ("fit", "calibrate") else "cal"
    return label_pairs_stage3(pairs, run, sp_name, purpose="train").to_numpy()

def differences(m, o, t):
    cols = ["record_id", "quantity", "price", "gross_amount", "commission", "trade_date", "settle_date", "acct_n"] + EXTRA
    a = m[["ours_id"]].merge(o[cols], left_on="ours_id", right_on="record_id", how="left")
    b = m[["theirs_id"]].merge(t[cols], left_on="theirs_id", right_on="record_id", how="left")
    f = {"quantity": a.quantity.values != b.quantity.values,
         "price": np.abs(a.price.values - b.price.values) > 0.005 + 1e-9,
         "gross": np.abs(a.gross_amount.values - b.gross_amount.values) > 0.01 + 1e-9,
         "commission": np.abs(a.commission.values - b.commission.values) > 0.01 + 1e-9,
         "trade_date": a.trade_date.values != b.trade_date.values,
         "settle_date": a.settle_date.values != b.settle_date.values,
         "account": a.acct_n.values != b.acct_n.values}
    for c in EXTRA: f[c] = a[c].astype(str).values != b[c].astype(str).values
    out = np.full(len(m), "", dtype=object)
    for name, v in f.items(): out[v] = np.where(out[v] == "", name, out[v] + ";" + name)
    return out

S = {p: stage(p) for p in ("fit", "calibrate", "select", "validate")}
print("staged", round(time.time() - t0), "s", {p: (len(s["o"]), len(s["t"]), len(s["exact"]), len(s["cand"])) for p, s in S.items()}, flush=True)
res = {"run": run, "parts": {p: {"ours": len(s["o"]), "theirs": len(s["t"]), "exact_matches": len(s["exact"]), "candidate_pairs": len(s["cand"])} for p, s in S.items()}}
sc = PairScorer("lgbm").fit(S["fit"]["cand"][C.FEATURES], labels(S["fit"]["cand"], "fit")).calibrate(S["calibrate"]["cand"][C.FEATURES], labels(S["calibrate"]["cand"], "calibrate"))
# threshold: every automatic match (exact + model) on the 'select' part, Bonferroni over the grid
sel = S["select"]; p_sel = sc.proba(sel["cand"][C.FEATURES]); y_sel = labels(sel["cand"], "select"); y_ex = labels(sel["exact"], "select")
m_ex, k_ex = len(y_ex), int((y_ex == 0).sum()); lam = None; rows = []
for g in GRID:
    mk = unique_above(sel["cand"], p_sel, g); m = m_ex + int(mk.sum()); k = k_ex + int((y_sel[mk] == 0).sum())
    u = cp_upper(k, m, 1 - 0.05 / len(GRID)); rows.append((float(g), m, k, u))
    if lam is None and u <= 0.001: lam = float(g)
res["threshold"] = {"chosen": lam, "at_floor": dict(zip(["lambda", "m", "k", "upper"], rows[0])), "exact_on_select": [m_ex, k_ex]}
print("threshold", res["threshold"], flush=True)

va = S["validate"]; n_t = len(va["t"])
key = load_stage3_key(run, "cal", "train"); key = key[key.record_id.isin(set(va["o"].record_id) | set(va["t"].record_id))]
def evaluate(name, model_pairs):
    m = pd.concat([va["exact"][["ours_id", "theirs_id"]].assign(stage="exact"), model_pairs.assign(stage="later")], ignore_index=True)
    y = labels(m, "validate"); m["wrong"] = y == 0; m["diff"] = differences(m, va["o"], va["t"])
    n, k = len(m), int(m.wrong.sum()); clean = int((m["diff"] == "").sum())
    st = pd.concat([pd.Series(np.where(m["diff"] == "", "clean", "diff"), index=m.ours_id.values),
                    pd.Series(np.where(m["diff"] == "", "clean", "diff"), index=m.theirs_id.values)])
    kk = key.assign(state=key.record_id.map(st).fillna("open"))
    rank = {"diff": 0, "open": 1, "clean": 2}
    tr = kk.assign(r=kk.state.map(rank)).groupby("trade_id").agg(b=("break_type", "max"), r=("r", "min"), n=("record_id", "size"))
    planted = tr[tr.b != ""]
    by = {bt: {"total": int(len(g)), "matched_with_differences": int((g.r == 0).sum()), "not_matched_goes_to_person_or_queue": int((g.r == 1).sum()), "passed_as_clean": int((g.r == 2).sum())} for bt, g in planted.groupby("b")}
    nb = tr[tr.b == ""]
    out = {"auto_matches": n, "share_auto": n / n_t, "share_clean": clean / n_t, "share_with_differences": (n - clean) / n_t,
           "share_left_for_person_or_queue": 1 - n / n_t, "wrong": k, "wrong_by_stage": m.groupby("stage").wrong.sum().astype(int).to_dict(),
           "upper95": cp_upper(k, n), "planted_breaks": int(len(planted)), "passed_as_clean": int((planted.r == 2).sum()), "by_type": by,
           "no_break_trades": int(len(nb)), "no_break_flagged": int((nb.r == 0).sum())}
    res[name] = out
    print(name, {a: (round(b, 5) if isinstance(b, float) else b) for a, b in out.items() if a != "by_type"}, flush=True)
c = va["cand"]; none = c.iloc[0:0][["ours_id", "theirs_id"]]
evaluate("exact_rules_only", none)
tol = c[(c.qty_rel == 0) & (c.px_rel <= 0.005) & (c.td_diff == 0) & (c.acct_equal == 1)]
tol = tol[(tol.theirs_id.map(tol.theirs_id.value_counts()) == 1) & (tol.ours_id.map(tol.ours_id.value_counts()) == 1)]
evaluate("exact_plus_tolerance_rules", tol[["ours_id", "theirs_id"]])
p_va = sc.proba(c[C.FEATURES])
if lam is not None: evaluate("exact_plus_lightgbm_stated_limit", c[unique_above(c, p_va, lam)][["ours_id", "theirs_id"]])
res["confirmations_validate"] = n_t; res["seconds"] = round(time.time() - t0)
res["feature_gain_top"] = pd.Series(sc.model.booster_.feature_importance("gain"), index=C.FEATURES).sort_values(ascending=False).head(4).round(0).to_dict()
json.dump(res, open(f"/tmp/review/sandbox_{run}.json", "w"), indent=1, default=str); print("done", res["seconds"], "s")
