"""Crossref connector — the Crossref REST API (api.crossref.org/works).

Ported from the openscience project
(backend/cli/src/science/connectors/literature/crossref.ts, Apache-2.0).

DOI metadata for ~150M scholarly works. ``mailto`` opts requests into
Crossref's "polite pool" (no key required). Abstracts, when present, are JATS
XML and are stripped to plain text by the shared helpers.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

import httpx

from ...types import ConnectorHit, FetchOptions, FetchedFile, SearchOptions
from .shared import raw, snippet

__all__ = ["CrossrefConnector"]

BASE = "https://api.crossref.org/works"
MAILTO = "mailto=support@syntheticsciences.ai"


def _http_get_json(url: str) -> dict[str, Any]:
    response = httpx.get(url, timeout=30.0)
    response.raise_for_status()
    return response.json()


def _year(w: dict[str, Any]) -> int | None:
    issued = w.get("issued") or w.get("published") or {}
    parts = issued.get("date-parts")
    try:
        return int(parts[0][0])
    except (TypeError, ValueError, IndexError):
        return None


def _authors(w: dict[str, Any]) -> str | None:
    names = []
    for a in w.get("author") or []:
        if a.get("name"):
            names.append(a["name"])
            continue
        joined = " ".join(x for x in [a.get("given"), a.get("family")] if x).strip()
        if joined:
            names.append(joined)
    if not names:
        return None
    return ", ".join(names[:4]) + (" et al." if len(names) > 4 else "")


def _to_hit(w: dict[str, Any]) -> ConnectorHit:
    title = ": ".join(
        x for x in [(w.get("title") or [None])[0], (w.get("subtitle") or [None])[0]] if x
    )
    container = (w.get("container-title") or [None])[0]
    meta = ". ".join(str(x) for x in [_authors(w), container, _year(w)] if x)
    doi = w.get("DOI") or ""
    return ConnectorHit(
        id=doi,
        title=snippet(title, 300) or doi or "Untitled",
        summary=snippet(w.get("abstract")) or (meta or None),
        url=w.get("URL") or (f"https://doi.org/{doi}" if doi else None),
        score=w.get("score")
        if isinstance(w.get("score"), (int, float))
        else None,
        extra=raw(w),
    )


class CrossrefConnector:
    """Cross-publisher DOI metadata via the Crossref REST API."""

    id = "crossref"
    name = "Crossref"
    domain = "literature"
    description = "Cross-publisher DOI metadata: titles, authors, venues, references, and citations."
    formats: list[str] | None = None

    def search(self, query: str, opts: SearchOptions | None = None) -> list[ConnectorHit]:
        limit = opts.get("limit") if opts else None
        rows = min(limit if isinstance(limit, int) else 10, 50)
        data = _http_get_json(
            f"{BASE}?query={quote(query)}&rows={rows}"
            "&select=DOI,title,subtitle,abstract,author,container-title,publisher,type,"
            "URL,score,is-referenced-by-count,issued"
            f"&{MAILTO}"
        )
        return [_to_hit(w) for w in (data.get("message") or {}).get("items") or []]

    def fetch(self, id: str, opts: FetchOptions | None = None) -> dict[str, Any] | None:
        doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", id.strip(), flags=re.I)
        if not doi:
            return None
        data = _http_get_json(f"{BASE}/{quote(doi, safe='')}?{MAILTO}")
        return data.get("message") or None

    def fetchFile(self, id: str, format: str, opts: FetchOptions | None = None) -> FetchedFile:
        raise NotImplementedError("crossref fetchFile is not supported")
