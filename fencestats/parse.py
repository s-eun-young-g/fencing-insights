"""Parse a fencingtracker ``/history`` page into structured models.

The page is a sequence of event panels (``section.person-history__event-panel``).
Each panel has a header (tournament name, event link, date, the fencer's seed and
final place) and a table of bout rows. Every cell carries a clean
``data-ranking-text`` or ``data-ranking-value`` attribute, so parsing is robust to
the surrounding markup.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Optional

from selectolax.parser import HTMLParser, Node

from .models import Bout, Fencer

_ID_RE = re.compile(r"/p/(\d+)/")
_PLACE_RE = re.compile(r"Place\s+(\d+)\s+of\s+(\d+)", re.I)
_SEED_RE = re.compile(r"Seed\s+(\d+)", re.I)
_DATE_RE = re.compile(r"[A-Z][a-z]+ \d{1,2}, \d{4}")
_TABLE_RE = re.compile(r"T(\d+)", re.I)

_WEAPONS = {
    "foil": "foil",
    "epee": "epee",
    "épée": "epee",
    "epée": "epee",
    "saber": "saber",
    "sabre": "saber",
}


def _weapon_from(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    low = text.lower()
    for key, canon in _WEAPONS.items():
        if key in low:
            return canon
    return None


def _int(value: Optional[str]) -> Optional[int]:
    if value is None:
        return None
    value = value.strip()
    return int(value) if value.isdigit() else None


def _cell_text(row: Node, cls: str) -> Optional[str]:
    """Prefer the clean ``data-ranking-text`` attribute over abbreviated visible text.

    The visible cell often shows a short form (e.g. ``V`` for a victory) while the
    attribute carries the full value (``Victory``).
    """
    node = row.css_first(f".person-history__{cls}")
    if node is None:
        return None
    txt = node.attributes.get("data-ranking-text")
    if txt is None:
        txt = node.text(strip=True)
    txt = (txt or "").strip()
    return txt if txt and txt != "-" else None


def _cell_value(row: Node, cls: str) -> Optional[str]:
    node = row.css_first(f".person-history__{cls}")
    if node is None:
        return None
    return node.attributes.get("data-ranking-value")


def _parse_score(text: Optional[str]) -> tuple[Optional[int], Optional[int]]:
    """``"5:4"`` -> (5, 4), subject's touches first. Missing/odd -> (None, None)."""
    if not text or ":" not in text:
        return None, None
    a, _, b = text.partition(":")
    return _int(a), _int(b)


def parse_subject(tree: HTMLParser) -> Optional[str]:
    """Subject fencer's display name from the page heading (nickname stripped)."""
    h1 = tree.css_first("h1")
    if h1 is None:
        return None
    name = h1.text(strip=True)
    return re.sub(r"\s*\(.*\)\s*$", "", name).strip() or None


def parse_history(html: str, fencer_id: str) -> tuple[Fencer, list[Bout]]:
    """Parse a history page into the subject :class:`Fencer` and their bouts."""
    tree = HTMLParser(html)
    subject_name = parse_subject(tree) or fencer_id
    fencer = Fencer(id=fencer_id, name=subject_name)

    bouts: list[Bout] = []
    for panel in tree.css("section.person-history__event-panel"):
        meta = _parse_panel_header(panel)
        for row in panel.css("table.person-history__event-table tbody tr"):
            bout = _parse_row(row, fencer_id, meta)
            if bout is not None:
                bouts.append(bout)
    return fencer, bouts


def _parse_panel_header(panel: Node) -> dict:
    h2 = panel.css_first("h2")
    tournament = h2.text(strip=True) if h2 else None

    ev_link = panel.css_first("a.person-history__event-link")
    event_name = ev_link.text(strip=True) if ev_link else None
    event_url = ev_link.attributes.get("href") if ev_link else None

    chips = [c.text(strip=True) for c in panel.css(".person-history__meta-chip")]
    event_date: Optional[date] = None
    for chip in chips:
        if _DATE_RE.fullmatch(chip):
            try:
                event_date = datetime.strptime(chip, "%B %d, %Y").date()
            except ValueError:
                pass

    place = field_size = seed = None
    for chip in panel.css(".person-history__fact-chip"):
        text = chip.text(strip=True)
        if m := _PLACE_RE.search(text):
            place, field_size = int(m.group(1)), int(m.group(2))
        elif m := _SEED_RE.search(text):
            seed = int(m.group(1))

    return {
        "tournament": tournament,
        "event_name": event_name,
        "event_url": event_url,
        "weapon": _weapon_from(event_name),
        "date": event_date,
        "event_place": place,
        "field_size": field_size,
        "event_seed": seed,
    }


def _parse_row(row: Node, fencer_id: str, meta: dict) -> Optional[Bout]:
    result = _cell_text(row, "result-col")
    if result not in ("Victory", "Defeat"):
        return None  # ties / malformed rows are dropped
    won = result == "Victory"

    bout_kind = _cell_text(row, "bout-col") or ""
    if bout_kind.lower().startswith("pool"):
        round_type, de_table = "POOL", None
    else:
        round_type = "DE"
        m = _TABLE_RE.search(bout_kind)
        de_table = int(m.group(1)) if m else None

    tf, ta = _parse_score(_cell_text(row, "score-col"))

    opp_link = row.css_first(".person-history__opponent-col a")
    opp_id = None
    if opp_link and (m := _ID_RE.search(opp_link.attributes.get("href", ""))):
        opp_id = m.group(1)

    chance_val = _cell_value(row, "chance-col")
    win_chance = int(chance_val) / 100 if (chance_val or "").isdigit() else None

    return Bout(
        fencer_id=fencer_id,
        opponent_id=opp_id,
        opponent_name=_cell_text(row, "opponent-col") or "(unknown)",
        opponent_club=_cell_text(row, "club-col"),
        opponent_country=_cell_text(row, "country-col"),
        won=won,
        touches_for=tf,
        touches_against=ta,
        round_type=round_type,
        de_table=de_table,
        opponent_seed=_int(_cell_value(row, "seed-col")),
        opponent_rating=_cell_text(row, "rating-col"),
        win_chance=win_chance,
        tournament=meta["tournament"],
        event_name=meta["event_name"],
        weapon=meta["weapon"],
        date=meta["date"],
        event_seed=meta["event_seed"],
        event_place=meta["event_place"],
        field_size=meta["field_size"],
    )
