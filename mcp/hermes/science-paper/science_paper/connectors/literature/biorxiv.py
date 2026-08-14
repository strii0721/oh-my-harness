"""bioRxiv / medRxiv connector — api.biorxiv.org + PDF full-text download.

Ported from the openscience project
(backend/cli/src/science/connectors/literature/biorxiv.ts, Apache-2.0); the
PDF download mirrors the approach in its biorxiv-database skill script
(skills/databases/biorxiv-database/scripts/biorxiv_search.py).

The public API is retrieval-oriented (by DOI or by most-recent window) and
offers no full-text search. So:
  - a DOI-shaped query resolves the record directly (exact);
  - any other query scans the most-recent preprints from both servers and
    ranks them by term overlap (title/abstract/authors/category).
``fetch`` takes a DOI, optionally prefixed with a server ("medrxiv:10.1101/…").
``fetchFile("pdf", id)`` downloads the preprint PDF to ``fetched/<doi>.pdf``
and returns the saved path.
"""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from ...types import ConnectorHit, FetchOptions, FetchedFile, SearchOptions
from .shared import raw, snippet

__all__ = ["BiorxivConnector"]

BASE = "https://api.biorxiv.org/details"
SERVERS = ("biorxiv", "medrxiv")

# ~/Projects/science-mcp/fetched/<id>.pdf (resolved from this file's location).
FETCH_DIR = Path(__file__).resolve().parents[3] / "fetched"


def _http_get_json(url: str) -> dict[str, Any]:
    response = httpx.get(url, timeout=30.0)
    response.raise_for_status()
    return response.json()


def _is_doi(q: str) -> bool:
    return bool(re.match(r"^10\.\d{4,9}/", q.strip()))


def _server(id: str) -> tuple[str, str]:
    """Split a "server:doi" id (or bare DOI) into (server, doi)."""
    colon = id.find(":")
    if colon > 0:
        s = id[:colon].lower()
        if s in SERVERS:
            return s, id[colon + 1 :]
    return "biorxiv", id


def _link(p: dict[str, Any]) -> str | None:
    if not p.get("doi"):
        return None
    host = "medrxiv" if (p.get("server") or "biorxiv").lower() == "medrxiv" else "biorxiv"
    return f"https://www.{host}.org/content/{p['doi']}v{p.get('version') or '1'}"


def _to_hit(p: dict[str, Any], score: float | None = None) -> ConnectorHit:
    meta = ". ".join(
        str(x) for x in [p.get("authors"), p.get("category"), p.get("date")] if x
    )
    server = (p.get("server") or "biorxiv").lower()
    return ConnectorHit(
        id=f"{server}:{p.get('doi') or ''}",
        title=snippet(p.get("title"), 300) or p.get("doi") or "Untitled preprint",
        summary=snippet(p.get("abstract")) or (meta or None),
        url=_link(p),
        score=score,
        extra=raw(p),
    )


def _details(server: str, path: str) -> list[dict[str, Any]]:
    """Fetch a ``details/{server}/{path}`` collection, defaulting server on items."""
    try:
        data = _http_get_json(f"{BASE}/{server}/{quote(path, safe='/:')}")
    except httpx.HTTPError:
        return []
    return [
        {**p, "server": p.get("server") or server}
        for p in (data.get("collection") or [])
    ]


class BiorxivConnector:
    """Biology / health-sciences preprints via api.biorxiv.org (bioRxiv + medRxiv)."""

    id = "biorxiv"
    name = "bioRxiv / medRxiv"
    domain = "literature"
    description = "Biology and health-sciences preprints (bioRxiv + medRxiv) via Cold Spring Harbor."
    formats: list[str] | None = ["pdf"]

    def search(self, query: str, opts: SearchOptions | None = None) -> list[ConnectorHit]:
        limit = opts.get("limit") if opts else None
        limit = min(limit if isinstance(limit, int) else 10, 50)
        params = (opts or {}).get("params") or {}
        only = str(params.get("server") or "").lower()
        targets = [s for s in SERVERS if not only or s == only]

        if _is_doi(query):
            found = []
            for s in targets:
                found += _details(s, query.strip())
            return [_to_hit(p) for p in found[:limit]]

        pool = int(params.get("pool") or 100)
        pool = min(pool, 200)
        papers = []
        for s in targets:
            papers += _details(s, str(pool))

        terms = [t for t in re.split(r"[^a-z0-9]+", query.lower()) if len(t) > 1]
        if not terms:
            return [_to_hit(p) for p in papers[:limit]]

        scored = []
        for p in papers:
            hay = " ".join(
                str(p.get(k) or "") for k in ("title", "abstract", "authors", "category")
            ).lower()
            score = sum(1 for t in terms if t in hay)
            if score > 0:
                scored.append((score, p))
        scored.sort(key=lambda x: -x[0])
        return [_to_hit(p, s) for s, p in scored[:limit]]

    def fetch(self, id: str, opts: FetchOptions | None = None) -> dict[str, Any] | None:
        server, doi = _server(id)
        primary = _details(server, doi)
        if primary:
            return primary[-1]
        other = "medrxiv" if server == "biorxiv" else "biorxiv"
        fallback = _details(other, doi)
        return fallback[-1] if fallback else None

    def fetchFile(self, id: str, format: str, opts: FetchOptions | None = None) -> FetchedFile:
        if (format or "").lower() != "pdf":
            raise NotImplementedError(f"biorxiv fetchFile format {format!r} is not supported")
        server, doi = _server(id)
        url = f"https://www.{server}.org/content/{doi}v1.full.pdf"
        content = _download_pdf(url)
        if not content[:5].startswith(b"%PDF"):
            raise RuntimeError(f"bioRxiv returned a non-PDF body for {doi}")

        FETCH_DIR.mkdir(parents=True, exist_ok=True)
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", doi).strip("._") or "record"
        path = FETCH_DIR / f"{safe}.pdf"
        path.write_bytes(content)
        return FetchedFile(body=str(path), mime="application/pdf")


def _download_pdf(url: str) -> bytes:
    """Download ``url`` with a browser-like UA, retrying transient 429/403 blocks."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
        ),
        "Accept": "application/pdf,*/*",
        "Accept-Language": "en-US,en;q=0.9",
    }
    last_status = 0
    for attempt in range(3):
        response = httpx.get(url, timeout=60.0, follow_redirects=True, headers=headers)
        if response.status_code == 200:
            return response.content
        if response.status_code in (403, 429) or 500 <= response.status_code < 600:
            last_status = response.status_code
            time.sleep(3 * (attempt + 1))
            continue
        response.raise_for_status()
    raise RuntimeError(
        f"bioRxiv PDF download failed after retries (HTTP {last_status}); "
        f"www.biorxiv.org may be blocking automated access — try again later."
    )
