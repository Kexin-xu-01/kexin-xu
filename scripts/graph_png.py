#!/usr/bin/env python3
"""build/site-data.json -> build/skill-graph.png, a static picture of the skill graph.

Owner: C.  This is the still image: for a slide, a poster, the README. The interactive
version (assets/js/graph.js) draws the same data in the browser; both read
build/site-data.json and nothing else, so they cannot disagree.

    python scripts/assemble.py
    python scripts/graph_png.py                  # -> build/skill-graph.png
    python scripts/graph_png.py --width 14       # bigger, for a poster

Layout: skills in a left column, grouped by category and sorted by the number of projects that
use them; projects in a right column; one curved line per link. Deterministic - the same data
gives the same picture on every run, which a forced layout with 16 nodes does not (it put the
single-project skills outside the frame and stacked three project titles on top of each other).

Why not a force-directed "hairball": with 5 projects and 16 skills, most skills have one link,
so a physical layout has nothing to pull them into place and the labels collide. A column
layout keeps every label horizontal and readable, and the category grouping is visible at a
glance. The free-form layout belongs in the browser, where the reader can drag and zoom.
"""
from __future__ import annotations

import argparse
import json
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Same colours as the --category-* tokens in assets/css/theme.css. Change both or neither.
CATEGORY_COLOURS = {
    "language": "#2f6f6a",
    "method": "#7a5ea8",
    "tool": "#b06a2c",
    "domain": "#3a6ea5",
    "soft": "#8a8a8a",
}
CATEGORY_ORDER = ["language", "method", "tool", "domain", "soft"]
INK = "#1c1c1e"
INK_SOFT = "#55555a"


def shown(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def place(skills: list[dict], projects: list[dict], edges: list[dict]) -> tuple[dict, dict]:
    """Return y positions for skills and projects. Groups by category, biggest first."""
    degree: dict[str, int] = {}
    for edge in edges:
        degree[edge["skill"]] = degree.get(edge["skill"], 0) + 1

    skill_y: dict[str, float] = {}
    headers: list[tuple[str, float, int]] = []
    y = 0.0
    for category in CATEGORY_ORDER:
        members = [s for s in skills if s["category"] == category]
        if not members:
            continue
        members.sort(key=lambda s: (-degree.get(s["id"], 0), s["label"].lower()))
        headers.append((category, y + 0.45, len(members)))
        for skill in members:
            skill_y[skill["id"]] = y
            y -= 1.0
        y -= 0.95  # a gap between categories
    bottom = y + 0.95 + 0.65  # leave room below the last skill row

    top = 0.0
    project_ids = [p["id"] for p in projects]
    project_y = {
        pid: top - i * ((top - bottom) / max(len(project_ids) - 1, 1))
        for i, pid in enumerate(project_ids)
    }
    return skill_y, project_y, headers, degree


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "build" / "site-data.json")
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "skill-graph.png")
    parser.add_argument("--width", type=float, default=11.0, help="figure width in inches")
    parser.add_argument("--dpi", type=int, default=200)
    args = parser.parse_args()

    data_path = args.data if args.data.is_absolute() else ROOT / args.data
    out = args.out if args.out.is_absolute() else ROOT / args.out
    if not data_path.exists():
        print(f"no such file: {data_path}\nrun: python scripts/assemble.py")
        return 1

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.path import Path as MplPath
    from matplotlib.patches import PathPatch

    data = json.loads(data_path.read_text(encoding="utf-8"))
    skills, projects, edges = data["skills"], data["projects"], data["edges"]
    if not skills or not projects:
        print("nothing to draw: no skills or no projects")
        return 1

    skill_y, project_y, headers, degree = place(skills, projects, edges)
    span = abs(min(skill_y.values()) - max(skill_y.values()))
    height = max(5.5, (span + 3.2) * args.width / 11.0 * 0.32)

    fig, ax = plt.subplots(figsize=(args.width, height))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    category_of = {s["id"]: s["category"] for s in skills}
    label_of = {p["id"]: p["title"] for p in projects}
    skills_of: dict[str, list[str]] = {}
    for edge in edges:
        skills_of.setdefault(edge["project"], []).append(edge["skill"])

    for edge in edges:  # one curve per link, so a project's reach is visible at a glance
        y0, y1 = skill_y[edge["skill"]], project_y[edge["project"]]
        path = MplPath(
            [(0.0, y0), (0.45, y0), (0.55, y1), (1.0, y1)],
            [MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4],
        )
        ax.add_patch(PathPatch(path, fill=False, linewidth=1.1, alpha=0.45,
                               color=CATEGORY_COLOURS.get(category_of[edge["skill"]], INK_SOFT),
                               capstyle="round"))

    for skill in skills:  # skills: size = how many projects use it
        y = skill_y[skill["id"]]
        ax.scatter([0.0], [y], s=110 + 105 * degree.get(skill["id"], 0),
                   color=CATEGORY_COLOURS.get(skill["category"], INK_SOFT),
                   edgecolors="white", linewidths=1.5, zorder=5)
        ax.text(-0.07, y, skill["label"], ha="right", va="center", fontsize=9,
                color=INK, zorder=6)

    for project in projects:  # projects: squares, size = how many skills they use
        y = project_y[project["id"]]
        ax.scatter([1.0], [y], s=520 + 22 * len(skills_of.get(project["id"], [])),
                   marker="s", color=INK, edgecolors="white", linewidths=1.5, zorder=5)
        ax.text(1.07, y, textwrap.fill(project["title"], 34), ha="left", va="center",
                fontsize=9.5, color=INK, fontweight="bold", zorder=6)

    for category, y, count in headers:  # the group headings hold the picture together
        ax.text(0.0, y, f"{category.upper()}  ({count})", ha="center", va="bottom",
                fontsize=8.2, fontweight="bold",
                color=CATEGORY_COLOURS.get(category, INK_SOFT), zorder=6)
        ax.axhline(y - 0.42, xmin=0.0, xmax=1.0, color=CATEGORY_COLOURS.get(category, INK_SOFT),
                   alpha=0.13, linewidth=6, zorder=0)

    ax.set_title("Skills and the projects that use them", fontsize=15.5, color=INK,
                 loc="left", pad=30, fontweight="bold")
    ax.text(0, 1.028, f"{len(skills)} skills in {len(headers)} categories · {len(projects)} projects"
                      f" · {len(edges)} links · size = number of links",
            transform=ax.transAxes, fontsize=9.2, color=INK_SOFT, va="bottom")
    ax.text(0, -0.02, f"from {data['person']['name']}'s CV — generated by scripts/graph_png.py",
            transform=ax.transAxes, fontsize=8, color=INK_SOFT)

    ax.set_xlim(-0.72, 1.32)
    ax.set_ylim(min(skill_y.values()) - 1.15, 1.05)
    ax.axis("off")

    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=args.dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"wrote {shown(out)} ({out.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
