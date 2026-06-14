"""Turn ``Bout`` objects into a tidy pandas DataFrame and provide shared filters.

The DataFrame is the single interface every stat builds on (and the future web UI
will reuse). Derived columns that nearly every stat needs — margin, season,
one-touch flag — are added here once.
"""

from __future__ import annotations

import dataclasses
from datetime import date
from typing import Iterable, Optional

import pandas as pd

from ..models import Bout


def season_of(d: Optional[date]) -> Optional[str]:
    """US fencing season label for a date (seasons run Aug 1 -> Jul 31)."""
    if d is None:
        return None
    start = d.year if d.month >= 8 else d.year - 1
    return f"{start}-{start + 1}"


def to_dataframe(bouts: Iterable[Bout]) -> pd.DataFrame:
    """Build the analytics DataFrame, adding derived columns."""
    rows = [dataclasses.asdict(b) for b in bouts]
    df = pd.DataFrame(rows)
    if df.empty:
        return df

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["win"] = df["won"].astype(int)
    df["margin"] = df["touches_for"] - df["touches_against"]
    df["abs_margin"] = df["margin"].abs()
    df["one_touch"] = df["abs_margin"] == 1
    df["is_de"] = df["round_type"] == "DE"
    df["season"] = df["date"].dt.date.map(season_of)
    return df


def anonymize(df: pd.DataFrame) -> pd.DataFrame:
    """Replace opponent identities with stable pseudonyms.

    Useful when sharing a report publicly: the subject's own stats are unchanged,
    but every opponent name/club/id is mapped to a neutral label (``Fencer 01``,
    ``Club A``). Mapping is deterministic within a report (by first appearance).
    """
    if df.empty:
        return df
    out = df.copy()

    def _mapping(series, fmt):
        labels = {}
        for i, val in enumerate(pd.unique(series.dropna())):
            labels[val] = fmt(i)
        return labels

    name_map = _mapping(out["opponent_name"], lambda i: f"Fencer {i + 1:02d}")
    club_map = _mapping(out["opponent_club"],
                        lambda i: f"Club {chr(ord('A') + i)}" if i < 26
                        else f"Club {i + 1}")
    out["opponent_name"] = out["opponent_name"].map(name_map).fillna(out["opponent_name"])
    out["opponent_club"] = out["opponent_club"].map(club_map).fillna(out["opponent_club"])
    if "opponent_id" in out:
        out["opponent_id"] = pd.NA
    return out


def filter_bouts(
    df: pd.DataFrame,
    *,
    weapon: Optional[str] = None,
    season: Optional[str] = None,
    since: Optional[date] = None,
    until: Optional[date] = None,
) -> pd.DataFrame:
    """Apply common slice filters; returns a copy."""
    if df.empty:
        return df
    out = df
    if weapon:
        out = out[out["weapon"] == weapon]
    if season:
        out = out[out["season"] == season]
    if since is not None:
        out = out[out["date"] >= pd.Timestamp(since)]
    if until is not None:
        out = out[out["date"] <= pd.Timestamp(until)]
    return out.copy()
