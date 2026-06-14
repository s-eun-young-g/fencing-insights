"""SQLite-backed cache of fetched pages.

Keeps re-runs off the network (and is the reason a full analysis hits the site
only once). Stores raw HTML keyed by URL with a fetch timestamp; callers decide
whether a cached row is fresh enough via ``cache_ttl_hours``.
"""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Optional


class Cache:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pages (
                url        TEXT PRIMARY KEY,
                body       TEXT NOT NULL,
                fetched_at REAL NOT NULL
            )
            """
        )
        self.conn.commit()

    def get(self, url: str, max_age_seconds: Optional[float]) -> Optional[str]:
        """Return cached body if present and not older than ``max_age_seconds``.

        ``max_age_seconds=None`` means "any age" (offline mode).
        """
        row = self.conn.execute(
            "SELECT body, fetched_at FROM pages WHERE url = ?", (url,)
        ).fetchone()
        if row is None:
            return None
        body, fetched_at = row
        if max_age_seconds is not None and (time.time() - fetched_at) > max_age_seconds:
            return None
        return body

    def put(self, url: str, body: str) -> None:
        self.conn.execute(
            "INSERT INTO pages (url, body, fetched_at) VALUES (?, ?, ?) "
            "ON CONFLICT(url) DO UPDATE SET body = excluded.body, "
            "fetched_at = excluded.fetched_at",
            (url, body, time.time()),
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()
