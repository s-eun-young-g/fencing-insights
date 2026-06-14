"""Fetch fencer pages from fencingtracker.com.

fencingtracker serves plain server-rendered HTML (no login, no JS) and its
robots.txt is fully permissive. We still behave well: a descriptive User-Agent,
a minimum interval between live requests, and a local cache so repeated analyses
do not re-hit the site.

A fencer is identified by a numeric USFA id. The page URL also contains a name
slug, but fencingtracker redirects to the canonical slug, so we can fetch with a
placeholder and read the real name back out of the page.
"""

from __future__ import annotations

import re
import time
from typing import Optional

import httpx

from ..cache import Cache
from ..config import Settings

BASE = "https://fencingtracker.com"

# Accepts a raw id, or a full/partial fencingtracker URL, and returns the id.
_ID_RE = re.compile(r"/p/(\d+)/")


def parse_fencer_id(text: str) -> str:
    """Extract a fencingtracker numeric id from an id string or a profile URL."""
    text = text.strip()
    if text.isdigit():
        return text
    m = _ID_RE.search(text)
    if m:
        return m.group(1)
    raise ValueError(
        f"Could not parse a fencingtracker id from {text!r}. "
        "Pass a numeric id or a profile URL like "
        "https://fencingtracker.com/p/100132393/Erik-Clippard/history"
    )


class FencingTracker:
    """Polite, cached client for fencingtracker pages."""

    def __init__(self, settings: Settings, cache: Cache):
        self.settings = settings
        self.cache = cache
        self._last_request_at = 0.0
        self._client = httpx.Client(
            headers={"User-Agent": settings.user_agent},
            timeout=settings.request_timeout,
            follow_redirects=True,
        )

    # -- low level ---------------------------------------------------------
    def _throttle(self) -> None:
        elapsed = time.time() - self._last_request_at
        wait = self.settings.min_request_interval - elapsed
        if wait > 0:
            time.sleep(wait)

    def fetch(self, url: str, *, refresh: bool = False, offline: bool = False) -> str:
        """Return page HTML, using cache unless ``refresh``.

        ``offline=True`` forbids any network access and uses cache at any age.
        """
        max_age = None if offline else self.settings.cache_ttl_hours * 3600
        if not refresh:
            cached = self.cache.get(url, max_age_seconds=max_age if not offline else None)
            if cached is not None:
                return cached
        if offline:
            raise RuntimeError(f"No cached copy of {url} and offline mode is on.")
        self._throttle()
        resp = self._client.get(url)
        self._last_request_at = time.time()
        resp.raise_for_status()
        self.cache.put(str(resp.url), resp.text)
        # also key under the requested url so the next lookup is a hit
        self.cache.put(url, resp.text)
        return resp.text

    # -- high level --------------------------------------------------------
    def history_url(self, fencer_id: str, slug: str = "x") -> str:
        return f"{BASE}/p/{fencer_id}/{slug}/history"

    def history_html(self, fencer_id: str, **kw) -> str:
        return self.fetch(self.history_url(fencer_id), **kw)

    def search(self, query: str, limit: int = 10) -> list[dict]:
        """Look up fencers by name via fencingtracker's autocomplete endpoint.

        Returns a list of ``{"usfa_id": int, "name": "First-Last", "club": str}``.
        Not cached — it's a cheap POST and results change as people register.
        """
        self._throttle()
        resp = self._client.post(f"{BASE}/search", json={"query": query, "limit": limit})
        self._last_request_at = time.time()
        resp.raise_for_status()
        return resp.json()

    def resolve(self, target: str) -> str:
        """Turn an id, a profile URL, or a name into a fencingtracker id."""
        try:
            return parse_fencer_id(target)
        except ValueError:
            matches = self.search(target, limit=5)
            if not matches:
                raise ValueError(f"No fencer found matching {target!r}.")
            return str(matches[0]["usfa_id"])

    def close(self) -> None:
        self._client.close()
