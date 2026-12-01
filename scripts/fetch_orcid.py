#!/usr/bin/env python3
"""ORCID -> publications, and DOI -> metadata. Owner: C.

ORCID took the place of Google Scholar, which has no API and blocks programs. No key is
needed, every answer is cached, and nothing is guessed: a field the API does not return stays
null.

    python scripts/fetch_orcid.py                          # ORCID from build/site-data.json
    python scripts/fetch_orcid.py --orcid 0000-0002-1234-5678
    python scripts/fetch_orcid.py --enrich                 # metadata for the DOIs the site has
    python scripts/fetch_orcid.py --offline                # cache only, no requests

What it writes (both are generated, `build/` is git-ignored):
  build/orcid.json      the person's works: title, year, type, DOI, journal, citations
  build/artifacts.json  `--enrich`: what Crossref knows about each DOI already on the site,
                        plus a thumbnail suggestion where one exists

Where the data comes from:
  https://pub.orcid.org/v3.0/<orcid>/works             works, no key
  https://api.crossref.org/works/<doi>                 title, journal, year, authors, URL
  https://api.openalex.org/works/doi:<doi>             citation count (optional: it may 429)

Merging these into `content/` is person A's job: this script only *offers* the facts, in a file,
so that no one has to retype a title from a PDF.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fetch_cache import Cache, RateLimited  # noqa: E402  (after sys.path)

ORCID_WORKS = "https://pub.orcid.org/v3.0/{orcid}/works"
CROSSREF_WORK = "https://api.crossref.org/works/{doi}"
OPENALEX_WORK = "https://api.openalex.org/works/doi:{doi}"
DOI_IN_URL = re.compile(r"(10\.\d{4,9}/\S+)")


def shown(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def doi_from_url(value: str | None) -> str | None:
    """'https://doi.org/10.1234/abc' -> '10.1234/abc'. Anything else -> None."""
    if not value:
        return None
    match = DOI_IN_URL.search(unquote(value))
    return match.group(1).rstrip(".;,)").lower() if match else None


def orcid_from_url(value: str | None) -> str | None:
    """'https://orcid.org/0000-0002-1234-5678' -> '0000-0002-1234-5678'."""
    if not value:
        return None
    match = re.search(r"(\d{4}-\d{4}-\d{4}-\d{3}[\dX])", value)
    return match.group(1) if match else None


def load_json(path: Path) -> dict | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        print(f"warning: {shown(path)} is not valid JSON, ignoring it")
        return None


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- ORCID works ---


def read_works(cache: Cache, orcid: str, limit: int) -> list[dict]:
    """The works list, as flat records. The nesting in ORCID's JSON is three levels deep."""
    payload = cache.get_json(ORCID_WORKS.format(orcid=orcid))
    if payload is None:
        print(f"warning: ORCID returned nothing for {orcid} (wrong id, or no public works)")
        return []

    records: list[dict] = []
    for group in payload.get("group", []):
        for summary in group.get("work-summary", []) or []:
            title = ((summary.get("title") or {}).get("title") or {}).get("value")
            year = ((summary.get("publication-date") or {}).get("year") or {}).get("value")
            doi = None
            for external in (summary.get("external-ids") or {}).get("external-id", []) or []:
                if (external.get("external-id-type") or "").lower() == "doi":
                    doi = doi_from_url(external.get("external-id-value"))
                    if doi:
                        break
            records.append(
                {
                    "title": title,
                    "year": year,
                    "type": summary.get("type"),
                    "doi": doi,
                    "journal": (summary.get("journal-title") or {}).get("value"),
                    "url": f"https://doi.org/{doi}" if doi else None,
                    "citations": None,
                    "metadata_from": ["orcid"],
                }
            )
    # Newest first; a work without a year goes last rather than pretending to be 0.
    records.sort(key=lambda r: (r["year"] is None, -int(r["year"] or 0), r["title"] or ""))
    return records[:limit]


def crossref_metadata(cache: Cache, doi: str) -> dict:
    """What Crossref knows: the authoritative title, journal, year and author list."""
    payload = cache.get_json(CROSSREF_WORK.format(doi=doi))
    if not payload or "message" not in payload:
        return {}
    message = payload["message"]
    title = (message.get("title") or [None])[0]
    year = None
    for key in ("issued", "published-print", "published-online", "created"):
        parts = (message.get(key) or {}).get("date-parts") or [[None]]
        if parts and parts[0] and parts[0][0]:
            year = str(parts[0][0])
            break
    authors = [
        " ".join(filter(None, [author.get("given"), author.get("family")]))
        for author in message.get("author", []) or []
    ]
    return {
        "title": title,
        "year": year,
        "journal": (message.get("container-title") or [None])[0],
        "authors": [a for a in authors if a],
        "publisher": message.get("publisher"),
        "url": message.get("URL") or f"https://doi.org/{doi}",
        "type": message.get("type"),
        "metadata_from": ["crossref"],
    }


def openalex_citations(cache: Cache, doi: str) -> dict:
    """Citation count only. Optional by design: OpenAlex may rate-limit the whole workshop."""
    try:
        payload = cache.get_json(OPENALEX_WORK.format(doi=doi))
    except RateLimited:
        print("  OpenAlex is rate-limiting this address; continuing without citation counts")
        return {}
    if not payload:
        return {}
    return {
        "citations": payload.get("cited_by_count"),
        "open_access": (payload.get("open_access") or {}).get("oa_status"),
        "metadata_from": ["openalex"],
    }


def merge(base: dict, extra: dict) -> dict:
    """Crossref wins on facts, OpenAlex adds counts; nothing is filled in when both are silent."""
    out = dict(base)
    for key, value in extra.items():
        if value in (None, "", []):
            continue
        if key == "metadata_from":
            out["metadata_from"] = sorted(set(out.get("metadata_from", []) + value))
        elif key == "title" and out.get("title") and value and len(value) < len(out["title"]) * 0.6:
            continue  # a truncated title from another source is not an improvement
        else:
            out[key] = value
    return out


# ------------------------------------------------------------------------ enrich artefacts ---


def github_thumb(url: str | None) -> tuple[str | None, str | None]:
    """GitHub publishes an open-graph image for every public repo; that is a real thumbnail."""
    if not url:
        return None, None
    match = re.search(r"github\.com/([^/]+)/([^/#?]+)", url)
    if not match:
        return None, None
    owner, repo = match.group(1), match.group(2).removesuffix(".git")
    return f"https://opengraph.githubassets.com/1/{owner}/{repo}", "github-open-graph"


def enrich(data: dict, cache: Cache) -> list[dict]:
    """Every DOI already on the site, with what Crossref says about it.

    Crossref and OpenAlex publish no pictures, so a DOI gets no thumbnail: the honest answer is
    null, and the page shows the title instead. Code links get the GitHub open-graph image.
    """
    items: list[dict] = []
    for project in data.get("projects", []):
        for index, artifact in enumerate(project.get("artifacts", []) or []):
            kind = artifact.get("type")
            item = {
                "project": project["id"],
                "artifact": index,
                "type": kind,
                "value": artifact.get("value"),
                "title": artifact.get("title"),
                "url": artifact.get("url"),
                "thumb": artifact.get("thumb"),
                "thumb_source": None,
                "metadata_from": [],
            }
            if kind == "doi":
                doi = doi_from_url(artifact.get("value")) or doi_from_url(artifact.get("url"))
                if not doi:
                    print(f"warning: {project['id']}: DOI {artifact.get('value')!r} is not a DOI")
                else:
                    item = merge(item, crossref_metadata(cache, doi))
                    item = merge(item, openalex_citations(cache, doi))
                    item["doi"] = doi
                    item["url"] = item["url"] or f"https://doi.org/{doi}"
                    item["thumb_hint"] = "None available from Crossref or OpenAlex"
            elif kind == "code":
                thumb, source = github_thumb(artifact.get("url") or artifact.get("value"))
                if thumb:
                    item["thumb"] = item["thumb"] or thumb
                    item["thumb_source"] = source
            items.append(item)
    return items


# ------------------------------------------------------------------------------------ main ---


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--orcid", help="default: the orcid link in --data")
    parser.add_argument("--data", type=Path, default=ROOT / "build" / "site-data.json")
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "orcid.json")
    parser.add_argument(
        "--enrich",
        action="store_true",
        help="instead of one person's works: fetch metadata for the DOIs in --data, "
        "into build/artifacts.json",
    )
    parser.add_argument("--limit", type=int, default=20, help="works to look up (default 20)")
    parser.add_argument("--cache-dir", type=Path, default=ROOT / "data" / "cache")
    parser.add_argument("--refresh", action="store_true", help="ignore the cache, ask again")
    parser.add_argument("--offline", action="store_true", help="cache only, never the network")
    args = parser.parse_args()

    data = load_json(args.data)
    cache = Cache(cache_dir=args.cache_dir, offline=args.offline, refresh=args.refresh)

    if args.enrich:
        if data is None:
            print(f"no {shown(args.data)}: run python scripts/assemble.py first")
            return 1
        items = enrich(data, cache)
        out = ROOT / "build" / "artifacts.json"
        write_json(
            out,
            {
                "version": 1,
                "generated_from": shown(args.data),
                "checked": now(),
                "items": items,
            },
        )
        found = sum(1 for item in items if item.get("metadata_from"))
        print(
            f"wrote {shown(out)}: {len(items)} artifacts, {found} with new metadata "
            f"({cache.requests} requests, {cache.hits} from cache)"
        )
        for item in items:
            if item.get("metadata_from"):
                print(f"  {item['project']}: {item.get('title') or item['value']!r}")
        return 0

    orcid = orcid_from_url(args.orcid) or orcid_from_url(
        ((data or {}).get("person", {}).get("links", {}) or {}).get("orcid")
    )
    if not orcid:  # a missing link is a missing fact, not something to guess
        print(
            "no ORCID: pass --orcid, or add one to content/person.yml "
            "(links: orcid: https://orcid.org/...)"
        )
        return 1

    print(f"ORCID {orcid}: reading works")
    works = read_works(cache, orcid, args.limit)

    for i, work in enumerate(works):
        if not work["doi"]:
            continue
        enriched = merge(work, crossref_metadata(cache, work["doi"]))
        works[i] = merge(enriched, openalex_citations(cache, work["doi"]))

    write_json(
        args.out,
        {"version": 1, "orcid": orcid, "checked": now(), "works": works},
    )
    print(
        f"wrote {shown(args.out)}: {len(works)} works, "
        f"{sum(1 for w in works if w['doi'])} with a DOI "
        f"({cache.requests} requests, {cache.hits} from cache)"
    )
    for work in works:
        print(f"  {work.get('year') or '----'}  {work.get('title') or '(no title)'}")
    print("next: person A merges the ones that belong to a project into content/projects/*.yml")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
