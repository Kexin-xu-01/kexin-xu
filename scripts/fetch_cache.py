#!/usr/bin/env python3
"""Cached, polite HTTP for the fetch_*.py scripts. Owner: C.

Import this; do not run it. It exists because of one sentence in the brief: *the workshop shares
one internet address, and the free limits are collective*. So every response is cached in
`data/cache/` and a second run makes no request at all.

    from fetch_cache import Cache

    cache = Cache()                                  # data/cache/, one request per second
    cache = Cache(refresh=True)                      # ignore the cache once
    cache = Cache(offline=True)                      # cache only, never the network
    data = cache.get_json("https://api.crossref.org/works/10.5281/zenodo.0000001")

Rules it enforces for you:
  * one request per `min_interval` seconds, no matter how many calls you make;
  * `429 Too Many Requests` and `Retry-After` are obeyed, then the request is retried once;
  * a 404 is "not there", not a crash: `get_json` returns None;
  * the cache is a plain JSON file per URL, named after the host and the path, so it can be
    read, diffed and deleted by hand. `data/` is git-ignored: nothing here is committed.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "data" / "cache"

# Identify the project honestly; some APIs refuse a request without a user agent.
USER_AGENT = "cv-to-site/1.0 (academic CV website; workshop project; 1 request/second)"


class RateLimited(Exception):
    """The server said "slow down" and meant it. Callers decide what to do without that API."""


def cache_path(url: str, cache_dir: Path = CACHE_DIR) -> Path:
    """One file per URL: host and path in the name, a hash so long URLs stay distinct."""
    parsed = urlparse(url)
    slug = re.sub(r"[^a-z0-9]+", "-", f"{parsed.netloc}{parsed.path}".lower()).strip("-")[:70]
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]
    return cache_dir / f"{slug}-{digest}.json"


class Cache:
    def __init__(
        self,
        cache_dir: Path = CACHE_DIR,
        min_interval: float = 1.1,
        offline: bool = False,
        refresh: bool = False,
    ) -> None:
        self.cache_dir = Path(cache_dir)
        self.min_interval = min_interval
        self.offline = offline
        self.refresh = refresh
        self.requests = 0
        self.hits = 0
        self._last_request = 0.0

    def _store(self, url: str, payload: object) -> None:
        path = cache_path(url, self.cache_dir)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)

    def _wait(self) -> None:
        pause = self.min_interval - (time.monotonic() - self._last_request)
        if pause > 0:
            time.sleep(pause)

    def get_json(self, url: str, headers: dict[str, str] | None = None, accept: str = "application/json"):
        """GET a URL as JSON, from the cache when possible. None means "not there"."""
        path = cache_path(url, self.cache_dir)
        if path.exists() and not self.refresh:
            self.hits += 1
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                path.unlink()  # a half-written file from an interrupted run: fetch it again
        if self.offline:
            return None

        request_headers = {"User-Agent": USER_AGENT, "Accept": accept}
        request_headers.update(headers or {})

        for attempt in (1, 2):
            self._wait()
            request = urllib.request.Request(url, headers=request_headers)
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    self._last_request = time.monotonic()
                    self.requests += 1
                    payload = json.loads(response.read().decode("utf-8"))
                self._store(url, payload)
                return payload
            except urllib.error.HTTPError as error:
                self._last_request = time.monotonic()
                self.requests += 1
                if error.code == 404:
                    return None
                if error.code == 429:
                    wait = _retry_after(error.headers.get("Retry-After"), default=5.0)
                    if attempt == 1:
                        print(f"  {_short(url)}: 429, waiting {wait:.0f}s once")
                        time.sleep(wait)
                        continue
                    raise RateLimited(url) from error
                raise
        return None  # not reached; keeps type checkers happy


def _retry_after(value: str | None, default: float = 5.0, ceiling: float = 20.0) -> float:
    """`Retry-After` is seconds, or a date; a workshop is not going to wait for a date."""
    try:
        seconds = float(value or default)
    except (TypeError, ValueError):
        return default
    return max(1.0, min(seconds, ceiling))


def _short(url: str, limit: int = 70) -> str:
    return url if len(url) <= limit else url[: limit - 1] + "\u2026"
