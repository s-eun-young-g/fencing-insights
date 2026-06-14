"""High-level glue: id -> fetched HTML -> bouts -> DataFrame.

Shared by every CLI command so fetch/parse/enrich logic lives in one place.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .analytics import to_dataframe
from .cache import Cache
from .config import Settings, settings as default_settings
from .models import Bout, Fencer
from .parse import parse_history
from .sources.askfred import enrich_locations
from .sources.fencingtracker import FencingTracker


@dataclass
class Loaded:
    fencer: Fencer
    bouts: list[Bout]
    df: pd.DataFrame


def load_fencer(
    target: str,
    *,
    settings: Settings = default_settings,
    refresh: bool = False,
    offline: bool = False,
    geo: bool = False,
) -> Loaded:
    """Fetch + parse one fencer into bouts and an analytics DataFrame."""
    cache = Cache(settings.db_path)
    client = FencingTracker(settings, cache)
    try:
        # accepts an id, a profile URL, or a fencer name (resolved via search)
        fencer_id = client.resolve(target)
        html = client.history_html(fencer_id, refresh=refresh, offline=offline)
    finally:
        client.close()
    fencer, bouts = parse_history(html, fencer_id)
    if geo:
        bouts = enrich_locations(bouts, settings, online=True)
    else:
        bouts = enrich_locations(bouts, settings, online=False)  # apply local map
    return Loaded(fencer=fencer, bouts=bouts, df=to_dataframe(bouts))
