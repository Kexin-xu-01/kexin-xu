#!/usr/bin/env python3
"""build/site-data.json -> the graph the page draws: assets/graph/graph.json.

Owner: C.  Both the interactive graph (assets/js/graph.js) and the still image
(scripts/graph_png.py) are drawn from the same content, so they cannot disagree.

    python scripts/assemble.py
    python scripts/build_graph.py            # -> build/graph.json + assets/graph/graph.json
    python scripts/build_graph.py --check    # fail if the committed copy is out of date

`assets/graph/graph.json` is committed because the website serves it: the page fetches it at view
time, and a static host has no build step to run. `--check` keeps it honest - run it after
changing content/ and it tells you whether the committed copy still matches.

Each link carries an optional `evidence`: one sentence saying how the skill was actually used in
that project. It is what the page shows when the reader hovers or clicks, and it is the only
place that sentence may come from. It is written by hand (or by the cv-to-site skill, from the
project page), never generated at view time: a graph that improvises "how this skill was used"
would be making things up about somebody's career.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def shown(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def build(data: dict) -> dict:
    skills = data["skills"]
    projects = data["projects"]
    edges = data["edges"]

    degree: dict[str, int] = {}
    projects_of: dict[str, list[str]] = {}
    skills_of: dict[str, list[str]] = {}
    for edge in edges:
        degree[edge["skill"]] = degree.get(edge["skill"], 0) + 1
        projects_of.setdefault(edge["skill"], []).append(edge["project"])
        skills_of.setdefault(edge["project"], []).append(edge["skill"])

    nodes = [
        {
            "id": f"skill:{skill['id']}",
            "label": skill["label"],
            "kind": "skill",
            "category": skill["category"],
            # One plain sentence saying what the thing is. Without it the graph tells a visitor
            # the name of a method and nothing else, which is the complaint this answers.
            "what": (skill.get("what") or "").strip(),
            "degree": degree.get(skill["id"], 0),
            "projects": projects_of.get(skill["id"], []),
        }
        for skill in skills
    ] + [
        {
            "id": f"project:{project['id']}",
            # The graph shows the short name everywhere; project pages use the full title.
            "label": project.get("short") or project["title"],
            "short": project.get("short") or project["title"],
            "kind": "project",
            "summary": project.get("summary") or "",
            "start": project.get("start"),
            "end": project.get("end"),
            "page": project.get("page"),
            "skills": skills_of.get(project["id"], []),
            "artifacts": len(project.get("artifacts") or []),
        }
        for project in projects
    ]

    links = [
        {
            "id": f"{edge['skill']}--{edge['project']}",
            "source": f"skill:{edge['skill']}",
            "target": f"project:{edge['project']}",
            "weight": edge.get("weight", 1),
            "evidence": (edge.get("evidence") or "").strip() or None,
        }
        for edge in edges
    ]

    return {
        "meta": {
            "person": (data.get("person") or {}).get("name", ""),
            "version": data.get("version", 1),
            "counts": {
                "skills": len(skills),
                "projects": len(projects),
                "links": len(links),
                "with_evidence": sum(1 for link in links if link["evidence"]),
            },
        },
        "nodes": nodes,
        "edges": links,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "build" / "site-data.json")
    parser.add_argument("--out", type=Path, default=ROOT / "assets" / "graph" / "graph.json",
                        help="the copy the website serves (committed)")
    parser.add_argument("--build-out", type=Path, default=ROOT / "build" / "graph.json",
                        help="the working copy (git-ignored)")
    parser.add_argument("--check", action="store_true",
                        help="only compare: exit 1 if the served copy is out of date")
    args = parser.parse_args()

    data_path = args.data if args.data.is_absolute() else ROOT / args.data
    out = args.out if args.out.is_absolute() else ROOT / args.out
    build_out = args.build_out if args.build_out.is_absolute() else ROOT / args.build_out
    if not data_path.exists():
        print(f"no such file: {data_path}\nrun: python scripts/assemble.py")
        return 1

    graph = build(json.loads(data_path.read_text(encoding="utf-8")))
    text = json.dumps(graph, indent=2, ensure_ascii=False) + "\n"
    counts = graph["meta"]["counts"]

    if args.check:
        if not out.exists():
            print(f"{shown(out)} is missing: run python scripts/build_graph.py")
            return 1
        if out.read_text(encoding="utf-8") != text:
            print(f"{shown(out)} is out of date with content/: run python scripts/build_graph.py")
            return 1
        print(f"{shown(out)} is up to date")
        return 0

    for path in (build_out, out):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    print(f"wrote {shown(out)} (and {shown(build_out)}): "
          f"{counts['skills']} skills, {counts['projects']} projects, {counts['links']} links, "
          f"{counts['with_evidence']} with written evidence")
    if counts["with_evidence"] < counts["links"]:
        print(f"  {counts['links'] - counts['with_evidence']} link(s) still fall back to the "
              f"project summary on hover; see reports/gaps.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
