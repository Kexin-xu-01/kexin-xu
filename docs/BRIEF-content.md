# Brief — Data & Content  ·  branch `w1-g6-1-content`

You turn the CV into `content/*.yml`, and those into `build/site-data.json`.
Read `docs/CONTRACT.md` first. Hand this file to your agent at the start of a session.

## You write

`content/**` · `scripts/ingest_cv.py` · `scripts/assemble.py` · `scripts/validate_data.py`
· `scripts/cv_gaps.py` · `.agents/skills/cv-to-site/**` · `reports/**` · `docs/DATA-NOTES.md`

Your work is driven by the skill in `.agents/skills/cv-to-site/`: read its `SKILL.md` first and
follow it step by step. It is the procedure for importing a CV, finding what is missing, asking
the user for it, and writing the content files without inventing anything.

## Never touch

`_quarto.yml` · `*.qmd` at the root · `assets/**` · `theme/**` · `scripts/build_graph.py` · `scripts/fetch_*.py`
Somebody else owns each of those. Ask them instead.

## Deliverables

1. `data/cv-text.txt` from the real CV — `python scripts/ingest_cv.py ~/cv.pdf --keep-pdf`
2. `content/person.yml` filled in, `content/timeline.yml` complete, `content/skills.yml` as a
   closed vocabulary, one `content/projects/<id>.yml` per project plus its `<id>.md` body text
3. `build/site-data.json` that passes `python scripts/validate_data.py --data build/site-data.json`
   (a minimal `assemble.py` exists; you own it now, extend it as the real content needs)
4. `docs/DATA-NOTES.md`: for every fact, where it came from; and every place you were unsure

## Done when

The validator passes, every date and job title has been checked against the PDF by eye, and
no skill id in the projects is missing from `skills.yml`.

## First three tasks

1. Run `ingest_cv.py` on the real CV and re-read the text: are the dates and titles intact,
   or did the two-column layout scramble them?
2. Draft `timeline.yml` and `skills.yml` from the text. Normalise the skill names yourself —
   an agent will otherwise give you "Python", "python" and "Python (advanced)" as three skills.
3. Split the projects: one `<id>.yml` each, skills chosen from the closed list only.

## The trap in this job

The site is only as good as the data. Do not let an agent write the YAML and then move on:
read every line against the PDF. Then run the validator — it catches drift between
`projects[].skills` and `edges` automatically.
