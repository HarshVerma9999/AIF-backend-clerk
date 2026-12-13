"""Build the final presentation from results/*.json. No result is typed by hand.

    python3 final-submission/deck/build_deck.py      # writes final-submission/deck/AI-Back-Office-Clerk_Final_Presentation.pptx
    python3 final-submission/deck/check_deck.py      # checks the deck (slide count, notes, presenters, numbers)

Numbers enter the slides only as placeholders, in the same form as the report:
{{stage3_hard.validate.Exact rules only.auto_matches|int}} is read from results/stage3_hard.json.
The fill code is the report builder's own (final-submission/build_final_report.py), so the deck and the
report can never print the same placeholder differently. A number that is missing prints as PENDING and
is listed when the deck is built. Rerun this script after a results file changes.

Needs python-pptx (pip install python-pptx).
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
OUT = HERE / "AI-Back-Office-Clerk_Final_Presentation.pptx"


def _report_builder():
    spec = importlib.util.spec_from_file_location("build_final_report", HERE.parent / "build_final_report.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RB = _report_builder()
TEAM = RB.TEAM
HARSH, KRISHNA, ATHARVA, YASH = TEAM

# ---------------------------------------------------------------- look
NAVY, INK, MUTED = "14233C", "1C1C1C", "5B6675"
BLUE, BLUE_PALE = "257DE0", "E8F1FC"
AMBER_PALE, RED, GREEN_PALE = "FDF3DA", "C8383A", "E6F4EA"
CARD, LINE, WHITE = "F3F6FA", "D5DCE5", "FFFFFF"
HEAD, BODY = "Cambria", "Calibri"

M = "Exact + LightGBM, stated limit"
T = "Exact + tolerance rules"
E = "Exact rules only"
H3P = "safety_hard.experiment.planted_wrong_matches"
H3O = "safety_hard.experiment.matcher_own_matches"

# ---------------------------------------------------------------- the slides
# Each slide: title, presenter, section, a list of blocks, and speaker notes.
# A block is a dict with "kind": bullets | table | cards | chart | image | callout.
# Positions are in inches on a 13.333 x 7.5 slide.

SLIDES = [
    {
        "kind": "title",
        "presenter": HARSH,
        "section": "Introduction",
        "title": RB.TITLE,
        "subtitle": RB.SUBTITLE,
        "blocks": [
            {"kind": "cards", "x": 0.8, "y": 4.15, "w": 11.7, "h": 1.25, "items": [
                ("Matched", "the two records are the same trade, and the system is allowed to say so"),
                ("Not matched", "no partner: the record goes to the break queue"),
                ("Not sure", "a person decides. When in doubt, this is the answer"),
            ]},
        ],
        "notes": (
            "Good evening. We built a prototype back-office clerk that pairs each broker confirmation with the "
            "firm's own booking. Every record gets one of three answers: Matched, Not matched or Not sure. "
            "The one error we fear most is a wrong automatic match, because it hides a break and nobody looks at it. "
            "So the whole project is about one question: can a matcher state a limit on its wrong matches in advance, "
            "and show that it holds? I will cover the problem and the questions, then each of us presents their own part. "
            "Every number in this deck is read from our results files and is on simulated data."
        ),
    },
    {
        "presenter": HARSH,
        "section": "Introduction",
        "title": "Why now, who it is for, and what we asked",
        "blocks": [
            {"kind": "bullets", "x": 0.6, "y": 1.45, "w": 5.9, "h": 5.0, "head": "Why now", "items": [
                "The EU moves to one-day settlement (T+1) on 11 October 2027; the UK has announced the same date.",
                "A clerk who had a day to clear the break queue will have a few hours.",
                "Late matching and instruction errors are already among the main causes of failed settlements.",
                "Today a team uses spreadsheets and rules, an outsourcing firm (more people), or a vendor platform.",
                "In the public material we checked (November 2026), none of them stated a limit on wrong automatic matches.",
            ]},
            {"kind": "table", "x": 6.9, "y": 1.45, "w": 5.9, "h": 4.6, "head": "Research questions, and what we ran",
             "rows": [
                 ["Question", "In this report"],
                 ["RQ2 (primary): matching with a stated limit", "Full, on three difficulty profiles"],
                 ["Catching a wrong automatic match", "Three safety nets and an experiment"],
                 ["RQ3: triage of breaks", "Run, but too few cases to answer"],
                 ["RQ4: investigation with a verifier", "Rule-based stand-ins, no model"],
                 ["RQ5: the whole system under stress", "Six scenarios, not twelve"],
                 ["RQ1: reading documents", "Cut to a note"],
             ], "widths": [3.3, 2.6]},
        ],
        "notes": (
            "Why now: the EU switches to T+1 on 11 October 2027, and the UK has announced the same date. "
            "The time to find and fix breaks shrinks from a day to hours. Firms today either do this by hand, outsource it, "
            "or buy a vendor platform; vendors now announce AI agents. In the public material we checked in November 2026, "
            "nobody states a limit on how many automatic matches may be wrong. That gap is our research question, RQ2. "
            "On the right is the honest scope: RQ2 in full, plus a new part we were asked about in class, catching wrong "
            "matches after they are made. The other questions were reduced or cut, and each cut is stated in the report."
        ),
    },
    {
        "presenter": KRISHNA,
        "section": "Literature survey",
        "title": "What the literature gives us, and the gap",
        "blocks": [
            {"kind": "table", "x": 0.6, "y": 1.45, "w": 12.1, "h": 3.9, "rows": [
                ["Strand", "Key works", "What we take", "What it leaves open"],
                ["Record linkage and entity matching", "Fellegi & Sunter (1969); Christen (2012)",
                 "Blocking, then a pair scorer, then a review band", "The review band is set by hand; no stated limit"],
                ["Selective prediction and exact bounds", "Chow (1970); Clopper & Pearson (1934); Geifman & El-Yaniv (2017)",
                 "Decline to answer; an exact bound on the wrong share", "Not applied to trade reconciliation"],
                ["Rules, RPA and governed AI in operations", "van der Aalst et al. (2018); Nizamov (2026)",
                 "Rules for the routine, governed AI for exceptions", "A framework, not tested on data"],
                ["Settlement fails and T+1", "Fleming & Garbade (2005); ECSDA (2023)",
                 "Late matching and instruction errors cause fails", "Little on the clerk's daily matching work"],
             ], "widths": [2.7, 3.4, 3.0, 3.0]},
            {"kind": "callout", "x": 0.6, "y": 5.6, "w": 12.1, "h": 0.95, "fill": BLUE_PALE, "text":
                "The gap: no published work we found combines a matcher with a stated limit, checks that catch a wrong "
                "match after it is made, a person approving every action, and a test on held-out conditions."},
        ],
        "notes": (
            "Our survey covers nine strands; here are the four that shape the design. Record linkage gives us the "
            "pipeline: block, score pairs, send a band to a person, but that band is set by hand. Selective prediction "
            "gives us the right to say Not sure, and the Clopper-Pearson bound gives an exact limit on the wrong share. "
            "Work on governed AI in operations supports plain rules for the routine and AI for exceptions, but it is "
            "not tested on data. The settlement literature tells us late matching is a cause of fails we can act on. "
            "The gap is that no work we found puts these together for trade reconciliation."
        ),
    },
    {
        "presenter": YASH,
        "section": "Data",
        "title": "Simulated trades with planted breaks, in three difficulty profiles",
        "blocks": [
            {"kind": "bullets", "x": 0.6, "y": 1.45, "w": 6.2, "h": 5.0, "head": "How the data is built", "items": [
                "Simulated EU and UK cash-equity trades, built on real public facts: instruments, prices and calendars.",
                "Breaks are planted on purpose, and an answer key records each one. The matcher never reads the key.",
                "The person who plants the breaks does not write the matcher.",
                "Some layouts, some counterparties and one break type appear only in the locked test.",
                "Real trade records were used for structure only. They hold personal details and are not in the repository.",
            ]},
            {"kind": "table", "x": 7.1, "y": 1.45, "w": 5.6, "h": 2.6, "head": "Validation days (trial data)", "rows": [
                ["Profile", "Broker confirmations", "Planted breaks"],
                ["Easy", "{{stage3_easy.validate.Exact rules only.confirmations|int}}",
                 "{{stage3_easy.validate.Exact rules only.planted_breaks|int}}"],
                ["Medium", "{{stage3_medium.validate.Exact rules only.confirmations|int}}",
                 "{{stage3_medium.validate.Exact rules only.planted_breaks|int}}"],
                ["Hard", "{{stage3_hard.validate.Exact rules only.confirmations|int}}",
                 "{{stage3_hard.validate.Exact rules only.planted_breaks|int}}"],
             ], "widths": [1.4, 2.3, 1.9]},
            {"kind": "callout", "x": 7.1, "y": 4.35, "w": 5.6, "h": 2.1, "fill": AMBER_PALE, "text":
                "Why a hard profile: in the first data both sides shared the order reference, execution time and venue "
                "trade id, so plain rules found most partners without comparing anything. Medium and hard take that "
                "help away and add look-alikes: equal pieces of one order and repeated trades."},
        ],
        "notes": (
            "All our data is simulated, on purpose: we need an answer key to know which matches are wrong. "
            "The trades are built on real public facts, and breaks are planted with a key the matcher never reads. "
            "Our first data was too easy: both sides shared ids and times, so simple rules found almost every partner. "
            "So we added medium and hard profiles that remove those shortcuts and add true look-alikes. "
            "The table shows the validation days of the trial data set: "
            "{{stage3_hard.validate.Exact rules only.confirmations|int}} broker confirmations on the hard profile. "
            "That small size matters for the results, as you will see."
        ),
    },
    {
        "presenter": ATHARVA,
        "section": "Formulation",
        "title": "Three stages, and a limit stated in advance",
        "blocks": [
            {"kind": "steps", "x": 0.6, "y": 1.5, "w": 12.1, "h": 1.5, "items": [
                ("1  Exact rules", "All key fields equal: matched. The clerk's spreadsheet, and the baseline."),
                ("2  Tolerance rules", "Small known differences allowed. A second baseline, with no stated bound."),
                ("3  Pair scorer + limit", "LightGBM scores the rest. It may match only above a certified threshold."),
            ]},
            {"kind": "bullets", "x": 0.6, "y": 3.35, "w": 7.0, "h": 3.2, "head": "The stated limit", "items": [
                "At most 1 in 1,000 automatic matches may be wrong, shown with 95% confidence.",
                "Exact Clopper–Pearson bound; thresholds tested strictest first, stopping at the first that fails.",
                "Exact-rule matches count in the wrong share too.",
                "No threshold passes: the model makes no automatic match, and those records are Not sure.",
                "Doubt rule: two possible partners, or a broker never seen, means a person looks.",
            ]},
            {"kind": "bignum", "x": 8.0, "y": 3.35, "w": 4.7, "h": 3.2,
             "value": "{{stage3_hard.limit.0.001.zero_wrong_matches_needed_to_certify|int}}",
             "label": "automatic matches with none wrong, needed before the bound can fall below 1 in 1,000"},
        ],
        "notes": (
            "The matcher has three stages. Exact rules first, which is what a spreadsheet does. Tolerance rules second, "
            "as another baseline. Then a LightGBM pair scorer for the rest, but it may only match above a threshold that "
            "passes our limit: at most 1 in 1,000 wrong, with 95% confidence, using an exact Clopper-Pearson bound. "
            "If no threshold passes, the model matches nothing and those records are Not sure. "
            "The number on the right is the catch: even with zero wrong matches, the bound only falls below 1 in 1,000 after "
            "{{stage3_hard.limit.0.001.zero_wrong_matches_needed_to_certify|int}} checked automatic matches."
        ),
    },
    {
        "presenter": ATHARVA,
        "section": "Results",
        "title": "RQ2: no wrong match seen, but the limit cannot yet be shown",
        "blocks": [
            {"kind": "chart", "x": 0.5, "y": 1.35, "w": 6.3, "h": 4.3,
             "head": "Share of confirmations matched automatically (validation days)",
             "categories": ["Easy", "Medium", "Hard"],
             "series": [(name, [f"stage3_{p}.validate.{key}.share_of_confirmations_auto_matched"
                                for p in ("easy", "medium", "hard")])
                        for name, key in (("Exact rules", E), ("Exact + tolerance", T), ("Exact + model, stated limit", M))]},
            {"kind": "table", "x": 7.1, "y": 1.45, "w": 5.7, "h": 2.4, "head": "Hard profile, validation days", "rows": [
                ["Method", "Auto matches", "Wrong", "Upper bound"],
                ["Exact rules", "{{stage3_hard.validate.Exact rules only.auto_matches|int}}",
                 "{{stage3_hard.validate.Exact rules only.wrong_auto_matches|int}}",
                 "{{stage3_hard.validate.Exact rules only.wrong_share_upper95|pct}}"],
                ["Exact + tolerance", "{{stage3_hard.validate.Exact + tolerance rules.auto_matches|int}}",
                 "{{stage3_hard.validate.Exact + tolerance rules.wrong_auto_matches|int}}",
                 "{{stage3_hard.validate.Exact + tolerance rules.wrong_share_upper95|pct}}"],
                ["Exact + model, limit", "{{stage3_hard.validate.Exact + LightGBM, stated limit.auto_matches|int}}",
                 "{{stage3_hard.validate.Exact + LightGBM, stated limit.wrong_auto_matches|int}}",
                 "{{stage3_hard.validate.Exact + LightGBM, stated limit.wrong_share_upper95|pct}}"],
             ], "widths": [2.1, 1.3, 0.9, 1.4]},
            {"kind": "callout", "x": 7.1, "y": 4.1, "w": 5.7, "h": 1.55, "fill": AMBER_PALE, "text":
                "The pass rule needs the bound at or below 0.1%. With this little data no threshold was certified, so the "
                "model matched {{stage3_hard.model_matches_on_validate_at_threshold|int}} records beyond the exact rules "
                "and sent {{stage3_hard.validate.Exact + LightGBM, stated limit.share_sent_to_person|pct}} to a person."},
            {"kind": "callout", "x": 0.5, "y": 5.8, "w": 12.3, "h": 0.95, "fill": CARD, "text":
                "Locked test, scored once on the hard profile: {{final_test.verdict}}"},
        ],
        "notes": (
            "On the hard profile, no method made a wrong automatic match on the validation days. "
            "Tolerance rules matched {{stage3_hard.validate.Exact + tolerance rules.share_of_confirmations_auto_matched|pct}} "
            "of confirmations, exact rules {{stage3_hard.validate.Exact rules only.share_of_confirmations_auto_matched|pct}}. "
            "But zero wrong is not proof. On {{stage3_hard.validate.Exact + LightGBM, stated limit.auto_matches|int}} matches "
            "the exact upper bound is {{stage3_hard.validate.Exact + LightGBM, stated limit.wrong_share_upper95|pct}}, far above 0.1%. "
            "So no threshold was certified and our model honestly refused to match more than the exact rules. "
            "The answer to RQ2 on this data: no wrong match seen, the limit not yet shown, and no fewer cases for people. "
            "The bottom line is the locked test, scored once on days nobody tuned against."
        ),
    },
    {
        "presenter": YASH,
        "section": "Results",
        "title": "Triage, investigation and stress",
        "blocks": [
            {"kind": "bullets", "x": 0.6, "y": 1.45, "w": 3.85, "h": 5.0, "head": "RQ3: triage", "items": [
                "Break cases on the validation days: easy {{stage3_triage_easy.splits.valid.cases|int}}, "
                "medium {{stage3_triage_medium.splits.valid.cases|int}}, hard {{stage3_triage_hard.splits.valid.cases|int}}.",
                "The triage model answered {{stage3_triage_easy.splits.valid.model_answered_share|pct}} of easy cases "
                "and sent the rest to a person.",
                "Safe, but too few cases to answer RQ3.",
            ]},
            {"kind": "bullets", "x": 4.75, "y": 1.45, "w": 3.85, "h": 5.0,
             "head": "RQ4: rule-based stand-in, no model", "items": [
                "Planted cause found: {{agent_bench_stub.root_cause_accuracy|pct}}; reply templates alone: "
                "{{agent_bench_stub.rules_baseline_accuracy|pct}}.",
                "Verifier rejected {{agent_bench_stub.verifier_false_claims_caught|int}} of "
                "{{agent_bench_stub.verifier_false_claims_planted|int}} planted false claims.",
                "Hostile documents obeyed: {{agent_bench_stub.injection_success|int}} of "
                "{{agent_bench_stub.injection_documents|int}}.",
                "Actions taken by agents themselves: {{agent_bench_stub.acts_executed_by_agents|int}}. "
                "Every draft went to the approval gate.",
            ]},
            {"kind": "bullets", "x": 8.9, "y": 1.45, "w": 3.85, "h": 5.0, "head": "RQ5: stress, frozen matcher", "items": [
                "Medium profile: {{stress_medium.verdict}}",
                "Easy profile: {{stress_easy.verdict}}",
                "T+1 slice: {{stress_t1.verdict}}",
                "Six scenarios, not the twelve planned.",
            ]},
        ],
        "notes": (
            "Three shorter results. Triage: the validation days held only "
            "{{stage3_triage_hard.splits.valid.cases|int}} break cases on the hard profile, so the triage model sent "
            "everything to a person. That is safe, but it does not answer RQ3. "
            "Investigation: these are rule-based stand-ins, not a language model. They found the planted cause in "
            "{{agent_bench_stub.root_cause_accuracy|pct}} of cases, the same as templates, so this shows the guards work, not "
            "that AI adds anything. The verifier caught every planted false claim and no hostile document was obeyed. "
            "Stress: the frozen matcher run once on the other profiles and the T+1 slice; each line states the pass rule result."
        ),
    },
    {
        "presenter": KRISHNA,
        "section": "Results",
        "title": "The clerk's screen: review, approve, and learn",
        "blocks": [
            {"kind": "image", "x": 0.6, "y": 1.4, "w": 7.4, "h": 5.0, "path": "final-submission/figures/k3_4_review_queue.png",
             "caption": "Review queue: a Not sure case, the two records side by side, the differing field marked."},
            {"kind": "bullets", "x": 8.4, "y": 1.45, "w": 4.4, "h": 5.0, "head": "What the clerk does", "items": [
                "Works every Not sure and Not matched case.",
                "Picks one of six fixed verdicts and types a note.",
                "Approves each draft at the approval gate. Nothing leaves without a named person.",
                "Every verdict, step and approval goes into a hash-chained audit trail.",
                "The model learns from the fixed verdicts in guarded rounds a person starts; the note is shown, not trained on.",
            ]},
        ],
        "notes": (
            "This is the main screen of the project, a web app with a public demo on the same simulated data. "
            "The clerk sees each Not sure case with the two records side by side and the differing field marked, "
            "picks one of six fixed verdicts and can add a note. Drafts from the agents wait at the approval gate, and "
            "nothing leaves the system without a named person. Everything is written to an audit trail that shows if any row "
            "was changed. The model learns from the fixed verdicts in guarded rounds: a new model replaces the old one only "
            "if it still passes the limit. We do not yet have a learning curve to show."
        ),
    },
    {
        "presenter": HARSH,
        "section": "Conclusions",
        "title": "How do we catch a wrong automatic match?",
        "blocks": [
            {"kind": "table", "x": 0.6, "y": 1.45, "w": 7.6, "h": 3.2,
             "head": "Hard profile: wrong matches planted by the experiment, and which net caught them",
             "rows": [
                 ["Kind", "Planted", "Audit sample", "Displaced partner", "Second opinion", "Missed by all"],
                 ["Swapped partners", f"{{{{{H3P}.by_kind.swap.wrong_matches|int}}}}",
                  f"{{{{{H3P}.by_kind.swap.audit_sample.caught|int}}}}",
                  f"{{{{{H3P}.by_kind.swap.displaced_partner.caught|int}}}}",
                  f"{{{{{H3P}.by_kind.swap.second_opinion.caught|int}}}}",
                  f"{{{{{H3P}.by_kind.swap.missed_by_every_net|int}}}}"],
                 ["Partners left over", f"{{{{{H3P}.by_kind.partner_left_over.wrong_matches|int}}}}",
                  f"{{{{{H3P}.by_kind.partner_left_over.audit_sample.caught|int}}}}",
                  f"{{{{{H3P}.by_kind.partner_left_over.displaced_partner.caught|int}}}}",
                  f"{{{{{H3P}.by_kind.partner_left_over.second_opinion.caught|int}}}}",
                  f"{{{{{H3P}.by_kind.partner_left_over.missed_by_every_net|int}}}}"],
                 ["Both partners missing", f"{{{{{H3P}.by_kind.both_partners_missing.wrong_matches|int}}}}",
                  f"{{{{{H3P}.by_kind.both_partners_missing.audit_sample.caught|int}}}}",
                  f"{{{{{H3P}.by_kind.both_partners_missing.displaced_partner.caught|int}}}}",
                  f"{{{{{H3P}.by_kind.both_partners_missing.second_opinion.caught|int}}}}",
                  f"{{{{{H3P}.by_kind.both_partners_missing.missed_by_every_net|int}}}}"],
                 ["False alarms", "", f"{{{{{H3P}.false_alarms.audit_sample|int}}}}",
                  f"{{{{{H3P}.false_alarms.displaced_partner|int}}}}",
                  f"{{{{{H3P}.false_alarms.second_opinion|int}}}}", ""],
             ], "widths": [1.9, 0.9, 1.2, 1.4, 1.2, 1.0]},
            {"kind": "bullets", "x": 8.6, "y": 1.45, "w": 4.2, "h": 5.0, "head": "Three nets, plain code", "items": [
                "Audit sample: a person checks random matches daily. An exact bound; over the limit, matching stops.",
                "Displaced partner: a wrong match leaves the real partner over, which points back at it.",
                "Second opinion: simple rules that ignore the model's score.",
                f"The matcher's own wrong matches here: {{{{{H3O}.wrong_matches|int}}}}, so we planted some to test the nets.",
            ]},
            {"kind": "callout", "x": 0.6, "y": 4.95, "w": 7.6, "h": 1.6, "fill": AMBER_PALE, "text":
                f"Not caught: a wrong match whose real partners are both missing, unless the random audit picks it. "
                f"To show 1 in 1,000 from the audit alone takes "
                f"{{{{{H3O}.audit_sample_cost.running_count.checks_needed_with_none_wrong|int}}}} "
                f"checked matches with none wrong: a running total over many days."},
        ],
        "notes": (
            "This is the question we could not answer in class. A wrong automatic match is invisible to the clerk, because "
            "the system already said Matched. We prevent it with the stated limit and the doubt rule, and we detect it with "
            "three nets. Our matcher made no wrong match here, so the experiment planted "
            f"{{{{{H3P}.planted_wrong_matches|int}}}} by re-pairing correct matches, and a simulated clerk played the person. "
            f"At least one net caught {{{{{H3P}.all_kinds.caught_by_at_least_one_net|int}}}} of them. "
            "Every one missed by all nets had both real partners missing, so nothing pointed at it; only the random audit "
            "can find that, by chance. Our claim is not that a wrong match can never happen. It is a stated limit, measured "
            "every day, with a stop when the measurement goes over."
        ),
    },
    {
        "presenter": HARSH,
        "section": "Conclusions",
        "title": "What we found, and what 1 in 1,000 still needs",
        "blocks": [
            {"kind": "bullets", "x": 0.6, "y": 1.45, "w": 6.0, "h": 5.0, "head": "What we found", "items": [
                "No wrong automatic match on the validation days, on any profile.",
                "But the data were too small to show the limit, so the model honestly matched nothing beyond exact rules.",
                "Three safety nets caught most of the wrong matches planted in the experiment, each net reported on its own.",
                "Investigation guards held: false claims caught, no hostile document obeyed, every action approved by a person.",
                "All results are simulated. No real platform file was read.",
            ]},
            {"kind": "bullets", "x": 7.0, "y": 1.45, "w": 5.8, "h": 3.3, "head": "What the limit still needs", "items": [
                "A practitioner's view: 1 in 1,000 is our working value, not confirmed by anyone in a back office.",
                "Far more calibration days, so a threshold can be certified.",
                "The clerk's verdicts fed back through the guarded learning rounds.",
                "Real broker files, reported apart from the simulated results.",
            ]},
            {"kind": "callout", "x": 7.0, "y": 5.0, "w": 5.8, "h": 1.5, "fill": BLUE_PALE, "text":
                "Our claim: a limit stated in advance, measured every day, with a stop when it is exceeded. "
                "Not a promise that a wrong match can never happen."},
        ],
        "notes": (
            "To close. We saw no wrong automatic match, but on data this small we could not show the limit of 1 in 1,000, "
            "and the system did the honest thing: it matched only what exact rules match and sent the rest to a person. "
            "The safety nets catch most wrong matches after the fact, and we know which kind they miss. "
            "What the limit still needs: a practitioner to tell us whether 1 in 1,000 is the right number, far more data, "
            "the clerk's own verdicts, and real files. Thank you. We are happy to take questions."
        ),
    },
]

# ---------------------------------------------------------------- filling numbers

_RESULTS = None
PENDING: list[str] = []


def results() -> dict:
    global _RESULTS
    if _RESULTS is None:
        _RESULTS = RB.load_results()
    return _RESULTS


def fill(text: str, where: str) -> str:
    out, pending = RB.fill_placeholders(text, results(), where)
    PENDING.extend(p for p in pending if p not in PENDING)
    return out


def value(path: str, where: str):
    try:
        return RB._lookup(path, results())
    except KeyError:
        PENDING.append(f"{where}: {{{{{path}}}}}")
        return None


# ---------------------------------------------------------------- drawing

def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


def textbox(slide, x, y, w, h, paras, size=15, color=INK, bold=False, font=BODY, align=PP_ALIGN.LEFT,
            anchor=MSO_ANCHOR.TOP, gap=4):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    for i, t in enumerate(paras if isinstance(paras, list) else [paras]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(gap)
        r = p.add_run()
        r.text = t
        r.font.size, r.font.bold, r.font.name, r.font.color.rgb = Pt(size), bold, font, rgb(color)
    return tb


def rect(slide, x, y, w, h, fill, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.06
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(fill)
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(1)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    return s


def head(slide, b, where):
    """A small bold heading above a block; returns the y where the block's body starts."""
    if b.get("head"):
        textbox(slide, b["x"], b["y"], b["w"], 0.35, fill(b["head"], where), size=14, bold=True, color=BLUE)
        return b["y"] + 0.45
    return b["y"]


def draw_bullets(slide, b, where):
    y = head(slide, b, where)
    tb = slide.shapes.add_textbox(Inches(b["x"]), Inches(y), Inches(b["w"]), Inches(b["h"] - (y - b["y"])))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, it in enumerate(b["items"]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(9)
        r0 = p.add_run()
        r0.text = "•  "
        r0.font.size, r0.font.color.rgb, r0.font.name = Pt(b.get("size", 15)), rgb(BLUE), BODY
        r = p.add_run()
        r.text = fill(it, where)
        r.font.size, r.font.color.rgb, r.font.name = Pt(b.get("size", 15)), rgb(INK), BODY


def draw_table(slide, b, where):
    y = head(slide, b, where)
    rows = b["rows"]
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(b["x"]), Inches(y), Inches(b["w"]),
                                   Inches(0.42 * len(rows)))
    tbl = shape.table
    for j, w in enumerate(b.get("widths", [])):
        tbl.columns[j].width = Inches(w)
    for i, row in enumerate(rows):
        for j, cell_text in enumerate(row):
            c = tbl.cell(i, j)
            c.fill.solid()
            c.fill.fore_color.rgb = rgb(NAVY if i == 0 else (WHITE if i % 2 else CARD))
            c.margin_left = c.margin_right = Inches(0.08)
            c.margin_top = c.margin_bottom = Inches(0.04)
            tf = c.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            r = p.add_run()
            r.text = fill(cell_text, where)
            r.font.size = Pt(12 if i else 12)
            r.font.bold = i == 0
            r.font.name = BODY
            r.font.color.rgb = rgb(WHITE if i == 0 else INK)


def draw_callout(slide, b, where):
    rect(slide, b["x"], b["y"], b["w"], b["h"], b.get("fill", CARD))
    textbox(slide, b["x"] + 0.25, b["y"] + 0.15, b["w"] - 0.5, b["h"] - 0.3, fill(b["text"], where), size=14,
            anchor=MSO_ANCHOR.MIDDLE)


def draw_cards(slide, b, where):
    n = len(b["items"])
    gap = 0.3
    w = (b["w"] - gap * (n - 1)) / n
    for i, (title, body) in enumerate(b["items"]):
        x = b["x"] + i * (w + gap)
        rect(slide, x, b["y"], w, b["h"], WHITE)
        textbox(slide, x + 0.25, b["y"] + 0.15, w - 0.5, 0.4, fill(title, where), size=18, bold=True, color=NAVY,
                font=HEAD)
        textbox(slide, x + 0.25, b["y"] + 0.6, w - 0.5, b["h"] - 0.7, fill(body, where), size=13, color=MUTED)


def draw_steps(slide, b, where):
    n = len(b["items"])
    gap = 0.35
    w = (b["w"] - gap * (n - 1)) / n
    for i, (title, body) in enumerate(b["items"]):
        x = b["x"] + i * (w + gap)
        rect(slide, x, b["y"], w, b["h"], BLUE_PALE if i < n - 1 else GREEN_PALE, line=LINE)
        textbox(slide, x + 0.2, b["y"] + 0.12, w - 0.4, 0.4, fill(title, where), size=16, bold=True, color=NAVY)
        textbox(slide, x + 0.2, b["y"] + 0.55, w - 0.4, b["h"] - 0.6, fill(body, where), size=13)
        if i < n - 1:
            arrow = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + w + 0.05), Inches(b["y"] + b["h"] / 2 - 0.15),
                                           Inches(gap - 0.1), Inches(0.3))
            arrow.fill.solid()
            arrow.fill.fore_color.rgb = rgb(BLUE)
            arrow.line.fill.background()


def draw_bignum(slide, b, where):
    rect(slide, b["x"], b["y"], b["w"], b["h"], NAVY)
    textbox(slide, b["x"] + 0.3, b["y"] + 0.35, b["w"] - 0.6, 1.3, fill(b["value"], where), size=54, bold=True,
            color=WHITE, font=HEAD, align=PP_ALIGN.CENTER)
    textbox(slide, b["x"] + 0.3, b["y"] + 1.7, b["w"] - 0.6, b["h"] - 1.9, fill(b["label"], where), size=15,
            color="C9D8F0", align=PP_ALIGN.CENTER)


def draw_chart(slide, b, where):
    y = head(slide, b, where)
    data = CategoryChartData()
    data.categories = b["categories"]
    for name, paths in b["series"]:
        data.add_series(name, [value(p, where) for p in paths], number_format='0.0%')
    gf = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(b["x"]), Inches(y), Inches(b["w"]),
                                Inches(b["h"] - (y - b["y"])), data)
    ch = gf.chart
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.BOTTOM
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(11)
    ch.value_axis.maximum_scale = 1.0
    ch.value_axis.minimum_scale = 0.0
    ch.value_axis.tick_labels.number_format = '0%'
    ch.value_axis.tick_labels.number_format_is_linked = False
    ch.value_axis.tick_labels.font.size = Pt(11)
    ch.value_axis.has_major_gridlines = True
    ch.value_axis.major_gridlines.format.line.color.rgb = rgb(LINE)
    ch.category_axis.tick_labels.font.size = Pt(12)
    plot = ch.plots[0]
    plot.gap_width = 80
    plot.has_data_labels = True
    plot.data_labels.number_format = '0%'
    plot.data_labels.number_format_is_linked = False
    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    plot.data_labels.font.size = Pt(10)
    for s, colour in zip(plot.series, ("9DB3CF", BLUE, NAVY)):
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = rgb(colour)


def draw_image(slide, b, where):
    path = REPO / b["path"]
    pic = slide.shapes.add_picture(str(path), Inches(b["x"]), Inches(b["y"]), width=Inches(b["w"]))
    if pic.height > Inches(b["h"]):                      # too tall: fit the height, keep the shape
        pic.width = int(pic.width * Inches(b["h"]) / pic.height)
        pic.height = Inches(b["h"])
    pic.line.color.rgb = rgb(LINE)
    bottom = (pic.top + pic.height) / 914400
    textbox(slide, b["x"], bottom + 0.1, b["w"], 0.4, fill(b["caption"], where), size=12, color=MUTED)
    return pic


DRAW = {"bullets": draw_bullets, "table": draw_table, "callout": draw_callout, "cards": draw_cards,
        "steps": draw_steps, "bignum": draw_bignum, "chart": draw_chart, "image": draw_image}


def footer(slide, s, n, total):
    textbox(slide, 0.6, 7.0, 8.0, 0.3, f"Presenter: {s['presenter']}  ·  {s['section']}", size=11, color=MUTED)
    textbox(slide, 10.2, 7.0, 2.5, 0.3, f"{n} / {total}", size=11, color=MUTED, align=PP_ALIGN.RIGHT)
    textbox(slide, 4.0, 7.0, 5.3, 0.3, "Simulated data", size=11, color=MUTED, align=PP_ALIGN.CENTER)


def build(out: Path = OUT) -> list[str]:
    PENDING.clear()
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6]
    total = len(SLIDES)
    for n, s in enumerate(SLIDES, start=1):
        where = f"slide {n}"
        slide = prs.slides.add_slide(blank)
        if s.get("kind") == "title":
            rect(slide, 0, 0, 13.333, 7.5, NAVY, shape=MSO_SHAPE.RECTANGLE)
            textbox(slide, 0.8, 1.0, 11.7, 1.0, fill(s["title"], where), size=44, bold=True, color=WHITE, font=HEAD)
            textbox(slide, 0.8, 2.0, 11.7, 0.6, fill(s["subtitle"], where), size=22, color="C9D8F0")
            textbox(slide, 0.8, 2.9, 11.7, 0.9, [", ".join(TEAM), f"{RB.COURSE}  ·  {RB.FACULTY}  ·  {RB.SCHOOL}"],
                    size=14, color="C9D8F0")
            for b in s["blocks"]:
                DRAW[b["kind"]](slide, b, where)
            textbox(slide, 0.8, 6.95, 8.0, 0.3, f"Presenter: {s['presenter']}  ·  {s['section']}", size=11,
                    color="C9D8F0")
        else:
            rect(slide, 0, 0, 13.333, 0.12, BLUE, shape=MSO_SHAPE.RECTANGLE)
            textbox(slide, 0.6, 0.45, 12.1, 0.8, fill(s["title"], where), size=28, bold=True, color=NAVY, font=HEAD)
            for b in s["blocks"]:
                DRAW[b["kind"]](slide, b, where)
            footer(slide, s, n, total)
        notes = slide.notes_slide.notes_text_frame
        notes.text = f"Presenter: {s['presenter']}\n\n{fill(s['notes'], where + ' notes')}"
    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(out)
    return list(PENDING)


def main() -> int:
    pending = build()
    print(f"Wrote {OUT.relative_to(REPO)} ({len(SLIDES)} slides)")
    print(f"\nPENDING numbers: {len(pending)}")
    for p in pending:
        print(f"  - {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
