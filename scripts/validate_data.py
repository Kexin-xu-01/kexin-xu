#!/usr/bin/env python3
"""Check a site-data.json against docs/CONTRACT.md.

Owner: A.  B and C run it too, before they say a task is done.

    python scripts/validate_data.py                       # examples/sample-data.json
    python scripts/validate_data.py --data build/site-data.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def shown(path: Path) -> str:
    """Path as written in output: relative to the project when possible."""
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)

DATE = re.compile(r"^\d{4}(-\d{2})?$")
SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
KINDS = {"education", "employment"}
CATEGORIES = {"language", "method", "tool", "domain", "soft"}
ARTIFACT_TYPES = {"doi", "pdf", "poster", "slides", "code", "dataset", "video", "other"}


def bad_date(value: object) -> bool:
    return not (isinstance(value, str) and DATE.match(value))


def check(data: dict) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    for key in ("version", "person", "timeline", "skills", "projects", "edges"):
        if key not in data:
            errors.append(f"missing top-level key: {key}")
    if errors:
        return errors, warnings
    if data["version"] != 1:
        errors.append(f"version is {data['version']}, expected 1 (see docs/CONTRACT.md)")

    person = data["person"]
    for field in ("name", "affiliation"):
        if not person.get(field):
            errors.append(f"person.{field} is empty")
    if not isinstance(person.get("links", {}), dict):
        errors.append("person.links must be an object of name -> url")

    skill_ids = set()
    for i, skill in enumerate(data["skills"]):
        where = f"skills[{i}]"
        sid = skill.get("id", "")
        if not SLUG.match(str(sid)):
            errors.append(f"{where}.id {sid!r} is not lowercase-hyphenated")
        if sid in skill_ids:
            errors.append(f"{where}.id {sid!r} appears twice")
        skill_ids.add(sid)
        if not skill.get("label"):
            errors.append(f"{where}.label is empty")
        if skill.get("category") not in CATEGORIES:
            errors.append(f"{where}.category {skill.get('category')!r} not in {sorted(CATEGORIES)}")

    project_ids = set()
    declared_pairs = set()
    for i, project in enumerate(data["projects"]):
        where = f"projects[{i}]"
        pid = project.get("id", "")
        if not SLUG.match(str(pid)):
            errors.append(f"{where}.id {pid!r} is not lowercase-hyphenated")
        if pid in project_ids:
            errors.append(f"{where}.id {pid!r} appears twice")
        project_ids.add(pid)
        for field in ("title", "summary"):
            if not project.get(field):
                errors.append(f"{where}.{field} is empty")
        for field in ("start", "end"):
            value = project.get(field)
            if value is not None and bad_date(value):
                errors.append(f"{where}.{field} {value!r} is not YYYY or YYYY-MM")
        if project.get("start") and project.get("end") and project["start"] > project["end"]:
            errors.append(f"{where}: start {project['start']} is after end {project['end']}")
        for sid in project.get("skills", []):
            if sid not in skill_ids:
                errors.append(f"{where}.skills: {sid!r} is not in content/skills.yml")
            declared_pairs.add((sid, pid))
        for j, artifact in enumerate(project.get("artifacts", [])):
            if artifact.get("type") not in ARTIFACT_TYPES:
                errors.append(
                    f"{where}.artifacts[{j}].type {artifact.get('type')!r} not in {sorted(ARTIFACT_TYPES)}"
                )
            if not artifact.get("value"):
                warnings.append(f"{where}.artifacts[{j}].value is empty")
            if not artifact.get("url"):
                warnings.append(
                    f"{where}.artifacts[{j}] has no url - it can only be shown if a thumb exists"
                )
        page = project.get("page")
        if page is not None and not isinstance(page, str):
            errors.append(f"{where}.page must be a path string or null")

    for i, entry in enumerate(data["timeline"]):
        where = f"timeline[{i}]"
        if entry.get("kind") not in KINDS:
            errors.append(f"{where}.kind {entry.get('kind')!r} not in {sorted(KINDS)}")
        for field in ("role", "org"):
            if not entry.get(field):
                errors.append(f"{where}.{field} is empty")
        for field in ("start", "end"):
            value = entry.get(field)
            if value is not None and bad_date(value):
                errors.append(f"{where}.{field} {value!r} is not YYYY or YYYY-MM")
        if not entry.get("start"):
            errors.append(f"{where}.start is empty")
        if entry.get("start") and entry.get("end") and entry["start"] > entry["end"]:
            errors.append(f"{where}: start {entry['start']} is after end {entry['end']}")

    edge_pairs = set()
    for i, edge in enumerate(data["edges"]):
        where = f"edges[{i}]"
        sid, pid = edge.get("skill"), edge.get("project")
        if sid not in skill_ids:
            errors.append(f"{where}.skill {sid!r} is not in skills[]")
        if pid not in project_ids:
            errors.append(f"{where}.project {pid!r} is not in projects[]")
        if edge.get("weight", 1) not in (1, 2, 3):
            warnings.append(f"{where}.weight {edge.get('weight')!r} is unusual (1-3 expected)")
        evidence = edge.get("evidence")
        if evidence is not None:
            if not isinstance(evidence, str):
                errors.append(f"{where}.evidence must be a string or null")
            elif not evidence.strip():
                warnings.append(f"{where}.evidence is empty: use null instead")
            elif len(evidence.split()) > 45:
                warnings.append(
                    f"{where}.evidence is {len(evidence.split())} words; "
                    f"the panel shows one short sentence (aim under 30)"
                )
        else:
            warnings.append(
                f"{where} ({sid} in {pid}) has no evidence: the hover panel will fall back "
                f"to the project summary"
            )
        edge_pairs.add((sid, pid))

    for pair in sorted(declared_pairs - edge_pairs):
        errors.append(f"edges is missing the pair {pair[0]} -> {pair[1]} (derived from projects)")
    for pair in sorted(edge_pairs - declared_pairs):
        errors.append(f"edges has {pair[0]} -> {pair[1]} but the project does not list that skill")

    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data",
        type=Path,
        default=ROOT / "examples" / "sample-data.json",
        help="file to check (default: examples/sample-data.json)",
    )
    args = parser.parse_args()

    path = args.data if args.data.is_absolute() else ROOT / args.data
    if not path.exists():
        print(f"no such file: {path}", file=sys.stderr)
        return 1
    data = json.loads(path.read_text(encoding="utf-8"))

    errors, warnings = check(data)
    counts = {key: len(data.get(key, []) or []) for key in ("timeline", "skills", "projects", "edges")}
    print(f"{shown(path)}: " + ", ".join(f"{v} {k}" for k, v in counts.items()))
    for warning in warnings:
        print(f"  warning: {warning}")
    for error in errors:
        print(f"  ERROR:   {error}")

    if errors:
        print(f"\n{len(errors)} error(s), {len(warnings)} warning(s). Not ready.")
        return 1
    print(f"\nOK, {len(warnings)} warning(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
