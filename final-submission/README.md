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
