# Your group's project

This is your group's repository. Each of you has a copy of it, the folder `project` in your workspace, and
git keeps the copies together.

https://adaptation-trust-geography-none.trycloudflare.com/

- **Public data only.** What you type goes to an AI provider outside the university: nothing private or
  personal.
- **`shared/`** is one folder for the whole group. A file one of you puts there, the others see at once:
  the place for data sets and large files.
- **`data/`** is for data you download yourself. Git leaves it out.
- **Only what is on git is kept after the workshop**: code, notes, reports, small results.
- **Git.** Your assistant works on a branch of your own and saves your work on git. When a piece of work
  is ready for the group, ask the assistant to merge it into `main`. Whatever is unclear, ask it in plain
  words.

## The academic website: where to start

The plan, with phases and what is still open, is in `plan.md`. The rest is in `docs/`:

- `docs/CONTRACT.md` — the one data format all three parts share (`build/site-data.json`)
- `docs/BRIEF-content.md` — data & content (the CV becomes `content/*.yml`)
- `docs/BRIEF-pages.md` — pages & design (timeline, project pages)
- `docs/BRIEF-graph.md` — graph & integrations (skill graph, papers, code)
- `.agents/skills/cv-to-site/` — the intake skill: CV in, questions where the CV is silent,
  content files out. Your agent picks it up automatically in this repository; `/skill:cv-to-site`
  forces it.

Each person works on their own branch and only edits their own folders:

| Branch | Part |
|---|---|
| `w1-g6-1-content` | data & content |
| `w1-g6-2-pages` | pages & design |
| `w1-g6-3-graph` | graph & integrations |

## Turn a CV into the site's data, with an LLM

`cv-builder.html` is one self-contained page: no server, no install. Open it, paste your API key
(it stays in that browser, never in the file), drop a CV in (PDF, Word, OpenDocument, .txt, .md), and
it asks the model at `api.deepseek.com` to extract the same data the site is built from: timeline,
skills, projects, and one sentence per link saying how the skill was used. It then draws the graph
from that data, and offers the `content/*.yml` files to download straight into the repository.

Nothing is invented: what the CV does not say becomes a visible gap, and private details (phone,
address, date of birth, referees) are dropped before anything leaves the page.

The page is generated from `app/cv-builder.src.html`; rebuild it after changing that or the graph:

```bash
python scripts/build_app.py          # -> cv-builder.html
node scripts/test_cv_app.js          # 38 checks, no browser, no API call
```

