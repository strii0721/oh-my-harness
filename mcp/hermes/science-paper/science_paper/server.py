"""FastMCP entry point for the science-paper server.

Three database-agnostic tools route through the shared connector registry:
- science_list_dbs — catalog of registered databases grouped by domain
- science_search  — normalized hits for a query in a database
- science_fetch   — one record (or file in a format) by id

Importing ``.connectors.literature`` registers all literature connectors
(implemented + placeholders) into the shared registry.
"""

from __future__ import annotations

import json
from typing import Any

from mcp.server.fastmcp import FastMCP

from .connectors import literature  # noqa: F401  (import registers connectors)
from .registry import registry

mcp = FastMCP("science-paper")


@mcp.tool()
def science_list_dbs() -> str:
    """List the scientific databases available to search via science_search.

    Returns each database's id, name, domain, and description grouped by domain.
    Call this first to discover which `db` id to pass to science_search.
    """
    entries = registry.catalog()
    if not entries:
        return "No scientific databases are registered yet."

    by_domain: dict[str, list[dict[str, Any]]] = {}
    for entry in entries:
        by_domain.setdefault(entry["domain"], []).append(entry)

    sections = []
    for domain in sorted(by_domain):
        rows = []
        for entry in by_domain[domain]:
            formats = f" · formats: {', '.join(entry['formats'])}" if entry.get("formats") else ""
            rows.append(f"- **{entry['id']}** ({entry['name']}) — {entry['description']}{formats}")
        sections.append(f"### {domain}\n" + "\n".join(rows))

    return f"Scientific databases ({len(entries)}):\n\n" + "\n\n".join(sections)


@mcp.tool()
def science_search(db: str, query: str, limit: int = 10) -> str:
    """Search a scientific database registered in the connector registry.

    Pass a `db` id (from science_list_dbs) and a `query`. Returns normalized
    hits: id, title, summary, and URL.
    """
    connector = registry.get(db)
    if connector is None:
        available = ", ".join(e["id"] for e in registry.catalog())
        return (
            f'No database "{db}". '
            f"Available: {available or '(none registered)'}. Use science_list_dbs."
        )
    try:
        hits = connector.search(query, {"limit": limit})
    except NotImplementedError:
        return "connector not implemented"

    if not hits:
        return f'No results for "{query}" in "{db}".'

    lines = [f'### {db}: {len(hits)} result(s) for "{query}"']
    for i, hit in enumerate(hits, 1):
        block = [f"{i}. **{hit.title}** (`{hit.id}`)"]
        # Surface a direct PDF link when a connector extracted one (e.g. arXiv
        # parses its self-closing `title="pdf"` link into extra.pdf) — otherwise
        # the agent sees the record but not the full-text URL already in hand.
        pdf = hit.extra.get("pdf") if isinstance(hit.extra, dict) else None
        if pdf:
            block.append(f"   **pdf**: {pdf}")
        if hit.summary:
            block.append(f"   {hit.summary}")
        if hit.url:
            block.append(f"   {hit.url}")
        if hit.score is not None:
            block.append(f"   score: {hit.score}")
        lines.append("\n".join(block))
    return "\n\n".join(lines)


@mcp.tool()
def science_fetch(db: str, id: str, format: str | None = None) -> str:
    """Retrieve one record from a scientific database by id.

    Pass a `db` id (from science_list_dbs) and the record `id` returned by
    science_search. Pass `format` (e.g. 'pdf', 'xml') to retrieve a file
    instead of a structured record.
    """
    connector = registry.get(db)
    if connector is None:
        available = ", ".join(e["id"] for e in registry.catalog())
        return (
            f'No database "{db}". '
            f"Available: {available or '(none registered)'}. Use science_list_dbs."
        )
    try:
        if format:
            file = connector.fetchFile(id, format, {"format": format})
            return f"### {db} · {format}\n{file.body}"
        record = connector.fetch(id, {"format": format})
    except NotImplementedError:
        return "connector not implemented"

    if record is None:
        return f'No record found in "{db}" for id "{id}".'
    return _render_record(db, record)


def _render_record(db: str, record: Any) -> str:
    """Render a source-specific fetch record as readable text."""
    if not isinstance(record, dict):
        return f"### {db}\n{record}"
    headline = (
        record.get("title")
        or record.get("display_name")
        or record.get("name")
        or f"record {record.get('id', '')}"
    )
    lines = [f"### {db} · {headline}"]
    pdf = record.get("pdf")
    if pdf is None and isinstance(record.get("extra"), dict):
        pdf = record["extra"].get("pdf")
    for key in ("id", "doi", "url", "summary", "published", "primary_category"):
        value = record.get(key)
        if value not in (None, ""):
            lines.append(f"- **{key}**: {value}")
    if pdf not in (None, ""):
        lines.append(f"- **pdf**: {pdf}")
    known = {"id", "title", "display_name", "name", "url", "summary", "published", "primary_category", "pdf"}
    others = {k: v for k, v in record.items() if k not in known}
    if others:
        lines.append("```json")
        lines.append(json.dumps(others, ensure_ascii=False, indent=2, default=str))
        lines.append("```")
    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run(transport="stdio")
