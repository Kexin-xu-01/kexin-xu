# Plan

Where the academic website stands, who does what, and what comes next. If you only read one
file before starting work, read this one, then `docs/CONTRACT.md`.

## Goal

A personal academic website generated from a CV: education and employment timeline, a page per
project, a skill graph, skills organised by project, and pages enriched with papers, posters,
slides, code and datasets. Three people build it in parallel, each on their own branch.

| What it must do | Built where | Part |
|---|---|---|
| Take a CV in, and ask for what the CV lacks | `.agents/skills/cv-to-site/` + `content/` | A |
| Timeline of education and employment | `timeline.qmd` | B |
| Page per project, with figures and motion | `projects/` templates | B |
| Graph of skills: hover a skill, click a project | `scripts/build_graph.py`, `assets/js/graph.js`, `skills.qmd` | C |
| Skills organised by project | same data, filter in `graph.js` | C |
| Papers, posters, slides, code, ORCID, GitHub | `scripts/fetch_*.py` | C |
| Nothing invented, nothing private published | `scripts/validate_data.py`, `cv_gaps.py` | A |

## Who does what

| Branch | Part | Writes | Never touches |
|---|---|---|---|
| `w1-g6-1-content` | A · data & content | `content/**`, `scripts/ingest_cv.py`, `scripts/assemble.py`, `scripts/validate_data.py`, `scripts/cv_gaps.py`, `docs/DATA-NOTES.md`, `reports/**`, `.agents/skills/cv-to-site/**` | `_quarto.yml`, `*.qmd`, `assets/css/**`, `assets/js/**`, `scripts/build_graph.py`, `scripts/fetch_*.py` |
| `w1-g6-2-pages` | B · pages & design | `_quarto.yml`, `index.qmd`, `timeline.qmd`, `projects/**`, `skills.qmd`, `assets/css/**`, `assets/img/**` | `content/**`, `scripts/**`, `assets/js/**` |
| `w1-g6-3-graph` | C · graph & integrations | `scripts/build_graph.py`, `scripts/fetch_*.py`, `assets/js/**`, `data/cache/**` | `content/**`, `_quarto.yml`, `*.qmd`, `assets/css/**` |

The full brief for each is in `docs/BRIEF-content.md`, `docs/BRIEF-pages.md`,
`docs/BRIEF-graph.md`. Hand yours to your agent at the start of a session.

## What already exists

- [x] `docs/CONTRACT.md` — the data format all three parts share (`build/site-data.json`)
- [x] `example/sample-data.json` — fake data with the right shape, so nobody waits for the CV
- [x] `content/` — templates for person, timeline, skills, projects
- [x] `scripts/ingest_cv.py` — PDF, DOCX, ODT, text → `data/cv-text.txt` (tested on PDF only)
- [x] `scripts/assemble.py` — `content/*.yml` → `build/site-data.json`
- [x] `scripts/validate_data.py` — enforces the contract, catches drift between skills and edges
- [x] `scripts/cv_gaps.py` — what is missing, in three severities, with a suggested question each
- [x] `scripts/build_graph.py` — minimal bipartite skill↔project graph
- [x] `scripts/graph_png.py` — the static picture, `build/skill-graph.png` (and a snapshot in
      `assets/img/skill-graph.png`); deterministic layout, one column of skills grouped by
      category, one column of projects
- [x] `assets/js/graph.js` + `graph-data.js` + `skills.qmd` — the interactive graph: hover shows
      a one-line preview, click opens a panel with the projects that used the skill and how,
      category filters, search, keyboard navigation, and a table fallback
- [x] `scripts/test_graph_js.js` — 40 checks in node (model, hover preview, filter, cytoscape,
      headless layout); `node scripts/test_graph_js.js`
- [x] `edges[].evidence` — optional sentence per skill/project link; the only source of the
      "how was it used" text. 29 of 33 written; the 4 left are the ones the project pages do not
      support yet (see `reports/gaps.md`)
- [x] `cv-builder.html` — a single page, no server: upload a CV, an LLM (deepseek) extracts the
      contract data, the same graph draws it, and the `content/*.yml` files download from it.
      Source `app/cv-builder.src.html`, core `assets/js/cv-core.js`, built by
      `scripts/build_app.py`, tested by `scripts/test_cv_app.js` (38 checks)
- [x] `skills[].what` — one plain sentence per skill saying what the thing *is*, so a reader who
      has never met "distributed lag non-linear models" can still read the graph
- [x] `projects[].short` — a tooltip-sized project name; the full title stays on the node
- [x] `.agents/skills/cv-to-site/` — the intake skill: ingest, extract, privacy pass, gap report,
      four rounds of questions, then validate. Discovered automatically by the agent in this repo.
- [x] `_quarto.yml`, `index.qmd`, `assets/css/theme.css` — a site that renders
- [ ] The real CV has not been imported yet (that is A's first task)

## Phase 1 — parallel from the first hour

Nobody waits for anybody: A works from the CV, B and C work from `examples/sample-data.json`.

| A | B | C |
|---|---|---|
| Run the skill on the real CV | Copy the sample data, build `timeline.qmd` | Draw the sample graph, judge the layout |
| `timeline.yml`, `skills.yml` from it | Front page: who, three projects, short timeline | Click-to-filter by skill |
| Normalise the vocabulary with the user | `projects/index.qmd` cards | `<div id="skill-graph">` shell agreed with B |

**Done when:** the timeline renders from A's real data, and the graph renders from the same
file, in all three branches.

## Phase 2 — the pages people actually read

| A | B | C |
|---|---|---|
| Project `.yml` + page prose, drafted then corrected by the user | Project page template: summary, dates, skills, artifacts, figures | `fetch_orcid.py`, `fetch_github.py`, both cached |
| Round 2 and 3 of the interview | Scroll reveal, print stylesheet, mobile | DOI → Crossref/OpenAlex metadata, thumbnails |
| Gap report clean of blocking items | Skills page around C's graph | Artifact enrichment merged back into the data |

**Done when:** a project page shows a paper, a poster thumbnail and the code link without
anyone editing HTML by hand.

## Phase 3 — bring it together and put it online

Owner: B (integration). A and C review and fix; they do not merge.

- [ ] Merge all three branches into `main`
- [ ] Check the real data end to end: assemble → validate → gaps → render
- [ ] Deploy: GitHub Pages, Netlify or Cloudflare Pages (free), or the group's Forgejo
- [ ] README for the next person: how to add a project, how to re-run the skill
- [ ] A final pass on `reports/gaps.md`: what is still missing, written down

## Deliberately out of scope

- **A public upload form.** It needs a backend, logins, file validation and hosting.
  Files are dropped into the project and the `cv-to-site` skill ingests them. Revisit only if
  other people must edit the site without git.
- **Google Scholar scraping.** No API, against their terms, and it breaks monthly. ORCID is the
  replacement, plus Crossref and OpenAlex for metadata.
- **LinkedIn import.** No public API at all. A manual link in `person.yml`.
- **A graph database.** The edges are a list in one JSON file. That is enough for 20 skills.

## Decisions taken

- Content is text in git (`content/*.yml` + Markdown), not a database, and the site is generated
  from it. The CV is a seed, never the source of truth after the first import.
- One contract file, `build/site-data.json`, is the only interface between the three parts.
  It is generated, never committed.
- Skill ids form a closed vocabulary of 8–20 entries; every node must be evidenced by a project.
- Nothing is invented: a missing fact is `null` and a line in the gap report.
- Privacy pass before publication: no phone, address, date of birth, ID or referee contacts.
- Binaries (papers, PPTs, caches) live in `data/` or `shared/`; the repo stays small.
  The group repo is capped at 1 GB and a single push at 200 MB.

## Open questions for the group

1. **Hosting:** free static hosting (GitHub Pages / Netlify / Cloudflare) or the group's Forgejo?
   Recommend one before phase 3, because it decides where binaries may live.
2. **Email on the site:** show it, obfuscate it, or omit it. Default: omit.
3. **How many projects** on the front page: three is the recommendation, more becomes a list.
4. **Soft skills in the graph:** include or keep the graph technical only.
5. **Who reviews the prose?** The project page text must be read by the person it describes.

## Risks

| Risk | Mitigation |
|---|---|
| Three agents invent three different schemas | `docs/CONTRACT.md`, and changes need all three |
| B or C blocked waiting for A | `examples/sample-data.json` from hour one |
| Skill names drift ("Python"/"python") | closed vocabulary in `content/skills.yml` + validator |
| CV PDFs with two columns scramble dates | `references/extraction-rules.md`, then confirm the timeline with the user |
| Personal data published by accident | privacy pass in the skill, before any YAML is written |
| Visual inconsistency across pages | all styling in `assets/css/theme.css`, judged from screenshots |
| Merge conflicts in shared config | file ownership table; B resolves as integrator |

## Checking progress in 30 seconds

```bash
git status -sb                          # which branch, is anything unsaved
python scripts/assemble.py              # content -> build/site-data.json
python scripts/validate_data.py --data build/site-data.json
python scripts/cv_gaps.py --data build/site-data.json --cv data/cv-text.txt
python scripts/build_graph.py           # skill graph from the same data
quarto preview                          # look at it
```

Speak git in plain words: a **branch** is your own line of work, a **merge** brings it into
`main` where the group sees it. Nobody works on `main` directly.
