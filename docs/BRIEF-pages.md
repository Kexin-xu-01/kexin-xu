# Brief — Pages & Design  ·  branch `w1-g6-2-pages`

You build what a visitor sees: the timeline, the project pages, the front page.
Read `docs/CONTRACT.md` first. Hand this file to your agent at the start of a session.

## You write

`_quarto.yml` · `index.qmd` · `timeline.qmd` · `projects/index.qmd` · `projects/*.qmd` templates
· `skills.qmd` (the page shell around C's graph) · `assets/css/**` · `assets/img/**`

## Never touch

`content/**` · `scripts/**` · `assets/js/**` · `data/**`
Content is A's, the graph and the fetching are C's.

## You start against fake data

`examples/sample-data.json` has the right shape and fake content. Copy it to
`build/site-data.json` and build against it from hour one — **do not wait for A.**
When A's real file appears, your pages must still work: read only the fields in the contract.

## Deliverables

1. `index.qmd` — who, one paragraph, links, three latest projects, and the timeline in short form
2. `timeline.qmd` — education and employment, newest first, `end: null` shown as "present",
   overlapping entries readable side by side, printable
3. `projects/index.qmd` — a card per project; clicking one goes to its page
4. Project pages — Quarto cannot generate a page per data row, so write a small
   `scripts/render_projects.py`-style loop or use the `listing` feature; page body comes from
   `content/projects/<id>.md`, artifacts and skills from the JSON
5. Animation: scroll reveal with `IntersectionObserver`, respects `prefers-reduced-motion`
   (already handled in `theme.css`). Library-driven, not hand-written per element.
6. Print/PDF works: `quarto render --to pdf` or a browser print stylesheet, timeline and
   project pages readable on paper

## Done when

`quarto render` finishes with no errors on the sample data, the page works on a phone width,
and a project with zero artifacts or no `end` date does not break anything.

## First three tasks

1. `cp examples/sample-data.json build/site-data.json`, then map the data into templates
   with the smallest amount of glue you can.
2. Build the timeline first: it is the page that proves the data model works.
3. Agree with C on the two page shells: `<div id="skill-graph">` and the filter controls.
   That agreement is the whole interface between you.

## The trap in this job

Visual consistency collapses when three people (three agents) each invent a card. Everything
visual goes in `assets/css/theme.css` as a class with the tokens at the top of the file.
Judge the result from a screenshot, not from the code.
