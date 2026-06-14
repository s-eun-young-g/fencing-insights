"""Stat registry: each stat is a function ``df -> StatResult``.

Register with ``@stat("key", "Title")``. Reports iterate the registry, so adding a
new stat is a single decorated function — no wiring elsewhere.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

import pandas as pd


@dataclass
class StatResult:
    """The output of one stat: a headline plus an optional table."""

    key: str
    title: str
    headline: str = ""
    columns: list[str] = field(default_factory=list)
    rows: list[list] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def has_table(self) -> bool:
        return bool(self.rows)


# stat function signature: (df, ctx) -> StatResult | None
StatFn = Callable[[pd.DataFrame, dict], Optional[StatResult]]
REGISTRY: dict[str, tuple[str, StatFn]] = {}
ORDER: list[str] = []


def stat(key: str, title: str):
    def deco(fn: StatFn) -> StatFn:
        REGISTRY[key] = (title, fn)
        ORDER.append(key)
        fn._stat_key = key  # type: ignore[attr-defined]
        return fn

    return deco


def run_one(key: str, df: pd.DataFrame, ctx: Optional[dict] = None) -> Optional[StatResult]:
    title, fn = REGISTRY[key]
    try:
        return fn(df, ctx or {})
    except Exception as exc:  # a single bad stat shouldn't kill the whole report
        return StatResult(key=key, title=title, headline=f"(could not compute: {exc})")


def run_all(df: pd.DataFrame, ctx: Optional[dict] = None) -> list[StatResult]:
    results = []
    for key in ORDER:
        res = run_one(key, df, ctx)
        if res is not None:
            results.append(res)
    return results
