#!/usr/bin/env bash
# Runs before every `quarto render` (see _quarto.yml -> project: pre-render).
# Owner: B. Quarto executes this file, so it must stay executable: chmod +x scripts/prerender.sh
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/assemble.py          # content/*.yml        -> build/site-data.json
python3 scripts/render_pages.py      # build/site-data.json -> projects/<id>.qmd, _generated/*.qmd
python3 scripts/build_graph.py       # build/site-data.json -> build/graph.json (C's skill graph)
