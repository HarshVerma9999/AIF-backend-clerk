# Introduction

Every trade a firm makes is recorded twice: once in its own books, and once in the confirmation the broker sends back. Before the trade settles, someone in the back office has to pair each confirmation with the firm's own booking and check that the instrument, side, quantity, price, dates, fees and account agree. A pair that does not agree is a *break*, and a break that is not found in time becomes a failed settlement, a fine or a wrong position. This work is still done largely by clerks with spreadsheets and fixed matching rules (Fleming & Garbade, 2005).

The time for this work is shrinking. The UK and the European Union are moving securities settlement from two business days to one (Accelerated Settlement Taskforce, 2024; ESMA, 2026). A clerk who used to have a day to clear the break queue will have a few hours. Automation is the obvious answer, but it carries a specific danger. A matcher that pairs two records that do not belong together hides a break instead of finding it, and nobody looks at a pair the system has already called matched. **A wrong automatic match is the worst error this kind of system can make.**

This project builds a prototype back-office clerk, working name *Counterfoil*, for cash equities and FX trades under EU and UK rules. It is built on three rules:

- **Three answers.** Every record ends as *Matched*, *Not matched* or *Not sure*. When the system is in doubt, the answer is Not sure, and the case goes to a person.
- **A stated limit.** The share of automatic matches that are wrong must stay below a limit chosen in advance, 1 in 1,000, and the system must be able to show that it does.
- **A person approves.** Plain code makes every decision that counts: matching, arithmetic, thresholds and deadlines. Any action that leaves the system, such as a message to a broker, runs only after a named person approves it, and every step is written to a tamper-evident audit trail.

## Research questions

The proposal set five research questions. The primary one is **RQ2**: *can a calibrated pair scorer with a selective-risk threshold keep the share of automatic matches that are wrong below a limit chosen in advance, while sending fewer cases to people than exact rules alone?* The secondary questions cover reading documents (RQ1), triage of breaks into real ones and false alarms (RQ3), investigation by a tool-using agent checked by a verifier (RQ4), and the behaviour of the whole system under stress (RQ5).

## Scope of this report

In the last two days the team reduced the scope and recorded the cuts in DECISIONS.md.

- RQ2 is answered in full on three difficulty profiles of simulated data.
- RQ3 is answered on the same data.
- RQ4 is run with rule-based stand-ins in place of a language model.
- RQ1 is reduced to a note.
- RQ5 and the experiment on the safety nets for wrong automatic matches were not finished in time. Section 5 says so where the numbers would be.

All results are on simulated data. No real platform file was read.

Section 2 surveys the literature. Section 3 describes the data, and Section 4 the method. Section 5 reports the results, and Section 6 answers the research questions and states what the prototype cannot yet show.
