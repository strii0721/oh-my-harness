"""Semantic Scholar connector — the S2 Academic Graph API.

Ported from the openscience project
(backend/cli/src/science/connectors/literature/semantic-scholar.ts, Apache-2.0).

Ids may be a Semantic Scholar paperId or an external id such as "DOI:10.…",
"ARXIV:2101.00001", "PMID:12345678". The key-free tier is aggressively rate
limited (HTTP 429), so requests are paced and retried with backoff. Setting the
``S2_API_KEY`` environment variable lifts the shared keyless 429 limit (the key
is sent as an ``x-api-key`` header, read at request time so a key set mid-session
applies without a restart).
"""

from __future__ import annotations

import os
import time
from typing import Any
from urllib.parse import quote

import httpx

from ...types import ConnectorHit, FetchOptions, FetchedFile, SearchOptions
from .shared import raw, snippet

__all__ = ["SemanticScholarConnector"]

BASE = "https://api.semanticscholar.org/graph/v1/paper"
FIELDS = "title,abstract,url,year,venue,citationCount,externalIds,authors.name,openAccessPdf"

# Keyless Semantic Scholar throttles hard; pacing + backoff keep us polite.
MIN_INTERVAL_S = 1.0
_LAST_REQUEST_AT = 0.0
MAX_RETRIES = 3


def _api_headers() -> dict[str, str] | None:
    """``x-api-key`` header when ``S2_API_KEY`` is set; None otherwise."""
    key = (os.environ.get("S2_API_KEY") or "").strip()
    return {"x-api-key": key} if key else None


def _pace() -> None:
    """Enforce ≥1s spacing between requests to Semantic Scholar."""
    global _LAST_REQUEST_AT
    elapsed = time.monotonic() - _LAST_REQUEST_AT
    if elapsed < MIN_INTERVAL_S:
        time.sleep(MIN_INTERVAL_S - elapsed)
    _LAST_REQUEST_AT = time.monotonic()


def _http_get_json(url: str) -> dict[str, Any]:
    """GET JSON with 429/5xx retry + exponential backoff."""
    last_status = 0
    for attempt in range(MAX_RETRIES):
        _pace()
        response = httpx.get(url, timeout=30.0, headers=_api_headers())
        if response.status_code == 200:
            return response.json()
        if response.status_code in (429, 408) or 500 <= response.status_code < 600:
            last_status = response.status_code
            time.sleep(min(2 ** attempt, 16))
            continue
        response.raise_for_status()
    raise RuntimeError(
        f"Semantic Scholar request failed after {MAX_RETRIES} attempts (last status {last_status})"
    )


def _authors(p: dict[str, Any]) -> str | None:
    names = [a.get("name") for a in p.get("authors") or [] if a.get("name")]
    if not names:
        return None
    return ", ".join(names[:4]) + (" et al." if len(names) > 4 else "")


def _to_hit(p: dict[str, Any]) -> ConnectorHit:
    meta = ". ".join(str(x) for x in [_authors(p), p.get("venue"), p.get("year")] if x)
    paper_id = p.get("paperId") or ""
    extra = raw(p)
    oa_pdf = (p.get("openAccessPdf") or {}).get("url")
    if oa_pdf:
        extra["pdf"] = oa_pdf
    return ConnectorHit(
        id=paper_id,
        title=snippet(p.get("title"), 300) or paper_id or "Untitled",
        summary=snippet(p.get("abstract")) or (meta or None),
        url=p.get("url") or (f"https://www.semanticscholar.org/paper/{paper_id}" if paper_id else None),
        score=p.get("citationCount")
        if isinstance(p.get("citationCount"), (int, float))
        else None,
        extra=extra,
    )


class SemanticScholarConnector:
    """AI-powered academic graph via the Semantic Scholar Academic Graph API."""

    id = "semantic-scholar"
    name = "Semantic Scholar"
    domain = "literature"
    description = "AI-powered academic graph: abstracts, citations, references, and influence."
    formats: list[str] | None = None

    def search(self, query: str, opts: SearchOptions | None = None) -> list[ConnectorHit]:
        limit = opts.get("limit") if opts else None
        size = min(limit if isinstance(limit, int) else 10, 50)
        data = _http_get_json(
            f"{BASE}/search?query={quote(query)}&limit={size}&fields={FIELDS}"
        )
        return [_to_hit(p) for p in data.get("data") or []]

    def fetch(self, id: str, opts: FetchOptions | None = None) -> dict[str, Any] | None:
        # Ids (paperId hex, or "DOI:10.x/y", "ARXIV:…") are passed as a raw path
        # segment — the colon/slash in external ids must not be percent-encoded.
        data = _http_get_json(f"{BASE}/{id.strip()}?fields={FIELDS}")
        return data or None

    def fetchFile(self, id: str, format: str, opts: FetchOptions | None = None) -> FetchedFile:
        raise NotImplementedError("semantic-scholar fetchFile is not supported")
