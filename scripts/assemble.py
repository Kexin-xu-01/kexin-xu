#!/usr/bin/env python3
"""content/*.yml -> build/site-data.json, the one file B and C read.

Owner: A.  A minimal version exists so B and C are not blocked: extend it as the real
content needs it (artifacts from the fetch scripts, thumbnails, extra fields).

    python scripts/assemble.py
    python scripts/validate_data.py --data build/site-data.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

def shown(path: Path) -> str:
    """Path as written in output: relative to the project when possible."""
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)

CONTENT = ROOT / "content"
BUILD = ROOT / "build"


def load_yaml(path: Path):
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=BUILD / "site-data.json")
    args = parser.parse_args()

    person = load_yaml(CONTENT / "person.yml")
    timeline = load_yaml(CONTENT / "timeline.yml") or []
    skills = load_yaml(CONTENT / "skills.yml") or []

    projects = []
    for path in sorted((CONTENT / "projects").glob("*.yml")):
        if path.name.startswith("_"):
            continue  # templates
        project = load_yaml(path)
        project.setdefault("id", path.stem)
        if project["id"] != path.stem:
            raise SystemExit(f"{path.name}: id {project['id']!r} must equal the file name")
        project.setdefault("artifacts", [])
        project.setdefault("page", None)
        projects.append(project)

    edges = []
    for project in projects:
        # `evidence` is an optional map skill-id -> one sentence, in the project's .yml.
        # It becomes edges[].evidence, which is what the skills page shows on hover.
        notes = project.pop("evidence", None) or {}
        unknown = set(notes) - set(project.get("skills", []))
        if unknown:
            raise SystemExit(
                f"content/projects/{project['id']}.yml: evidence given for "
                f"{', '.join(sorted(unknown))}, which is not in the project's skills list"
            )
        for skill in project.get("skills", []):
            edges.append(
                {
                    "skill": skill,
                    "project": project["id"],
                    "weight": 1,
                    "evidence": notes.get(skill) or None,
                }
            )

    data = {
        "version": 1,
        "person": person,
        "timeline": timeline,
        "skills": skills,
        "projects": projects,
        "edges": edges,
    }
    # Optional extras, outside the contract's required keys: read by render_pages.py only.
    for extra in ("publications", "awards"):
        path = CONTENT / f"{extra}.yml"
        if path.exists():
            data[extra] = load_yaml(path) or []

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"wrote {shown(args.out)}: "
        f"{len(timeline)} timeline, {len(skills)} skills, {len(projects)} projects, {len(edges)} edges"
    )
    written = sum(1 for edge in edges if edge["evidence"])
    if written < len(edges):
        print(f"  {len(edges) - written} of {len(edges)} links have no `evidence:` sentence yet "
              f"(the graph falls back to the project summary)")
    print("now run: python scripts/validate_data.py --data build/site-data.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
