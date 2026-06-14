"""Render a report as Markdown (also the basis for the HTML report)."""

from __future__ import annotations

from ..analytics.registry import StatResult


def _col_name(col) -> str:
    return col[0] if isinstance(col, tuple) else col


def render_markdown(title: str, subtitle: str, results: list[StatResult]) -> str:
    out: list[str] = [f"# {title}", "", f"*{subtitle}*", ""]
    for res in results:
        out.append(f"## {res.title}")
        out.append("")
        if res.headline:
            out.append(f"**{res.headline}**")
            out.append("")
        for note in res.notes:
            out.append(f"> {note}")
            out.append("")
        if res.has_table:
            header = "| " + " | ".join(_col_name(c) for c in res.columns) + " |"
            sep = "| " + " | ".join("---" for _ in res.columns) + " |"
            out.append(header)
            out.append(sep)
            for row in res.rows:
                out.append("| " + " | ".join(str(c) for c in row) + " |")
            out.append("")
    return "\n".join(out).rstrip() + "\n"
