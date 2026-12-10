#!/usr/bin/env python3
"""build/site-data.json -> the data-driven pages of the site. Owner: B.

Quarto cannot loop over data rows, so this script writes small .qmd partials that the
hand-written pages include, plus one real page per project. Everything it writes is generated:
it lives in `_generated/` and `projects/<id>.qmd`, both git-ignored, and runs before every
render via `_quarto.yml` -> `project: pre-render`.

    python scripts/render_pages.py          # after scripts/assemble.py
    quarto render                           # runs it for you
"""
from __future__ import annotations

import html
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "build" / "site-data.json"
GEN = ROOT / "_generated"
PROJECTS = ROOT / "content" / "projects"

WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def when(value: str | None) -> str:
    if not value:
        return "present"
    year, _, month = value.partition("-")
    return f"{MONTHS[int(month) - 1]} {year}" if month else year


def word(count: int) -> str:
    """Five projects read better than 5 projects; above ten, the number is clearer."""
    return WORDS[count] if count < len(WORDS) else str(count)


def span(start: str | None, end: str | None) -> str:
    if not start:
        return when(end) if end else ""
    if start == end:
        return when(start)
    return f"{when(start)} – {when(end)}"


def esc(value: object) -> str:
    return html.escape(str(value))


def sort_key(entry: dict) -> tuple[str, str]:
    """Newest first: ongoing entries on top, then by end date, then by start date."""
    return (entry.get("end") or "9999", entry.get("start") or "0000", bool(entry.get("featured")))


def yq(value: object) -> str:
    """A string safe to put in YAML front matter."""
    return json.dumps(str(value), ensure_ascii=False)


# ---------------------------------------------------------------- pieces of markup

def chip_row(skill_ids: list[str], labels: dict[str, str], cats: dict[str, str]) -> str:
    # Under a project, show what the work was about, not the coding tools and languages.
    skill_ids = [s for s in skill_ids if cats[s] not in ("language", "tool")]
    if not skill_ids:
        return ""
    chips = "".join(
        f'<span class="chip chip--{cats[s]}">{esc(labels[s])}</span>' for s in skill_ids
    )
    return f'<p class="chips">{chips}</p>'


def timeline_items(entries: list[dict]) -> str:
    rows = []
    for entry in entries:
        kind = entry["kind"]
        note = f'<p class="timeline__note">{esc(entry["note"])}</p>' if entry.get("note") else ""
        place = f'<span class="timeline__place">{esc(entry["place"])}</span>' if entry.get("place") else ""
        rows.append(
            f'<li class="timeline__item">'
            f'<span class="timeline__when">{esc(span(entry["start"], entry["end"]))}</span>'
            f'<span class="timeline__body">'
            f'<span class="kind kind--{kind}">{"Education" if kind == "education" else "Employment"}</span>'
            f'<strong>{esc(entry["role"])}</strong>'
            f'<span class="timeline__org">{esc(entry["org"])}</span>{place}{note}'
            f"</span></li>"
        )
    return f'<ol class="timeline">{"".join(rows)}</ol>'


# Organisation -> logo path, filled from content/timeline.yml in main().
LOGOS: dict[str, str] = {}


def logo_img(org: str | None, prefix: str, cls: str) -> str:
    """The organisation's logo, if the timeline has one for it. `prefix` reaches the site root."""
    if not org or org not in LOGOS:
        return ""
    return f'<img class="{cls}" src="{esc(prefix + LOGOS[org])}" alt="{esc(org)} logo">'


def project_card(project: dict, labels, cats, href_prefix: str = "", root: str = "../") -> str:
    org = project.get("org")
    org_line = (f'<span class="card__org">{logo_img(org, root, "card__logo")}{esc(org)}</span>'
                if org else "")
    return (
        f'<a class="card" href="{esc(href_prefix + project["id"])}.html">'
        f'<span class="card__when">{esc(span(project["start"], project["end"]))}</span>'
        f"{org_line}"
        f'<span class="card__title">{esc(project["title"])}</span>'
        f'<span class="card__summary">{esc(project["summary"])}</span>'
        f"{chip_row(project['skills'], labels, cats)}"
        f"</a>"
    )


def artifacts_block(artifacts: list[dict]) -> str:
    if not artifacts:
        return ""
    names = {"doi": "paper", "pdf": "paper", "code": "code", "poster": "poster",
             "slides": "slides", "dataset": "data", "video": "video", "other": "link"}
    items = []
    for a in artifacts:
        badge = f'<span class="artifact__type">{esc(names.get(a["type"], a["type"]))}</span>'
        title = esc(a.get("title") or a.get("value") or "output")
        if a.get("url"):
            items.append(f'<li class="artifact">{badge}<a href="{esc(a["url"])}">{title}</a></li>')
        else:
            items.append(f'<li class="artifact">{badge}<span>{title}</span></li>')
    return f'<ul class="artifact-grid">{"".join(items)}</ul>'


def project_body(project_id: str) -> str:
    """The prose from content/projects/<id>.md, without its own H1 (the page title repeats it)."""
    path = PROJECTS / f"{project_id}.md"
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8")
    return re.sub(r"^#\s+.*?\n", "", text, count=1).strip()


def publications_list(pubs: list[dict], name: str) -> str:
    """Numbered list, newest first, with the site owner's name in bold."""
    if not pubs:
        return ""
    surname, _, given = name.partition(" ")
    me = re.compile(rf"\b{re.escape(given or surname)}\s+{re.escape((surname or 'X')[0])}\.?|\bXu K\.?")
    items = []
    for pub in pubs:
        authors = esc(pub["authors"])
        authors = me.sub(lambda m: f"<strong>{m.group(0)}</strong>", authors)
        venue = esc(pub["venue"])
        if pub.get("url"):
            venue = f'<a href="{esc(pub["url"])}"><em>{venue}</em></a>'
        else:
            venue = f"<em>{venue}</em>"
        status = f' <span class="pub__status">{esc(pub["status"])}</span>' if pub.get("status") else ""
        year = f" ({esc(pub['year'])})" if pub.get("year") else ""
        items.append(f'<li class="pub">{authors} {esc(pub["title"])}. {venue}{year}.{status}</li>')
    return f'<ol class="pubs">{"".join(items)}</ol>'


def awards_list(awards: list[dict]) -> str:
    if not awards:
        return ""
    rows = "".join(
        f'<li><span class="award__year">{esc(a.get("year") or "")}</span>'
        f'<span>{esc(a["text"])}</span></li>'
        for a in awards
    )
    return f'<ul class="awards">{rows}</ul>'


LICENCES = {"CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/"}


def figures_block(figures: list[dict]) -> str:
    """Figures from the project's papers, posters and blog posts, each with its source credited."""
    if not figures:
        return ""
    out = []
    for f in figures:
        src = "../" + f["src"]
        credit = esc(f["credit"])
        if f.get("url"):
            credit = f'<a href="{esc(f["url"])}">{credit}</a>'
        if f.get("license"):
            lic = f["license"]
            link = LICENCES.get(lic)
            lic_html = f'<a href="{link}">{esc(lic)}</a>' if link else esc(lic)
            credit += f", licensed under {lic_html}" + (f"; {esc(f.get('changes', 'resized'))}" if f.get("changes", "resized") else "")
        out.append(
            f'<figure class="project-figure"><a href="{esc(src)}"><img src="{esc(src)}" '
            + (f'style="max-width: {esc(f["width"])}" ' if f.get("width") else "")
            + f'alt="{esc(f["caption"])}" loading="lazy"></a>'
            f'<figcaption>{esc(f["caption"])}<span class="figure-credit">{credit}.</span>'
            f"</figcaption></figure>"
        )
    return "".join(out)


PERIOD_FILE = ROOT / "content" / "periods.yml"


def periods(projects: list[dict]) -> list[tuple[str, str, str]]:
    """The tabs of the projects page: (key, label, since), newest first.

    A site like ours can name them after the places: `content/periods.yml` says so, and
    this file never has to know whose site it is.

        - key: recent
          label: "Since 2025"
          since: "2025"
        - key: earlier
          label: "2016–2024"
          since: "0000"

    Without that file the tabs are made from the data: one per group of start years.
    A site generated from a stranger's CV therefore gets that person's years, never
    somebody else's cities.
    """
    if PERIOD_FILE.exists():
        custom = yaml.safe_load(PERIOD_FILE.read_text(encoding="utf-8")) or []
        return [(str(p["key"]), str(p["label"]), str(p.get("since") or "0000")) for p in custom]

    years = sorted({(p.get("start") or "")[:4] for p in projects if p.get("start")}, reverse=True)
    if not years:
        return [("all", "All projects", "0000")]
    size = max(1, math.ceil(len(years) / 3))
    groups = [years[i:i + size] for i in range(0, len(years), size)][:3]
    out = []
    for index, group in enumerate(groups):
        newest, oldest = group[0], group[-1]
        if index == 0:
            label = f"Since {oldest}"
        else:
            label = newest if newest == oldest else f"{oldest}–{newest}"
        out.append((f"period-{index}", label, oldest if index + 1 < len(groups) else "0000"))
    return out


def period_of(project: dict, periods_: list[tuple[str, str, str]]) -> str:
    """Which tab of the projects page the project belongs to, judged by when it started."""
    if not project.get("end"):
        return periods_[0][0]  # ongoing work belongs with the most recent projects
    start = project.get("start") or ""
    for key, _, since in periods_[:-1]:
        if start >= since:
            return key
    return periods_[-1][0]
CATEGORIES = [
    ("tool", "Tools"),
    ("technique", "Techniques"),
    ("soft", "Working with people"),
]


# ---------------------------------------------------------------- writing the pages

def write(path: Path, text: str, generated: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = text.strip() + "\n"
    if generated:
        body = (
            f"<!-- GENERATED by scripts/render_pages.py from build/site-data.json.\n"
            f"     Do not edit: the next render overwrites it. Change content/ or the script. -->\n"
            f"{body}"
        )
    path.write_text(body, encoding="utf-8")


def clean(gen: Path) -> None:
    """Remove partials from an earlier run, so a renamed tab cannot leave an orphan behind."""
    if gen.exists():
        for path in gen.glob("*.qmd"):
            path.unlink()


def main() -> int:
    if not DATA.exists():
        print(f"no {DATA.relative_to(ROOT)} - run scripts/assemble.py first", file=sys.stderr)
        return 1
    data = json.loads(DATA.read_text(encoding="utf-8"))
    clean(GEN)
    LOGOS.update({e["org"]: e["logo"] for e in data["timeline"] if e.get("logo")})
    labels = {s["id"]: s["label"] for s in data["skills"]}
    cats = {s["id"]: s["category"] for s in data["skills"]}
    projects = sorted(data["projects"], key=sort_key, reverse=True)
    timeline = sorted(data["timeline"], key=sort_key, reverse=True)

    # front page: projects marked `featured: true` in content/projects/, else the newest three
    featured = [p for p in projects if p.get("featured")] or projects[:3]
    write(
        GEN / "front-projects.qmd",
        f'<div class="card-grid">'
        f'{"".join(project_card(p, labels, cats, "projects/") for p in featured)}</div>',
    )
    write(GEN / "front-timeline.qmd", timeline_items(timeline[:3]))
    write(GEN / "publications.qmd", publications_list(data.get("publications") or [], data["person"]["name"]))
    write(GEN / "awards.qmd", awards_list(data.get("awards") or []))

    # projects page: one tab per period, and the page itself, so the tabs follow the data
    tabs = periods(projects)
    written = []
    for key, label, _ in tabs:
        cards = [p for p in projects if period_of(p, tabs) == key]
        if not cards:
            continue
        body = "\n".join(project_card(p, labels, cats) for p in cards)
        write(GEN / f"cards-{key}.qmd", f'<div class="card-grid">{body}</div>')
        written.append(f"## {label}\n\n{{{{< include ../_generated/cards-{key}.qmd >}}}}\n\n")
    write(
        ROOT / "projects" / "index.qmd",
        f"""---
title: "Projects"
format:
  html:
    page-layout: full
---

::: {{.panel-tabset}}

{''.join(written)}
:::
""",
        generated=False,
    )

    # skills page: the graph shell stays empty for C; this table is the readable fallback
    titles = {p["id"]: p["title"] for p in projects}
    for cat, _ in CATEGORIES:
        rows = []
        for skill in [s for s in data["skills"] if s["category"] == cat]:
            used = [titles[e["project"]] for e in data["edges"] if e["skill"] == skill["id"]]
            if not used:
                continue
            cells = "".join(f'<span class="chip chip--{cat}">{esc(t)}</span>' for t in used)
            rows.append(
                f'<tr><td><strong>{esc(skill["label"])}</strong></td>'
                f'<td class="num">{len(used)}</td><td>{cells}</td></tr>'
            )
        write(
            GEN / f"skills-{cat}.qmd",
            f'<table class="skills-table"><thead><tr><th>Skill</th><th>Projects</th>'
            f"<th>Used in</th></tr></thead><tbody>{''.join(rows)}</tbody></table>",
        )

    # one page per project. Front matter must be the first thing in the file, or Quarto
    # prints it as text.
    for project in projects:
        pid = project["id"]
        # Dates, logo and organisation on one line under the title, then the summary.
        when_ = span(project["start"], project["end"])
        org = project.get("org")
        meta = [f'<span>{esc(when_)}</span>'] if when_ else []
        if org:
            meta.append(f'<span class="project-org">{logo_img(org, "../", "project-logo")}{esc(org)}</span>')
        sep = '<span class="sep">·</span>'
        meta_line = f'<p class="project-meta">{sep.join(meta)}</p>'
        summary_line = f'<p class="project-summary">{esc(project["summary"])}</p>'
        outputs = artifacts_block(project["artifacts"])
        write(
            ROOT / "projects" / f"{pid}.qmd",
            f"""---
title: {yq(project['title'])}
description: {yq(project['summary'])}
sidebar: profile
body-classes: project-page
---

<!-- GENERATED by scripts/render_pages.py from build/site-data.json and
     content/projects/{pid}.md. Do not edit: the next render overwrites it. -->

{meta_line}

{summary_line}

{chip_row(project['skills'], labels, cats)}

{project_body(pid) or project['summary']}

{"## Figures" if project.get("figures") else ""}

{figures_block(project.get("figures") or [])}

{"## Outputs" if outputs else ""}

{outputs}
""",
            generated=False,
        )

    print(
        f"render_pages: {len(projects)} project pages, "
        f"{len(list(GEN.glob('*.qmd')))} partials for {len(timeline)} timeline entries"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
