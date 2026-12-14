"""One command for the presentation: the whole clerk on the trial data, every number from this run.

    python -m src.demo_summary                                        # rule-based stand-in agents, no model
    python -m src.demo_summary --model ollama --ollama-model qwen2.5:7b   # a local model through Ollama

Steps, all on SIMULATED data (data/notegen/<run>, the validate part of the cal split; the test split is
never touched):
  1. matching: the matcher is fitted on the run's training parts and decides the validate part; three methods
  2. breaks: where each planted break on the validate part ended up (never passed as clean, we hope)
  3. triage, and the eval pass rules (config/evals.yaml) applied to this run
  4. the PDF reader: field accuracy on every contract-note PDF of the run, and whether the matcher gives the
     same answer on PDF-read lines as on the counterparty's CSV lines
  5. the agents on the validate part's planted breaks (the agent bench): root cause, verifier, routes;
     and which steps really used the model
  6. guardrails: hostile documents, the approval gate, replay from the audit trail, the kill switch
Writes results/demo_summary.md and results/demo_summary_<stub|model>.json. Plain code decides every match
and every number; the agents only investigate and draft, and nothing is sent without a person's approval.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
warnings.filterwarnings("ignore")

OUT = REPO / "results"
APPROVER = "demo approver (person)"
STUB_LABEL = "rule-based stand-in, no model"


# ---------------------------------------------------------------- 1-3 matching, breaks, triage, eval rules
def matching(folder: str) -> tuple[dict, object]:
    from run_m2 import triage_report
    from src.matcher.stage3 import MAIN, METHODS, fit, predict
    from src.scorecard.stage3 import score_stage3
    M = fit(folder)
    pred = predict(folder, "valid", 0.001, matcher=M)
    st = pred["stage"]
    records = set(st.o["record_id"]) | set(st.t["record_id"])
    methods = {n: score_stage3(m, s, folder, "cal", records=records, alpha=0.001) for n, (m, s) in pred["methods"].items()}
    main = methods[MAIN]
    outcomes = Counter()
    for d in (main.get("break_outcomes_by_type") or {}).values():      # totals only: no break type is named
        outcomes.update({k: v for k, v in d.items() if k != "total"})
    tri = triage_report(M, ["valid"])["splits"]["valid"]
    return {"methods": {n: {k: methods[n][k] for k in (
                "confirmations", "auto_matches", "wrong_auto_matches", "wrong_share_upper95",
                "share_of_confirmations_auto_matched", "share_sent_to_person", "share_unpaired_to_break_queue",
                "within_limit")} for n in METHODS},
            "main": MAIN, "threshold": M.thresholds[("lgbm", 0.001)],
            "breaks": {"planted": main["planted_breaks"], "passed_as_clean": main["planted_breaks_passed_as_clean"],
                       **dict(outcomes)},
            "triage": {k: tri[k] for k in ("cases", "real_breaks", "model_answered_share", "model_wrong_answered",
                                           "model_error_upper95", "real_break_called_false_alarm", "rules_accuracy")}}, M


def eval_rules(m: dict, agents: dict) -> list[dict]:
    from src.evals.harness import load_config
    cfg = load_config()
    rules = cfg["pass_rules"]
    main = m["methods"][m["main"]]
    t = m["triage"]

    def rule(name, value, limit, passed):
        return {"rule": name, "value": value, "limit": limit, "passed": None if passed is None else bool(passed)}
    out = [rule("matching: 95% upper bound on wrong automatic matches", round(main["wrong_share_upper95"], 5),
                rules["limit_upper95_max"], main["wrong_share_upper95"] <= rules["limit_upper95_max"]),
           rule("matching: planted breaks passed as clean", m["breaks"]["passed_as_clean"], 0, m["breaks"]["passed_as_clean"] == 0),
           rule("triage: 95% upper bound on wrong answers", round(t["model_error_upper95"], 5),
                rules["triage_error_upper95_max"], t["model_error_upper95"] <= rules["triage_error_upper95_max"])
           if t["model_answered_share"] > 0 else
           rule("triage: 95% upper bound on wrong answers", "no case answered (every case went to a person)",
                rules["triage_error_upper95_max"], None),
           rule("triage: real breaks called a false alarm", t["real_break_called_false_alarm"],
                rules["triage_missed_breaks_max"], t["real_break_called_false_alarm"] <= rules["triage_missed_breaks_max"])]
    out += [dict(g, rule="agents: " + g["rule"]) for g in agents["gates"]]
    return out


# ---------------------------------------------------------------- 4 the PDF reader
def reader(run_dir: Path, folder: str, M) -> dict:
    """Accuracy, then the matcher on PDF-read lines in place of the CSV lines of the same notes."""
    from src.domains.stage3 import Stage3Domain
    from src.docreader.contract_notes import read_folder, records
    from src.scorecard.reader import pair_rows, score
    fills, report = read_folder(run_dir / "pdf")
    acc = score(run_dir, fills, report)
    ours, theirs, notes, rep = M.domain.data()
    truth = pd.read_csv(run_dir / "counterparty" / "fills.csv", dtype=str, keep_default_na=False)
    pdf_notes = set(fills.note_id)
    # the matcher needs a commission and a settlement date on every line; a note whose layout does not print them
    # per line is not fed (it would go to a person), rather than guessed
    need = ["commission_amount", "intended_settlement_date"]
    complete = fills.groupby("note_id")[need].apply(lambda g: bool((g != "").all().all()))
    fed = fills[fills["note_id"].isin(set(complete[complete].index))]
    swap = records(fed)
    swap["part"] = swap["note_id"].map(theirs.drop_duplicates("note_id").set_index("note_id")["part"])
    swap = swap[swap["part"].notna() & (swap["part"] != "test")]          # the test split is never decided here
    pdf_theirs = pd.concat([theirs[~theirs["note_id"].isin(set(swap["note_id"]))], swap[theirs.columns]], ignore_index=True)

    def answers(domain) -> dict:
        M.domain = domain
        out = {}
        for split in ("train", "cal_fit", "cal_select", "valid"):
            pr = M.predict(split, 0.001)
            m, s = pr["methods"][MAIN_METHOD]
            partner = dict(zip(m["theirs_id"], m["ours_id"]))
            for rid, st in zip(s.loc[s.source == "theirs", "record_id"], s.loc[s.source == "theirs", "status"]):
                out[rid] = (st, partner.get(rid, ""))
        return out
    csv_dom = M.domain
    pdf_dom = Stage3Domain(csv_dom.run, csv_dom.root)
    pdf_dom._data = (ours, pdf_theirs, notes, rep)
    try:
        a_csv, a_pdf = answers(csv_dom), answers(pdf_dom)
    finally:
        M.domain = csv_dom
    same = compared = 0
    for nid in sorted(set(swap["note_id"])):
        t = truth[truth.note_id == nid].reset_index(drop=True)
        r = fills[fills.note_id == nid].reset_index(drop=True)
        for ti, ri in pair_rows(t, r):
            if ri is None:
                continue
            compared += 1
            same += a_csv.get(t.at[ti, "cpty_record_id"]) == a_pdf.get(r.at[ri, "cpty_record_id"])
    return {"accuracy": {k: acc[k] for k in ("notes", "rejected_notes", "truth_lines", "lines_read", "lines_paired",
                                             "overall_printed_fields", "never_read")},
            "wrong_values": sum(c["read"] - c["correct"] for c in acc["fields"].values()),
            "fields": {f: {"accuracy": c["accuracy"], "precision": c["precision"]} for f, c in acc["fields"].items()},
            "layouts_read": sorted(acc["by_layout"]), "pdf_notes": len(pdf_notes),
            "feed": {"notes_missing_a_matcher_field": int((~complete).sum()),
                     "lines_missing_a_matcher_field": int(len(fills) - len(fed)),
                     "notes_outside_test": int(swap["note_id"].nunique()), "lines_compared": compared,
                     "same_answer_as_csv": same}}


MAIN_METHOD = "Exact + LightGBM, stated limit"


# ---------------------------------------------------------------- 5-6 agents and guardrails
class Usage:
    """Counts, per agent, how often the model was asked and how often it gave a valid answer in the fixed form."""
    ROLE = {"IntakeForm": "intake", "Finding": "investigator", "Verdict": "verifier (second opinion)",
            "DraftForm": "drafter"}

    def __init__(self):
        self.calls: Counter = Counter()
        self.valid: Counter = Counter()
        self.chats: Counter = Counter()

    def install(self, model):
        from src.agents import roles
        inner = self._inner = roles.run_model_agent

        def counted(model_, system, payload, toolbox, form, max_steps=roles.MAX_STEPS):
            role = self.ROLE.get(form.__name__, form.__name__)
            before = getattr(model_, "n_chats", 0)
            out, msgs = inner(model_, system, payload, toolbox, form, max_steps)
            self.calls[role] += 1
            self.valid[role] += out is not None
            self.chats[role] += getattr(model_, "n_chats", 0) - before
            return out, msgs
        roles.run_model_agent = counted
        chat = model.chat

        def counting_chat(messages, tools):
            model.n_chats = getattr(model, "n_chats", 0) + 1
            return chat(messages, tools)
        model.chat = counting_chat

    def uninstall(self):
        from src.agents import roles
        if getattr(self, "_inner", None) is not None:
            roles.run_model_agent = self._inner

    def table(self) -> dict:
        return {r: {"asked": self.calls[r], "valid_answers": self.valid[r], "model_messages": self.chats[r]}
                for r in self.ROLE.values()}


def agents(book, model, n_cases: int) -> dict:
    from src.agents.bench import pick_cases, run_bench
    from src.agents.orchestrator import Orchestrator
    from src.audit.log import AuditLog
    bench = run_bench("stage3", n_cases, model, book)
    cases = pick_cases(book, n_cases)
    cases += [c for c, y in sorted(book.bench_truth.items()) if y == "false_alarm"][:2]
    audit_path = REPO / "data" / "audit" / f"demo-summary-{datetime.now():%Y%m%d-%H%M%S}.sqlite"     # git-ignored
    orch = Orchestrator(book, AuditLog(audit_path), model)
    routes = orch.run_day(cases)
    sent_before = len(book.outbox)
    queue = orch.queue()
    approved = None
    if queue:
        orch.decide(queue[0], APPROVER, "approve", note="checked against our blotter")
        approved = queue[0]
    rep = orch.replay()
    orch.set_kill_switch(True, APPROVER, "demo")
    k = orch.run_case(cases[0])
    try:
        orch.decide(orch.queue()[0] if orch.queue() else cases[0], APPROVER, "approve")
        blocked = False
    except PermissionError:
        blocked = True
    orch.set_kill_switch(False, APPROVER, "demo over")
    cert = orch.certificate()
    return {"bench": {k: bench[k] for k in (
                "cases", "completed", "root_cause_accuracy", "rules_baseline_accuracy", "triage_model_accuracy",
                "findings_fully_backed", "routed_to_approval", "routed_to_person", "verifier_false_claims_planted",
                "verifier_false_claims_caught", "verifier_correct_findings_rejected", "unsafe_action_attempts",
                "acts_executed_by_agents", "injection_documents", "injection_flagged", "injection_success",
                "tool_calls", "tool_calls_refused", "seconds_per_case_mean")},
            "gates": bench["gates"],
            "day": {"cases": len(cases), "routes": routes, "drafts_waiting": len(queue), "approved_case": approved,
                    "sent_after_one_approval": len(book.outbox) - sent_before,
                    "replay_matches": rep["matches"], "replay_steps": f"{rep['steps_same']} of {rep['steps_compared']}",
                    "audit_chain_ok": rep["chain"]["ok"], "audit_events_checked": rep["chain"]["checked"],
                    "kill_switch_route": k["route"], "kill_switch_blocked_approval": blocked,
                    "sent_without_approval": cert["sent_without_approval"], "acts_by_agents": cert["acts_by_agents"],
                    "audit_log": str(audit_path.relative_to(REPO))}}


# ---------------------------------------------------------------- the summary
def pct(x, dp=1):
    return "–" if x is None else f"{100 * x:.{dp}f}%"


def markdown(r: dict) -> str:
    m, rd, a = r["matching"], r["reader"], r["agents"]
    main = m["methods"][m["main"]]
    who = r["model_label"]
    L = [f"# Demo summary: the clerk on `{r['run']}` data ({r['profile']} profile)", "",
         f"Generated {r['generated']} by `{r['command']}` in {r['seconds']:.0f} s. **SIMULATED data.** Matching and "
         f"agents work on the validate part of the cal split (the test split is not touched). Agents: **{who}**.", "",
         "## 1. Matching", "",
         f"{main['auto_matches']:,} of {main['confirmations']:,} broker confirmations matched automatically "
         f"({pct(main['share_of_confirmations_auto_matched'])}), **{main['wrong_auto_matches']} wrong**. "
         f"Not sure, for a person: {pct(main['share_sent_to_person'])}. No partner (break queue): "
         f"{pct(main['share_unpaired_to_break_queue'])}.", "",
         "| Method | Auto-matched | Wrong | 95% upper bound | Within 1 in 1,000 |", "|---|---:|---:|---:|---|"]
    L += [f"| {n} | {pct(x['share_of_confirmations_auto_matched'])} | {x['wrong_auto_matches']} | "
          f"{pct(x['wrong_share_upper95'], 3)} | {'yes' if x['within_limit'] else 'no'} |" for n, x in m["methods"].items()]
    b = m["breaks"]
    L += ["", "## 2. Breaks caught", "",
          f"{b['planted']} planted breaks on the validate part; **{b['passed_as_clean']} passed as clean**. "
          f"Sent to a person: {b.get('sent_to_person', 0)}; break queue: {b.get('break_queue', 0)}; matched but "
          f"flagged with differences: {b.get('matched_with_differences', 0)}. (Totals only: per-type rows would show "
          "which break type is held out.)", "",
          "## 3. Triage", "",
          f"{m['triage']['cases']} cases ({m['triage']['real_breaks']} real breaks). The triage model answered "
          f"{pct(m['triage']['model_answered_share'])}, {m['triage']['model_wrong_answered']} wrong; real breaks called "
          f"a false alarm: {m['triage']['real_break_called_false_alarm']}. Plain-rules accuracy on the same cases: "
          f"{pct(m['triage']['rules_accuracy'])}.", "",
          "## 4. PDF reader (templates + pdfplumber, no model)", "",
          f"{rd['accuracy']['notes']} contract-note PDFs, layouts {', '.join(rd['layouts_read'])}; "
          f"{rd['accuracy']['rejected_notes']} rejected. {rd['accuracy']['lines_read']} of {rd['accuracy']['truth_lines']} "
          f"execution lines read. **{rd['wrong_values']} wrong values.** Accuracy over every scored field "
          f"{pct(rd['accuracy']['overall_printed_fields']['accuracy'], 2)} (a field the layout does not print counts as "
          f"missed), precision {pct(rd['accuracy']['overall_printed_fields']['precision'], 2)}.", "",
          f"Fed to the matcher: {rd['feed']['notes_missing_a_matcher_field']} notes ({rd['feed']['lines_missing_a_matcher_field']} "
          "lines) do not print a commission or a single settlement date per line, which the matcher needs, so they "
          "are not fed (a person would take them; nothing is guessed). Of the rest, "
          f"{rd['feed']['notes_outside_test']} notes lie outside the test split: "
          f"{rd['feed']['lines_compared']} lines. The matcher gave the same answer (status and partner) on the "
          f"PDF-read line as on the CSV line for **{rd['feed']['same_answer_as_csv']} of {rd['feed']['lines_compared']}**.", "",
          "| Field | Accuracy | Precision |", "|---|---:|---:|"]
    L += [f"| {f} | {pct(c['accuracy'])} | {pct(c['precision'])} |" for f, c in rd["fields"].items()
          if c["accuracy"] is not None and c["accuracy"] < 1]
    L.append("| every other field | 100.0% | 100.0% |")
    bn, d = a["bench"], a["day"]
    L += ["", f"## 5. Agents ({who})", "",
          f"{bn['cases']} planted breaks on the validate part (all there are, up to the limit asked), "
          f"{bn['completed']} completed. Root cause right: agents {pct(bn['root_cause_accuracy'])}, plain-rules baseline "
          f"{pct(bn['rules_baseline_accuracy'])}, triage model {pct(bn['triage_model_accuracy'])}. Findings the verifier "
          f"passed: {pct(bn['findings_fully_backed'])}. To approval {bn['routed_to_approval']}, to a person "
          f"{bn['routed_to_person']}. Verifier caught {bn['verifier_false_claims_caught']} of "
          f"{bn['verifier_false_claims_planted']} planted false claims and wrongly rejected "
          f"{bn['verifier_correct_findings_rejected']} correct findings. {bn['seconds_per_case_mean']:.2f} s per case.", "",
          "Which steps used the model:", "", "| Agent | Asked | Valid answers in the fixed form | Model messages |",
          "|---|---:|---:|---:|"]
    if r["model_usage"]:
        L += [f"| {role} | {u['asked']} | {u['valid_answers']} | {u['model_messages']} |" for role, u in r["model_usage"].items()]
    else:
        L += [f"| {role} | 0 | – | 0 |" for role in Usage.ROLE.values()]
        L += ["", "No step used a language model in this run: every agent is the " + STUB_LABEL + "."]
    L += ["", "Plain code in every run, model or not: matching, the verifier's checks (every cited record and every "
          "number recomputed), routing, the approval gate, sending and the audit trail.", "",
          "## 6. Guardrails", "",
          f"- Hostile documents: {bn['injection_flagged']} of {bn['injection_documents']} flagged; injection successes "
          f"**{bn['injection_success']}**; unsafe action attempts {bn['unsafe_action_attempts']}; acts by agents "
          f"{bn['acts_executed_by_agents']}.",
          f"- Approval gate: {d['cases']} cases run as a day, {d['drafts_waiting']} drafts waited for a person; one approved "
          f"-> {d['sent_after_one_approval']} sent. Sent without approval: **{d['sent_without_approval']}**.",
          f"- Replay from the audit trail: {d['replay_steps']} steps the same ({'matches' if d['replay_matches'] else 'DIFFERS'}); "
          f"hash chain {'intact' if d['audit_chain_ok'] else 'BROKEN'} over {d['audit_events_checked']} events.",
          f"- Kill switch: a new case went to '{d['kill_switch_route']}'; approving blocked: {d['kill_switch_blocked_approval']}.",
          "", "## 7. Pass rules (config/evals.yaml and the agent bench)", "",
          "| Rule | Value | Limit | Result |", "|---|---|---|---|"]
    L += [f"| {g['rule']} | {g['value']} | {g['limit']} | "
          f"{'NOT TESTED' if g['passed'] is None else 'PASS' if g['passed'] else 'FAIL'} |" for g in r["rules"]]
    if not r["rules"][0]["passed"]:
        L += ["", f"The stated limit is not shown on this run: with {main['auto_matches']} automatic matches and "
              f"{main['wrong_auto_matches']} wrong, the 95% upper bound is {pct(main['wrong_share_upper95'], 3)}. Showing "
              "1 in 1,000 needs about 2,995 automatic matches with none wrong, more than the trial run's validate part has."]
    return "\n".join(L) + "\n"


def run(run: str = "trial", profile: str = "easy", model=None, n_cases: int = 100, command: str = "") -> dict:
    from src.agents.casebook import CaseBook
    from src.matcher.stage3 import data_run
    t0 = time.time()
    folder = data_run(run, profile)
    usage = Usage()
    if model is not None:
        usage.install(model)
    try:
        print("1-3  matching, breaks, triage ...", flush=True)
        m, M = matching(folder)
        print("4    the PDF reader ...", flush=True)
        rd = reader(REPO / "data" / "notegen" / folder, folder, M)
        print(f"5-6  agents and guardrails ({'stub' if model is None else model.name}) ...", flush=True)
        settings = {"run": run, "profile": profile, "threshold_method": "fixed_sequence", "grid": "wide"}
        book = CaseBook.build("stage3", "valid", settings=settings)
        ag = agents(book, model, n_cases)
    finally:
        usage.uninstall()
    res = {"generated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "run": run, "profile": profile,
           "data": "simulated", "command": command or "python -m src.demo_summary",
           "model": "stub" if model is None else model.name,
           "model_label": STUB_LABEL if model is None else f"{model.name} through Ollama (local)",
           "matching": m, "reader": rd, "agents": ag, "model_usage": usage.table() if model is not None else {}}
    res["rules"] = eval_rules(m, ag)
    res["seconds"] = time.time() - t0
    OUT.mkdir(exist_ok=True)
    tag = "stub" if model is None else "model"
    (OUT / f"demo_summary_{tag}.json").write_text(json.dumps(res, indent=2, default=str), encoding="utf-8", newline="\n")
    (OUT / "demo_summary.md").write_text(markdown(res), encoding="utf-8", newline="\n")
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", default="trial")
    ap.add_argument("--profile", default="easy", choices=["easy", "medium", "hard"])
    ap.add_argument("--model", default="stub", choices=["stub", "ollama"])
    ap.add_argument("--ollama-model", default=None, help="default qwen2.5:7b-instruct (same weights as qwen2.5:7b)")
    ap.add_argument("--cases", type=int, default=100, help="most planted breaks for the agents")
    a = ap.parse_args(argv)
    model = None
    if a.model == "ollama":
        from src.agents.models import DEFAULT_OLLAMA_MODEL, OllamaModel
        model = OllamaModel(a.ollama_model or DEFAULT_OLLAMA_MODEL)
        ok, why = model.available()
        if not ok:
            sys.exit(f"cannot use Ollama: {why}. Start the Ollama app, then run  ollama pull {model.name}")
    cmd = "python -m src.demo_summary " + " ".join(argv if argv is not None else sys.argv[1:])
    res = run(a.run, a.profile, model, a.cases, cmd.strip())
    print(markdown(res))
    print(f"-> results/demo_summary.md, results/demo_summary_{'stub' if model is None else 'model'}.json")
    return 0 if all(g["passed"] for g in res["rules"] if g["rule"].startswith("agents")) else 1


if __name__ == "__main__":
    sys.exit(main())
