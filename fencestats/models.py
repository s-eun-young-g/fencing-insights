"""Core data models.

A ``Bout`` is the atomic unit of everything in fencestats: one recorded touch-bout
between the subject fencer and an opponent, as published on fencingtracker. Every
statistic in :mod:`fencestats.analytics` derives from a list of these.

Fields that fencingtracker does not always publish (seed, ratings, win chance,
location) are optional and may be ``None``; the analytics layer degrades gracefully
when they are missing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional


@dataclass(frozen=True)
class Fencer:
    """Identity of a fencer on fencingtracker."""

    id: str
    name: str
    club: Optional[str] = None

    @property
    def slug(self) -> str:
        """URL slug fencingtracker uses, e.g. ``Erik-Clippard``."""
        return self.name.strip().replace(" ", "-")


@dataclass(frozen=True)
class Event:
    """A single event a fencer competed in (one weapon/category at one tournament)."""

    tournament: str
    event_name: Optional[str]       # e.g. "Senior Mixed Foil"
    weapon: Optional[str]           # foil / epee / saber (inferred from event_name)
    category: Optional[str]         # e.g. "E1, SNR"
    date: Optional[date]
    place: Optional[int]            # final finishing place
    field_size: Optional[int]       # number of competitors ("X of Y")
    seed: Optional[int]             # initial (post-pools) seed into the DE bracket
    rating: Optional[str]           # the fencer's rating at the event, e.g. "E25"
    event_url: Optional[str] = None # fencingtracker /event/<id>/results link
    location: Optional[str] = None  # best-effort enrichment (city/state)


@dataclass(frozen=True)
class Bout:
    """One bout between the subject fencer and an opponent."""

    # subject
    fencer_id: str
    # opponent
    opponent_id: Optional[str]
    opponent_name: str
    opponent_club: Optional[str]
    opponent_country: Optional[str]

    # outcome
    won: bool
    touches_for: Optional[int]
    touches_against: Optional[int]

    # context
    round_type: str                 # "POOL" or "DE"
    de_table: Optional[int]         # bracket size for DE bouts (e.g. 64 from "T64")
    opponent_seed: Optional[int]
    opponent_rating: Optional[str]
    win_chance: Optional[float]     # fencingtracker's pre-bout win probability (0..1)

    # event the bout belongs to (denormalized for easy DataFrame building)
    tournament: Optional[str]
    event_name: Optional[str]
    weapon: Optional[str]
    date: Optional[date]
    event_seed: Optional[int]       # subject's seed for the whole event
    event_place: Optional[int]
    field_size: Optional[int]
    location: Optional[str] = None

    @property
    def margin(self) -> Optional[int]:
        if self.touches_for is None or self.touches_against is None:
            return None
        return self.touches_for - self.touches_against

    @property
    def is_one_touch(self) -> Optional[bool]:
        """Was the bout decided by a single touch (clutch)?"""
        m = self.margin
        return None if m is None else abs(m) == 1


@dataclass
class H2HRecord:
    """Aggregated head-to-head ledger versus a single opponent."""

    opponent_id: Optional[str]
    opponent_name: str
    wins: int = 0
    losses: int = 0
    touches_for: int = 0
    touches_against: int = 0
    last_result: Optional[bool] = None
    last_date: Optional[date] = None
    clubs: set[str] = field(default_factory=set)

    @property
    def bouts(self) -> int:
        return self.wins + self.losses

    @property
    def win_pct(self) -> float:
        return self.wins / self.bouts if self.bouts else 0.0

    @property
    def touch_diff(self) -> int:
        return self.touches_for - self.touches_against
