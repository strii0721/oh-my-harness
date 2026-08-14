"""OpenAlex connector — the OpenAlex Works API (api.openalex.org/works).

Ported from the openscience project
(backend/cli/src/science/connectors/literature/openalex.ts, Apache-2.0).
OpenAlex — open catalog of ~250M works, authors, venues, and concepts.

Abstracts arrive as an ``abstract_inverted_index`` (word → positions) and are
reconstructed to plain text. ``mailto`` uses OpenAlex's polite pool (faster,
higher limits) and comes from the ``OPENALEX_MAILTO`` environment variable,
falling back to the project contact so unauthenticated installs still work.
"""

from __future__ import annotations

import os
import re
from typing import Any
from urllib.parse import quote

import httpx

from ...types import ConnectorHit, FetchOptions, FetchedFile, SearchOptions
from .shared import from_inverted, raw, snippet

__all__ = ["OpenAlexConnector"]

BASE = "https://api.openalex.org/works"

DEFAULT_MAILTO = "support@syntheticsciences.ai"


def _polite_params() -> str:
    """Read at call time so credentials saved mid-session apply without a restart."""
    email = (os.environ.get("OPENALEX_MAILTO") or "").strip() or DEFAULT_MAILTO
    return f"mailto={quote(email, safe='')}"


def _short_id(id: str | None) -> str:
    return re.sub(r"^https?://openalex\.org/", "", id or "", flags=re.I)


def _authors(w: dict[str, Any]) -> str | None:
    names = [
        a.get("author", {}).get("display_name")
        for a in w.get("authorships") or []
        if a.get("author", {}).get("display_name")
    ]
    if not names:
        return None
    return ", ".join(names[:4]) + (" et al." if len(names) > 4 else "")


def _to_hit(w: dict[str, Any]) -> ConnectorHit:
    loc = w.get("primary_location") or {}
    source_name = (loc.get("source") or {}).get("display_name")
    meta = " ".join(
        str(x)
        for x in [
            _authors(w),
            source_name,
            w.get("publication_year"),
        ]
        if x
    ).strip()
    short = _short_id(w.get("id"))
    return ConnectorHit(
        id=short or (w.get("doi") or ""),
        title=snippet(w.get("display_name") or w.get("title"), 300) or short or "Untitled",
        summary=snippet(from_inverted(w.get("abstract_inverted_index"))) or (meta or None),
        url=w.get("id") or loc.get("landing_page_url") or w.get("doi"),
        score=w.get("relevance_score")
        if isinstance(w.get("relevance_score"), (int, float))
        else w.get("cited_by_count"),
        extra=raw(w),
    )


class OpenAlexConnector:
    """OpenAlex works via the Works API (api.openalex.org/works)."""

    id = "openalex"
    name = "OpenAlex"
    domain = "literature"
    description = "Open scholarly graph of works, authors, venues, and concepts (successor to MAG)."
    formats: list[str] | None = None

    def search(self, query: str, opts: SearchOptions | None = None) -> list[ConnectorHit]:
        limit = opts.get("limit") if opts else None
        per_page = min(limit if isinstance(limit, int) else 10, 50)
        url = f"{BASE}?search={quote(query, safe='')}&per-page={per_page}&{_polite_params()}"
        data = _http_get_json(url)
        return [_to_hit(w) for w in data.get("results") or []]

    def fetch(self, id: str, opts: FetchOptions | None = None) -> dict[str, Any] | None:
        # OpenAlex accepts a bare work id (W…), or a DOI as a raw path segment
        # ("works/doi:10.x/y"); the DOI's slash/colon must stay unencoded.
        if re.match(r"^10\.\d", id):
            path = f"doi:{id}"
        else:
            path = quote(_short_id(id) or id, safe="")
        return _http_get_json(f"{BASE}/{path}?{_polite_params()}") or None

    def fetchFile(self, id: str, format: str, opts: FetchOptions | None = None) -> FetchedFile:
        raise NotImplementedError("openalex fetchFile is not supported")


def _http_get_json(url: str) -> dict[str, Any]:
    response = httpx.get(url, timeout=30.0)
    response.raise_for_status()
    return response.json()
