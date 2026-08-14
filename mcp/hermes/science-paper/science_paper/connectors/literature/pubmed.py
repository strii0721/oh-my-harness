"""PubMed connector — NCBI E-utilities (esearch + esummary).

Ported from the openscience project
(backend/cli/src/science/connectors/literature/pubmed.ts, Apache-2.0).

Search is two hops: ESearch (query → PMID list) then ESummary (PMIDs → citation
metadata). Fetch adds the abstract text via EFetch. All endpoints are public
and key-free. NCBI allows ~3 requests/second without an API key, so requests
are paced to ≥0.34s apart via a module-level timestamp.
"""

from __future__ import annotations

import re
import time
from typing import Any
from urllib.parse import quote

import httpx

from ...types import ConnectorHit, FetchOptions, FetchedFile, SearchOptions
from .shared import raw, snippet

__all__ = ["PubmedConnector"]

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

# NCBI allows ~3 requests/second without an API key (per host).
MIN_INTERVAL_S = 0.34
_LAST_REQUEST_AT = 0.0


def _pace() -> None:
    """Enforce ≥0.34s spacing between requests to NCBI E-utilities."""
    global _LAST_REQUEST_AT
    elapsed = time.monotonic() - _LAST_REQUEST_AT
    if elapsed < MIN_INTERVAL_S:
        time.sleep(MIN_INTERVAL_S - elapsed)
    _LAST_REQUEST_AT = time.monotonic()


def _http_get(url: str) -> str:
    _pace()
    response = httpx.get(url, timeout=30.0)
    response.raise_for_status()
    return response.text


def _http_get_json(url: str) -> dict[str, Any]:
    import json

    return json.loads(_http_get(url))


def _citation(s: dict[str, Any]) -> str | None:
    """A compact authors + venue citation for the search summary."""
    authors = [a.get("name") for a in s.get("authors") or [] if a.get("name")][:3]
    lead = ""
    if authors:
        lead = ", ".join(authors) + (". " if len(s.get("authors") or []) <= 3 else " et al. ")
    venue = ", ".join(x for x in [s.get("fulljournalname") or s.get("source"), s.get("pubdate")] if x)
    out = f"{lead}{venue}".strip()
    return out if out else None


class PubmedConnector:
    """Biomedical literature via NCBI E-utilities (PubMed/MEDLINE)."""

    id = "pubmed"
    name = "PubMed"
    domain = "literature"
    description = "Biomedical literature abstracts and citations from NCBI (MEDLINE/PubMed)."
    formats: list[str] | None = None

    def search(self, query: str, opts: SearchOptions | None = None) -> list[ConnectorHit]:
        limit = opts.get("limit") if opts else None
        size = min(limit if isinstance(limit, int) else 10, 50)
        esearch = _http_get_json(
            f"{BASE}/esearch.fcgi?db=pubmed&retmode=json&sort=relevance"
            f"&retmax={size}&term={quote(query)}"
        )
        ids = (esearch.get("esearchresult") or {}).get("idlist") or []
        if not ids:
            return []

        esummary = _http_get_json(
            f"{BASE}/esummary.fcgi?db=pubmed&retmode=json&id={','.join(ids)}"
        )
        result = esummary.get("result") or {}
        hits = []
        for pmid in ids:
            s = result.get(pmid)
            if not isinstance(s, dict):
                continue
            hits.append(
                ConnectorHit(
                    id=s.get("uid") or "",
                    title=snippet(s.get("title"), 300) or f"PMID {s.get('uid')}",
                    summary=_citation(s),
                    url=f"https://pubmed.ncbi.nlm.nih.gov/{s.get('uid')}/",
                    extra=raw(s),
                )
            )
        return hits

    def fetch(self, id: str, opts: FetchOptions | None = None) -> dict[str, Any] | None:
        clean = re.sub(r"[^0-9]", "", id)
        if not clean:
            return None
        esummary = _http_get_json(
            f"{BASE}/esummary.fcgi?db=pubmed&retmode=json&id={clean}"
        )
        record = esummary.get("result", {}).get(clean)
        summary = record if isinstance(record, dict) else None

        abstract: str | None = None
        try:
            text = _http_get(
                f"{BASE}/efetch.fcgi?db=pubmed&rettype=abstract&retmode=text&id={clean}"
            ).strip()
            abstract = text or None
        except Exception:
            pass

        return {
            "pmid": clean,
            "url": f"https://pubmed.ncbi.nlm.nih.gov/{clean}/",
            "summary": summary,
            "abstract": abstract,
        }

    def fetchFile(self, id: str, format: str, opts: FetchOptions | None = None) -> FetchedFile:
        raise NotImplementedError("pubmed fetchFile is not supported")
