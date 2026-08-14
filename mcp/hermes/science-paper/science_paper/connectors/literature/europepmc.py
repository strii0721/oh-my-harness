"""Europe PMC connector — the Europe PMC REST API (EBI).

Ported from the openscience project
(backend/cli/src/science/connectors/literature/europepmc.ts, Apache-2.0).

A single search endpoint returns rich records (``resultType=core`` includes the
abstract). Ids are namespaced by source (e.g. "MED/12345678", "PMC/PMC123");
fetch resolves them back through the same search endpoint via ``ext_id``/``src``.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

import httpx

from ...types import ConnectorHit, FetchOptions, FetchedFile, SearchOptions
from .shared import raw, snippet

__all__ = ["EuropepmcConnector"]

BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest"


def _http_get_json(url: str) -> dict[str, Any]:
    response = httpx.get(url, timeout=30.0)
    response.raise_for_status()
    return response.json()


def _journal_name(r: dict[str, Any]) -> str | None:
    """The publication venue, from whichever shape the record uses."""
    return (r.get("journalInfo") or {}).get("journal", {}).get("title") or r.get("journalTitle")


def _url(r: dict[str, Any]) -> str | None:
    if r.get("source") and r.get("id"):
        return f"https://europepmc.org/article/{r['source']}/{r['id']}"
    if r.get("doi"):
        return f"https://doi.org/{r['doi']}"
    return None


def _to_hit(r: dict[str, Any]) -> ConnectorHit:
    meta = ". ".join(
        str(x) for x in [r.get("authorString"), _journal_name(r), r.get("pubYear")] if x
    )
    rid = r.get("id") or ""
    return ConnectorHit(
        id=f"{r.get('source')}/{rid}" if r.get("source") and rid else rid,
        title=snippet(r.get("title"), 300) or rid or "Untitled",
        summary=snippet(r.get("abstractText")) or (meta or None),
        url=_url(r),
        score=r.get("citedByCount")
        if isinstance(r.get("citedByCount"), (int, float))
        else None,
        extra=raw(r),
    )


class EuropepmcConnector:
    """Life-science literature and full-text via the Europe PMC REST API."""

    id = "europepmc"
    name = "Europe PMC"
    domain = "literature"
    description = "Life-science literature and full-text (PubMed, PMC, Agricola, patents) via EBI."
    formats: list[str] | None = None

    def search(self, query: str, opts: SearchOptions | None = None) -> list[ConnectorHit]:
        limit = opts.get("limit") if opts else None
        size = min(limit if isinstance(limit, int) else 10, 50)
        data = _http_get_json(
            f"{BASE}/search?query={quote(query)}&format=json&resultType=core&pageSize={size}"
        )
        return [_to_hit(r) for r in (data.get("resultList") or {}).get("result") or []]

    def fetch(self, id: str, opts: FetchOptions | None = None) -> dict[str, Any] | None:
        slash = id.find("/")
        query = f"ext_id:{id[slash + 1:]} AND src:{id[:slash]}" if slash > 0 else id
        data = _http_get_json(
            f"{BASE}/search?query={quote(query)}&format=json&resultType=core&pageSize=1"
        )
        results = (data.get("resultList") or {}).get("result") or []
        return results[0] if results else None

    def fetchFile(self, id: str, format: str, opts: FetchOptions | None = None) -> FetchedFile:
        raise NotImplementedError("europepmc fetchFile is not supported")
