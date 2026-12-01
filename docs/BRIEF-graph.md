# Brief — Graph & Integrations  ·  branch `w1-g6-3-graph`

You build the skill graph, the skills-by-project filter, and the scripts that pull in papers,
posters, slides and code.
Read `docs/CONTRACT.md` first. Hand this file to your agent at the start of a session.

## You write

`scripts/build_graph.py` · `scripts/graph_png.py` · `scripts/fetch_orcid.py` · `scripts/fetch_github.py`
· `assets/js/**` · `assets/img/skill-graph.png` (generated) · `data/cache/**` (git-ignored)
· `app/cv-builder.src.html` + `cv-builder.html` (generated) · `scripts/build_app.py`

## Never touch

`content/**` · `_quarto.yml` · `*.qmd` · `assets/css/**`
Exception you negotiate with B: the one `<div id="skill-graph">` shell and the filter
controls on `skills.qmd`.

## You start against fake data

`cp examples/sample-data.json build/site-data.json`, then `python scripts/build_graph.py`.
A minimal bipartite graph builder already works; layout, colours, clustering and the
filter are yours.

## Deliverables

1. `build/graph.json` — skills and projects as nodes, `edges` as links (works, minimal)
2. `scripts/graph_png.py` — the still image, `build/skill-graph.png`, committed as a snapshot in
   `assets/img/skill-graph.png`. Deterministic: same data, same picture, every time.
3. `assets/js/graph-data.js` — the model: what the hover line and the panel say. Tested in node.
4. `assets/js/graph.js` + `skills.qmd` — the interactive graph: hover preview, click-to-open
   panel, category filters, search, keyboard (arrows/Enter/Escape), table fallback.
5. `scripts/test_graph_js.js` — `node scripts/test_graph_js.js`; 33 checks, no browser needed.
6. `scripts/build_standalone.py` — `graph-demo.html`, the whole page in one file with the data
   inlined, so it can be opened by double click, mailed, or shown without a web server.
2. `assets/js/graph.js` — draws it (Cytoscape.js or d3), colour by `category`, node size by
   `degree`, click a skill to highlight the projects that use it and click a project to
   highlight its skills. Keyboard reachable and readable on a phone.
3. The skills-by-project view — the same data, so the two views can never disagree
4. `scripts/fetch_orcid.py` — real implementation, cached in `data/cache/`
5. `scripts/fetch_github.py` — real implementation, cached in `data/cache/`
6. Artifact enrichment: DOI → Crossref/OpenAlex metadata → title, year, thumbnail suggestion

## The one thing you cannot invent

The hover text is `edges[].evidence` — a sentence per skill/project link saying how the skill was
used there. It is written by a human, or drafted from the project page and checked by the author.
Never generated at view time. When it is missing the page says so and falls back to the project
summary, and `cv_gaps.py` lists it.

## Done when

A CV with a skill used by one project and a skill used by four both look sensible, the graph
is readable without a mouse, and every network call is cached so a second run makes none.

## First three tasks

1. Draw the sample graph and look at it. The code is easy; the layout is the work.
2. Implement the click-to-filter interaction, which is what makes the graph useful rather
   than decorative.
3. Then the two fetch scripts, with caching from the first line — the workshop shares one
   internet address and the free limits are collective.

## The traps in this job

- **Google Scholar has no API.** Do not promise it. ORCID is the replacement, and it is what
  you should build. LinkedIn has no public API at all — a manual link only.
- **Rate limits are shared by everyone in the workshop.** Cache to `data/cache/`, one request
  per second, and never loop over hundreds of records.
- Design the graph for the reader: an unlabelled hairball of 40 nodes is worse than a list.
