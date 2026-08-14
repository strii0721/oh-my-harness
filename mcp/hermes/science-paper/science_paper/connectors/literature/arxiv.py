"""arXiv connector — the arXiv Atom query API (export.arxiv.org/api/query).

Ported from the openscience project
(backend/cli/src/science/connectors/literature/arxiv.ts, Apache-2.0). The API
returns Atom XML, not JSON, so entries are parsed with the small regex helpers
in ``shared``. ``fetch`` uses the ``id_list`` form for exact lookup.

Politeness: arXiv asks for at most one request every ~3 seconds from a single
client, enforced by a module-level timestamp shared by every request here.
"""

from __future__ import annotations

import re
import time
from typing import Any
from urllib.parse import quote

import httpx

from ...types import ConnectorHit, FetchOptions, FetchedFile, SearchOptions
from .shared import raw, snippet, xml_attr, xml_blocks, xml_self_closing, xml_text

__all__ = ["ArxivConnector"]

BASE = "https://export.arxiv.org/api/query"

# arXiv asks for ≤ 1 request every 3s from a single client. Applied globally
# (module-level timestamp) so sequential searches from the same process are
# never more frequent than this.
MIN_INTERVAL_S = 3.0
_LAST_REQUEST_AT = 0.0

# Query prefixes arXiv understands. When the caller already fields their query
# (e.g. `ti:transformer AND cat:cs.LG`) we pass it through instead of wrapping
# the whole thing in `all:`, which would break the field syntax.
_FIELDED = re.compile(r"^(ti|au|abs|co|jr|cat|rn|id|all):", re.I)


def _bare_id(id_url: str) -> str:
    return re.sub(r"^https?://arxiv\.org/abs/", "", id_url, flags=re.I).strip()


def _quote(text: str) -> str:
    return quote(text, safe="")


def _is_atom_feed(xml: str) -> bool:
    """A genuine Atom feed opens with ``<feed …>``; HTML error pages don't."""
    return bool(re.search(r"<feed[\s>]", xml))


def _is_error_entry(e: dict[str, Any]) -> bool:
    """arXiv answers a bad query/id with HTTP 200 and an error entry.

    The entry's id points at ``…/api/errors`` and its title is literally
    "Error". Those are not results — surface them as an error instead of a
    bogus hit.
    """
    return e.get("id", "").startswith("http://arxiv.org/api/errors") or e.get("title") == "Error"


def _search_expr(query: str) -> str:
    """Wrap a bare query in ``all:``; leave an already-fielded query untouched."""
    q = query.strip()
    return q if _FIELDED.match(q) else f"all:{q}"


def _parse(xml: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for block in xml_blocks(xml, "entry"):
        authors = [
            name
            for name in (xml_text(b, "name") for b in xml_blocks(block, "author"))
            if name
        ]
        # arXiv's PDF link is self-closing: `<link title="pdf" href="…" …/>`. It
        # has no `</link>` close tag, so the paired-block helpers can't see it.
        pdf = next(
            (
                link["attrs"].get("href")
                for link in xml_self_closing(block, "link")
                if (link["attrs"].get("title") or "").lower() == "pdf"
            ),
            None,
        )
        entries.append(
            {
                "id": xml_text(block, "id") or "",
                "title": xml_text(block, "title"),
                "summary": xml_text(block, "summary"),
                "published": xml_text(block, "published"),
                "updated": xml_text(block, "updated"),
                "authors": authors,
                "doi": xml_text(block, "arxiv:doi"),
                "primaryCategory": xml_attr(block, "arxiv:primary_category", "term"),
                "pdf": pdf,
            }
        )
    return entries


def _pace() -> None:
    """Enforce the ≥3s global rate limit between requests to arXiv."""
    global _LAST_REQUEST_AT
    elapsed = time.monotonic() - _LAST_REQUEST_AT
    if elapsed < MIN_INTERVAL_S:
        time.sleep(MIN_INTERVAL_S - elapsed)
    _LAST_REQUEST_AT = time.monotonic()


def _http_get(url: str) -> str:
    """GET ``url`` with the arXiv rate limit applied; return the body text."""
    _pace()
    response = httpx.get(url, timeout=30.0)
    response.raise_for_status()
    return response.text


def _feed(url: str) -> list[dict[str, Any]]:
    """Fetch + validate one arXiv Atom response.

    Raises (rather than returning ``[]``) for non-Atom bodies and for arXiv's
    error entries, so the tool layer can tell a source error apart from a
    genuine zero-result query.
    """
    xml = _http_get(url)
    if not _is_atom_feed(xml):
        raise RuntimeError("arXiv returned a non-Atom response (likely rate-limited or unavailable); retry shortly.")
    entries = _parse(xml)
    bad = next((e for e in entries if _is_error_entry(e)), None)
    if bad:
        raise RuntimeError(f"arXiv rejected the query: {bad.get('summary') or bad.get('title') or 'malformed request'}")
    return entries


def _to_hit(e: dict[str, Any]) -> ConnectorHit:
    id = _bare_id(e.get("id", ""))
    who = e.get("authors", [])
    who_text = ", ".join(who[:4]) + (" et al." if len(who) > 4 else "")
    meta = " ".join(
        x for x in [who_text, e.get("primaryCategory"), (e.get("published") or "")[:10]] if x
    ).strip()
    return ConnectorHit(
        id=id,
        title=snippet(e.get("title"), 300) or id,
        summary=snippet(e.get("summary")) or (meta or None),
        url=e.get("id") or f"https://arxiv.org/abs/{id}",
        extra=raw(
            {
                "authors": e.get("authors"),
                "published": e.get("published"),
                "updated": e.get("updated"),
                "doi": e.get("doi"),
                "primaryCategory": e.get("primaryCategory"),
                "pdf": e.get("pdf"),
            }
        ),
    )


class ArxivConnector:
    """arXiv preprints via the Atom query API (export.arxiv.org/api/query)."""

    id = "arxiv"
    name = "arXiv"
    domain = "literature"
    description = "Open-access preprints in physics, math, CS, quantitative biology, and more."
    formats: list[str] | None = None

    def search(self, query: str, opts: SearchOptions | None = None) -> list[ConnectorHit]:
        limit = opts.get("limit") if opts else None
        max_results = min(limit if isinstance(limit, int) else 10, 50)
        expr = _search_expr(query)
        url = (
            f"{BASE}?search_query={_quote(expr)}&start=0&max_results={max_results}"
            "&sortBy=relevance"
        )
        return [_to_hit(e) for e in _feed(url)]

    def fetch(self, id: str, opts: FetchOptions | None = None) -> dict[str, Any] | None:
        clean = _bare_id(id)
        url = f"{BASE}?id_list={_quote(clean)}&max_results=1"
        entries = _feed(url)
        if not entries:
            return None
        e = entries[0]
        return {
            "id": _bare_id(e.get("id", "")),
            "title": e.get("title"),
            "summary": e.get("summary"),
            "url": e.get("id") or f"https://arxiv.org/abs/{_bare_id(e.get('id', ''))}",
            **{k: v for k, v in e.items() if k != "id"},
        }

    def fetchFile(self, id: str, format: str, opts: FetchOptions | None = None) -> FetchedFile:
        raise NotImplementedError("arxiv fetchFile is not supported")
