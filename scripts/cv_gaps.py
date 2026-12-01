#!/usr/bin/env python3
"""Report what the content is missing, so the agent asks instead of inventing.

Owner: A.  Used by the `cv-to-site` skill (see .agents/skills/cv-to-site/SKILL.md), step 4.
Reads build/site-data.json, optionally the CV text, and scans content/ for placeholders.

    python scripts/assemble.py
    python scripts/cv_gaps.py --data build/site-data.json --cv data/cv-text.txt

Writes reports/gaps.md: blocking / important / nice, each item with a suggested question.
Exit code 1 when anything blocking remains, so a script can stop there.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def shown(path: Path) -> str:
    """Path as written in output: relative to the project when possible."""
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)

DATE = re.compile(r"^\d{4}(-\d{2})?$")
DOI = re.compile(r"^10\.\d{4,9}/\S+$")
PLACEHOLDER = re.compile(r"\b(TODO|TBD|FIXME|lorem ipsum)\b", re.IGNORECASE)
SEVERITY_ORDER = ("blocking", "important", "nice")


def month_index(value: object) -> int | None:
    """'2021' -> year*12, '2021-09' -> year*12+8. None when not a valid date."""
    if not isinstance(value, str) or not DATE.match(value):
        return None
    parts = value.split("-")
    return int(parts[0]) * 12 + (int(parts[1]) - 1 if len(parts) > 1 else 0)


def month_label(index: int) -> str:
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


class Report:
    def __init__(self) -> None:
        self.items: list[tuple[str, str, str, str]] = []  # severity, where, message, ask

    def add(self, severity: str, where: str, message: str, ask: str) -> None:
        self.items.append((severity, where, message, ask))

    def count(self, severity: str) -> int:
        return sum(1 for item in self.items if item[0] == severity)

    def render(self, sources: list[str]) -> str:
        lines = ["# Gap report", ""]
        lines.append("Generated from " + ", ".join(f"`{s}`" for s in sources) + f" on {date.today()}.")
        lines.append("")
        lines.append(" · ".join(f"**{s.capitalize()}**: {self.count(s)}" for s in SEVERITY_ORDER))
        lines.append("")
        if not self.items:
            lines.append("Nothing missing: every field the site needs is present.")
            return "\n".join(lines) + "\n"
        for severity in SEVERITY_ORDER:
            group = [item for item in self.items if item[0] == severity]
            if not group:
                continue
            lines.append(f"## {severity.capitalize()} ({len(group)})")
            lines.append("")
            for _, where, message, ask in group:
                lines.append(f"- [ ] **{where}** — {message}")
                if ask:
                    lines.append(f"  → ask: {ask}")
            lines.append("")
        lines.append("Turn each item into one short question (see "
                     "`.agents/skills/cv-to-site/references/gap-report.md`). "
                     "Never fill a gap with a guess.")
        return "\n".join(lines) + "\n"


def is_placeholder(value: object) -> bool:
    return isinstance(value, str) and bool(PLACEHOLDER.search(value))


def check_person(report: Report, person: dict) -> None:
    for field in ("name", "affiliation"):
        value = person.get(field)
        if not value or is_placeholder(value):
            report.add("blocking", f"person.{field}", "empty or still the template",
                       f"what is your {field}?")
    links = person.get("links") or {}
    if not links:
        report.add("important", "person.links", "no links at all", "ORCID and GitHub?")
    else:
        if not links.get("orcid"):
            report.add("important", "person.links.orcid", "no ORCID",
                       "ORCID lets us pull your publication list automatically")
        if not links.get("github"):
            report.add("nice", "person.links.github", "no GitHub", "GitHub user name?")
    if person.get("email"):
        if is_placeholder(person.get("email")):
            report.add("important", "person.email", "still the template",
                       "show an email on the site, and which one?")
        else:
            report.add("nice", "person.email", "a public email will be scraped by spam bots",
                       "show it anyway, or omit it?")


def check_timeline(report: Report, entries: list[dict]) -> None:
    if not entries:
        report.add("blocking", "timeline", "no education or employment entries",
                   "send your CV, or list the degrees and jobs")
        return
    parsed: list[tuple[int, int, int, dict]] = []
    for i, entry in enumerate(entries):
        where = f"timeline[{i}] ({entry.get('role') or 'unnamed'})"
        for field in ("role", "org"):
            if not entry.get(field) or is_placeholder(entry.get(field)):
                report.add("blocking", f"{where}.{field}", "empty or still the template",
                           f"which {field} is this entry?")
        start, end = month_index(entry.get("start")), month_index(entry.get("end"))
        if entry.get("start") is None:
            report.add("blocking", f"{where}.start", "no start date",
                       "when did it start? A year is enough, I will not invent months")
        elif start is None:
            report.add("blocking", f"{where}.start", f"{entry.get('start')!r} is not YYYY or YYYY-MM",
                       f"the correct start of {entry.get('role')}?")
        if entry.get("end") is None and entry.get("start"):
            report.add("important", f"{where}.end", "no end date, so it shows as ongoing",
                       f"is {entry.get('role')} still ongoing? If it ended, which month?")
        elif entry.get("end") is not None and end is None:
            report.add("blocking", f"{where}.end", f"{entry.get('end')!r} is not YYYY or YYYY-MM",
                       f"the correct end of {entry.get('role')}?")
        if start is not None and end is not None:
            if start > end:
                report.add("blocking", f"{where}", f"starts {entry['start']} after it ends {entry['end']}",
                           "which of the two dates is right?")
            else:
                parsed.append((start, end, i, entry))
        elif start is not None:
            parsed.append((start, date.today().year * 12 + date.today().month - 1, i, entry))

    parsed.sort()
    for (s1, e1, _, first), (s2, e2, _, second) in zip(parsed, parsed[1:]):
        if s2 - e1 > 6:
            report.add("important", "timeline", f"gap between {month_label(e1)} and {month_label(s2)} "
                       f"({first.get('role')} → {second.get('role')})",
                       "was that a break, leave, or something not on the CV?")
    employment = [entry for _, _, _, entry in parsed if entry.get("kind") == "employment"]
    for i, first in enumerate(employment):
        for second in employment[i + 1:]:
            a, b = month_index(first.get("start")), month_index(second.get("start"))
            if a is not None and b is not None:
                end_a = month_index(first.get("end"))
                if end_a is not None and b <= end_a:
                    report.add("nice", f"timeline ({first.get('role')} / {second.get('role')})",
                               "two jobs at the same time",
                               "was one part-time? A note makes the timeline honest")


def check_projects(report: Report, projects: list[dict]) -> None:
    if not projects:
        report.add("blocking", "projects", "no projects at all",
                   "which 3-5 pieces of work should have their own page?")
        return
    for project in projects:
        pid = project.get("id", "?")
        where = f"project {pid}"
        summary = project.get("summary") or ""
        if not summary or is_placeholder(summary):
            report.add("blocking", f"{where}.summary", "empty or still the template",
                       f"one sentence on what {project.get('title') or pid} was?")
        elif len(re.findall(r"\w+", summary)) < 15:
            report.add("important", f"{where}.summary", "shorter than 15 words",
                       "what was the problem, and what came out of it?")
        if not project.get("skills"):
            report.add("important", f"{where}.skills", "no skills tagged",
                       "which skills did this project actually use?")
        if not project.get("artifacts"):
            report.add("important", f"{where}.artifacts", "no paper, poster, code or dataset",
                       "is there an output, or is this unpublished work?")
        for j, artifact in enumerate(project.get("artifacts") or []):
            kind, value = artifact.get("type"), artifact.get("value") or ""
            if kind == "doi" and not DOI.match(str(value).replace("https://doi.org/", "")):
                report.add("important", f"{where}.artifacts[{j}]", f"DOi {value!r} is not a DOI",
                           "the DOI, e.g. 10.5281/zenodo.1234567?")
            if not artifact.get("url") and not artifact.get("thumb"):
                report.add("nice", f"{where}.artifacts[{j}]", "no url and no thumbnail, cannot be shown",
                           "a link, or a thumbnail image?")
        body = ROOT / "content" / "projects" / f"{pid}.md"
        if not project.get("page"):
            report.add("important", f"{where}.page", "no page",
                       "does this project deserve a page, or only a card?")
        elif not body.exists():
            report.add("important", f"{where}", f"page body content/projects/{pid}.md is missing",
                       "who should draft it, and from what?")
        elif is_placeholder(body.read_text(encoding="utf-8")):
            report.add("important", f"{where}", f"content/projects/{pid}.md is still the template",
                       "what should the page say?")


def check_skills(report: Report, skills: list[dict], edges: list[dict], cv_text: str | None) -> None:
    if not skills:
        report.add("blocking", "skills", "empty skill vocabulary",
                   "send your CV, or list the skills yourself")
        return
    degree: dict[str, int] = {}
    for edge in edges:
        degree[edge["skill"]] = degree.get(edge["skill"], 0) + 1
    for skill in skills:
        sid = skill.get("id", "?")
        count = degree.get(sid, 0)
        if count == 0:
            report.add("important", f"skill {sid}", "used by no project - a floating dot on the graph",
                       f"which project did {skill.get('label', sid)} belong to, or shall I drop it?")
        elif count == 1:
            report.add("nice", f"skill {sid}", "used by only one project",
                       "was it also used somewhere else?")
    if cv_text:
        lowered = cv_text.lower()
        for skill in skills:
            sid = str(skill.get("id", ""))
            label = str(skill.get("label", sid)).lower()
            if label not in lowered and sid.replace("-", " ") not in lowered:
                report.add("nice", f"skill {sid}", "never appears in the CV text",
                           "was this added by hand? Check the spelling with the CV")


def check_evidence(report: Report, skills: list[dict], projects: list[dict],
                   edges: list[dict]) -> None:
    """edges[].evidence is the sentence the skills page shows on hover."""
    label_of = {s["id"]: s["label"] for s in skills}
    title_of = {p["id"]: p["title"] for p in projects}
    missing = [e for e in edges if not (e.get("evidence") or "").strip()]
    if not missing:
        return
    examples = ", ".join(
        f"{label_of.get(e['skill'], e['skill'])} in {title_of.get(e['project'], e['project'])}"
        for e in missing[:3]
    )
    report.add(
        "important",
        "edges.evidence",
        f"{len(missing)} of {len(edges)} links have no sentence saying how the skill was used "
        f"(e.g. {examples})",
        "draft them from the project pages one link at a time, and have the author check each",
    )


def check_content_placeholders(report: Report) -> None:
    content = ROOT / "content"
    if not content.is_dir():
        return
    for path in sorted(content.rglob("*")):
        if path.suffix not in {".yml", ".yaml", ".md"} or not path.is_file():
            continue
        if path.name.startswith("_"):
            continue  # templates: they are supposed to contain TODO
        text = path.read_text(encoding="utf-8")
        found = PLACEHOLDER.findall(text)
        if found:
            report.add("blocking", shown(path), f"still contains {len(found)} placeholder(s)",
                       "fill this in, or delete the file if it is not needed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "build" / "site-data.json")
    parser.add_argument("--cv", type=Path, default=ROOT / "data" / "cv-text.txt",
                        help="CV text from scripts/ingest_cv.py, optional")
    parser.add_argument("--out", type=Path, default=ROOT / "reports" / "gaps.md")
    args = parser.parse_args()

    data_path = args.data if args.data.is_absolute() else ROOT / args.data
    if not data_path.exists():
        print(f"no such file: {data_path}\nrun: python scripts/assemble.py")
        return 1
    data = json.loads(data_path.read_text(encoding="utf-8"))

    cv_path = args.cv if args.cv.is_absolute() else ROOT / args.cv
    cv_text = cv_path.read_text(encoding="utf-8", errors="replace") if cv_path.exists() else None

    report = Report()
    check_person(report, data.get("person") or {})
    check_timeline(report, data.get("timeline") or [])
    check_projects(report, data.get("projects") or [])
    check_skills(report, data.get("skills") or [], data.get("edges") or [], cv_text)
    check_evidence(report, data.get("skills") or [], data.get("projects") or [], data.get("edges") or [])
    check_content_placeholders(report)

    sources = [shown(data_path)]
    if cv_text is not None:
        sources.append(shown(cv_path))

    out = args.out if args.out.is_absolute() else ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report.render(sources), encoding="utf-8")

    print(f"wrote {shown(out)}")
    print(" · ".join(f"{s}: {report.count(s)}" for s in SEVERITY_ORDER))
    if report.count("blocking"):
        print("\nblocking gaps remain - ask the user before writing anything else")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
