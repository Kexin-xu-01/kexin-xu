# cv-to-website

cv-to-website builds a personal academic website from a CV. The CV is parsed into structured content (timeline, projects, skills), which is rendered with Quarto into a timeline page, one page per project and a graph linking skills to the projects they were used in. The site is published with GitHub Pages: https://kexin-xu-01.github.io/kexin-xu/

Only information in the CV is used. Missing details are reported as gaps rather than filled in, and private details (phone, address, date of birth, referees) are removed.

## Pipeline

| Step | Module | What it does |
|---|---|---|
| 1. Read the CV | `scripts/ingest_cv.py` | Extracts text from PDF, DOCX, ODT or plain text |
| 2. Extract content | `.agents/skills/cv-to-site/`, `cv-builder.html` | Writes `content/*.yml` (person, timeline, skills, projects) and lists what the CV leaves out |
| 3. Assemble and validate | `scripts/assemble.py`, `scripts/validate_data.py` | Combines the YAML files into `build/site-data.json` and checks it against `docs/CONTRACT.md` |
| 4. Graph and pages | `scripts/build_graph.py`, `scripts/render_pages.py` | Builds the skill graph and a page per project |
| 5. Links | `scripts/fetch_orcid.py`, `scripts/fetch_github.py` | Adds papers from ORCID and code from GitHub |
| 6. Render | `_quarto.yml`, `*.qmd` | Renders the site to `_site/` |

## Extracting content from a CV

There are two options for step 2.

`cv-builder.html` runs in the browser without installation. Open it, enter a DeepSeek API key (kept in the browser only) and load a CV. It shows the extracted timeline, skills and projects with the skill graph, and the `content/*.yml` files can be downloaded into this repository.

With a coding agent, the `cv-to-site` skill in `.agents/skills/` reads the CV, asks about missing information and writes `content/*.yml`. It is picked up automatically in this repository, or can be called with `/skill:cv-to-site`.

## Building locally

Requires Python 3.12, [Quarto](https://quarto.org) and Jupyter (`pip install jupyter`).

```bash
git clone https://github.com/Kexin-xu-01/kexin-xu.git
cd kexin-xu

python scripts/assemble.py
python scripts/validate_data.py --data build/site-data.json
python scripts/build_graph.py
python scripts/render_pages.py
quarto preview
```

If `content/` still contains the TODO templates, copy `examples/sample-data.json` to `build/site-data.json` to build the site with sample data.

## Publishing

`.github/workflows/publish.yml` builds and deploys the site on every push to `main`. The deploy stops if the data does not validate or a page still contains a TODO placeholder, and the previous version stays live. Pages must be set to deploy from GitHub Actions (Settings > Pages > Source). See `docs/DEPLOY.md` for details.
