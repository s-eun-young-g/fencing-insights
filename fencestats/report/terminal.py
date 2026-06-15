"""Render a report to the terminal with rich."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from ..analytics.registry import StatResult


def render_terminal(title: str, subtitle: str, results: list[StatResult],
                    console: Console | None = None) -> None:
    console = console or Console()
    console.print()
    console.print(Panel(Text(title, style="bold cyan"), subtitle=subtitle,
                        expand=False))

    for res in results:
        console.print()
        console.rule(f"[bold]{res.title}", style="cyan")
        if res.headline:
            console.print(Text(res.headline, style="bold"))
        for note in res.notes:
            console.print(Text(f", {note}", style="dim italic"))
        if res.has_table:
            table = Table(show_header=True, header_style="bold magenta",
                          box=None, pad_edge=False)
            for col in res.columns:
                col_name = col[0] if isinstance(col, tuple) else col
                table.add_column(str(col_name))
            for row in res.rows:
                table.add_row(*[str(c) for c in row])
            console.print(table)
    console.print()
