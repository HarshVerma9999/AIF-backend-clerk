"""Charts for the interim report and slides. Owner: Yash Petkar (evaluation design).

Static PNGs (for Word and PowerPoint), drawn from results/interim_results.json only.
Colours follow a validated palette: blue for our method, neutral grey for baselines,
status amber and red only for "not sure" and breaks, always with a text label.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from src.matcher.candidates import FEATURES  # noqa: E402
from src.scorecard.labels import label_pairs  # noqa: E402

TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, BLUE_DARK, BLUE_LIGHT = "#257de0", "#1757ac", "#84b9f3"
ORANGE, AQUA, GREY = "#f47230", "#00b894", "#9a9a9a"
WARN, CRIT = "#fbb315", "#dc3c3d"
MAIN = "Exact + LightGBM, stated limit"

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 11, "text.color": TEXT,
    "axes.labelcolor": TEXT2, "axes.edgecolor": GRID, "xtick.color": TEXT2, "ytick.color": TEXT2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True, "figure.dpi": 100,
    "savefig.dpi": 220, "savefig.bbox": "tight", "axes.titleweight": "bold", "axes.titlesize": 13,
    "axes.titlelocation": "left", "legend.frameon": False,
})


def calibration_points(M, st, split: str) -> dict:
    y = label_pairs(st.cand, split, purpose="evaluate").to_numpy()
    s = M.scorers["lgbm"]
    raw, cal = s.raw(st.cand[FEATURES]), s.proba(st.cand[FEATURES])
    bins = np.linspace(0, 1, 11)
    out = {}
    for name, p in (("raw", raw), ("calibrated", cal)):
        idx = np.clip(np.digitize(p, bins) - 1, 0, 9)
        out[name] = [{"bin": int(b), "mean_pred": float(p[idx == b].mean()), "observed": float(y[idx == b].mean()),
                      "n": int((idx == b).sum())} for b in range(10) if (idx == b).sum() > 0]
    return out


def _save(fig, out: Path, name: str) -> None:
    fig.savefig(out / name, facecolor="white")
    plt.close(fig)


def fig_funnel(r: dict, out: Path) -> None:
    rows = [("Exact rules only", "Exact rules only"),
            ("Exact + tolerance rules", "Exact + tolerance rules"),
            ("Exact + LightGBM, stated limit", "Exact + LightGBM\n+ stated limit (ours)")]
    fig, ax = plt.subplots(figsize=(10, 3.6))
    for i, (key, label) in enumerate(rows[::-1]):
        a = r["valid"][key]["seen_brokers"]
        exact, other = a["share_matched_by_exact_rules"], a["share_matched_after_exact"]
        segs = [(exact, BLUE_DARK, "Matched by exact rules", "white"),
                (other, BLUE_LIGHT, "Matched by rule or model", TEXT),
                (a["share_sent_to_person"], WARN, "Not sure: sent to a person", TEXT),
                (a["share_unpaired_to_break_queue"], CRIT, "No partner: break queue", "white")]
        left = 0
        for w, c, lab, tc in segs:
            ax.barh(i, w, left=left, color=c, height=0.62, edgecolor="white", linewidth=2,
                    label=lab if i == 0 else None)
            if w >= 0.04:
                ax.text(left + w / 2, i, f"{100 * w:.1f}%", ha="center", va="center", color=tc,
                        fontsize=10.5, fontweight="bold")
            left += w
    ax.set_yticks(range(3), [lab for _, lab in rows[::-1]])
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.grid(axis="y", visible=False)
    n_seen = r["valid"][MAIN]["seen_brokers"]["confirmations"]
    ax.set_title(f"Where each broker confirmation went (validation, brokers seen in training, {n_seen:,} confirmations)",
                 fontsize=12)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=4, fontsize=9.5)
    _save(fig, out, "fig_r1_where_confirmations_went.png")


def fig_risk_coverage(r: dict, out: Path) -> None:
    """Every method on the same days: work sent to people, and the bound on wrong matches. Seen brokers."""
    a = r["alpha"]
    rows = [("Exact rules only", "Exact rules only"),
            ("Exact + tolerance rules", "Exact + tolerance rules"),
            ("Exact + logistic regression, stated limit", "Logistic regression + limit"),
            ("Exact + LightGBM, plain 0.5 cut-off", "LightGBM, plain 0.5 cut-off"),
            (MAIN, "LightGBM + limit + doubt rule (ours)")]
    rows = rows[::-1]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True, gridspec_kw={"width_ratios": [1, 1.15]})
    for i, (key, _) in enumerate(rows):
        v = r["valid"][key]["seen_brokers"]
        col = BLUE if key == MAIN else GREY
        person = v["share_sent_to_person"]
        a1.barh(i, person, color=col, height=0.55)
        a1.text(person + 0.006, i, f"{100 * person:.1f}%", va="center", fontsize=10, color=TEXT)
        up, k, m = v["wrong_share_upper95"], v["wrong_auto_matches"], v["auto_matches"]
        a2.plot([0, up], [i, i], color=col, lw=2, solid_capstyle="round")
        a2.scatter(up, i, s=70, color=col, zorder=5, edgecolor="white", linewidth=1.2)
        a2.text(up + a * 0.03, i, f"{k} of {m:,} wrong", va="center", fontsize=10, color=TEXT)
    a1.set_yticks(range(len(rows)), [lab for _, lab in rows])
    a1.set_xlim(0, 0.5)
    a1.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    a1.set_title("Sent to a person (not sure)", fontsize=11.5)
    a1.grid(axis="y", visible=False)
    a2.axvline(a, color=CRIT, lw=1.4, ls="--")
    a2.text(a * 0.98, len(rows) - 0.45, "stated limit\n1 in 1,000", color=CRIT, fontsize=9.5, ha="right", va="top")
    a2.set_xlim(0, a * 1.15)
    a2.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=2))
    a2.set_title("95% upper bound on wrong automatic matches", fontsize=11.5)
    a2.grid(axis="y", visible=False)
    fig.suptitle("Validation days, brokers seen in training", fontsize=12, x=0.02, ha="left", fontweight="bold")
    fig.tight_layout(w_pad=2)
    _save(fig, out, "fig_r2_risk_coverage.png")


def fig_threshold(r: dict, out: Path) -> None:
    t = r["threshold_table_lgbm_matches"]
    lam = r["fit"]["thresholds"].get(f"lgbm@{r['alpha']}")
    x = [d["lambda"] for d in t]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(7.2, 4.6), sharex=True, gridspec_kw={"height_ratios": [1.3, 1]})
    a1.plot(x, [d["upper"] for d in t], color=BLUE, lw=2)
    a1.axhline(r["alpha"], color=CRIT, lw=1.4, ls="--")
    a1.text(x[-1], r["alpha"] * 1.15, "limit 0.1%", color=CRIT, ha="right", fontsize=10)
    a1.set_ylabel("Upper bound on\nwrong share")
    a1.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=2))
    a1.set_ylim(0, max(0.003, r["alpha"] * 2.5))
    a1.set_title("How the threshold is chosen (calibration data, never the test set)")
    a2.plot(x, [d["m"] for d in t], color=BLUE_DARK, lw=2)
    a2.set_ylabel("Automatic matches\non calibration days")
    a2.set_xlabel("Threshold on calibrated match probability")
    a2.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    if lam is not None:
        for ax in (a1, a2):
            ax.axvline(lam, color=TEXT2, lw=1, ls=":")
        a1.annotate(f"chosen threshold = {lam:.2f}\n(smallest one whose bound is within the limit)",
                    (lam, r["alpha"]), xytext=(12, 30), textcoords="offset points", fontsize=9.5, color=TEXT)
    _save(fig, out, "fig_m1_threshold_selection.png")


def fig_seeds(r: dict, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(10, 3.8))
    seeds = list(r["seeds"].values())
    labels = ["main validation"] + [f"seed {d['seed']}" for d in seeds]
    main_v = r["valid"]
    for j, (key, col, lab) in enumerate((("Exact + tolerance rules", GREY, "Tolerance rules"), (MAIN, BLUE, "LightGBM + stated limit (ours)"))):
        ys = [main_v[key]["all"]["wrong_share_upper95"]] + [d[key]["wrong_share_upper95"] for d in seeds]
        ax.scatter(np.arange(len(ys)) + (j - 0.5) * 0.18, ys, s=70, color=col, edgecolor="white", linewidth=1.5,
                   label=lab, zorder=5)
    ax.axhline(r["alpha"], color=CRIT, lw=1.4, ls="--")
    ax.text(len(labels) - 0.6, r["alpha"] * 1.06, "stated limit", color=CRIT, ha="right", fontsize=10)
    ax.set_xticks(range(len(labels)), labels)
    ax.set_ylim(0, r["alpha"] * 1.6)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=2))
    ax.set_ylabel("95% upper bound on\nwrong automatic matches")
    ax.set_title("The result holds on fresh simulated days with new random seeds")
    ax.legend(loc="upper left", fontsize=9.5)
    _save(fig, out, "fig_r4_robustness_seeds.png")


def fig_data(r: dict, out: Path) -> None:
    d = r["data"]["valid"]
    brk = {k: v for k, v in d["breaks_by_type"].items() if k != "none"}
    lk = d["lookalikes"]
    names_lk = {"clock_offset": "Clock in another time zone", "no_ref": "Our order reference missing",
                "rounding": "Price printed with fewer decimals", "fee_next_day": "Fee booked a day later",
                "pence_mislabel": "Pence labelled as pounds"}
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.9))
    order = sorted(brk, key=brk.get)
    lab = {k: (f"{k} (held out)" if k == "Account" else k) for k in order}
    a1.barh([lab[k] for k in order], [brk[k] for k in order], color=CRIT, height=0.6)
    for i, k in enumerate(order):
        a1.text(brk[k] + 4, i, f"{brk[k]}", va="center", fontsize=10)
    a1.set_title("Planted breaks by type")
    a1.grid(axis="y", visible=False)
    a1.set_xlabel("trades in the validation split")
    order2 = sorted(lk, key=lk.get)
    a2.barh([names_lk.get(k, k) for k in order2], [lk[k] for k in order2], color=GREY, height=0.6)
    for i, k in enumerate(order2):
        a2.text(lk[k] + 150, i, f"{lk[k]:,}", va="center", fontsize=10)
    a2.set_title("Lookalikes that are NOT breaks")
    a2.grid(axis="y", visible=False)
    a2.set_xlabel("broker confirmations affected")
    a2.set_xlim(0, max(lk.values()) * 1.2)
    a2.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    fig.tight_layout(w_pad=3)
    _save(fig, out, "fig_d1_breaks_and_lookalikes.png")


def fig_importance(r: dict, out: Path) -> None:
    imp = r["feature_importance_gain"]
    names = {"rank_in_theirs": "Rank among candidates", "qty_rel": "Quantity difference",
             "time_mod_hour": "Time gap (ignoring whole hours)", "gross_rel": "Gross amount difference",
             "time_diff_min": "Raw time gap", "px_rel": "Price difference", "px_rel_unit": "Price difference (pence-aware)",
             "acct_equal": "Same account", "ref_equal": "Same order reference", "qty_log_ratio": "Quantity ratio (x10 typos)"}
    top = list(imp.items())[:10][::-1]
    tot = sum(imp.values())
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.barh([names.get(k, k) for k, _ in top], [v / tot for _, v in top], color=BLUE, height=0.6)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.grid(axis="y", visible=False)
    ax.set_title("What the pair scorer relies on (LightGBM gain, top 10)")
    _save(fig, out, "fig_m2_feature_importance.png")


def fig_calibration(r: dict, out: Path) -> None:
    """Reliability diagram on validation pairs. Dot area grows with the number of pairs in the bin."""
    c = r["calibration_valid"]
    fig, ax = plt.subplots(figsize=(6.4, 4.8))
    ax.plot([0, 1], [0, 1], color=GREY, lw=1, ls="--", label="perfect calibration")
    for name, col, lab in (("raw", GREY, "raw LightGBM score"), ("calibrated", BLUE, "after isotonic calibration")):
        xs = [p["mean_pred"] for p in c[name]]
        ys = [p["observed"] for p in c[name]]
        ax.plot(xs, ys, color=col, lw=1.6, alpha=0.9, label=lab, zorder=2)
        ax.scatter(xs, ys, s=[18 + 22 * np.log10(p["n"]) for p in c[name]], color=col, edgecolor="white",
                   linewidth=1, zorder=3)
        if name == "calibrated":
            for p in c[name]:
                ax.annotate(f"n={p['n']:,}", (p["mean_pred"], p["observed"]), xytext=(4, -12), textcoords="offset points",
                            fontsize=7.5, color=TEXT2)
    ax.set_xlim(-0.02, 1.02); ax.set_ylim(-0.02, 1.06)
    ax.set_xlabel("Predicted probability of same trade")
    ax.set_ylabel("Observed share that are the same trade")
    ax.set_title("Calibration on validation pairs (dot size grows with pairs in the bin)", fontsize=10.5)
    ax.legend(loc="lower right", fontsize=9, frameon=False)
    _save(fig, out, "fig_m3_calibration.png")


def make_all(r: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for f in (fig_funnel, fig_risk_coverage, fig_threshold, fig_seeds, fig_data, fig_importance, fig_calibration):
        f(r, out)
