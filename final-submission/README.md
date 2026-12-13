# Final report: how it is built

One command builds the Word report from the section files and the results files:

```
python3 final-submission/build_final_report.py            # writes final-submission/build/AI-Back-Office-Clerk_Final_Report.docx
python3 final-submission/build_final_report.py --strict   # same, but exits with an error if anything is PENDING or unmatched
```

It needs `python-docx` (`pip install python-docx`). The `build/` folder is not tracked by Git. Krishna (K4) is the only person who commits built `.docx` and `.pdf` files.

## Who writes which file

| File | Owner | Report heading |
|---|---|---|
| `sections/0-abstract.md` | Krishna (K4, written last) | Abstract |
| `sections/1-introduction.md` | Harsh (H4) | 1. Introduction |
| `sections/2-literature.md` | Krishna (K1) | 2. Literature survey |
| `sections/3-data.md` | Yash (Y4) | 3. Data |
| `sections/4-formulation.md` | Atharva (A4) | 4. Formulation |
| `sections/5-results.md` | Atharva (A4) | 5. Results |
| `sections/6-conclusions.md` | Harsh (H4) | 6. Conclusions |
| `references.md` | Krishna (K1) | References (APA) |
| `sections/appendix*.md` | Yash (Y4), optional | Appendix, after the references |

The first line of each section file is `# Title`. The builder prints its own heading from the rubric, so that line is only a label. Write the body under it. Use `##` and `###` for sub-headings.

The header carries the title, the four names, the course, the faculty and the date. No student IDs go in this report.

## Writing in a section file

Supported Markdown: `##` and `###` headings, paragraphs, `- ` bullets, `1. ` numbered lists, `**bold**`, `*italic*`, pipe tables, and figures as `![caption](results/figures/name.png)` (path from the repository root).

## Numbers: placeholders only

Never type a result. Write a placeholder, and the builder fills it from `results/*.json`:

```
On the validation days the matcher paired {{stage3_hard.valid.share_auto|pct}} of records by itself.
We checked {{stage3_hard.valid.n_pairs|int}} pairs.
```

- The first word is the results file without `.json` (`results/stage3_hard.json` is `stage3_hard`). The rest is the path inside the file; a list item is its position, such as `rows.0.value`.
- `|pct` turns a share (0.987) into `98.7%`. `|int` adds thousands separators. With no format the number prints as it is.
- A number that cannot be found prints as **PENDING**, and the build lists each one with its file. K4 may not hand in until the list is empty.

## Citations

Write citations in author-year form: `Fellegi and Sunter (1969)`, `(Fleming & Garbade, 2005; ESMA, 2020)`. The build checks them against `references.md`:

- *Cited but not in references.md*: add the reference, or fix the citation.
- *In references.md but never cited*: cite it or delete it.

The match is on the first author's surname (or a short form in brackets, such as `(ESMA)`) and the year, so keep the year in the reference as `(2005).` The check is a safety net, not a replacement for reading the list once.

## What the build prints

PENDING numbers; citations with no reference; references never cited; missing figures; and section files that are still empty. Empty sections show `[Not yet written: <file>]` in the report so nobody mistakes them for finished text.

## Tests

```
python3 -m pytest -q tests/test_final_report.py
```

## Hand-in check (K4, 13 December 2026)

Built with `python3 final-submission/build_final_report.py --strict`. Result: 0 PENDING numbers, 0 citations without a reference, 0 references never cited, 0 missing figures, 0 empty sections. The built files are `AI-Back-Office-Clerk_Final_Report.docx` and `.pdf` (22 pages, PDF made with LibreOffice) in this folder.

| Rubric line | Check | Note |
|---|---|---|
| Header | ✓ | Title, course (MAIB AI 217), faculty, school, four names and the date on the title page. No student IDs |
| Abstract | ✓ | Written last, from the final numbers. Every number is a placeholder filled from `results/` |
| Introduction | ✓ (draft) | Drafted by K4 from the proposal, README and DECISIONS.md, because the file on `main` was empty at 23:00. **Harsh to check** |
| Literature survey | ✓ | K1 (#37): eight strands, 66 APA references |
| Formulation and data | ✓ (data from Yash's branch; formulation draft) | Data: Yash's section, taken from `yash/y-tasks` because it was not on `main`. Formulation: drafted by K4 from `src/matcher/stage3.py`, the model card and MASTER_INSTRUCTIONS. **Atharva to check** |
| Results | ✓ (draft) | Drafted by K4. Every number is a placeholder from `results/stage3_*.json`, `stage3_triage_*.json` and `agent_bench_stub.json`. **Atharva to check** |
| Conclusions | ✓ (draft) | Drafted by K4. Answers RQ2 and the class question on catching a wrong automatic match. **Harsh to check** |
| References in APA | ✓ | The build's citation check passes in both directions |
| Two-numbers rule | ✓ | No real platform file was read. Section 5 and the abstract say all results are on simulated data |
| Cuts stated | ✓ | Section 1 (scope) and Section 5.5: the H3 safety-net experiment, the A3 learning curve, RQ5 stress scenarios, the Y5 local-model run and real files have no results files, and the report says so |
| One voice, plain English | To do (Krishna) | The drafted sections use the project's words: break, case, not sure, approval gate. Krishna reads the whole PDF once before handing it in |
