# Extraction rules: turning CV text into YAML

Read this before writing `content/*.yml`. Each rule below is a mistake that has actually been
made, and what to do instead.

## Dates

| In the CV | Write | Note |
|---|---|---|
| `2021 – present`, `2021 –`, `since 2021` | `start: "2021"`, `end: null` | `null` renders as "present". Never write "present" as a value. |
| `Sep 2021 – Jun 2023` | `"2021-09"`, `"2023-06"` | Two digits for the month, always. |
| `2021 – 2023` | `"2021"`, `"2023"` | Do not invent months. |
| `2021/22` (academic year) | `"2021-09"`, `"2022-06"` | Academic years: this is a convention, so say in the notes that you applied it. |
| `Expected 2025` | `start` as given, `end: "2025"`, note `expected` | |
| `2019 – 2020 (maternity leave 2020)` | dates as given, note the leave | Do not shorten the entry to hide it. |

Order in the file: newest first. The page sorts by what is in the file, so keep it consistent.

## Education or employment?

- **Education**: a degree you are enrolled in or awarded. Includes a PhD you are still doing.
- **Employment**: a contract with an organisation, including research assistant, lecturer,
  technician, internship, visiting position.
- A **PhD position that is also a job** (common in Europe): write it as `education`, and put
  the employment side in `note` — or as two entries if the user says both matter. **Ask**
  rather than guess; this one changes the shape of the timeline.
- **Teaching during a PhD**: usually `employment` with `role: Teaching Assistant`, if it was
  paid and titled. Supervision, guest lectures, marking: `note` on the degree, or a project
  page, or left out. Ask which the user wants visible.
- **Unpaid visiting stays, summer schools, exchanges**: `education` with the host as `org`,
  or a `note`. Ask.

## role and org

- `role` = the title the person held, in title case, as the CV has it ("Research Assistant",
  "PhD Candidate in Ecology").
- `org` = the institution or company, without the department ("University of Somewhere"),
  unless the department is what makes the title meaningful. Put the department in `note`.
- Do not merge two jobs at the same institution into one entry if the titles differ.
- Do not split one job with a title change into two entries unless the dates are given
  separately.

## Two-column PDFs

The most common failure: `pdfplumber` reads left column then right column, so a date from one
entry lands next to a title from another. Symptoms: dates out of order, an org that belongs to
a different role, text from two jobs interleaved. When you see it:

1. Run `python scripts/ingest_cv.py <cv> --tables` and look at the tables as well as the text.
2. Reconstruct each entry, and write down in `docs/DATA-NOTES.md` that you reconstructed it.
3. Ask the user to confirm the timeline in one message — that is what round 1 of the interview
   is for. Show the reconstructed entries as a numbered list, not a question about method.

## Grids with no rules: `--tables` finds nothing

Awards, grants and language levels are often laid out as a three-column grid **without any ruled
lines**. `extract_tables()` returns nothing, and `extract_text()` reads row by row *across* the
columns, which produces words from three different awards in one sentence — "Travel Award 2024
Student Presentation 2018 Project Award 2017" followed by "CIHR-IGH 2025 Summer Award University
of Bielefeld". You cannot resolve that from the text alone; you resolve it from **where the words
sit**:

```python
import pdfplumber
with pdfplumber.open(path) as pdf:
    page = pdf.pages[PAGE]
    rows = {}
    for w in page.extract_words():
        if TOP < w["top"] < BOTTOM:            # the y-band of the scrambled block
            rows.setdefault(round(w["top"]), []).append((w["x0"], w["text"]))
    for top in sorted(rows):
        print(top, sorted(rows[top]))          # x0 tells you which column a word is in
```

Words that share an `x0` belong to one column, so an award and the body that granted it pair up
vertically; words that share a `top` were on one visual line. Rebuild the grid, put it in
`docs/DATA-NOTES.md` as a table, and say in one sentence that you reconstructed it from the word
positions — then let the user confirm or correct it. Do not present a scrambled list back to the
user as if the CV had said it.

Awards and the like have no field in `docs/CONTRACT.md`: they go to
`reports/front-page-material.md`, not into `skills`.

## What is a project?

A project is a piece of work with an outcome that deserves its own page. Usually a paper, a
thesis chapter, a funded project, a tool, a dataset, a substantial collaboration.

- Not every CV line is a project: "Assisted in lab maintenance" is a duty, not a project.
- Publications are not projects. A paper is an **artifact** of the project that produced it
  (`type: doi`). One project may have several artifacts: paper, poster, slides, code, dataset.
- A PhD thesis is usually a project with several artifacts, or several projects. Ask.
- Aim for 3–8 projects. More than that and the front page becomes a list nobody reads; ask the
  user which 3 they want a visitor to see first.

## Sections with nowhere to go

CVs contain awards, grants, teaching, supervision, reviewing, languages, outreach, memberships,
refereeing, software, invited talks. The schema has no field for these. So:

1. List them for the user explicitly, one line each.
2. Offer the three options: (a) a line in a project's `note` or page body, (b) a paragraph on
   the front page, (c) leave it out.
3. Do not silently drop a section, and do not stuff it into `skills` to make it "fit" —
   "Awarded best poster" is not a skill.

## Missing or contradictory information

- Two dates that contradict each other in the same CV: ask, do not average.
- A gap of more than six months in the timeline: ask. Often it is parental leave, illness,
  military service, or a job that was left off. It is the user's decision whether it appears.
- Anything written in a way you cannot parse: quote it back verbatim and ask.
