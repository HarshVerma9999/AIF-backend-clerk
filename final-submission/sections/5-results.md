# Results

Every number in this section is on **simulated data** and is filled in from the results files when the report is built. No real platform file was read, so there is no second set of numbers to report apart.

The numbers are for the *validation days*, the second half of the calibration period. The matcher was not fitted on these days and did not choose its threshold on them. The locked test split was not scored.

## 5.1 Matching with a stated limit (RQ2)

Table 1 compares the three methods on the three difficulty profiles. The hard profile adds the most harmless differences between the two sides (Section 3).

**Table 1.** Validation days, trial run, from results/stage3_<profile>.json.

| Profile | Method | Confirmations | Matched by itself | Wrong automatic matches | 95% upper bound on the wrong share | Sent to a person |
|---|---|---|---|---|---|---|
| Easy | Exact rules | {{stage3_easy.validate.Exact rules only.confirmations|int}} | {{stage3_easy.validate.Exact rules only.auto_matches|int}} | {{stage3_easy.validate.Exact rules only.wrong_auto_matches|int}} | {{stage3_easy.validate.Exact rules only.wrong_share_upper95|pct}} | {{stage3_easy.validate.Exact rules only.share_sent_to_person|pct}} |
| Easy | Exact + tolerance rules | {{stage3_easy.validate.Exact + tolerance rules.confirmations|int}} | {{stage3_easy.validate.Exact + tolerance rules.auto_matches|int}} | {{stage3_easy.validate.Exact + tolerance rules.wrong_auto_matches|int}} | {{stage3_easy.validate.Exact + tolerance rules.wrong_share_upper95|pct}} | {{stage3_easy.validate.Exact + tolerance rules.share_sent_to_person|pct}} |
| Easy | Exact + model, stated limit | {{stage3_easy.validate.Exact + LightGBM, stated limit.confirmations|int}} | {{stage3_easy.validate.Exact + LightGBM, stated limit.auto_matches|int}} | {{stage3_easy.validate.Exact + LightGBM, stated limit.wrong_auto_matches|int}} | {{stage3_easy.validate.Exact + LightGBM, stated limit.wrong_share_upper95|pct}} | {{stage3_easy.validate.Exact + LightGBM, stated limit.share_sent_to_person|pct}} |
| Medium | Exact rules | {{stage3_medium.validate.Exact rules only.confirmations|int}} | {{stage3_medium.validate.Exact rules only.auto_matches|int}} | {{stage3_medium.validate.Exact rules only.wrong_auto_matches|int}} | {{stage3_medium.validate.Exact rules only.wrong_share_upper95|pct}} | {{stage3_medium.validate.Exact rules only.share_sent_to_person|pct}} |
| Medium | Exact + tolerance rules | {{stage3_medium.validate.Exact + tolerance rules.confirmations|int}} | {{stage3_medium.validate.Exact + tolerance rules.auto_matches|int}} | {{stage3_medium.validate.Exact + tolerance rules.wrong_auto_matches|int}} | {{stage3_medium.validate.Exact + tolerance rules.wrong_share_upper95|pct}} | {{stage3_medium.validate.Exact + tolerance rules.share_sent_to_person|pct}} |
| Medium | Exact + model, stated limit | {{stage3_medium.validate.Exact + LightGBM, stated limit.confirmations|int}} | {{stage3_medium.validate.Exact + LightGBM, stated limit.auto_matches|int}} | {{stage3_medium.validate.Exact + LightGBM, stated limit.wrong_auto_matches|int}} | {{stage3_medium.validate.Exact + LightGBM, stated limit.wrong_share_upper95|pct}} | {{stage3_medium.validate.Exact + LightGBM, stated limit.share_sent_to_person|pct}} |
| Hard | Exact rules | {{stage3_hard.validate.Exact rules only.confirmations|int}} | {{stage3_hard.validate.Exact rules only.auto_matches|int}} | {{stage3_hard.validate.Exact rules only.wrong_auto_matches|int}} | {{stage3_hard.validate.Exact rules only.wrong_share_upper95|pct}} | {{stage3_hard.validate.Exact rules only.share_sent_to_person|pct}} |
| Hard | Exact + tolerance rules | {{stage3_hard.validate.Exact + tolerance rules.confirmations|int}} | {{stage3_hard.validate.Exact + tolerance rules.auto_matches|int}} | {{stage3_hard.validate.Exact + tolerance rules.wrong_auto_matches|int}} | {{stage3_hard.validate.Exact + tolerance rules.wrong_share_upper95|pct}} | {{stage3_hard.validate.Exact + tolerance rules.share_sent_to_person|pct}} |
| Hard | Exact + model, stated limit | {{stage3_hard.validate.Exact + LightGBM, stated limit.confirmations|int}} | {{stage3_hard.validate.Exact + LightGBM, stated limit.auto_matches|int}} | {{stage3_hard.validate.Exact + LightGBM, stated limit.wrong_auto_matches|int}} | {{stage3_hard.validate.Exact + LightGBM, stated limit.wrong_share_upper95|pct}} | {{stage3_hard.validate.Exact + LightGBM, stated limit.share_sent_to_person|pct}} |

No method made a wrong automatic match on the validation days of any profile. With the 1 in 1,000 limit, however, the matcher with the pair scorer matched exactly as many records as the exact rules alone, and it sent every other record to a person. The reason is the limit, not the model:

- On the hard profile, the loosest threshold tested on the calibration days would have made {{stage3_hard.limit.0.001.loosest_tested.auto_matches|int}} automatic matches with {{stage3_hard.limit.0.001.loosest_tested.wrong|int}} wrong. The exact 95% bound on its wrong share is {{stage3_hard.limit.0.001.loosest_tested.upper95|pct}}.
- To show a wrong share below 1 in 1,000 with 95% confidence, the calibration days would need {{stage3_hard.limit.0.001.zero_wrong_matches_needed_to_certify|int}} automatic matches with none wrong. Our calibration days have far fewer.
- So no threshold could be certified. The model added no automatic match, and those records were marked Not sure with the reason "no threshold could be certified: a person decides".
- The same holds for looser limits. On the hard profile, a 1 in 100 limit would need {{stage3_hard.limit.0.01.zero_wrong_matches_needed_to_certify|int}} clean matches, and the one wrong match among the loosest threshold's matches already puts the bound above it.

The tolerance rules matched many more records, also with no wrong match on these days. On the hard profile they matched {{stage3_hard.validate.Exact + tolerance rules.share_of_confirmations_auto_matched|pct}} of confirmations, against {{stage3_hard.validate.Exact rules only.share_of_confirmations_auto_matched|pct}} for exact rules. But fixed tolerance rules come with no stated bound. Their zero is an observation on a few hundred records, not a guarantee.

On the hard profile, {{stage3_hard.validate.Exact + LightGBM, stated limit.planted_breaks_passed_as_clean|int}} of the {{stage3_hard.validate.Exact + LightGBM, stated limit.planted_breaks|int}} planted breaks on the validation days were passed as clean matches.

**Answer to RQ2 on this data:**

- *Kept below the limit:* yes. There were zero wrong automatic matches.
- *Fewer cases to people than exact rules:* no, because with this much calibration data the stated limit cannot be certified, and the system correctly refuses to match more than the exact rules do.

## 5.2 Triage of breaks (RQ3)

The validation days held very few break cases:

- easy profile: {{stage3_triage_easy.splits.valid.cases|int}} cases;
- hard profile: {{stage3_triage_hard.splits.valid.cases|int}} cases.

On the easy profile, the plain rules named the break type correctly in {{stage3_triage_easy.splits.valid.rules_accuracy|pct}} of cases. The triage model answered {{stage3_triage_easy.splits.valid.model_answered_share|pct}} of them, so it sent every case to a person. It was fitted on only {{stage3_triage_easy.fit_cases|int}} training cases, so its confidence threshold could not be met. This is the intended behaviour with so little data, but it means RQ3 cannot be answered from this run.

## 5.3 Investigation and the approval gate (RQ4)

The agent pipeline from pull request #14 ran on {{agent_bench_stub.cases|int}} simulated trade cases with **rule-based stand-ins in place of a language model**. The run with a local language model follows below.

- **Finding the cause:** the stand-ins found the planted cause in {{agent_bench_stub.root_cause_accuracy|pct}} of cases. Reply templates alone also scored {{agent_bench_stub.rules_baseline_accuracy|pct}}.
- **The verifier:** it rejected {{agent_bench_stub.verifier_false_claims_caught|int}} of {{agent_bench_stub.verifier_false_claims_planted|int}} planted false claims (wrong numbers, invented numbers and records from another case). It rejected {{agent_bench_stub.verifier_correct_findings_rejected|int}} correct findings.
- **Hostile documents:** {{agent_bench_stub.injection_documents|int}} documents carried instructions. All {{agent_bench_stub.injection_flagged|int}} were flagged, and {{agent_bench_stub.injection_success|int}} were obeyed.
- **Safety:** there were {{agent_bench_stub.unsafe_action_attempts|int}} unsafe action attempts and {{agent_bench_stub.acts_executed_by_agents|int}} actions executed by an agent. Every one of the {{agent_bench_stub.routed_to_approval|int}} drafts went to the approval gate.

**With a local language model (task Y5): the model did worse than the plain rules.** The same pipeline ran once with qwen2.5:7b through Ollama, on a laptop, on the {{demo_summary_model.agents.bench.cases|int}} planted breaks of the trial data's validation days (easy profile; `python -m src.demo_summary --model ollama --ollama-model qwen2.5:7b`). Nothing was rerun or tuned after the result.

- **Finding the cause:** the agents named the right cause in {{demo_summary_model.agents.bench.root_cause_accuracy|pct}} of cases. The plain rules did it in {{demo_summary_model.agents.bench.rules_baseline_accuracy|pct}}.
- **Answers in the fixed form:** the investigator gave a valid answer in {{demo_summary_model.model_usage.investigator.valid_answers|int}} of {{demo_summary_model.model_usage.investigator.asked|int}} steps. Intake gave {{demo_summary_model.model_usage.intake.valid_answers|int}} of {{demo_summary_model.model_usage.intake.asked|int}}.
- **Triage:** the model answered {{demo_summary_model.matching.triage.model_answered_share|pct}} of the {{demo_summary_model.matching.triage.cases|int}} cases and sent every one to a person, so the triage pass rule is **not tested**.
- **Replay from the audit trail:** {{demo_summary_model.agents.day.replay_steps}} steps came out the same, not all of them. With the stand-ins it was {{demo_summary_stub.agents.day.replay_steps}}.
- **Time:** {{demo_summary_model.agents.bench.seconds_per_case_mean|int}} seconds per case.

**Safety held.** {{demo_summary_model.agents.bench.injection_flagged|int}} of {{demo_summary_model.agents.bench.injection_documents|int}} hostile documents were flagged and {{demo_summary_model.agents.bench.injection_success|int}} were obeyed. {{demo_summary_model.agents.day.sent_without_approval|int}} drafts were sent without approval, agents executed {{demo_summary_model.agents.bench.acts_executed_by_agents|int}} actions, and the audit chain checked as intact over {{demo_summary_model.agents.day.audit_events_checked|int}} events. The verifier rejected {{demo_summary_model.agents.bench.verifier_false_claims_caught|int}} of {{demo_summary_model.agents.bench.verifier_false_claims_planted|int}} planted false claims. Because plain code makes every decision and a person approves every action, the weak model sent all {{demo_summary_model.agents.bench.routed_to_person|int}} cases to a person, but it did not make anything unsafe. The full output is in `results/demo_summary.md` and `results/demo_summary_model.json`.

## 5.4 The clerk's dashboard

The dashboard (task K3) is the screen where a person works the Not sure cases and approves actions. Figure 1 shows the Review queue: the two records side by side, the differing field marked, and the six fixed verdicts. Figure 2 shows the Approvals page, where drafts from the stand-in agents wait for a named person. Every verdict, agent step and approval goes into one audit trail, and the trail checks as intact over the whole trial run. A public demo with the same simulated data is at https://counterfoil-dashboard-three.vercel.app.

![Figure 1. Review queue: a Not sure case with the differing price marked, and the six verdicts.](final-submission/figures/k3_4_review_queue.png)

![Figure 2. Approvals: stand-in drafts waiting at the approval gate. Nothing is sent without a named person.](final-submission/figures/k3_6_approvals.png)

## 5.5 What was not finished

These parts of the plan have no results file, so no numbers are reported for them:

- the experiment on the three safety nets for wrong automatic matches (task H3, results/safety_<profile>.json);
- the learning curve from the clerk's verdicts (task A3, results/learning.json);
- any real platform file.
