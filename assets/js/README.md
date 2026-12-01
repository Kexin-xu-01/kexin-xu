# assets/js/ — owner: C

The skill graph, the skills-by-project matrix, and the code that keeps them agreeing with the
data. Plain ES modules, no build step, no library, no CDN: one JSON file, fetched once.

| File | What it is |
|---|---|
| `graph.js` | Draws the graph and the matrix into a page, and runs the click-to-filter |
| `graph-demo.html` | A scratch page to look at it without waiting for `skills.qmd` |
| `README.md` | This file |

## What the page has to do

Two lines, and C writes neither of them (B owns the pages):

```html
<div id="skill-graph"></div>
<script type="module" src="assets/js/graph.js"></script>
```

That is the whole contract. `graph.js` builds the toolbar, the picture, the legend and the
detail panel inside that div, so the page template stays a template. Optional attributes:

| Attribute on the div | Default | Use |
|---|---|---|
| `data-graph-src` | `build/graph.json` | Another file, e.g. `build/graph-sample.json` |
| `data-default-view` | `graph` | `matrix` to open on the skills-by-project table |

### Getting `graph.json` into the built site

`build/` is generated and git-ignored, so Quarto has to be told to copy the file. In
`_quarto.yml` (B's file):

```yaml
project:
  type: website
  resources:
    - build/graph.json
```

Then `_site/build/graph.json` exists and the default `data-graph-src` resolves. Without it the
page says so, in words, with the command to run — it does not fail silently.

## Where the data comes from

```bash
python scripts/assemble.py       # A: content/*.yml -> build/site-data.json
python scripts/build_graph.py    # C: build/site-data.json -> build/graph.json (+ layout)
python scripts/build_graph.py --check   # exit 1 if the picture has a real problem
```

`build_graph.py` does the layout, not the browser: positions, sizes, colours, wrapped labels and
the ring order are decided in Python, so the same data always gives the same picture and the
layout can be tested without a browser. `graph.js` only draws what it is given.

The graph and the matrix are both built from `nodes` + `edges` in that one file. There is no
second data model, so the two views cannot disagree — that was the point of the contract.

## What the page shows

- **The graph** — skills on a ring, grouped by category and sized by how many projects use them;
  projects inside as numbered squares, pulled towards the skills they use.
- **The legend** — each project's number and full title. Titles are too long to sit inside a
  ring, so they live here, and in the hover tooltip, and in the screen-reader label.
- **The skills-by-project matrix** — the same edges as rows (skills) and columns (projects), for
  reading down a skill or across a project, and for printing.
- **The panel** — what the selection means: a skill and which projects use it, or a project and
  its skills, its dates, its summary and a link to its page.

### Selecting, with a mouse or without one

| Action | Mouse / touch | Keyboard |
|---|---|---|
| Select a skill or project | Click the node, its label, or a legend/matrix entry | `Tab` to the node, `Enter` or `Space` |
| Move between nodes | — | Arrow keys while a node has focus |
| Clear the selection | Clear selection button, or click the same node again | `Escape` |

Nodes are real buttons (`role="button"`, `aria-pressed`, a spoken description), the panel is an
`aria-live` region, and the table has proper header cells. Nothing needs a mouse.

### On a phone

Below 560px wide the matrix opens first, because a ring of labels squeezed into 390px is not
readable; the Graph button is still there, and the drawing scrolls sideways instead of shrinking
to nothing. `data-default-view` overrides the choice.

### Colours

C owns the palette (`scripts/build_graph.py`), but the page may override any colour from CSS
without touching the javascript:

```css
.sg {
  --graph-cat-language: #1d4ed8;   /* also -method, -tool, -domain, -soft */
  --graph-project: #0f172a;        /* the project squares */
  --sg-fg: #0f172a;                /* text */
  --sg-muted: #64748b;             /* secondary text */
  --sg-edge: #cbd5e1;              /* the lines */
  --sg-line: #e2e8f0;              /* borders, table rules */
  --sg-accent: #0f172a;            /* pressed buttons, number badges */
}
```

Colour is never the only signal: skills are circles, projects are squares and carry a number,
and every node has a label or a legend entry. That is also why the graph stays readable in
greyscale, in print and to someone who cannot tell the five categories apart by hue.

## Looking at it while working

```bash
python3 -m http.server 8000        # from the project root
# http://localhost:8000/assets/js/graph-demo.html
# http://localhost:8000/assets/js/graph-demo.html?data=../../build/graph-sample.json
```

## The limit worth knowing

The ring holds about 16 skills with labels of a normal length. More than that and
`build_graph.py` shortens the labels; past the point where shortening helps, it prints a warning
and `--check` fails, because a ring of overlapping words is worse than the matrix. If the
vocabulary grows, trim it (`content/skills.yml` is A's) or send readers to the matrix — it has no
such limit.
