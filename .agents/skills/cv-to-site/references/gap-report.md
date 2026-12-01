# Read the gap report properly

`python scripts/cv_gaps.py` writes `reports/gaps.md`. It is mechanical: it looks at the data and
the content files and lists what is absent. It cannot tell you whether the *content* is good.
Your job is to turn each item into a question, or into a decision to leave it.

## The three severities

**Blocking** — the page is broken or empty without it. An empty `start`, a project with no
summary, `content/**` still containing `TODO`, a skill id a project uses but `skills.yml` lacks
(this one the validator also catches). Nothing else gets done until these are answered.

**Important** — the page exists but is thin. A project with no artifacts, a skill no project
uses, no ORCID, a summary under fifteen words, a project page whose body is still the template.
Worth a round of questions; not worth blocking on.

**Nice** — enrichment. A skill used by only one project, an artifact with neither URL nor
thumbnail, no GitHub link. Mention once, then let it go.

## What the report does and does not see

It sees: missing fields, invalid or missing dates, timeline holes longer than six months,
overlapping employment, empty or placeholder content files, orphan skills, unusable artifacts,
and skills whose label never appears in the CV text.

It does **not** see: whether a description is accurate, whether the CV's own section headings
(awards, teaching, reviewing, languages, outreach) were dropped, whether two entries are really
one project, or whether the person wants this private. Those you find by reading
`data/cv-text.txt` against the report, which is exactly what step 4 of the skill asks for.

## Turning an item into a question

| Report line | Bad ask | Good ask |
|---|---|---|
| `timeline[2].start empty` | "Please provide the missing date." | "Everything else starts in September — did the RA role start in Sep 2020 too, or earlier?" |
| `project 'x' has no artifacts` | "Add artifacts." | "Project X has no paper, poster or code attached. Is there one, or is it unpublished work?" |
| `skill 'gis' used by 0 projects` | "Fix orphan skill." | "GIS is in your skills but no project uses it. Which project should it hang from, or shall I drop it?" |
| `timeline gap 2020-08..2021-09` | "You have a gap in your timeline." | "There's nothing between Aug 2020 and Sep 2021 — was that a break, or a job that isn't on the CV?" |

The pattern: name the specific item, offer a concrete guess drawn from the data, and give the
option of dropping it.

## Housekeeping

- One file, `reports/gaps.md`, regenerated every run. It is committed: it is the group's view of
  what the site is still missing.
- When an item is resolved, the next run simply does not list it. Never hand-edit the report.
- Open questions you have asked but not had answered go into `docs/DATA-NOTES.md`, so a week
  later nobody re-asks the same thing.
- If blocking items remain when you stop for the day, say so plainly: "the timeline is complete,
  two projects still have no summary, I need three answers from you."
