"""fencestats command-line interface."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from .analytics import anonymize, filter_bouts, run_all, run_one
from .config import settings
from .pipeline import Loaded, load_fencer
from .report.markdown import render_markdown
from .report.terminal import render_terminal

app = typer.Typer(
    add_completion=False,
    help="Personalized fencing analytics from public fencingtracker data.",
    no_args_is_help=True,
)
console = Console()


def _parse_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    return datetime.strptime(value, "%Y-%m-%d").date()


def _resolve_target(target: Optional[str]) -> str:
    target = target or settings.default_fencer_id
    if not target:
        raise typer.BadParameter(
            "Provide a fencer id/URL, or set FENCESTATS_DEFAULT_ID.")
    return target


def _load(target: str, refresh: bool, offline: bool, geo: bool) -> Loaded:
    with console.status(f"Fetching {target}..."):
        return load_fencer(target, refresh=refresh, offline=offline, geo=geo)


def _sliced(loaded: Loaded, weapon, season, since, until):
    return filter_bouts(loaded.df, weapon=weapon, season=season,
                        since=_parse_date(since), until=_parse_date(until))


def _emit(title, subtitle, results, fmt, output, df=None):
    if fmt == "terminal":
        render_terminal(title, subtitle, results, console)
    elif fmt == "md":
        text = render_markdown(title, subtitle, results)
        if output:
            Path(output).write_text(text)
            console.print(f"[green]Wrote[/] {output}")
        else:
            print(text)
    elif fmt == "html":
        from .report.html import render_html
        text = render_html(title, subtitle, results, df=df)
        out = output or "report.html"
        Path(out).write_text(text)
        console.print(f"[green]Wrote[/] {out}")
    else:
        raise typer.BadParameter(f"Unknown format {fmt!r}")


@app.command()
def analyze(
    target: Optional[str] = typer.Argument(None, help="Fencer id or profile URL"),
    weapon: Optional[str] = typer.Option(None, help="foil/epee/saber"),
    season: Optional[str] = typer.Option(None, help='e.g. "2024-2025"'),
    since: Optional[str] = typer.Option(None, help="YYYY-MM-DD"),
    until: Optional[str] = typer.Option(None, help="YYYY-MM-DD"),
    fmt: str = typer.Option("terminal", "--format", "-f", help="terminal|md|html"),
    output: Optional[str] = typer.Option(None, "--output", "-o"),
    refresh: bool = typer.Option(False, help="Bypass cache and refetch"),
    offline: bool = typer.Option(False, help="Use cache only, no network"),
    geo: bool = typer.Option(False, help="Resolve tournament locations via AskFRED"),
    anon: bool = typer.Option(False, "--anonymize", "-a",
                              help="Mask opponent names/clubs (for sharing)"),
):
    """Full uncommon-stats report for one fencer."""
    target = _resolve_target(target)
    loaded = _load(target, refresh, offline, geo)
    df = _sliced(loaded, weapon, season, since, until)
    if df.empty:
        console.print("[yellow]No bouts match those filters.[/]")
        raise typer.Exit(0)
    if anon:
        df = anonymize(df)
    results = run_all(df)
    subtitle = f"{len(df)} bouts" + (f", {weapon}" if weapon else "")
    _emit(f"{loaded.fencer.name}, fencestats", subtitle, results, fmt, output, df)


@app.command()
def scout(
    opponent: str = typer.Argument(..., help="Opponent id or profile URL"),
    me: Optional[str] = typer.Option(None, "--me", help="Your id (or FENCESTATS_DEFAULT_ID)"),
    refresh: bool = typer.Option(False),
    offline: bool = typer.Option(False),
):
    """Scout an opponent: their profile, your head-to-head, and shared opponents."""
    me = _resolve_target(me)
    opp = _load(opponent, refresh, offline, geo=False)
    mine = _load(me, refresh, offline, geo=False)

    console.rule(f"[bold cyan]Scouting {opp.fencer.name}")

    # Opponent tendencies (a few headline stats)
    for key in ("h2h", "rivals", "clutch", "pools", "touches", "seeding"):
        res = run_one(key, opp.df)
        if res and res.headline:
            console.print(f"[bold]{res.title}:[/] {res.headline}")

    # Your head-to-head vs them
    opp_id = opp.fencer.id
    h2h = mine.df[mine.df["opponent_id"] == opp_id]
    console.rule("[bold]Your head-to-head")
    if h2h.empty:
        console.print("You have no recorded bouts against this fencer.")
    else:
        w = int(h2h["win"].sum())
        l = len(h2h) - w
        console.print(f"You are [bold]{w}-{l}[/] vs {opp.fencer.name} "
                      f"({len(h2h)} bouts).")
        t = Table(box=None)
        for c in ("Date", "Round", "Score", "Result"):
            t.add_column(c)
        for _, b in h2h.sort_values("date").iterrows():
            score = (f"{int(b['touches_for'])}:{int(b['touches_against'])}"
                     if b["touches_for"] == b["touches_for"] else "-")
            t.add_row(str(b["date"].date()) if b["date"] == b["date"] else "-",
                      b["round_type"], score, "W" if b["win"] else "L")
        console.print(t)

    # Shared opponents
    _shared_opponents(mine, opp)


def _shared_opponents(mine: Loaded, opp: Loaded) -> None:
    console.rule("[bold]Common opponents")
    mine_ids = set(mine.df["opponent_id"].dropna()) - {opp.fencer.id}
    opp_ids = set(opp.df["opponent_id"].dropna()) - {mine.fencer.id}
    shared = mine_ids & opp_ids
    if not shared:
        console.print("No common opponents found.")
        return
    t = Table(box=None)
    for c in ("Opponent", "You", "Them"):
        t.add_column(c)
    rows = []
    for oid in shared:
        ms = mine.df[mine.df["opponent_id"] == oid]
        os_ = opp.df[opp.df["opponent_id"] == oid]
        name = ms.iloc[0]["opponent_name"]
        mw = int(ms["win"].sum())
        ow = int(os_["win"].sum())
        rows.append((name, len(ms) + len(os_),
                     f"{mw}-{len(ms) - mw}", f"{ow}-{len(os_) - ow}"))
    rows.sort(key=lambda r: -r[1])
    for name, _, you, them in rows[:20]:
        t.add_row(name, you, them)
    console.print(t)


@app.command()
def search(query: str = typer.Argument(..., help="Fencer name to look up")):
    """Find a fencer's id by name (via fencingtracker search)."""
    from .cache import Cache
    from .sources.fencingtracker import FencingTracker

    client = FencingTracker(settings, Cache(settings.db_path))
    try:
        matches = client.search(query)
    finally:
        client.close()
    if not matches:
        console.print(f"[yellow]No fencer found matching {query!r}.[/]")
        raise typer.Exit(0)
    t = Table(box=None, header_style="bold magenta")
    for c in ("Name", "Club", "id"):
        t.add_column(c)
    for m in matches:
        t.add_row(m["name"].replace("-", " "), m.get("club") or "-", str(m["usfa_id"]))
    console.print(t)


@app.command()
def compare(
    fencer_a: str = typer.Argument(..., help="First fencer id/URL"),
    fencer_b: str = typer.Argument(..., help="Second fencer id/URL"),
    refresh: bool = typer.Option(False),
    offline: bool = typer.Option(False),
):
    """Compare two fencers side by side on key metrics."""
    a = _load(fencer_a, refresh, offline, geo=False)
    b = _load(fencer_b, refresh, offline, geo=False)

    def metrics(loaded: Loaded) -> dict[str, str]:
        df = loaded.df
        scored = df.dropna(subset=["margin"])
        de = df[df["is_de"]]
        pool = df[~df["is_de"]]
        one = scored[scored["one_touch"]]

        def pct(sub):
            return f"{sub['win'].mean() * 100:.0f}%" if len(sub) else "-"

        return {
            "Total bouts": str(len(df)),
            "Overall win%": pct(df),
            "Pool win%": pct(pool),
            "DE win%": pct(de),
            "Clutch (1-touch) win%": pct(one),
            "Avg touch diff": (f"{(scored['touches_for'] - scored['touches_against']).mean():+.1f}"
                               if len(scored) else "-"),
        }

    ma, mb = metrics(a), metrics(b)
    t = Table(title="Comparison", header_style="bold magenta")
    t.add_column("Metric")
    t.add_column(a.fencer.name)
    t.add_column(b.fencer.name)
    for k in ma:
        t.add_row(k, ma[k], mb[k])
    console.print(t)


if __name__ == "__main__":
    app()
