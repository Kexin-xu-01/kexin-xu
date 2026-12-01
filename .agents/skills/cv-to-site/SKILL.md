---
name: cv-to-site
description: Turn a CV into this academic site's content files. Use when a CV is added or updated (PDF, DOCX, ODT, text), when content/*.yml still contains TODO, when the timeline, project pages or skill graph lack data, when asked what is missing from the CV, or when the user wants to be interviewed about their background to complete the site.
---

# CV to site

You take a CV and, over a short interview, turn it into the content files the site is built
from. You never invent a date, a title, a project or a skill. A gap that is visible is fine;
a gap filled with a plausible guess is a lie on somebody's public website.

Read `docs/CONTRACT.md` first: it defines the data you produce. This skill is owned by
person A (data & content); do not edit the site templates or the graph code while using it.

## The loop

```
CV file ─► ingest ─► extract ─► GAP REPORT ─► ask ─► answers ─► write YAML ─► validate ─► render
                      ▲                                  │
                      └────────── repeat until no blocking gaps ─────────┘
```

## Step 1 — find and ingest the CV

Look for a newly added file: `.pdf`, `.docx`, `.odt`, `.md`, `.txt`, or a LinkedIn export
(which is a PDF). Ask which it is if there are several. Then:

```bash
python scripts/ingest_cv.py <file> --keep-pdf     # writes data/cv-text.txt, copies the PDF into data/
```

`data/` is not on git, so large or private CVs stay out of the repository. Good.

**Before you touch git at all.** A CV usually lands in the project root, where `git status` sees
it and one `git add -A` would put a phone number into the group's repository for good. Move it
into `data/` (git-ignored) first, or run with `--keep-pdf` and delete the copy in the root. Then
check `git status --short`: no `*.pdf`, `*.docx`, `*.odt` and no `CV*` file may be listed, and
nothing CV-shaped may be inside a commit.

**Then read the links, before the text.** A CV PDF carries its URLs as link annotations rather
than visible text: the ORCID, the LinkedIn, an email in a `mailto:`, a phone in a `tel:`, and
often one DOI per publication. They are the most reliable facts in the whole document — hand-
typed or rewritten strings are not:

```python
import pdfplumber
with pdfplumber.open(path) as pdf:
    for page in pdf.pages:
        for link in page.hyperlinks:
            print(link.get("uri"))
```

ORCID and the profile links go into `content/person.yml` verbatim. The publication DOIs go into
`content/projects/<id>.yml` artifacts. The `tel:` and `mailto:` entries go straight into the
privacy pass (step 3): the phone number enters no file at all, and the email only with the
user's yes.

Never skip this step and work from memory of the file: read `data/cv-text.txt`.

## Step 2 — extract, on paper first

Read `references/extraction-rules.md` before you write any YAML. It covers the things that
actually go wrong: two-column PDFs that interleave dates, "2019–present", month-less years,
a role described in a paragraph, teaching experience counted as employment or education, and
a section you do not have a place for.

Write `content/timeline.yml`, `content/skills.yml` and one pair of files per project in
`content/projects/`, using the templates there. Mark anything you were not sure of with
`# TODO confirm` and note it in `docs/DATA-NOTES.md` with the CV line you took it from.

**Publication DOIs come first from the PDF's annotations** (step 1), whether or not the CV prints
them. Anything still missing is looked up by title — one title per request, no names, back off on
429 — and whatever cannot be found is written down as not found, never guessed. See
`references/lookups.md`.

**Sections with no field** — awards, grants, teaching, supervision, peer review, memberships —
do not go into `content/`: `docs/CONTRACT.md` has nowhere to put them, and pushing them into
`skills` to make them fit makes the graph lie. Collect them in `reports/front-page-material.md`
with the page number they came from, and tell the user that file is theirs to hand to the front
page owner or to drop. That is how a section with nowhere to go survives contact with the
schema instead of being silently deleted.

## Step 3 — the privacy pass

A CV usually contains things that must not appear on a public website. Before you go further,
list for the user what you are leaving out and confirm:

- phone, postal address, date of birth, nationality, marital status, photo, student ID;
- referee names and their contact details;
- any employer or grant detail the user is not allowed to publish.

Ask before publishing an email address: a public page gets scraped by spam bots. Default to
publishing no email, or an obfuscated one, and say so.

**The privacy pass covers the notes and the repository, not only the site.** `docs/DATA-NOTES.md`,
`reports/` and `content/` are committed and every member of the group can read them, so a phone
number written there "to show what I left out" is published all the same. Write
"phone number (redacted here on purpose: this file is on git)" and never the digits; same for
the email, the referees' addresses and any ID number. The CV itself stays in `data/`, off git.
Before committing, look for what you missed:

```bash
git diff --cached | grep -nE '[0-9]{3}[-. ][0-9]{3}[-. ][0-9]{4}|@[a-z0-9.]+\.(com|ca|org|edu)'
```

DOIs and ORCID-shaped strings will match; that is fine. A phone shape or an address that is not
a DOI is a leak — fix it before the commit, not after the push.

## Step 4 — the gap report

```bash
python scripts/assemble.py
python scripts/cv_gaps.py --data build/site-data.json --cv data/cv-text.txt
```

It writes `reports/gaps.md`: what is missing, sorted by whether it breaks the page, weakens
it, or is merely enrichment. Read `references/gap-report.md` for what counts as a gap and why.
Do not guess the gaps yourself — run the script, then read the CV text against it.

## Step 5 — ask, in rounds

This is the part that makes the site good, and the part that is easy to ruin. Read
`references/interview.md` for the question bank.

- **At most 5 questions per message, numbered, in one batch.** Wait for the answers.
- Ask only what the CV does not already say. Check `data/cv-text.txt` before asking.
- Give every question a default and a way out: "if you'd rather not say, I'll leave it out".
- Four rounds, in this order: (1) timeline facts, (2) projects, (3) skills, (4) enrichment.
  Stop early if the user has had enough; whatever is unanswered becomes `null` and stays in
  the gap report as open.
- When an answer is vague ("worked on a few projects"), ask one follow-up with concrete
  options drawn from the CV, not an open-ended "tell me more".
- **The user may answer "defaults" — one question, one round, or all four rounds.** It is a
  legitimate answer, and getting four rounds over in four words is a good outcome, not a
  brush-off. But it only works if every default you offered was the conservative one: the gap
  stays empty, the email stays out, the unpublished paper stays off the site, the inferred date
  stays exactly as the CV wrote it. If a question's default would put a guess on the site, it
  was never a default question. Record the answer as an answer ("user chose all defaults") in
  `docs/DATA-NOTES.md` — it is a decision, not silence — and never read it as permission to
  invent. Then say plainly which defaults are now facts and which are still open in
  `reports/gaps.md`.

Record each answer in `docs/DATA-NOTES.md` as you go: the question, the answer, the date.
Answers that come from the user are the only source that never needs re-checking against the CV.

## Step 6 — write, validate, render

```bash
python scripts/assemble.py
python scripts/validate_data.py --data build/site-data.json
python scripts/cv_gaps.py --data build/site-data.json --cv data/cv-text.txt
quarto preview
```

Say what a visitor will now see, and what is still missing. If the validator fails, fix the
data, never the validator. Do not report success while a blocking gap remains.

## Step 7 — hand over

The page content (`content/projects/<id>.md`) is prose that a person has to recognise as
themselves. Draft it, then say: "this is a draft from your CV and the paper abstract, read it
and change what does not sound like you." Ask before you invent emphasis, motivation or
impact.

## Hard rules

1. **No invented facts.** Not a month, not a job title, not a co-author, not a number. When
   unsure: `null` plus a line in the gap report.
2. **The skill vocabulary is closed.** Every id in `content/skills.yml`; a project may only
   use those ids. See `references/skill-normalisation.md` — this is what keeps the graph
   readable instead of a cloud of near-duplicates.
3. **Do not edit outside your part.** `content/**`, `scripts/ingest_cv.py`,
   `scripts/assemble.py`, `scripts/validate_data.py`, `docs/DATA-NOTES.md`, `reports/**`.
4. **One round of questions at a time.** Five questions answered beat thirty abandoned.
5. **Nothing private leaves the machine.** No CV, no personal detail in an API query
   (OpenAlex, Crossref, ORCID lookups only ever carry a DOI or an ORCID id).
6. **`data/` and `build/` are never committed.** Only `content/`, `reports/` and the notes —
   and those are public to the group, so the privacy pass applies to them too: no phone number,
   no email, no referee address, not even "to show what was left out".
