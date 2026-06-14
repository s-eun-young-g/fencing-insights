"""Best-effort tournament -> location enrichment.

fencingtracker's bout history does not carry a venue location, so geographic stats
need a tournament-name -> location mapping. We keep this deliberately simple and
honest:

* A JSON map (``locations.json`` in the cache dir) the user can grow over time.
* An optional, conservative online lookup against AskFRED's public tournament
  search (``--geo`` on the CLI). AskFRED markup changes occasionally, so misses are
  expected and never fatal — unresolved tournaments just stay un-located and the
  geography stat falls back to grouping by tournament.

This is intentionally not a hard dependency of the core pipeline.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterable, Optional

import httpx

from ..config import Settings
from ..models import Bout

_STATE_RE = re.compile(r",\s*([A-Z]{2})\b")


class LocationMap:
    """Persistent tournament-name -> location lookup."""

    def __init__(self, path: Path):
        self.path = path
        self.data: dict[str, str] = {}
        if path.exists():
            try:
                self.data = json.loads(path.read_text())
            except json.JSONDecodeError:
                self.data = {}

    def get(self, tournament: Optional[str]) -> Optional[str]:
        if not tournament:
            return None
        return self.data.get(tournament)

    def set(self, tournament: str, location: str) -> None:
        self.data[tournament] = location

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2, sort_keys=True))


def enrich_locations(
    bouts: list[Bout],
    settings: Settings,
    *,
    online: bool = False,
) -> list[Bout]:
    """Return bouts with ``location`` filled in where resolvable.

    ``online=True`` attempts an AskFRED lookup for tournaments not already in the
    local map and caches whatever it finds.
    """
    loc_map = LocationMap(settings.cache_dir / "locations.json")
    tournaments = {b.tournament for b in bouts if b.tournament}

    if online:
        client = httpx.Client(
            headers={"User-Agent": settings.user_agent},
            timeout=settings.request_timeout, follow_redirects=True,
        )
        try:
            for name in tournaments:
                if loc_map.get(name):
                    continue
                found = _lookup_askfred(client, name)
                if found:
                    loc_map.set(name, found)
        finally:
            client.close()
        loc_map.save()

    out = []
    for b in bouts:
        loc = loc_map.get(b.tournament)
        out.append(b if loc is None else _with_location(b, loc))
    return out


def _with_location(b: Bout, location: str) -> Bout:
    import dataclasses
    return dataclasses.replace(b, location=location)


def _lookup_askfred(client: httpx.Client, name: str) -> Optional[str]:
    """Conservative AskFRED search; returns a "City, ST" string if found."""
    try:
        resp = client.get("https://www.askfred.net/results",
                          params={"search": name})
        if resp.status_code != 200:
            return None
        m = _STATE_RE.search(resp.text)
        return m.group(0).lstrip(", ") if m else None
    except httpx.HTTPError:
        return None
