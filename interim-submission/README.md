# Interim submission (8 December 2026)

| File | What it is |
|---|---|
| `AI-Back-Office-Clerk_Interim_Report.pdf` | The interim report to submit (25 pages): literature survey, data, model and methodology, results |
| `AI-Back-Office-Clerk_Interim_Report.docx` | The same report in Word, to edit |
| `AI-Back-Office-Clerk_Interim_Presentation.pptx` | 14 slides with speaker notes on every slide |
| `AI-Back-Office-Clerk_Interim_Presentation_5-slides.pptx` (and `.pdf`) | Short version: 5 slides, one per section owner, with speaker notes |
| `build_report.py`, `build_deck.py`, `build_deck_5.py` | Rebuild the report and slides from `results/interim_results.json` |

No number in the report or slides is typed by hand. To rebuild everything:

```
python run_all.py                          # about 2 minutes: data, models, results, charts
python interim-submission/build_deck.py
python interim-submission/build_report.py  # then open the .docx, update the contents, save as PDF
```

Before submitting, each owner should read their own section: Harsh (1), Krishna (2), Yash (3),
Atharva (4, and `src/matcher/BRIEF.md`). Two things need a team decision: the change from
pair-level to match-level certification (report section 4.4) and the product name.
