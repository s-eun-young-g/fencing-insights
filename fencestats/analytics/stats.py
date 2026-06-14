"""The stat catalog.

Each function takes the analytics DataFrame (see :mod:`fencestats.analytics.core`)
plus a context dict and returns a :class:`StatResult`. They are registered via the
``@stat`` decorator so reports can iterate them generically.

Everything degrades gracefully: a stat returns a "not enough data" headline rather
than raising when the inputs it needs (seeds, scores, win chances, locations) are
missing.
"""

from __future__ import annotations

from typing import Optional

import pandas as pd

from .registry import StatResult, stat

# Minimum bouts before we'll call someone a rival / a club a pattern.
MIN_RIVAL_BOUTS = 3
MIN_GROUP_BOUTS = 4


def _pct(num: float, denom: float) -> str:
    return f"{100 * num / denom:.0f}%" if denom else "—"


def _wl(df: pd.DataFrame) -> tuple[int, int]:
    wins = int(df["win"].sum())
    return wins, len(df) - wins


def _record(df: pd.DataFrame) -> str:
    w, l = _wl(df)
    return f"{w}-{l} ({_pct(w, w + l)})"


# --------------------------------------------------------------------------
# 1. Head-to-head ledger
# --------------------------------------------------------------------------
@stat("h2h", "Head-to-head — who you fence most")
def head_to_head(df: pd.DataFrame, ctx: dict) -> Optional[StatResult]:
    if df.empty:
        return None
    res = StatResult(
        key="h2h",
        title="Head-to-head — who you fence most",
        columns=["Opponent", "Bouts", "W-L", "Win%", "Touch ±", "Last"],
    )
    grouped = df.groupby("opponent_name", dropna=False)
    table = []
    for name, sub in grouped:
        w, l = _wl(sub)
        td = int((sub["touches_for"] - sub["touches_against"]).sum())
        last = sub.sort_values("date").iloc[-1]
        last_str = ("W" if last["win"] else "L")
        if pd.notna(last["date"]):
            last_str += f" {last['date'].date()}"
        table.append((name, w + l, w, l, td, last_str, last["date"]))
    table.sort(key=lambda r: (-r[1], -r[2]))
    most = table[0]
    res.headline = (
        f"You've fenced {most[0]} the most: {most[1]} bouts, "
        f"{most[2]}-{most[3]} ({_pct(most[2], most[1])})."
    )
    for name, n, w, l, td, last_str, _ in table[:20]:
        res.rows.append([name, n, f"{w}-{l}", _pct(w, n), f"{td:+d}", last_str])
    return res


# --------------------------------------------------------------------------
# 2. Nemesis & favorite victim
# --------------------------------------------------------------------------
@stat("rivals", "Nemesis & favorite victim")
def rivals(df: pd.DataFrame, ctx: dict) -> Optional[StatResult]:
    if df.empty:
        return None
    recs = []
    for name, sub in df.groupby("opponent_name", dropna=False):
        w, l = _wl(sub)
        n = w + l
        if n >= MIN_RIVAL_BOUTS:
            recs.append((name, n, w, l, w / n))
    res = StatResult(key="rivals", title="Nemesis & favorite victim",
                     columns=["Type", "Opponent", "Bouts", "W-L", "Win%"])
    if not recs:
        res.headline = f"No opponent fenced {MIN_RIVAL_BOUTS}+ times yet."
        return res
    nemesis = min(recs, key=lambda r: (r[4], -r[3]))      # lowest win%, then most losses
    victim = max(recs, key=lambda r: (r[4], r[2]))         # highest win%, then most wins
    # closest rivalry: most bouts among those nearest a 50/50 split
    rivalry = min(recs, key=lambda r: (abs(r[4] - 0.5), -r[1]))
    res.headline = (
        f"Nemesis: {nemesis[0]} ({nemesis[2]}-{nemesis[3]}).  "
        f"Favorite victim: {victim[0]} ({victim[2]}-{victim[3]})."
    )
    for label, r in (("Nemesis", nemesis), ("Favorite victim", victim),
                     ("Closest rivalry", rivalry)):
        res.rows.append([label, r[0], r[1], f"{r[2]}-{r[3]}", _pct(r[2], r[1])])
    return res


# --------------------------------------------------------------------------
# 3. Clutch — bouts decided by a single touch
# --------------------------------------------------------------------------
@stat("clutch", "Clutch — one-touch bouts")
def clutch(df: pd.DataFrame, ctx: dict) -> Optional[StatResult]:
    scored = df.dropna(subset=["margin"])
    if scored.empty:
        return None
    one = scored[scored["one_touch"]]
    res = StatResult(key="clutch", title="Clutch — bouts decided by a single touch",
                     columns=["Situation", "Bouts", "W-L", "Win%"])
    if one.empty:
        res.headline = "No one-touch bouts on record."
        return res
    w, l = _wl(one)
    overall = scored["win"].mean()
    res.headline = (
        f"In one-touch bouts you're {w}-{l} ({_pct(w, w + l)}) — "
        f"vs {overall * 100:.0f}% overall."
    )
    for label, sub in (
        ("All one-touch", one),
        ("One-touch in pools", one[~one["is_de"]]),
        ("One-touch in DEs", one[one["is_de"]]),
    ):
        if len(sub):
            ww, ll = _wl(sub)
            res.rows.append([label, ww + ll, f"{ww}-{ll}", _pct(ww, ww + ll)])
    return res


# --------------------------------------------------------------------------
# 4. Geography (best-effort)
# --------------------------------------------------------------------------
@stat("geography", "Geography — where you fence best & worst")
def geography(df: pd.DataFrame, ctx: dict) -> Optional[StatResult]:
    if df.empty:
        return None
    has_loc = df["location"].notna().any()
    key = "location" if has_loc else "tournament"
    res = StatResult(
        key="geography",
        title="Geography — where you fence best & worst",
        columns=[("Location" if has_loc else "Tournament"), "Bouts", "W-L", "Win%"],
    )
    if not has_loc:
        res.notes.append(
            "Location data unavailable — grouped by tournament. "
            "Enable AskFRED enrichment for true geographic stats."
        )
    rows = []
    for place, sub in df.groupby(key, dropna=True):
        w, l = _wl(sub)
        if w + l >= MIN_GROUP_BOUTS:
            rows.append((place, w + l, w, l, w / (w + l)))
    if not rows:
        res.headline = "Not enough bouts per venue yet."
        return res
    rows.sort(key=lambda r: (-r[4], -r[1]))
    best, worst = rows[0], rows[-1]
    res.headline = (
        f"Best at {best[0]} ({_pct(best[2], best[1])}); "
        f"worst at {worst[0]} ({_pct(worst[2], worst[1])})."
    )
    for place, n, w, l, _ in rows[:15]:
        res.rows.append([place, n, f"{w}-{l}", _pct(w, n)])
    return res


# --------------------------------------------------------------------------
# helper: collapse bouts to one row per event
# --------------------------------------------------------------------------
def _events(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    keys = ["tournament", "event_name", "date"]
    agg = df.groupby(keys, dropna=False).agg(
        event_seed=("event_seed", "first"),
        event_place=("event_place", "first"),
        field_size=("field_size", "first"),
        weapon=("weapon", "first"),
        bouts=("win", "size"),
    ).reset_index()
    return agg


# --------------------------------------------------------------------------
# 5. Seed performance
# --------------------------------------------------------------------------
@stat("seeding", "Seed performance — over vs under")
def seeding(df: pd.DataFrame, ctx: dict) -> Optional[StatResult]:
    ev = _events(df)
    ev = ev.dropna(subset=["event_seed", "event_place"])
    res = StatResult(key="seeding", title="Seed performance — do you beat your seed?",
                     columns=["Outcome", "Events", "Share"])
    if ev.empty:
        res.headline = "No events with both a seed and a final place on record."
        return res
    # lower place number = better finish; finishing above seed = place < seed
    diff = ev["event_seed"] - ev["event_place"]   # positive = finished better than seed
    above = int((diff > 0).sum())
    same = int((diff == 0).sum())
    below = int((diff < 0).sum())
    n = len(ev)
    avg_gain = diff.mean()
    res.headline = (
        f"You finish above your seed {_pct(above, n)} of the time "
        f"(avg {avg_gain:+.1f} places vs seed across {n} events)."
    )
    res.rows = [
        ["Above seed", above, _pct(above, n)],
        ["At seed", same, _pct(same, n)],
        ["Below seed", below, _pct(below, n)],
    ]
    return res


# --------------------------------------------------------------------------
# 6. DE upsets — suffered and inflicted
# --------------------------------------------------------------------------
@stat("upsets", "DE upsets — suffered & giant-kills")
def upsets(df: pd.DataFrame, ctx: dict) -> Optional[StatResult]:
    de = df[df["is_de"]].dropna(subset=["opponent_seed", "event_seed"])
    res = StatResult(key="upsets", title="Direct-elimination upsets",
                     columns=["Scenario", "Count", "Of", "Rate"])
    if de.empty:
        res.headline = "No DE bouts with both seeds known."
        return res
    # you are favored when your seed number is lower than opponent's
    favored = de[de["event_seed"] < de["opponent_seed"]]
    underdog = de[de["event_seed"] > de["opponent_seed"]]
    upset_losses = int((~favored["won"].astype(bool)).sum())
    giant_kills = int(underdog["won"].sum())
    res.headline = (
        f"Upset in DE (lost as favorite) {upset_losses}/{len(favored)} "
        f"({_pct(upset_losses, len(favored))}); "
        f"giant-kills (won as underdog) {giant_kills}/{len(underdog)} "
        f"({_pct(giant_kills, len(underdog))})."
    )
    res.rows = [
        ["Upset as favorite (lost)", upset_losses, len(favored),
         _pct(upset_losses, len(favored))],
        ["Giant-kill as underdog (won)", giant_kills, len(underdog),
         _pct(giant_kills, len(underdog))],
    ]
    return res


# --------------------------------------------------------------------------
# 7. Pool dominance
# --------------------------------------------------------------------------
@stat("pools", "Pool dominance")
def pools(df: pd.DataFrame, ctx: dict) -> Optional[StatResult]:
    pool = df[~df["is_de"]]
    if pool.empty:
        return None
    w, l = _wl(pool)
    res = StatResult(key="pools", title="Pool dominance",
                     columns=["Metric", "Value"])
    # per-event pool record to find undefeated pools
    undef = total_pools = 0
    for _, sub in pool.groupby(["tournament", "event_name", "date"], dropna=False):
        total_pools += 1
        if sub["win"].all():
            undef += 1
    five_oh = pool[(pool["touches_for"] == 5) & (pool["touches_against"] == 0)]
    indicator = int((pool["touches_for"] - pool["touches_against"]).sum())
    res.headline = (
        f"Pool record {w}-{l} ({_pct(w, w + l)}); "
        f"{undef}/{total_pools} pools undefeated ({_pct(undef, total_pools)})."
    )
    res.rows = [
        ["Pool win %", _pct(w, w + l)],
        ["Undefeated pools", f"{undef}/{total_pools} ({_pct(undef, total_pools)})"],
        ["Cumulative indicator", f"{indicator:+d}"],
        ["5-0 pool wins", str(len(five_oh))],
    ]
    return res


# --------------------------------------------------------------------------
# 8. Streaks & current form
# --------------------------------------------------------------------------
@stat("streaks", "Streaks & current form")
def streaks(df: pd.DataFrame, ctx: dict) -> Optional[StatResult]:
    if df.empty:
        return None
    # chronological: stable sort by date keeps within-event page order (pool->DE)
    chrono = df.sort_values("date", kind="stable")
    results = chrono["win"].tolist()
    best_w = best_l = cur_w = cur_l = 0
    for r in results:
        if r:
            cur_w += 1
            cur_l = 0
        else:
            cur_l += 1
            cur_w = 0
        best_w = max(best_w, cur_w)
        best_l = max(best_l, cur_l)
    # current streak from the tail
    cur_len = 0
    last = results[-1]
    for r in reversed(results):
        if r == last:
            cur_len += 1
        else:
            break
    if last:
        word = "win" if cur_len == 1 else "wins"
    else:
        word = "loss" if cur_len == 1 else "losses"
    cur_label = f"{cur_len} {word}"
    res = StatResult(key="streaks", title="Streaks & current form",
                     columns=["Metric", "Value"])
    res.headline = (
        f"Longest win streak {best_w}; longest losing streak {best_l}; "
        f"current: {cur_label}."
    )
    res.rows = [
        ["Longest win streak", str(best_w)],
        ["Longest losing streak", str(best_l)],
        ["Current streak", cur_label],
    ]
    return res


# --------------------------------------------------------------------------
# 9. Touch economy
# --------------------------------------------------------------------------
@stat("touches", "Touch economy")
def touches(df: pd.DataFrame, ctx: dict) -> Optional[StatResult]:
    scored = df.dropna(subset=["touches_for", "touches_against"])
    if scored.empty:
        return None
    res = StatResult(key="touches", title="Touch economy",
                     columns=["Split", "Bouts", "Avg scored", "Avg conceded", "Diff"])
    res.headline = (
        f"You average {scored['touches_for'].mean():.1f} scored vs "
        f"{scored['touches_against'].mean():.1f} conceded per bout."
    )

    def add(label, sub):
        if len(sub):
            res.rows.append([
                label, len(sub), f"{sub['touches_for'].mean():.1f}",
                f"{sub['touches_against'].mean():.1f}",
                f"{(sub['touches_for'] - sub['touches_against']).mean():+.1f}",
            ])

    add("Overall", scored)
    add("Pools", scored[~scored["is_de"]])
    add("DEs", scored[scored["is_de"]])
    for wpn, sub in scored.groupby("weapon", dropna=True):
        add(f"  {wpn}", sub)
    return res


# --------------------------------------------------------------------------
# 10. Expectation vs result (uses fencingtracker win chance)
# --------------------------------------------------------------------------
@stat("expectation", "Expectation vs result")
def expectation(df: pd.DataFrame, ctx: dict) -> Optional[StatResult]:
    e = df.dropna(subset=["win_chance"])
    if e.empty:
        return None
    expected = e["win_chance"].sum()
    actual = e["win"].sum()
    res = StatResult(key="expectation", title="Expectation vs result",
                     columns=["Bout", "Opponent", "Win chance", "Result"])
    verb = "over" if actual >= expected else "under"
    res.headline = (
        f"Across {len(e)} rated bouts you won {int(actual)} vs {expected:.1f} "
        f"expected — {verb}performing by {abs(actual - expected):.1f}."
    )
    # biggest upset win (won at lowest chance) and worst loss (lost at highest chance)
    wins = e[e["win"] == 1]
    losses = e[e["win"] == 0]
    if len(wins):
        bu = wins.sort_values("win_chance").iloc[0]
        res.rows.append(["Biggest upset win", bu["opponent_name"],
                         f"{bu['win_chance'] * 100:.0f}%", "Won"])
    if len(losses):
        wl = losses.sort_values("win_chance").iloc[-1]
        res.rows.append(["Worst loss", wl["opponent_name"],
                         f"{wl['win_chance'] * 100:.0f}%", "Lost"])
    return res


# --------------------------------------------------------------------------
# 11. Splits — weapon & season
# --------------------------------------------------------------------------
@stat("splits", "Splits — by weapon & season")
def splits(df: pd.DataFrame, ctx: dict) -> Optional[StatResult]:
    if df.empty:
        return None
    res = StatResult(key="splits", title="Splits — by weapon & season",
                     columns=["Split", "Bouts", "W-L", "Win%"])
    parts = []
    for wpn, sub in df.groupby("weapon", dropna=True):
        w, l = _wl(sub)
        parts.append((f"Weapon: {wpn}", w + l, w, l))
    for season, sub in df.groupby("season", dropna=True):
        w, l = _wl(sub)
        parts.append((f"Season: {season}", w + l, w, l))
    if not parts:
        return None
    seasons = [p for p in parts if p[0].startswith("Season") and p[1] >= MIN_GROUP_BOUTS]
    if seasons:
        best = max(seasons, key=lambda p: p[2] / p[1])
        res.headline = f"Best season: {best[0].split(': ')[1]} ({_pct(best[2], best[1])})."
    for label, n, w, l in parts:
        res.rows.append([label, n, f"{w}-{l}", _pct(w, n)])
    return res


# --------------------------------------------------------------------------
# 12. Rust factor — performance vs time since last event
# --------------------------------------------------------------------------
@stat("rust", "Rust factor — layoff vs results")
def rust(df: pd.DataFrame, ctx: dict) -> Optional[StatResult]:
    ev = _events(df).dropna(subset=["date"]).sort_values("date")
    if len(ev) < 4:
        return None
    ev = ev.copy()
    ev["gap"] = ev["date"].diff().dt.days
    # join each event's pool win% back on
    pool = df[~df["is_de"]]
    winmap = pool.groupby(["tournament", "event_name", "date"])["win"].mean()
    ev = ev.set_index(["tournament", "event_name", "date"])
    ev["pool_win"] = winmap
    ev = ev.reset_index().dropna(subset=["gap", "pool_win"])
    if ev.empty:
        return None
    buckets = [(-1, 14, "≤2 weeks"), (14, 45, "2-6 weeks"),
               (45, 120, "6-17 weeks"), (120, 10_000, ">17 weeks")]
    res = StatResult(key="rust", title="Rust factor — layoff vs pool performance",
                     columns=["Layoff since last event", "Events", "Avg pool win%"])
    rows = []
    for lo, hi, label in buckets:
        sub = ev[(ev["gap"] > lo) & (ev["gap"] <= hi)]
        if len(sub):
            rows.append((label, len(sub), sub["pool_win"].mean()))
    if not rows:
        return None
    for label, n, wp in rows:
        res.rows.append([label, n, f"{wp * 100:.0f}%"])
    fresh = rows[0]
    res.headline = (
        f"After a short rest ({fresh[0]}) your pool win% is {fresh[2] * 100:.0f}% "
        f"across {fresh[1]} events."
    )
    return res


# --------------------------------------------------------------------------
# 13. Club matchups
# --------------------------------------------------------------------------
@stat("clubs", "Club matchups")
def clubs(df: pd.DataFrame, ctx: dict) -> Optional[StatResult]:
    c = df.dropna(subset=["opponent_club"])
    if c.empty:
        return None
    rows = []
    for club, sub in c.groupby("opponent_club"):
        w, l = _wl(sub)
        if w + l >= MIN_GROUP_BOUTS:
            rows.append((club, w + l, w, l, w / (w + l)))
    res = StatResult(key="clubs", title="Club matchups",
                     columns=["Opponent club", "Bouts", "W-L", "Win%"])
    if not rows:
        res.headline = f"No club fenced {MIN_GROUP_BOUTS}+ times yet."
        return res
    rows.sort(key=lambda r: (-r[4], -r[1]))
    best, worst = rows[0], rows[-1]
    res.headline = (
        f"Best vs {best[0]} ({_pct(best[2], best[1])}); "
        f"toughest vs {worst[0]} ({_pct(worst[2], worst[1])})."
    )
    for club, n, w, l, _ in rows[:12]:
        res.rows.append([club, n, f"{w}-{l}", _pct(w, n)])
    return res
