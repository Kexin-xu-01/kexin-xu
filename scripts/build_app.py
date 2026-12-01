#!/usr/bin/env python3
"""Build cv-builder.html: the CV page as one self-contained file.

Owner: C.

    python scripts/build_app.py                  # app/cv-builder.src.html -> cv-builder.html
    python scripts/build_app.py --check          # exit 1 if the built file is older than its parts

The workshop's brief is a single HTML file with no server: open it on a laptop, paste a key, and it
works. That means every piece has to be inside it - the page, the graph script, the PDF reader,
the skill vocabulary - so this script reads the source page and inlines what it points at, the way
scripts/build_standalone.py does for the graph page.

Two things are replaced rather than inlined, because they are data:
  - window.CV_VOCABULARY, from content/skills.yml, so the app starts from the project's closed list
  - window.GRAPH_BUNDLE, the graph's CSS, scripts and markup as strings, so the graph can be
    mounted in a frame of its own after a CV has been parsed

The API key is not here and never is: the page asks for it and keeps it in the browser.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "app" / "cv-builder.src.html"
OUTPUT = ROOT / "cv-builder.html"

LINK_RE = re.compile(r'<link\s+[^>]*rel="stylesheet"[^>]*href="([^"]+)"[^>]*>', re.I)
SCRIPT_RE = re.compile(r'<script\s+[^>]*src="([^"]+)"[^>]*>\s*</script>', re.I)

# The graph page's markup, taken from skills.qmd so there is one copy of those ids in the
# repository. If the page is restructured, the extraction fails loudly rather than drifting.
GRAPH_MARKUP_IDS = ('id="skill-graph"', 'id="graph-tooltip"', 'id="graph-panel"', 'id="graph-toolbar"', 'id="graph-table"')


def shown(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def guard(text: str) -> str:
    """Anything inlined inside <script> must not be able to close it early."""
    return text.replace("</script", "<\\/script")


def graph_markup() -> str:
    """The divs the graph script looks for, cut out of skills.qmd's raw-html blocks."""
    page = read(ROOT / "skills.qmd")
    blocks = re.findall(r"```\{=html\}\n(.*?)```", page, re.S)
    markup = []
    for block in blocks:
        if "<script" in block.lower() or "<details" in block.lower():
            continue
        if 'id="skill-graph"' in block or "graph-toolbar" in block:
            markup.append(block.strip())
    joined = "\n".join(markup)
    if 'id="skill-graph"' not in joined:
        raise SystemExit("could not find the graph markup in skills.qmd: has the page been restructured?")
    # the table fallback lives in its own <details> block, added by hand below
    if 'id="graph-table"' not in joined:
        joined += '\n<details><summary>The same data as a table</summary><div id="graph-table"></div></details>'
    return joined


def graph_bundle() -> dict:
    css = read(ROOT / "assets" / "css" / "graph.css")
    scripts = "\n;\n".join([
        read(ROOT / "assets" / "js" / "vendor" / "cytoscape.min.js"),
        read(ROOT / "assets" / "js" / "graph-data.js"),
        read(ROOT / "assets" / "js" / "graph.js"),
    ])
    return {"css": css, "scripts": scripts, "markup": graph_markup()}


def vocabulary() -> list[dict]:
    skills = yaml.safe_load(read(ROOT / "content" / "skills.yml")) or []
    return [
        {"id": s["id"], "label": s.get("label", s["id"]),
         "category": s.get("category", "method"), "what": s.get("what") or ""}
        for s in skills if isinstance(s, dict) and s.get("id")
    ]


def inline_assets(html: str) -> tuple[str, list[str]]:
    missing: list[str] = []

    def inline_link(match: re.Match) -> str:
        href = match.group(1)
        target = (SOURCE.parent / href).resolve()
        if not target.exists():
            missing.append(href)
            return match.group(0)
        return f"<style>\n{guard(read(target))}\n</style>"

    def inline_script(match: re.Match) -> str:
        src = match.group(1)
        target = (SOURCE.parent / src).resolve()
        if not target.exists():
            missing.append(src)
            return match.group(0)
        return f"<script>\n{guard(read(target))}\n</script>"

    html = LINK_RE.sub(inline_link, html)
    html = SCRIPT_RE.sub(inline_script, html)
    return html, missing


def build() -> int:
    html, missing = inline_assets(read(SOURCE))
    if missing:
        print("these files are referenced but do not exist:")
        for name in missing:
            print(f"  {name}")
        return 1

    worker = read(ROOT / "assets" / "js" / "vendor" / "pdf.worker.min.js")
    html = html.replace(
        "window.PDFJS_WORKER_SRC = window.PDFJS_WORKER_SRC || null;",
        "window.PDFJS_WORKER_SRC = " + json.dumps(worker) + ";", 1)

    html = re.sub(
        r"window\.CV_VOCABULARY = window\.CV_VOCABULARY \|\| \[.*?\];",
        lambda _m: "window.CV_VOCABULARY = " + json.dumps(vocabulary(), ensure_ascii=False) + ";",
        html, count=1, flags=re.S)

    html = html.replace(
        "window.GRAPH_BUNDLE = window.GRAPH_BUNDLE || null;",
        "window.GRAPH_BUNDLE = " + json.dumps(graph_bundle(), ensure_ascii=False) + ";", 1)

    # a leftover placeholder means a replacement silently did not happen
    for needle in ("window.CV_VOCABULARY = window.CV_VOCABULARY",
                   "window.GRAPH_BUNDLE = window.GRAPH_BUNDLE",
                   "window.PDFJS_WORKER_SRC = window.PDFJS_WORKER_SRC"):
        if needle in html:
            print(f"replacement failed: {needle}")
            return 1

    # A stamp the reader can see: "which version is this file?" has cost us two rounds already.
    core_hash = hashlib.sha256(read(ROOT / "assets" / "js" / "cv-core.js").encode()).hexdigest()[:8]
    stamp = (f"Built {datetime.now():%Y-%m-%d %H:%M} from cv-builder.src.html, "
             f"cv-core.js {core_hash}. The API key is not in this file: paste it below, "
             f"it stays in your browser.")
    html = html.replace("__BUILD_STAMP__", stamp, 1)

    OUTPUT.write_text(html, encoding="utf-8")
    size = OUTPUT.stat().st_size
    print(f"wrote {shown(OUTPUT)} ({size // 1024} KB)")
    print(f"  {len(vocabulary())} skills, graph bundle {len(graph_bundle()['scripts']) // 1024} KB, "
          f"pdf worker {len(worker) // 1024} KB")
    if re.search(r'src="\.\./assets', html):
        print("warning: some assets are still referenced by path and will not load offline")
    return 0


def check_stale() -> int:
    if not OUTPUT.exists():
        print(f"{shown(OUTPUT)} does not exist: run python scripts/build_app.py")
        return 1
    parts = [SOURCE, ROOT / "assets/js/cv-core.js", ROOT / "assets/js/graph.js",
             ROOT / "assets/js/graph-data.js", ROOT / "assets/js/vendor/cytoscape.min.js",
             ROOT / "assets/js/vendor/pdf.min.js", ROOT / "assets/js/vendor/pdf.worker.min.js",
             ROOT / "assets/css/graph.css", ROOT / "content/skills.yml", ROOT / "skills.qmd"]
    built_at = OUTPUT.stat().st_mtime
    stale = [p for p in parts if p.exists() and p.stat().st_mtime > built_at + 1]
    if stale:
        print(f"{shown(OUTPUT)} is older than:")
        for path in stale:
            print(f"  {shown(path)}")
        print("run python scripts/build_app.py")
        return 1
    print(f"{shown(OUTPUT)} is up to date ({OUTPUT.stat().st_size // 1024} KB)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="exit 1 if the built file is stale")
    args = parser.parse_args()
    if args.check:
        return check_stale()
    return build()


if __name__ == "__main__":
    sys.exit(main())
