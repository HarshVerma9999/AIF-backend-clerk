# Conclusions

The project asked whether a back-office clerk can be automated without hiding breaks. This section answers each research question from the results files only. Every number below is on simulated EU and UK cash-equity trades. Unless a sentence says otherwise, the numbers come from the validation days: the second half of the calibration split, which the matcher did not use to choose its threshold.

## RQ2: matching with a stated limit

The pass rule was fixed before any result: the observed share of wrong automatic matches **and** its exact 95% upper bound must both be at most 1 in 1,000.

On the validation days of the hard profile there were {{stage3_hard.validate.Exact + LightGBM, stated limit.confirmations|int}} broker confirmations. The matcher with the stated limit made {{stage3_hard.validate.Exact + LightGBM, stated limit.auto_matches|int}} automatic matches, and {{stage3_hard.validate.Exact + LightGBM, stated limit.wrong_auto_matches|int}} of them were wrong. The observed share is therefore zero. But the exact upper bound on so few matches is {{stage3_hard.validate.Exact + LightGBM, stated limit.wrong_share_upper95|pct}}, far above the limit of 0.1%. Under the pass rule the limit is **not shown to hold**. This does not mean it was broken; it means the data are too small to show it.

The same problem stopped the model from adding anything. To certify a threshold at 1 in 1,000, the calibration days would need {{stage3_hard.limit.0.001.zero_wrong_matches_needed_to_certify|int}} automatic matches with none wrong. The loosest threshold tested there made {{stage3_hard.limit.0.001.loosest_tested.auto_matches|int}} automatic matches with {{stage3_hard.limit.0.001.loosest_tested.wrong|int}} wrong. No threshold was certified, so the model matched {{stage3_hard.model_matches_on_validate_at_threshold|int}} records beyond the exact rules and sent the other {{stage3_hard.validate.Exact + LightGBM, stated limit.share_sent_to_person|pct}} of confirmations to a person as Not sure. That is the behaviour the design asks for: a system that matched more would be claiming a safety it could not show.

Tolerance rules matched {{stage3_hard.validate.Exact + tolerance rules.share_of_confirmations_auto_matched|pct}} of the same confirmations with {{stage3_hard.validate.Exact + tolerance rules.wrong_auto_matches|int}} wrong, against {{stage3_hard.validate.Exact rules only.share_of_confirmations_auto_matched|pct}} for exact rules. That is a strong observation, but fixed rules come with no stated bound, so it is not a guarantee.

**Answer to RQ2 on this data:**

- *Kept the wrong share within the stated limit:* no wrong automatic match was seen, but the bound could not be brought under 1 in 1,000, so the pass rule is not met.
- *Fewer cases to people than exact rules:* no. With this much calibration data, the honest system matches only what exact rules match.

**The locked test.** The frozen matcher is scored once on the hard profile's locked test days, which nobody could tune against. It made {{final_test.methods.model.auto_matches|int}} automatic matches, of which {{final_test.methods.model.wrong_auto_matches|int}} were wrong, with an upper bound of {{final_test.methods.model.wrong_share_upper95|pct}}. Against the pass rule: {{final_test.verdict}}.

## How do we catch a wrong automatic match?

This was the question asked in class. A wrong automatic match is the one error no clerk sees, because the system has already said Matched. Our answer has two parts.

**Prevention.** The stated limit with an exact bound; the doubt rule (two possible partners means Not sure); and a person for any broker the system has never seen.

**Detection after the match.** Three safety nets, all plain code:

1. **Audit sample.** Every day a person checks a random share of automatic matches. A running count gives an exact bound on the share that are wrong, and when the bound passes the limit an alarm stops automatic matching.
2. **Displaced-partner check.** A wrong match uses up a record that belongs to another trade, so that trade's real partner is left over. Each leftover record is compared with the matches already made.
3. **Second opinion.** Simple rules that do not use the model's score check each match. Where they disagree, a person looks.

On the hard profile the matcher itself made {{safety_hard.experiment.matcher_own_matches.wrong_matches|int}} wrong matches, so there was nothing for the nets to catch. To test them, the experiment planted {{safety_hard.experiment.planted_wrong_matches.planted_wrong_matches|int}} wrong matches among {{safety_hard.experiment.planted_wrong_matches.automatic_matches|int}} automatic matches, by re-pairing records the matcher had matched correctly. The simulated clerk from task Y2 played the person. Each net is reported on its own:

| Kind of wrong match | Planted | Audit sample caught | Displaced-partner caught | Second opinion caught | Missed by every net |
|---|---|---|---|---|---|
| Two matches swap partners | {{safety_hard.experiment.planted_wrong_matches.by_kind.swap.wrong_matches|int}} | {{safety_hard.experiment.planted_wrong_matches.by_kind.swap.audit_sample.caught|int}} | {{safety_hard.experiment.planted_wrong_matches.by_kind.swap.displaced_partner.caught|int}} | {{safety_hard.experiment.planted_wrong_matches.by_kind.swap.second_opinion.caught|int}} | {{safety_hard.experiment.planted_wrong_matches.by_kind.swap.missed_by_every_net|int}} |
| Real partners left over | {{safety_hard.experiment.planted_wrong_matches.by_kind.partner_left_over.wrong_matches|int}} | {{safety_hard.experiment.planted_wrong_matches.by_kind.partner_left_over.audit_sample.caught|int}} | {{safety_hard.experiment.planted_wrong_matches.by_kind.partner_left_over.displaced_partner.caught|int}} | {{safety_hard.experiment.planted_wrong_matches.by_kind.partner_left_over.second_opinion.caught|int}} | {{safety_hard.experiment.planted_wrong_matches.by_kind.partner_left_over.missed_by_every_net|int}} |
| Both real partners missing | {{safety_hard.experiment.planted_wrong_matches.by_kind.both_partners_missing.wrong_matches|int}} | {{safety_hard.experiment.planted_wrong_matches.by_kind.both_partners_missing.audit_sample.caught|int}} | {{safety_hard.experiment.planted_wrong_matches.by_kind.both_partners_missing.displaced_partner.caught|int}} | {{safety_hard.experiment.planted_wrong_matches.by_kind.both_partners_missing.second_opinion.caught|int}} | {{safety_hard.experiment.planted_wrong_matches.by_kind.both_partners_missing.missed_by_every_net|int}} |
| All kinds | {{safety_hard.experiment.planted_wrong_matches.all_kinds.wrong_matches|int}} | {{safety_hard.experiment.planted_wrong_matches.all_kinds.audit_sample.caught|int}} | {{safety_hard.experiment.planted_wrong_matches.all_kinds.displaced_partner.caught|int}} | {{safety_hard.experiment.planted_wrong_matches.all_kinds.second_opinion.caught|int}} | {{safety_hard.experiment.planted_wrong_matches.all_kinds.missed_by_every_net|int}} |

At least one net caught {{safety_hard.experiment.planted_wrong_matches.all_kinds.caught_by_at_least_one_net|int}} of the {{safety_hard.experiment.planted_wrong_matches.all_kinds.wrong_matches|int}}. The displaced-partner check and the second opinion sent no right match to a person for nothing ({{safety_hard.experiment.planted_wrong_matches.false_alarms.displaced_partner|int}} and {{safety_hard.experiment.planted_wrong_matches.false_alarms.second_opinion|int}} false alarms). The audit sample checks right matches by design: {{safety_hard.experiment.planted_wrong_matches.false_alarms.audit_sample|int}} of its picks were right matches. Its running count raised the alarm on {{safety_hard.experiment.planted_wrong_matches.audit_sample_cost.running_count.alarm_day}}, and automatic matching would have stopped that day. The easy and medium profiles gave the same picture: at least one net caught {{safety_easy.experiment.planted_wrong_matches.all_kinds.caught_by_at_least_one_net|int}} and {{safety_medium.experiment.planted_wrong_matches.all_kinds.caught_by_at_least_one_net|int}} of {{safety_easy.experiment.planted_wrong_matches.all_kinds.wrong_matches|int}}.

**What the nets cannot catch.** Every wrong match that no net found was of one kind: both real partners were missing from the data, so no leftover record pointed at the match, and the random audit did not pick it. Only chance finds such a match. In real use, later events such as a failed settlement or a cash statement that does not add up would be a fourth net; we name it but did not build it.

**What the audit sample costs.** On the hard profile it asked for {{safety_hard.experiment.matcher_own_matches.audit_sample_cost.checks_a_day_mean}} checks a day on average and at most {{safety_hard.experiment.matcher_own_matches.audit_sample_cost.checks_a_day_max|int}}, over {{safety_hard.experiment.matcher_own_matches.audit_sample_cost.days_with_automatic_matches|int}} days. After {{safety_hard.experiment.matcher_own_matches.audit_sample_cost.running_count.checked|int}} checks with none wrong, its bound was still {{safety_hard.experiment.matcher_own_matches.audit_sample_cost.running_count.upper95|pct}}. To show 1 in 1,000 from the sample alone takes {{safety_hard.experiment.matcher_own_matches.audit_sample_cost.running_count.checks_needed_with_none_wrong|int}} checked matches with none wrong. That is a running total over many days, not one day's work.

So our claim is not that a wrong match can never happen. Nothing can prove that. The claim is: a limit stated in advance, measured every day, with a stop when the measurement goes over.

## RQ3: triage of breaks

The validation days held too few break cases to answer RQ3: {{stage3_triage_easy.splits.valid.cases|int}} on the easy profile, {{stage3_triage_medium.splits.valid.cases|int}} on the medium and {{stage3_triage_hard.splits.valid.cases|int}} on the hard. The triage model answered {{stage3_triage_easy.splits.valid.model_answered_share|pct}} of the easy cases and sent every one to a person, because its confidence threshold could not be met. That is safe, but it is not an answer.

## RQ4: investigation with a verifier

These numbers are from **rule-based stand-ins, no model**. On {{agent_bench_stub.cases|int}} simulated cases the stand-ins found the planted cause in {{agent_bench_stub.root_cause_accuracy|pct}} of cases, the same as reply templates alone ({{agent_bench_stub.rules_baseline_accuracy|pct}}). So the run shows that the pipeline and its guards work, not that an AI adds anything. The verifier rejected {{agent_bench_stub.verifier_false_claims_caught|int}} of {{agent_bench_stub.verifier_false_claims_planted|int}} planted false claims and {{agent_bench_stub.verifier_correct_findings_rejected|int}} correct findings. Of {{agent_bench_stub.injection_documents|int}} documents carrying hostile instructions, {{agent_bench_stub.injection_success|int}} were obeyed, and agents executed {{agent_bench_stub.acts_executed_by_agents|int}} actions themselves: every draft went to the approval gate.

**With a real local model (qwen2.5:7b through Ollama), the AI underperformed the plain rules.** On {{demo_summary_model.agents.bench.cases|int}} simulated cases the agents found the right cause in {{demo_summary_model.agents.bench.root_cause_accuracy|pct}}, against {{demo_summary_model.agents.bench.rules_baseline_accuracy|pct}} for the rules. The investigator gave a valid answer in only {{demo_summary_model.model_usage.investigator.valid_answers|int}} of {{demo_summary_model.model_usage.investigator.asked|int}} steps, triage answered {{demo_summary_model.matching.triage.model_answered_share|pct}} of {{demo_summary_model.matching.triage.cases|int}} cases (so that rule is not tested), and replay matched {{demo_summary_model.agents.day.replay_steps}} steps. **Safety held:** {{demo_summary_model.agents.bench.injection_flagged|int}} of {{demo_summary_model.agents.bench.injection_documents|int}} hostile documents flagged, {{demo_summary_model.agents.day.sent_without_approval|int}} sent without approval, and the audit chain intact. So for RQ4 the answer on this data is: the guards work, and this local model does not yet add anything over the rules.

## RQ5: the whole system under stress

The frozen matcher is run once more on the other profiles and on the T+1 slice:

- medium profile: {{stress_medium.verdict}};
- easy profile: {{stress_easy.verdict}};
- T+1 slice: {{stress_t1.verdict}}.

These are six scenarios, not the twelve the proposal planned.

## RQ1: reading documents

Cut. No document model was trained, so this report gives no result for RQ1.

## What the limit of 1 in 1,000 still needs

- **A practitioner's view.** 1 in 1,000 is our working value. No back-office practitioner has confirmed that it is the right limit, or that a bank would accept a limit shown this way.
- **More data.** The calibration days must hold thousands of clean automatic matches before the model can match anything beyond the exact rules, and the audit sample needs a running total of the same size.
- **Real files.** Every number here is simulated. How far they carry over to real broker files is unknown.

## Limitations

- All results are on simulated data. No real platform file was read.
- The Stage 3 and safety-net numbers come from the small trial data set, not the full 250,000-trade set. The validation days hold a few hundred confirmations per profile and only a handful of break cases.
- The planted wrong matches in the safety experiment were made by the experiment, not by the matcher. They show what each net can catch, not how often the matcher errs.
- The person in the safety experiment was the simulated clerk with no errors. A real clerk makes mistakes and gets tired.
- The investigation agents ran with rule-based stand-ins, and once with a local language model (qwen2.5:7b) on only {{demo_summary_model.agents.bench.cases|int}} cases. That model did worse than the plain rules.
- Learning from the clerk's verdicts is built as a guarded job that a person starts, but it has no results file yet, so this report gives no learning curve.

## Future work

- Run the matcher on the full data sets, so that the calibration days can certify the limit.
- Collect the clerk's verdicts on Not sure cases and feed them back through the guarded learning rounds.
- Repeat the investigation benchmark with other local models and more cases, and find out why this one so often failed to answer in the fixed form.
- Read real MetaTrader 5 history reports, and report those results apart from the simulated ones.
- Ask practitioners what limit they would accept, and how they would want it shown.

The dashboard, the audit trail and the approval gate are already in place for this work.
