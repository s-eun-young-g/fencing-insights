"""Runtime configuration: cache location, HTTP politeness, defaults.

Override any value with an environment variable (``FENCESTATS_*``). Notably set
``FENCESTATS_DEFAULT_ID`` to your own fencingtracker id so ``fencestats analyze``
works with no argument.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

__version__ = "0.1.0"

DEFAULT_CACHE_DIR = Path(
    os.environ.get("FENCESTATS_CACHE_DIR", Path.home() / ".cache" / "fencestats")
)

# A descriptive UA so the site owner can identify (and contact about) this traffic.
USER_AGENT = os.environ.get(
    "FENCESTATS_USER_AGENT",
    f"fencestats/{__version__} (open-source personal fencing analytics; "
    "+https://github.com/sofiaguerra/fencestats)",
)


@dataclass(frozen=True)
class Settings:
    cache_dir: Path = DEFAULT_CACHE_DIR
    user_agent: str = USER_AGENT
    # politeness: minimum seconds between live requests to the same host
    min_request_interval: float = float(os.environ.get("FENCESTATS_RATE", "1.0"))
    # cached pages are reused for this many hours before a live refetch
    cache_ttl_hours: float = float(os.environ.get("FENCESTATS_TTL_HOURS", "24"))
    request_timeout: float = float(os.environ.get("FENCESTATS_TIMEOUT", "30"))
    default_fencer_id: str | None = os.environ.get("FENCESTATS_DEFAULT_ID") or None

    @property
    def db_path(self) -> Path:
        return self.cache_dir / "cache.sqlite"


settings = Settings()
