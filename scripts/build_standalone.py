#!/usr/bin/env python3
"""Fold the rendered skills page into one HTML file that needs no server.

Owner: C.  `quarto render` produces a page that pulls 1.2 MB of css and js from site_libs/, and
fetches assets/graph/graph.json at view time. That is right for the website and useless for
looking at the graph quickly: it needs a web server, and a file:// page cannot fetch.

This inlines every local stylesheet, script and the data, so the result opens with a double
click, works offline, and can be mailed to a co-author. It is a preview and a keepsake, not the
site: the site is _site/.

    quarto render
    python scripts/build_standalone.py                  # -> graph-demo.html
    python scripts/build_standalone.py --page _site/index.html --out /tmp/x.html
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

LINK_RE = re.compile(r'<link\b[^>]*?href="([^"]+)"[^>]*>', re.IGNORECASE)
SCRIPT_RE = re.compile(r'<script\b[^>]*?src="([^"]+)"[^>]*>\s*</script>', re.IGNORECASE)
EXTERNAL = re.compile(r"^(https?:)?//|^data:|^#")


def shown(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def resolve(url: str, base: Path) -> Path | None:
    if EXTERNAL.match(url):
        return None
    path = (base / url).resolve()
    if path.exists() and path.is_file():
        return path
    return None


def guard(text: str) -> str:
    """A </script> inside an inlined script would end the block early."""
    return text.replace("</script", "<\\/script")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--page", type=Path, default=ROOT / "_site" / "skills.html")
    parser.add_argument("--data", type=Path, default=ROOT / "assets" / "graph" / "graph.json")
    parser.add_argument("--out", type=Path, default=ROOT / "graph-demo.html")
    args = parser.parse_args()

    page = args.page if args.page.is_absolute() else ROOT / args.page
    data_path = args.data if args.data.is_absolute() else ROOT / args.data
    out = args.out if args.out.is_absolute() else ROOT / args.out
    if not page.exists():
        print(f"no such file: {page}\nrun: quarto render")
        return 1
    if not data_path.exists():
        print(f"no such file: {data_path}\nrun: python scripts/build_graph.py")
        return 1

    html = page.read_text(encoding="utf-8")
    base = page.parent
    inlined = {"styles": 0, "scripts": 0}
    missing: list[str] = []

    # A stale _site/ is the trap this script fell into once: edit assets/js/graph.js, forget
    # `quarto render`, and the "fixed" preview still contains the old code.
    stale: list[str] = []
    for url in LINK_RE.findall(html) + SCRIPT_RE.findall(html):
        target = resolve(url, base)
        if target is None:
            continue
        source = ROOT / url.lstrip("./")
        if source.exists() and source.is_file() and source.stat().st_mtime > target.stat().st_mtime + 1:
            stale.append(url)
    if stale:
        print("the rendered page is older than the sources it copies:")
        for url in sorted(set(stale)):
            print(f"  {url}  ->  _site/{url}")
        print("run: quarto render   (then this script again)")
        return 1

    def link_sub(match: re.Match[str]) -> str:
        target = resolve(match.group(1), base)
        if target is None:
            if not EXTERNAL.match(match.group(1)):
                missing.append(match.group(1))
            return match.group(0)
        inlined["styles"] += 1
        return "<style>\n" + target.read_text(encoding="utf-8", errors="replace") + "\n</style>"

    def script_sub(match: re.Match[str]) -> str:
        url = match.group(1)
        target = resolve(url, base)
        if target is None:
            if not EXTERNAL.match(url):
                missing.append(url)
            return match.group(0)
        inlined["scripts"] += 1
        body = guard(target.read_text(encoding="utf-8", errors="replace"))
        prefix = ""
        if url.endswith("graph-data.js"):
            graph = json.loads(data_path.read_text(encoding="utf-8"))
            prefix = ("<script>window.CV_GRAPH = "
                      + guard(json.dumps(graph, ensure_ascii=False))
                      + ";</script>\n")
        return prefix + "<script>\n" + body + "\n</script>"

    html = SCRIPT_RE.sub(script_sub, html)
    html = LINK_RE.sub(link_sub, html)

    # A stamp the reader can see, so "which version is this file?" never becomes a guessing game:
    # a rebuilt preview carries a new time and a different hash of graph.js.
    js_path = ROOT / "assets" / "js" / "graph.js"
    js_hash = hashlib.sha256(js_path.read_bytes()).hexdigest()[:8] if js_path.exists() else "????????"
    stamp_text = f"single-file preview · built {datetime.now():%Y-%m-%d %H:%M} · graph.js {js_hash}"
    stamp = ('<div style="position:fixed;right:8px;bottom:8px;z-index:2147483647;'
             'font:11px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#55555a;'
             'background:#fff;border:1px solid #e2e2de;border-radius:4px;padding:2px 6px;'
             'pointer-events:none;">' + stamp_text + "</div>\n")

    banner = ("<!-- single-file preview built by scripts/build_standalone.py from _site/skills.html.\n"
              "     No server and no network needed: open it with a double click. -->\n")
    html = html.replace("<!DOCTYPE html>", "<!DOCTYPE html>\n" + banner, 1)
    html = html.replace("</body>", stamp + "</body>", 1)

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")

    size = out.stat().st_size
    print(f"wrote {shown(out)} ({size // 1024} KB): inlined {inlined['styles']} stylesheets, "
          f"{inlined['scripts']} scripts and the graph data")
    leftover = [u for u in re.findall(r'(?:href|src)="([^"]+)"', html) if not EXTERNAL.match(u)]
    if leftover:
        print(f"  {len(leftover)} reference(s) still point at local files and will not load: "
              + ", ".join(sorted(set(leftover))[:6]))
    if missing:
        print(f"  {len(missing)} referenced file(s) were not found: "
              + ", ".join(sorted(set(missing))[:6]))
    print(f"build stamp: {stamp_text}")
    print("open it with a double click; no server needed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
