# Final deck: how it is built

The deck is built from the results files by a script. No result is typed by hand.

```
python3 final-submission/deck/build_deck.py    # writes AI-Back-Office-Clerk_Final_Presentation.pptx here
python3 final-submission/deck/check_deck.py    # checks it; ends with ALL CHECKS PASSED
```

It needs `python-pptx` (`pip install python-pptx`), the same library the interim deck used.

## How numbers get onto a slide

Slide text uses the same placeholders as the report, for example `{{stage3_hard.validate.Exact rules only.auto_matches|int}}`. The deck builder fills them with the report builder's own code (`final-submission/build_final_report.py`), so the report and the deck always print the same value. A number whose results file does not exist yet prints as **PENDING** and is listed when the deck is built.

When a results file changes, run `build_deck.py` again. The checker fails if the saved deck no longer matches a fresh build.

## Slides and presenters

Ten slides, each with speaker notes, and the presenter named on the slide and at the top of its notes.

| # | Slide | Presenter |
|---|---|---|
| 1 | Title: the three answers | Harsh |
| 2 | Why now, who it is for, the questions and the cuts | Harsh |
| 3 | Literature: what we take, and the gap | Krishna |
| 4 | Data: simulated trades, three difficulty profiles | Yash |
| 5 | Method: three stages and the stated limit | Atharva |
| 6 | RQ2 results, and the locked test | Atharva |
| 7 | Triage, investigation and stress (RQ3, RQ4, RQ5) | Yash |
| 8 | The clerk's screen: review, approve, learn | Krishna |
| 9 | How we catch a wrong automatic match | Harsh |
| 10 | What we found, and what 1 in 1,000 still needs | Harsh |

To change a presenter, change the `presenter` line of that slide in `build_deck.py` and rebuild.

## What the checker checks

1. The deck opens and has at most 10 slides.
2. Every slide has speaker notes starting with `Presenter: <team member>`, and the slide shows the same name.
3. Every team member presents at least one slide.
4. No number is typed by hand: once the placeholders are removed, the only digits left are fixed settings (1 in 1,000, 0.1%, 95%, the T+1 date, RQ labels, citation years).
5. The saved deck matches a fresh build from today's `results/`.
6. Nothing is PENDING except numbers from results files that do not exist yet.

## Still PENDING

Until Yash runs the locked test (task Y3), four values are PENDING: the locked-test verdict on slide 6 and the three stress verdicts on slide 7. They come from `results/final_test.json` and `results/stress_<profile>.json`. After the run, rebuild the deck and nothing else needs to change.
