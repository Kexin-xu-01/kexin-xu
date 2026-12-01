#!/usr/bin/env python3
"""GitHub repositories -> code artefacts for the project pages. Owner: C.

Public API, no key needed, but without one GitHub allows 60 requests an hour *per address*, and
everyone in the workshop shares one address. So: one call for the repo list, cached on disk, and
a second run makes none at all.

    python scripts/fetch_github.py                     # user from build/site-data.json links
    python scripts/fetch_github.py --user example
    python scripts/fetch_github.py --offline

Writes build/github.json: for each public repository that is not a fork, what a project page can
show as an artifact of type "code" — name, description, language, stars, updated date, URL, and
the open-graph thumbnail GitHub publishes for it.

    https://api.github.com/users/<user>/repos?per_page=100&sort=updated
    https://api.github.com/repos/<user>/<repo>/languages        (only with --languages)

A personal token may be supplied in GITHUB_TOKEN (never on the command line, never printed).
It raises the limit to 5000 an hour; the cache still does the real work.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fetch_cache import Cache  # noqa: E402

API = "https://api.github.com"
REPOS = API + "/users/{user}/repos?per_page=100&sort=updated"
REPOS_ORG = API + "/orgs/{user}/repos?per_page=100&sort=updated"
LANGUAGES = API + "/repos/{user}/{repo}/languages"


def shown(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def login_from_url(value: str | None) -> str | None:
    """'https://github.com/example' -> 'example'; a bare name stays a bare name."""
    if not value:
        return None
    if "://" in value:
        parts = [part for part in urlparse(value).path.split("/") if part]
        return parts[0] if parts else None
    return value.strip().lstrip("@")


def headers() -> dict[str, str]:
    """Accept header for the API version, plus a token if the environment has one."""
    accept = "application/vnd.github+json"
    token = os.environ.get("GITHUB_TOKEN")
    if token:  # kept out of all output, on purpose
        return {"Authorization": f"Bearer {token}", "Accept": accept}
    return {"Accept": accept}


def read_repos(cache: Cache, user: str) -> list[dict]:
    """The user's public repos; if that 404s, try the same name as an organisation."""
    payload = cache.get_json(REPOS.format(user=user), headers=headers())
    if payload is None:
        payload = cache.get_json(REPOS_ORG.format(user=user), headers=headers())
    if payload is None:
        print(f"warning: GitHub has no public user or organisation called {user!r}")
        return []
    if isinstance(payload, dict):  # an error object rather than a list
        print(f"warning: GitHub said: {payload.get('message')}")
        return []

    repos = []
    for repo in payload:
        if repo.get("fork") or repo.get("archived"):
            continue
        repos.append(
            {
                "type": "code",
                "value": f"{user}/{repo['name']}",
                "title": repo.get("description") or repo["name"],
                "name": repo["name"],
                "url": repo["html_url"],
                "description": repo.get("description"),
                "language": repo.get("language"),
                "topics": repo.get("topics") or [],
                "stars": repo.get("stargazers_count"),
                "updated": (repo.get("pushed_at") or repo.get("updated_at") or "")[:10] or None,
                "homepage": repo.get("homepage") or None,
                # GitHub renders this image for every public repo; it is a real thumbnail.
                "thumb": f"https://opengraph.githubassets.com/1/{user}/{repo['name']}",
                "thumb_source": "github-open-graph",
            }
        )
    return repos


def read_languages(cache: Cache, user: str, repos: list[dict]) -> None:
    """Per-repo byte counts by language — one request each, so opt in."""
    for repo in repos:
        if not repo.get("name"):
            continue
        payload = cache.get_json(LANGUAGES.format(user=user, repo=repo["name"]), headers=headers())
        if isinstance(payload, dict) and payload:
            total = sum(payload.values()) or 1
            repo["languages"] = {
                language: round(100 * size / total, 1) for language, size in payload.items()
            }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--user", help="GitHub user name; default: the github link in --data")
    parser.add_argument("--data", type=Path, default=ROOT / "build" / "site-data.json")
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "github.json")
    parser.add_argument("--languages", action="store_true", help="one extra request per repo")
    parser.add_argument("--limit", type=int, default=30, help="repos to keep (default 30)")
    parser.add_argument("--cache-dir", type=Path, default=ROOT / "data" / "cache")
    parser.add_argument("--refresh", action="store_true", help="ignore the cache, ask again")
    parser.add_argument("--offline", action="store_true", help="cache only, never the network")
    args = parser.parse_args()

    data = {}
    if args.data.exists():
        try:
            data = json.loads(args.data.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            print(f"warning: {shown(args.data)} is not valid JSON, ignoring it")

    user = login_from_url(args.user) or login_from_url(
        (data.get("person", {}).get("links", {}) or {}).get("github")
    )
    if not user:  # nothing is guessed: no link, no fetch
        print(
            "no GitHub user: pass --user, or add one to content/person.yml "
            "(links: github: https://github.com/<name>)"
        )
        return 1

    cache = Cache(cache_dir=args.cache_dir, offline=args.offline, refresh=args.refresh)
    print(f"GitHub {user}: reading public repositories")
    repos = read_repos(cache, user)
    if args.languages:
        read_languages(cache, user, repos)
    repos = repos[: args.limit]

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(
            {
                "version": 1,
                "user": user,
                "checked": now(),
                "authenticated": bool(os.environ.get("GITHUB_TOKEN")),
                "repos": repos,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(
        f"wrote {shown(args.out)}: {len(repos)} repositories "
        f"({cache.requests} requests, {cache.hits} from cache)"
    )
    for repo in repos:
        print(f"  {repo['value']:<40} {repo.get('language') or '-':<12} {repo['title'][:50]}")
    print("next: person A picks the repos that belong to a project and adds them as artifacts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
