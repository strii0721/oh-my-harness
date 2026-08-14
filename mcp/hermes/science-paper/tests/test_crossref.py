"""Tests for the Crossref connector (JSON parsing, JATS strip, relevance score)."""

from __future__ import annotations

from science_paper.connectors.literature import crossref
from science_paper.connectors.literature.crossref import CrossrefConnector

from conftest import requires_network

SAMPLE_WORK = {
    "DOI": "10.1000/abc123",
    "title": ["A study on cancer"],
    "subtitle": ["with new insights"],
    "abstract": "<jats:p>Some <jats:italic>abstract</jats:italic> text.</jats:p>",
    "container-title": ["Journal of Testing"],
    "publisher": "Test Press",
    "type": "journal-article",
    "URL": "https://doi.org/10.1000/abc123",
    "score": 3.25,
    "is-referenced-by-count": 42,
    "issued": {"date-parts": [[2021, 3]]},
    "author": [{"given": "Jane", "family": "Doe"}, {"given": "John", "family": "Smith"}],
}
SEARCH_RESPONSE = {"message": {"total-results": 1, "items": [SAMPLE_WORK]}}


def test_search_parses_fields(monkeypatch):
    captured: dict[str, str] = {}

    def fake(url: str):
        captured["url"] = url
        return SEARCH_RESPONSE

    monkeypatch.setattr(crossref, "_http_get_json", fake)
    hits = CrossrefConnector().search("cancer", {"limit": 3})
    assert len(hits) == 1
    hit = hits[0]
    assert hit.id == "10.1000/abc123"
    assert hit.title == "A study on cancer: with new insights"
    assert "Some abstract text." in hit.summary
    assert "<jats:" not in hit.summary
    assert hit.score == 3.25
    assert hit.url == "https://doi.org/10.1000/abc123"
    assert "query=cancer" in captured["url"]
    assert "rows=3" in captured["url"]


def test_fetch_uses_doi_path(monkeypatch):
    captured: dict[str, str] = {}

    def fake(url: str):
        captured["url"] = url
        return {"message": SAMPLE_WORK}

    monkeypatch.setattr(crossref, "_http_get_json", fake)
    rec = CrossrefConnector().fetch("https://doi.org/10.1000/abc123")
    assert rec == SAMPLE_WORK
    assert "works/10.1000%2Fabc123?" in captured["url"]


def test_year_falls_back_to_published(monkeypatch):
    work = {"DOI": "10.1/x", "published": {"date-parts": [[2019, 12]]}}
    monkeypatch.setattr(crossref, "_http_get_json", lambda url: {"message": {"items": [work]}})
    hit = CrossrefConnector().search("x")[0]
    assert hit.summary and "2019" in hit.summary


def test_author_merges_given_and_family():
    work = {
        "DOI": "10.1/y",
        "title": ["T"],
        "author": [{"given": "Jane", "family": "Doe"}, {"name": "Mega Org"}],
    }
    hit = crossref._to_hit(work)
    assert hit.summary and "Jane Doe" in hit.summary
    assert "Mega Org" in hit.summary


def test_fetch_file_not_implemented():
    try:
        CrossrefConnector().fetchFile("10.1000/abc123", "xml")
    except NotImplementedError:
        pass
    else:
        raise AssertionError("expected NotImplementedError")


@requires_network
def test_crossref_smoke_live_search():
    hits = CrossrefConnector().search("cancer", {"limit": 3})
    assert hits
    assert all(h.title and h.id for h in hits)
